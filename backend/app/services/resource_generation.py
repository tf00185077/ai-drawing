"""Read-only exact-ID binding for the existing local SDXL generation path."""
from copy import deepcopy
import json
import os
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core import workflow
from app.core.resources import MODEL_EXTENSIONS, _split_dirs
from app.core.workflow_manifest import CapabilityRequest, manifest_covers, parse_manifest, validate_manifest
from app.db.models import DownloadedResource
from app.schemas.resource_selection import ResourceBinding, ResourceSelection
from app.services.resource_records import project_resource
from app.services.resource_defaults import apply_resource_defaults

ERRORS = {
    'invalid_resource_selection': (422, 'Resource selection requires closed selectors and local single-image template mode.',
        'Use checkpoint_id and an explicit ordered loras list; remove raw selectors and aliases.'),
    'resource_not_found': (404, 'A selected resource record does not exist.', 'Choose an existing ID from resource_records.'),
    'resource_unavailable': (409, 'A selected resource is unavailable for its required local loader role.',
        'Choose an installed resource with one unambiguous regular file under the configured role roots.'),
    'no_matching_workflow': (409, 'No supported workflow matches the selected resources.',
        'Choose supported SDXL-family resources and the matching default or default_lora template.'),
}


class ResourceSelectionError(ValueError):
    def __init__(self, code):
        self.status, message, hint = ERRORS[code]
        self.detail = {'code': code, 'message': message, 'hint': hint}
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


def _locator(stored, configured):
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
        return locator
    except (OSError, RuntimeError, ValueError, TypeError):
        raise ResourceSelectionError('resource_unavailable') from None


def _selected_graph(template, lora_count):
    has_lora = bool(lora_count)
    try:
        raw = json.loads((workflow.WORKFLOWS_DIR / f'{template}.meta.json').read_text(encoding='utf-8'))
        manifest = parse_manifest(template, raw)
        if (validate_manifest(manifest, expected_id=template) or manifest.deprecated
                or not manifest_covers(manifest, CapabilityRequest('txt2img','sdxl',io=('text',)))):
            raise ValueError()
        graph = workflow.load_template(template)
        # These existing graphs have one complete model/CLIP path. Labels alone
        # cannot establish capacity or that the selected LoRA actually feeds it.
        classes = {}
        for node_id, node in graph.items():
            if not isinstance(node, dict) or not isinstance(node.get('inputs'), dict):
                raise ValueError()
            classes.setdefault(node.get('class_type'), []).append(node_id)
        expected = {'CheckpointLoaderSimple':1,'KSampler':1,'CLIPTextEncode':2,
                    'EmptyLatentImage':1,'VAEDecode':1,'SaveImage':1}
        if has_lora: expected['LoraLoader'] = 1
        if {key:len(value) for key,value in classes.items()} != expected:
            raise ValueError()
        def node(kind): return classes[kind][0]
        ck = node('CheckpointLoaderSimple')
        model = node('LoraLoader') if has_lora else ck
        clip = [model, 1]
        if has_lora:
            inputs=graph[model]['inputs']
            if inputs.get('model') != [ck,0] or inputs.get('clip') != [ck,1]: raise ValueError()
            if not {'lora_name','strength_model','strength_clip'} <= inputs.keys(): raise ValueError()
        if 'ckpt_name' not in graph[ck]['inputs']: raise ValueError()
        sampler=graph[node('KSampler')]['inputs']
        if sampler.get('model') != [model,0] or sampler.get('latent_image') != [node('EmptyLatentImage'),0]: raise ValueError()
        texts=classes['CLIPTextEncode']
        if {tuple(sampler.get(key,[])) for key in ('positive','negative')} != {(key,0) for key in texts}: raise ValueError()
        if any(graph[key]['inputs'].get('clip') != clip for key in texts): raise ValueError()
        decode=graph[node('VAEDecode')]['inputs']
        if decode.get('samples') != [node('KSampler'),0] or decode.get('vae') != [ck,2]: raise ValueError()
        if graph[node('SaveImage')]['inputs'].get('images') != [node('VAEDecode'),0]: raise ValueError()
        graph = deepcopy(graph)
        if has_lora:
            # Validate the supported template above, then grow its model/CLIP
            # chain to the selected list. apply_params fills loaders in order.
            loader = graph[model]
            next_id = max(int(key) for key in graph) + 1
            for offset in range(lora_count - 1):
                new_id = str(next_id + offset)
                graph[new_id] = deepcopy(loader)
                graph[new_id]['inputs'].update(model=[model, 0], clip=[model, 1])
                model = new_id
            graph[node('KSampler')]['inputs']['model'] = [model, 0]
            for text in texts:
                graph[text]['inputs']['clip'] = [model, 1]
        return graph
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise ResourceSelectionError('no_matching_workflow') from None


def resolve_selection(selection: ResourceSelection, template, db: Session, settings, *, params):
    """No writes, acquisition, inventory scan, provider calls or model-byte reads."""
    chosen = 'default_lora' if selection.loras else 'default'
    records = []
    def bind(resource_id, role):
        # SQLite integer primary keys cannot represent a larger positive ID.
        if resource_id > 2**63 - 1:
            raise ResourceSelectionError('resource_not_found')
        row = db.get(DownloadedResource, resource_id)
        if row is None: raise ResourceSelectionError('resource_not_found')
        if row.resource_type != role or row.status not in {'installed','available'} or not row.local_path:
            raise ResourceSelectionError('resource_unavailable')
        locator = _locator(row.local_path, getattr(settings, f'comfyui_{"checkpoints" if role == "checkpoint" else "loras"}_dir'))
        try: projected = project_resource(row)
        except (ValidationError, ValueError, TypeError):
            raise ResourceSelectionError('no_matching_workflow') from None
        # A masked public path cannot be published as an executable locator,
        # and using its raw held value would leak it. Refuse without substitution.
        if projected.path_available is not True or projected.local_path != row.local_path:
            raise ResourceSelectionError('resource_unavailable')
        if projected.model_family != 'sdxl': raise ResourceSelectionError('no_matching_workflow')
        records.append(projected)
        return {'resource_id':row.id,'locator':locator,'sha256':projected.sha256,'sha256_verified':projected.sha256_verified}
    checkpoint = bind(selection.checkpoint_id,'checkpoint')
    loras=[]
    for entry in selection.loras:
        item=bind(entry.resource_id,'lora')
        loras.append({**item,'strength_model':entry.strength_model,
                      'strength_clip':entry.strength_clip if entry.strength_clip is not None else entry.strength_model})
    if template is not None and template != chosen: raise ResourceSelectionError('no_matching_workflow')
    graph = _selected_graph(chosen,len(loras))
    defaults, application = apply_resource_defaults(selection, records, params)
    binding = binding_snapshot({'schema_version':1,'template':chosen,'model_family':'sdxl',
                                'checkpoint':checkpoint,'loras':loras,'application':application})
    return {**defaults,'template':chosen,'checkpoint':checkpoint['locator'],
            'loras':[{'name':item['locator'],'strength_model':item['strength_model'],'strength_clip':item['strength_clip']} for item in loras],
            'batch_size':1,'resource_binding':binding,'resource_selection':selection.model_dump(),
            'resolved_resource_workflow':graph}
