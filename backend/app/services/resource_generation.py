"""Read-only exact-ID binding and manifest selection for local generation."""
from collections.abc import Callable
from copy import deepcopy
from functools import partial
import json
import os
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core import workflow
from app.core.resources import MODEL_EXTENSIONS, _split_dirs, comfyui_lora_loader_name
from app.core.workflow_manifest import CapabilityRequest, WorkflowManifest, manifest_covers, parse_manifest, validate_manifest
from app.db.models import DownloadedResource
from app.schemas.resource_selection import ResourceBinding, ResourceSelection
from app.schemas.resources import ResourceRecord
from app.services.lora_delivery import digest
from app.services.resource_defaults import apply_resource_defaults
from app.services.resource_records import LOCAL_TRAINING_PROVIDER, WORKFLOW_FAMILIES, project_resource

ERRORS = {
    'invalid_resource_selection': (422, 'Resource selection requires closed selectors and local single-image template mode.',
        'Use checkpoint_id and an explicit ordered loras list; remove raw selectors and aliases.'),
    'resource_not_found': (404, 'A selected resource record does not exist.', 'Choose an existing ID from resource_records.'),
    'resource_unavailable': (409, 'A selected resource is unavailable for its required local loader role.',
        'Choose an installed resource with one unambiguous regular file under the configured role roots.'),
    'no_matching_workflow': (409, 'No supported workflow matches the selected resources.',
        'Choose resources from a supported family with a matching txt2img template and LoRA capacity.'),
}


_TRAINED_LORA_UNAVAILABLE_HINT = (
    'Check the training job and restore the exact verified publication before selecting this resource again.'
)


class ResourceSelectionError(ValueError):
    def __init__(self, code, supported_families=None, *, managed_publication=False):
        self.status, message, hint = ERRORS[code]
        self.detail = {'code': code, 'message': message, 'hint': hint}
        if managed_publication:
            self.detail['hint'] = _TRAINED_LORA_UNAVAILABLE_HINT
            self.detail['details'] = {'reason': 'training_publication_unverified'}
        if supported_families is not None:
            self.detail['details'] = {'supported_families': supported_families}
        super().__init__(code)


def validate_resource_mode(raw, *, custom=False):
    """Run before permissive legacy schemas discard unsupported/falsey fields."""
    if not isinstance(raw, dict) or raw.get('resource_selection') is None:
        return raw
    conflicts = ('checkpoint','lora','loras','lora_strength','diffusion_model','text_encoder','vae',
                 'character','style')
    if (custom or any(key in raw for key in ('resource_binding', 'application'))
            or any(raw.get(key) is not None for key in conflicts)
            or raw.get('mode', 'template') != 'template'
            or raw.get('execution_target', 'local') != 'local'
            or raw.get('batch_seed_mode', 'shared') != 'shared'
            or ('batch_size' in raw and raw['batch_size'] is not None
                and (type(raw['batch_size']) is not int or raw['batch_size'] != 1))
            or raw.get('workflow') is not None):
        raise ValueError('invalid_resource_selection')
    return raw


def binding_snapshot(value):
    """Validate the closed Backend value and detach every nested structure."""
    return ResourceBinding.model_validate(value).model_dump() if value is not None else None


def artifact_binding(metadata_json):
    """Nullable additive metadata; legacy artifacts need no migration."""
    try:
        metadata = json.loads(metadata_json) if metadata_json else {}
        return binding_snapshot(metadata.get('resource_binding')) if isinstance(metadata, dict) else None
    except (ValueError, TypeError):
        return None


ResourceVerifier = Callable[[DownloadedResource, ResourceRecord, Path], str]


def _locator(stored, configured, *, expected_sha256=None, verify=None):
    try:
        source = Path(stored).expanduser()
        target = source.resolve(strict=True)
        if not target.is_file() or not os.access(target, os.R_OK) or source.suffix.lower() not in MODEL_EXTENSIONS:
            raise ValueError()
        roots = list(dict.fromkeys(root.absolute() for root in _split_dirs(configured)))
        locators = set()
        for root in roots:
            try:
                relative = source.absolute().relative_to(root)
            except ValueError:
                continue
            if '..' in relative.parts or not target.is_relative_to(root.resolve()):
                raise ValueError()
            locators.add(relative.as_posix())
        if len(locators) != 1:
            raise ValueError()
        locator = locators.pop()
        candidates = set()
        for root in roots:
            candidate = root / locator
            if candidate.exists() or candidate.is_symlink():
                resolved = candidate.resolve(strict=True)
                if not resolved.is_relative_to(root.resolve()) or not resolved.is_file() or not os.access(resolved, os.R_OK):
                    raise ValueError()
                candidates.add(resolved)
        if candidates != {target}:
            raise ValueError()
        if expected_sha256 is not None and digest(target) != expected_sha256:
            raise ValueError()
    except (OSError, RuntimeError, ValueError, TypeError):
        raise ResourceSelectionError(
            'resource_unavailable', managed_publication=expected_sha256 is not None,
        ) from None
    if verify is not None:
        verify(target)
    return locator


def _supports_text_image_manifest(manifest: WorkflowManifest, template: str, family: str) -> bool:
    return (
        not validate_manifest(manifest, expected_id=template)
        and not manifest.deprecated
        and manifest_covers(manifest, CapabilityRequest('txt2img', family, io=('text',)))
        and set(manifest.io) == {'text'}
        and set(manifest.conditioning) <= {'lora_model_only', 'multi_lora'}
    )


def _text_image_graph_nodes(graph: dict, model_family: str) -> dict[str, list[str]]:
    """Validate the single model, prompt, sampler and output path used by exact-ID generation."""
    classes: dict[str, list[str]] = {}
    for node_id, node in graph.items():
        if not isinstance(node, dict) or not isinstance(node.get('inputs'), dict):
            raise ValueError()
        classes.setdefault(node.get('class_type'), []).append(node_id)

    split = 'UNETLoader' in classes
    loader_kind = 'LoraLoaderModelOnly' if split else 'LoraLoader'
    latent_kind = 'EmptySD3LatentImage' if split and model_family != 'krea2' else 'EmptyLatentImage'
    loaders = classes.get(loader_kind, [])
    expected = {'KSampler': 1, 'CLIPTextEncode': 2, latent_kind: 1, 'VAEDecode': 1, 'SaveImage': 1}
    expected.update({'UNETLoader': 1, 'CLIPLoader': 1, 'VAELoader': 1} if split else {'CheckpointLoaderSimple': 1})
    if loaders:
        expected[loader_kind] = len(loaders)
    if 'PreviewImage' in classes:
        expected['PreviewImage'] = 1
    if {kind: len(ids) for kind, ids in classes.items()} != expected:
        raise ValueError()

    def node(kind):
        return classes[kind][0]

    checkpoint = node('UNETLoader' if split else 'CheckpointLoaderSimple')
    if ('unet_name' if split else 'ckpt_name') not in graph[checkpoint]['inputs']:
        raise ValueError()
    clip = [node('CLIPLoader'), 0] if split else [checkpoint, 1]
    vae = [node('VAELoader'), 0] if split else [checkpoint, 2]
    model = checkpoint
    for loader in loaders:
        inputs = graph[loader]['inputs']
        if inputs.get('model') != [model, 0] or not {'lora_name', 'strength_model'} <= inputs.keys():
            raise ValueError()
        if not split:
            if inputs.get('clip') != clip or 'strength_clip' not in inputs:
                raise ValueError()
            clip = [loader, 1]
        model = loader

    sampler = graph[node('KSampler')]['inputs']
    if sampler.get('model') != [model, 0] or sampler.get('latent_image') != [node(latent_kind), 0]:
        raise ValueError()
    texts = classes['CLIPTextEncode']
    if {tuple(sampler.get(key, [])) for key in ('positive', 'negative')} != {(key, 0) for key in texts}:
        raise ValueError()
    if any(graph[key]['inputs'].get('clip') != clip for key in texts):
        raise ValueError()
    decode = graph[node('VAEDecode')]['inputs']
    if decode.get('samples') != [node('KSampler'), 0] or decode.get('vae') != vae:
        raise ValueError()
    if graph[node('SaveImage')]['inputs'].get('images') != [node('VAEDecode'), 0]:
        raise ValueError()
    if 'PreviewImage' in classes and graph[node('PreviewImage')]['inputs'].get('images') != [node('VAEDecode'), 0]:
        raise ValueError()
    return classes


def recipe_graph_nodes(manifest: WorkflowManifest, graph: dict) -> dict[str, list[str]] | None:
    """Give recipe authoring the graph nodes admitted by the exact-ID resolver."""
    if (manifest.model_family not in WORKFLOW_FAMILIES.values()
            or not _supports_text_image_manifest(manifest, manifest.id, manifest.model_family)):
        return None
    try:
        classes = _text_image_graph_nodes(graph, manifest.model_family)
        if 'LoraLoader' in classes or 'LoraLoaderModelOnly' in classes:
            # The resolver allocates new numeric node IDs when growing the chain.
            for node_id in graph:
                int(node_id)
        return classes
    except (ValueError, TypeError, KeyError, AttributeError):
        return None


def _selected_graph(template, lora_count, family):
    try:
        raw = json.loads((workflow.WORKFLOWS_DIR / f'{template}.meta.json').read_text(encoding='utf-8'))
        manifest = parse_manifest(template, raw)
        if not _supports_text_image_manifest(manifest, template, family):
            raise ValueError()
        graph = workflow.load_template(template)
        classes = _text_image_graph_nodes(graph, manifest.model_family)
        split = 'UNETLoader' in classes
        loaders = classes.get('LoraLoaderModelOnly' if split else 'LoraLoader', [])
        if bool(loaders) != bool(lora_count) or len(loaders) > lora_count:
            raise ValueError()

        graph = deepcopy(graph)
        if loaders:
            # Grow the validated chain to the ordered list passed to apply_params.
            model = loaders[-1]
            loader = graph[model]
            next_id = max(int(key) for key in graph) + 1
            for offset in range(lora_count - len(loaders)):
                new_id = str(next_id + offset)
                graph[new_id] = deepcopy(loader)
                graph[new_id]['inputs']['model'] = [model, 0]
                if not split:
                    graph[new_id]['inputs']['clip'] = [model, 1]
                model = new_id
            graph[classes['KSampler'][0]]['inputs']['model'] = [model, 0]
            if not split:
                for text in classes['CLIPTextEncode']:
                    graph[text]['inputs']['clip'] = [model, 1]
        return graph
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise ResourceSelectionError('no_matching_workflow') from None

def _templates(lora_count):
    """Only mapped families and executable text-only graphs are offered."""
    choices = []
    for path in sorted(workflow.WORKFLOWS_DIR.glob('*.meta.json')):
        template = path.name.removesuffix('.meta.json')
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
            family = raw.get('model_family')
            if family not in WORKFLOW_FAMILIES.values(): continue
            graph = _selected_graph(template, lora_count, family)
            choices.append((template, family, graph))
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    return choices


def resolve_selection(
    selection: ResourceSelection, template, db: Session, settings, *, params,
    verify_resource: ResourceVerifier | None = None,
):
    """Resolve the exact chosen files using the caller's verification policy."""
    choices = _templates(len(selection.loras))
    supported = sorted({family for _, family, _ in choices})
    def no_match(): return ResourceSelectionError('no_matching_workflow', supported)
    records = []
    def lookup(resource_id, role):
        # SQLite integer primary keys cannot represent a larger positive ID.
        if resource_id > 2**63 - 1:
            raise ResourceSelectionError('resource_not_found')
        row = db.get(DownloadedResource, resource_id)
        if row is None: raise ResourceSelectionError('resource_not_found')
        trained = row.provider == LOCAL_TRAINING_PROVIDER
        roles = {'checkpoint', 'diffusion_model'} if role == 'checkpoint' else {role}
        if row.resource_type not in roles or row.status not in {'installed','available'} or not row.local_path:
            raise ResourceSelectionError('resource_unavailable', managed_publication=trained)
        try: projected = project_resource(row)
        except (ValidationError, ValueError, TypeError):
            raise no_match() from None
        # A masked public path cannot be published as an executable locator,
        # and using its raw held value would leak it. Refuse without substitution.
        if projected.path_available is not True or projected.local_path != row.local_path:
            raise ResourceSelectionError('resource_unavailable', managed_publication=trained)
        if trained and (
            role != 'lora'
            or not projected.sha256
            or (
                projected.sha256_verified is not True
                if verify_resource is None
                else not projected.training_job_id
            )
        ):
            raise ResourceSelectionError('resource_unavailable', managed_publication=True)
        if projected.model_family is None or (records and projected.model_family != records[0].model_family): raise no_match()
        records.append(projected)
        return row, projected

    def bind(row, projected, roots):
        trained = row.provider == LOCAL_TRAINING_PROVIDER
        locator = _locator(
            row.local_path,
            roots,
            expected_sha256=projected.sha256 if trained and verify_resource is None else None,
            verify=partial(verify_resource, row, projected) if verify_resource is not None else None,
        )
        if trained:
            locator = comfyui_lora_loader_name(locator, settings.comfyui_base_url)
        return {
            'resource_id': row.id,
            'locator': locator,
            'sha256': projected.sha256,
            'sha256_verified': True if verify_resource is not None else projected.sha256_verified,
        }

    base, base_projection = lookup(selection.checkpoint_id, 'checkpoint')
    family = base_projection.model_family
    matching = [item for item in choices if item[1] == family and (template is None or item[0] == template)]
    if not matching: raise no_match()
    chosen, _, graph = matching[0]
    split = any(node['class_type'] == 'UNETLoader' for node in graph.values())
    if not split and base_projection.resource_type != 'checkpoint': raise ResourceSelectionError('resource_unavailable')
    checkpoint = bind(base, base_projection, getattr(settings,
        'comfyui_diffusion_models_dir' if split else 'comfyui_checkpoints_dir'))
    # Fixed split components use the template's exact locator in their own roots.
    # Do not inventory/hash unrelated models or infer readiness from a filename.
    for node in graph.values():
        component = {'CLIPLoader': ('clip_name', 'comfyui_text_encoders_dir'),
                     'VAELoader': ('vae_name', 'comfyui_vae_dir')}.get(node['class_type'])
        if component:
            key, setting = component
            roots = getattr(settings, setting)
            locator = node['inputs'][key]
            paths = [root / locator for root in _split_dirs(roots)]
            path = next((path for path in paths if path.exists() or path.is_symlink()), None)
            if path is None or _locator(path, roots) != locator: raise ResourceSelectionError('resource_unavailable')
    loras=[]
    for entry in selection.loras:
        row, projected = lookup(entry.resource_id, 'lora')
        item = bind(row, projected, settings.comfyui_loras_dir)
        loras.append({**item,'strength_model':entry.strength_model,
                      'strength_clip':entry.strength_clip if entry.strength_clip is not None else entry.strength_model})
    defaults, application = apply_resource_defaults(selection, records, params)
    binding = binding_snapshot({'schema_version':1,'template':chosen,'model_family':family,
                                'checkpoint':checkpoint,'loras':loras,'application':application})
    return {**defaults,'template':chosen,'checkpoint':checkpoint['locator'],
            'loras':[{'name':item['locator'],'strength_model':item['strength_model'],'strength_clip':item['strength_clip']} for item in loras],
            'batch_size':1,'resource_binding':binding,'resource_selection':selection.model_dump(),
            'resolved_resource_workflow':graph}
