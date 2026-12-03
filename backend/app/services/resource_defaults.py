"""Bounded admission defaults from already projected selected records only."""
from typing import get_args

from app.schemas.resource_selection import ResourceApplication
from app.services.civitai_sampling import SamplerName, SchedulerName, split_sampler_scheduler


def apply_resource_defaults(selection, records, params):
    """Return overrides and a closed snapshot; never alter rows or caller params.

    Each candidate is (normalized value or None, resource ID, public source field).
    None means a projected label with no supported interpretation. Missing or
    invalid projection fields never enter the candidate set.
    """
    overrides = {}
    app = {'apply_trigger_words': selection.apply_trigger_words,
           'apply_recommended_parameters': selection.apply_recommended_parameters,
           'trigger_words': [], 'parameters': [], 'skipped': []}

    def skip(parameter, resource_id, reason):
        item = {'parameter': parameter, 'resource_id': resource_id, 'reason': reason}
        if item not in app['skipped']:
            app['skipped'].append(item)

    seen = set()
    for record in records:
        if not selection.apply_trigger_words:
            if record.trigger_words:
                skip('trigger_words', record.resource_id, 'disabled')
            continue
        for word in record.trigger_words:
            if word not in seen:
                seen.add(word)
                app['trigger_words'].append({'word': word, 'resource_id': record.resource_id})
    if app['trigger_words']:
        overrides['prompt'] = ', '.join([item['word'] for item in app['trigger_words']] + [params['prompt']])

    fields = ('sampler_name', 'scheduler', 'steps', 'cfg', 'width', 'height', 'clip_skip')
    candidates = {field: [] for field in fields}
    for record in records:
        for key, recommendation in record.recommended_parameters.items():
            field = 'sampler_name' if key == 'sampler' else key
            value = recommendation.value
            source = (record.resource_id, recommendation.source_field)
            if key == 'sampler':
                sampler, scheduler = split_sampler_scheduler(value)
                sampler = sampler.strip().casefold()
                value = sampler if sampler in get_args(SamplerName) else None
                if scheduler is not None:
                    candidates['scheduler'].append((scheduler, *source))
            elif key == 'scheduler':
                value = ' '.join(value.strip().casefold().split())
                # Known SGM suffix spelling also names that canonical scheduler.
                if value == 'sgm uniform': value = 'sgm_uniform'
                if value not in get_args(SchedulerName): value = None
            candidates[field].append((value, *source))

    for field in fields:
        entries = candidates[field]
        if not entries:
            continue
        reason = None
        if params.get(field) is not None:
            reason = 'caller_override'
        elif not selection.apply_recommended_parameters:
            reason = 'disabled'
        elif params.get('use_workflow_defaults'):
            reason = 'workflow_defaults'
        elif field == 'clip_skip':
            reason = 'unsupported_parameter'
        if reason:
            for _, resource_id, _ in entries: skip(field, resource_id, reason)
            continue
        usable = []
        for value, resource_id, source_field in entries:
            if value is None:
                skip(field, resource_id, 'unsupported_value')
            else:
                usable.append((value, resource_id, source_field))
        if not usable:
            continue
        value = usable[0][0]
        if any(item[0] != value for item in usable[1:]):
            for _, resource_id, _ in usable: skip(field, resource_id, 'conflict')
            continue
        sources = []
        for _, resource_id, source_field in usable:
            source = {'resource_id': resource_id, 'source_field': source_field}
            if source not in sources: sources.append(source)
        overrides[field] = value
        app['parameters'].append({'parameter': field, 'value': value, 'sources': sources})
    return overrides, ResourceApplication.model_validate(app).model_dump()
