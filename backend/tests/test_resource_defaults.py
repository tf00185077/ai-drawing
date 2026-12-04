"""Defaults at registered MCP -> route/SQLite -> actual compiler/recording.

Removing admission application, precedence, or snapshot detachment must fail here.
Transport, model files and ComfyUI outputs use the existing synthetic rig.
"""
from copy import deepcopy
import json

import pytest

from app.core import queue
from app.db.models import DownloadedResource, GeneratedArtifact, GeneratedImage
from .test_resource_generation import rig, call, selection, Execution


def metadata(rig, resource_id, *, words=(), parameters=None):
    with rig.factory() as db:
        row = db.get(DownloadedResource, resource_id)
        raw = json.loads(row.metadata_json)
        raw['trigger_words'] = list(words)
        raw['recommended_parameters'] = {
            key: {'value': value, 'source_field': 'version.meta.' + key}
            for key, value in (parameters or {}).items()
        }
        row.metadata_json = json.dumps(raw)
        db.commit()
    rig.writes.clear()


def applied(binding):
    app = binding['application']
    assert len(app['parameters']) == len({item['parameter'] for item in app['parameters']})
    return {item['parameter']: item['value'] for item in app['parameters']}


def skipped(binding):
    return {(item['parameter'], item['resource_id'], item['reason'])
            for item in binding['application']['skipped']}


def compile_job():
    execution = Execution()
    queue._process_pending(execution)
    assert len(execution.graphs) == 1
    return execution, execution.graphs[0]


async def test_two_resource_loras_chain_in_selection_order_and_persist_full_application(rig):
    second_path = rig.roots[1] / 'second.safetensors'
    second_path.write_bytes(b'fixture model')
    with rig.factory() as db:
        second = DownloadedResource(resource_name='second', resource_type='lora', source_url='https://source.invalid/',
            local_path=str(second_path), status='installed', sha256='c' * 64,
            metadata_json=db.get(DownloadedResource, rig.lora).metadata_json)
        db.add(second); db.commit(); second_id = second.id
    # Select in the opposite order to the resource IDs. Full trigger sets also
    # exceed the former aggregate cap; sampler + scheduler gives six sources.
    ids = [rig.checkpoint, second_id, rig.lora]
    words = [['base'], [f'second-{i}' for i in range(32)], [f'first-{i}' for i in range(32)]]
    for resource_id, triggers in zip(ids, words):
        metadata(rig, resource_id, words=triggers, parameters={
            'sampler': 'DPM++ 2M Karras', 'scheduler': 'Karras', 'steps': 29, 'cfg': 6.5,
            'width': 768, 'height': 896, 'clip_skip': 2})
    selected = {'checkpoint_id': rig.checkpoint, 'loras': [
        {'resource_id': second_id, 'strength_model': .75, 'strength_clip': .25},
        {'resource_id': rig.lora, 'strength_model': .6}]}
    result = await call(rig, 'generate', {'prompt': 'a cup', 'negative_prompt': 'blur',
        'seed': 123, 'steps': 13, 'cfg': 5.5, 'width': 512, 'height': 512,
        'resource_selection': selected})
    assert result['ok'], result
    job = result['data']['job_id']; binding = result['data']['resource_binding']
    assert [(item['resource_id'], item['locator'], item['strength_model'], item['strength_clip'])
            for item in binding['loras']] == [
        (second_id, 'second.safetensors', .75, .25),
        (rig.lora, 'AI-Drawing/run/selected.safetensors', .6, .6)]
    assert binding['application']['trigger_words'] == [
        {'word': word, 'resource_id': resource_id}
        for resource_id, triggers in zip(ids, words) for word in triggers]
    scheduler = next(p for p in binding['application']['parameters'] if p['parameter'] == 'scheduler')
    assert scheduler['sources'] == [
        {'resource_id': resource_id, 'source_field': f'version.meta.{field}'}
        for resource_id in ids for field in ('sampler', 'scheduler')]
    assert skipped(binding) == {(field, rid, 'caller_override')
        for rid in ids for field in ('steps', 'cfg', 'width', 'height')} | {
        ('clip_skip', rid, 'unsupported_parameter') for rid in ids}
    execution, graph = compile_job()
    loaders = [(nid, node['inputs']) for nid, node in graph.items() if node['class_type'] == 'LoraLoader']
    assert len(loaders) == 2
    upstream = '4'
    for (nid, inputs), (name, model, clip) in zip(loaders, [
            ('second.safetensors', .75, .25), ('AI-Drawing/run/selected.safetensors', .6, .6)]):
        assert inputs == {'model': [upstream, 0], 'clip': [upstream, 1],
                          'lora_name': name, 'strength_model': model, 'strength_clip': clip}
        upstream = nid
    assert graph['3']['inputs']['model'] == [upstream, 0]
    assert graph['6']['inputs']['clip'] == graph['7']['inputs']['clip'] == [upstream, 1]
    prompt = ', '.join([word for triggers in words for word in triggers] + ['a cup'])
    assert graph['6']['inputs']['text'] == prompt
    assert graph['3']['inputs']['steps'] == 13 and graph['3']['inputs']['cfg'] == 5.5
    queue._check_running_complete(execution)
    queue._reset_for_test()
    status = (await call(rig, 'job_status', {'job_id': job}))['data']
    assert status['resource_binding'] == binding
    artifact_id = status['artifacts'][0]['id']
    detail = await call(rig, 'gallery_get', {'artifact_id': artifact_id})
    assert json.loads(detail['data']['workflow_metadata']['metadata_json'])['resource_binding'] == binding
    with rig.factory() as db:
        artifact = db.get(GeneratedArtifact, artifact_id)
        assert json.loads(artifact.metadata_json)['resource_binding'] == binding
        assert json.loads(artifact.workflow_json) == graph
        image = db.query(GeneratedImage).filter_by(job_id=job).one()
        assert image.prompt == artifact.prompt == prompt


@pytest.mark.parametrize('with_lora', [False, True])
async def test_registered_defaults_reach_real_graph_and_canonical_fresh_reads(rig, monkeypatch, caplog, with_lora):
    metadata(rig, rig.checkpoint, words=['cup', 'Exact Case', 'cup'], parameters={
        'sampler': 'DPM++ 2M Karras', 'steps': 29, 'cfg': 6.5, 'width': 768, 'height': 896})
    metadata(rig, rig.lora, words=['Exact Case', 'exact case', 'LoRA'], parameters={
        'sampler': 'dpmpp_2m', 'scheduler': 'Karras', 'steps': 29, 'cfg': 6.5, 'width': 768})
    result = await call(rig, 'generate', {'prompt': 'cup,  original\n text ', 'negative_prompt': 'NEG',
        'seed': 123, 'resource_selection': selection(rig, with_lora)})
    assert result['ok'], result
    data = result['data']; job = data['job_id']; binding = deepcopy(data['resource_binding'])
    app = binding['application']
    words = ['cup', 'Exact Case', 'exact case', 'LoRA'] if with_lora else ['cup', 'Exact Case']
    assert app['apply_trigger_words'] is True and app['apply_recommended_parameters'] is True
    assert app['trigger_words'] == [{'word': word, 'resource_id': rig.checkpoint if i < 2 else rig.lora}
                                    for i, word in enumerate(words)]
    assert applied(binding) == {'sampler_name': 'dpmpp_2m', 'scheduler': 'karras',
                                'steps': 29, 'cfg': 6.5, 'width': 768, 'height': 896}
    assert not app['skipped']
    scheduler = next(item for item in app['parameters'] if item['parameter'] == 'scheduler')
    assert scheduler['sources'] == ([{'resource_id': rig.checkpoint, 'source_field': 'version.meta.sampler'},
                                     {'resource_id': rig.lora, 'source_field': 'version.meta.scheduler'}] if with_lora else
                                    [{'resource_id': rig.checkpoint, 'source_field': 'version.meta.sampler'}])
    sampler = next(item for item in app['parameters'] if item['parameter'] == 'sampler_name')
    assert sampler['sources'] == ([{'resource_id': rig.checkpoint, 'source_field': 'version.meta.sampler'},
                                   {'resource_id': rig.lora, 'source_field': 'version.meta.sampler'}] if with_lora else
                                  [{'resource_id': rig.checkpoint, 'source_field': 'version.meta.sampler'}])
    # Response, selected row, selector and source graph mutations cannot change admitted work.
    data['resource_binding']['application']['trigger_words'].clear()
    data['resource_binding']['application']['parameters'][0]['sources'].clear()
    pending = queue.get_job_status(job)
    assert pending['resource_binding'] == binding
    pending['resource_binding']['application']['parameters'].clear()
    metadata(rig, rig.checkpoint, words=['LATER'], parameters={'steps': 80})
    monkeypatch.setattr(queue, 'load_template', lambda *_: pytest.fail('must use admitted graph'))
    execution, graph = compile_job()
    expected_prompt = ', '.join([*words, 'cup,  original\n text '])
    assert graph['6']['inputs']['text'] == expected_prompt
    assert graph['7']['inputs']['text'] == 'NEG'
    assert graph['3']['inputs']['sampler_name'] == 'dpmpp_2m'
    assert graph['3']['inputs']['scheduler'] == 'karras'
    assert (graph['3']['inputs']['steps'], graph['3']['inputs']['cfg'], graph['3']['inputs']['seed']) == (29, 6.5, 123)
    assert graph['5']['inputs'] == {'batch_size': 1, 'width': 768, 'height': 896}
    assert graph['4']['inputs']['ckpt_name'] == 'selected.safetensors'
    if with_lora:
        assert graph['10']['inputs']['lora_name'] == 'AI-Drawing/run/selected.safetensors'
        assert (graph['10']['inputs']['strength_model'], graph['10']['inputs']['strength_clip']) == (.6, .4)
    assert (await call(rig, 'job_status', {'job_id': job}))['data']['resource_binding'] == binding
    queue._check_running_complete(execution)
    # Forget in-memory status so the route must use canonical artifact metadata.
    queue._reset_for_test()
    status = (await call(rig, 'job_status', {'job_id': job}))['data']
    assert status['resource_binding'] == binding
    artifact_id = status['artifacts'][0]['id']
    detail = await call(rig, 'gallery_get', {'artifact_id': artifact_id})
    stored = json.loads(detail['data']['workflow_metadata']['metadata_json'])
    assert stored['resource_binding'] == binding
    with rig.factory() as db:
        artifact = db.get(GeneratedArtifact, artifact_id)
        assert json.loads(artifact.metadata_json)['resource_binding'] == binding
        assert artifact.prompt == expected_prompt
        image = db.query(GeneratedImage).filter_by(job_id=job).one()
        assert (image.steps, image.cfg) == (29, 6.5)
        assert json.loads(artifact.workflow_json) == graph
    public = json.dumps([binding, status, detail, stored]) + caplog.text
    assert all(secret not in public for secret in ('held-auth', 'held-note', 'held-signature', 'LATER'))
    assert not rig.writes or all('downloaded_resources' not in sql for sql in rig.writes)
    assert all(count == 0 for key, count in rig.effects.items() if key != 'queue')


@pytest.mark.parametrize('trigger,parameters', [(False, False), (False, True), (True, False)])
async def test_explicit_false_controls_survive_registered_forwarding(rig, trigger, parameters):
    metadata(rig, rig.checkpoint, words=['WORD'], parameters={'steps': 31})
    chosen = {**selection(rig), 'apply_trigger_words': trigger, 'apply_recommended_parameters': parameters}
    result = await call(rig, 'generate', {'prompt': '  exact\n bytes ', 'seed': 0, 'resource_selection': chosen})
    assert result['ok'], result
    binding = result['data']['resource_binding']; app = binding['application']
    assert app['apply_trigger_words'] is trigger and app['apply_recommended_parameters'] is parameters
    _, graph = compile_job()
    assert graph['6']['inputs']['text'] == ('WORD,   exact\n bytes ' if trigger else '  exact\n bytes ')
    assert graph['3']['inputs']['steps'] == (31 if parameters else 20)
    assert graph['3']['inputs']['seed'] == 0
    assert applied(binding) == ({'steps': 31} if parameters else {})
    assert skipped(binding) == ({('trigger_words', rig.checkpoint, 'disabled')} if not trigger else set()) | (
        {('steps', rig.checkpoint, 'disabled')} if not parameters else set())


@pytest.mark.parametrize('seed_mode,extra,expected_seed', [
    ('workflow_default', {}, 0), ('fixed', {'seed': 456}, 456), ('random', {}, 987)])
async def test_workflow_defaults_suppress_recommendations_independently_of_triggers(rig, monkeypatch, seed_mode, extra, expected_seed):
    metadata(rig, rig.checkpoint, words=['WORD'], parameters={
        'steps': 33, 'cfg': 9, 'width': 640, 'height': 768, 'sampler': 'Euler a', 'scheduler': 'karras'})
    monkeypatch.setattr(queue.random, 'randint', lambda *_: 987)
    result = await call(rig, 'generate', {'prompt': 'cup', 'resource_selection': selection(rig),
        'use_workflow_defaults': True, 'seed_mode': seed_mode, 'width': 512, **extra})
    assert result['ok'], result
    binding = result['data']['resource_binding']
    assert applied(binding) == {}
    assert skipped(binding) == {(key, rig.checkpoint, 'workflow_defaults') for key in
                                ('steps', 'cfg', 'height', 'sampler_name', 'scheduler')} | {
                                ('width', rig.checkpoint, 'caller_override')}
    _, graph = compile_job()
    assert graph['6']['inputs']['text'] == 'WORD, cup'
    assert (graph['3']['inputs']['steps'], graph['3']['inputs']['cfg'], graph['3']['inputs']['seed']) == (20, 7., expected_seed)
    assert graph['5']['inputs']['width'] == 512 and graph['5']['inputs']['height'] == 1024


async def test_caller_overrides_suppress_conflicts_and_keep_falsey_strings(rig):
    metadata(rig, rig.checkpoint, parameters={'steps': 25, 'cfg': 8, 'width': 640, 'height': 768,
                                           'sampler': 'Euler a Karras', 'scheduler': 'normal'})
    metadata(rig, rig.lora, parameters={'steps': 35, 'cfg': 9, 'width': 896, 'height': 768,
                                      'sampler': 'DPM++ 2M', 'scheduler': 'exponential'})
    result = await call(rig, 'generate', {'prompt': 'cup', 'seed': 0, 'resource_selection': selection(rig, True),
        'sampler_name': '', 'scheduler': 'explicit-native', 'steps': 11, 'cfg': 4, 'width': 512, 'height': None})
    assert result['ok'], result
    binding = result['data']['resource_binding']
    assert applied(binding) == {'height': 768}
    assert skipped(binding) == {(key, resource_id, 'caller_override') for key in
        ('sampler_name', 'scheduler', 'steps', 'cfg', 'width') for resource_id in (rig.checkpoint, rig.lora)}
    _, graph = compile_job()
    assert (graph['3']['inputs']['sampler_name'], graph['3']['inputs']['scheduler']) == ('', 'explicit-native')
    assert (graph['3']['inputs']['steps'], graph['3']['inputs']['cfg']) == (11, 4.)
    assert graph['5']['inputs'] == {'batch_size': 1, 'width': 512, 'height': 768}


@pytest.mark.parametrize('case,want,skips', [
    ('agreement', {'sampler_name': 'euler_ancestral', 'scheduler': 'sgm_uniform', 'cfg': 7., 'height': 768}, set()),
    ('conflict', {}, {('steps', 'conflict'), ('scheduler', 'conflict'), ('sampler_name', 'conflict')}),
    ('within_resource', {'sampler_name': 'dpmpp_2m'}, {('scheduler', 'conflict')}),
    ('unsupported', {'scheduler': 'karras', 'width': 640}, {('sampler_name', 'unsupported_value'),
        ('scheduler', 'unsupported_value'), ('clip_skip', 'unsupported_parameter')}),
    ('missing', {}, set()),
])
async def test_bounded_normalization_and_per_field_agreement(rig, case, want, skips):
    cp, lo = {}, {}
    if case == 'agreement':
        cp = {'sampler': 'Euler a SGM Uniform', 'cfg': 7, 'height': 768}
        lo = {'sampler': 'EULER_ANCESTRAL', 'scheduler': 'sgm_uniform', 'cfg': 7.0}
    if case == 'conflict':
        cp = {'sampler': 'Euler', 'scheduler': 'normal', 'steps': 25}
        lo = {'sampler': 'Heun', 'scheduler': 'karras', 'steps': 30}
    if case == 'within_resource': cp = {'sampler': 'DPM++ 2M Karras', 'scheduler': 'normal'}
    if case == 'unsupported':
        cp = {'sampler': 'Mystery sampler', 'scheduler': 'Mystery scheduler', 'clip_skip': 2, 'width': 640}
        lo = {'sampler': 'Mystery sampler', 'scheduler': 'Karras'}
    metadata(rig, rig.checkpoint, parameters=cp); metadata(rig, rig.lora, parameters=lo)
    result = await call(rig, 'generate', {'prompt': 'cup', 'resource_selection': selection(rig, True),
                                        'steps': None, 'cfg': None, 'width': None})
    assert result['ok'], result
    binding = result['data']['resource_binding']
    assert applied(binding) == want
    assert {(key, reason) for key, _, reason in skipped(binding)} == skips
    if case == 'conflict':
        assert skipped(binding) == {(key, rid, 'conflict') for key in ('sampler_name', 'scheduler', 'steps')
                                    for rid in (rig.checkpoint, rig.lora)}
    _, graph = compile_job()
    actual = {**graph['3']['inputs'], **graph['5']['inputs']}
    for key in ('sampler_name', 'scheduler', 'steps', 'cfg', 'width', 'height'):
        assert actual[key] == want.get(key, {'sampler_name': 'dpmpp_2m', 'scheduler': 'normal',
                                           'steps': 20, 'cfg': 7., 'width': 1024, 'height': 1024}[key])


@pytest.mark.parametrize('flag', ['apply_trigger_words', 'apply_recommended_parameters'])
@pytest.mark.parametrize('value', [None, 'false', '', 0, 1, [], {}])
def test_backend_controls_are_strict_private_and_effect_free(rig, flag, value):
    response = rig.client.post('/api/generate/', json={'prompt': 'cup',
        'resource_selection': {**selection(rig), flag: value}})
    assert response.status_code == 422
    assert response.json()['detail']['code'] == 'invalid_resource_selection'
    assert response.json()['detail']['hint']
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


@pytest.mark.parametrize('field,value', [('steps', 0), ('cfg', 0), ('width', 0), ('height', 0)])
async def test_invalid_explicit_values_are_never_replaced_by_recommendations(rig, field, value):
    metadata(rig, rig.checkpoint, parameters={'steps': 28, 'cfg': 6, 'width': 768, 'height': 768})
    body = {'prompt': 'cup', 'resource_selection': selection(rig), field: value}
    response = rig.client.post('/api/generate/', json=body)
    assert response.status_code == 422 and response.json()['detail']['code'] == 'invalid_resource_selection'
    result = await call(rig, 'generate', body)
    assert not result['ok'] and result['error']['code'] == 'invalid_resource_selection'
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


@pytest.mark.parametrize('field', ['application', 'resource_binding'])
@pytest.mark.parametrize('value', [None, {'apply_trigger_words': False, 'held-auth': 'held-note'}])
async def test_caller_cannot_supply_application_or_binding(rig, field, value):
    body = {'prompt': 'cup', 'resource_selection': selection(rig), field: value}
    response = rig.client.post('/api/generate/', json=body)
    assert response.status_code == 422 and response.json()['detail']['code'] == 'invalid_resource_selection'
    result = await call(rig, 'generate', body)
    assert not result['ok'] and result['error']['code'] == 'request_validation_failed'
    assert 'held-auth' not in json.dumps(result) + response.text
    assert not queue._pending and not rig.writes and not any(rig.effects.values())


@pytest.mark.parametrize('fail', [False, True])
async def test_projection_is_only_metadata_authority_in_saved_and_failed_application(rig, caplog, fail):
    # Use actual standard URL encoding of the held synthetic key; unreserved
    # punctuation has no alternate representation in the settled filter.
    (rig.tmp / 'synthetic-key').write_text('held/auth+secret')
    metadata(rig, rig.checkpoint, words=['held/auth+secret', 'held%2Fauth%2Bsecret', 'go https://download.invalid/?signature=held-signature', 'public\x00word'],
        parameters={'steps': 0, 'cfg': 99, 'width': 10, 'height': 1024, 'sampler': 'held/auth+secret', 'clip_skip': 2})
    with rig.factory() as db:
        row = db.get(DownloadedResource, rig.checkpoint)
        raw = json.loads(row.metadata_json)
        raw['recommended_parameters']['height']['source_field'] = 'held-auth'
        raw['source_evidence']['sample'] = {'steps': 44, 'sampler': 'Heun'}
        row.metadata_json = json.dumps(raw)
        row.notes = json.dumps({'steps': 99, 'trigger_words': ['NOTE']})
        db.commit()
        public = __import__('app.services.resource_records', fromlist=['project_resource']).project_resource(row)
    rig.writes.clear()
    result = await call(rig, 'generate', {'prompt': 'cup', 'resource_selection': selection(rig)})
    assert result['ok'], result
    job = result['data']['job_id']; binding = deepcopy(result['data']['resource_binding'])
    assert [item['word'] for item in binding['application']['trigger_words']] == public.trigger_words
    assert applied(binding) == {'height': 1024}
    assert skipped(binding) == {('clip_skip', rig.checkpoint, 'unsupported_parameter')}
    assert binding['application']['parameters'][0]['sources'] == [{'resource_id': rig.checkpoint, 'source_field': 'height'}]
    class Failure(Execution):
        def submit_prompt(self, graph): raise RuntimeError('synthetic failure')
    if fail:
        queue._process_pending(Failure())
        failed = await call(rig, 'job_status', {'job_id': job})
        assert not failed['ok'] and failed['error']['details']['resource_binding'] == binding
        failed['error']['details']['resource_binding']['application']['trigger_words'].clear()
    else:
        execution, _ = compile_job()
        queue._check_running_complete(execution)
        with rig.factory() as db:
            artifact = db.query(GeneratedArtifact).filter_by(job_id=job).one()
            assert json.loads(artifact.metadata_json)['resource_binding'] == binding
        assert all('downloaded_resources' not in sql for sql in rig.writes)
    status = await call(rig, 'job_status', {'job_id': job})
    assert (status['error']['details'] if fail else status['data'])['resource_binding'] == binding
    output = json.dumps([result, binding, status]) + caplog.text
    assert all(value not in output for value in ('held/auth+secret', 'held%2Fauth%2Bsecret', 'held-auth', 'held-signature', 'held-note', 'NOTE'))
    assert (not fail or not rig.writes) and all(count == 0 for key, count in rig.effects.items() if key != 'queue')


async def test_queue_detaches_nested_application_and_caller_parameters(rig):
    metadata(rig, rig.checkpoint, words=['WORD'], parameters={'steps': 27})
    result = await call(rig, 'generate', {'prompt': 'cup', 'resource_selection': selection(rig)})
    binding = deepcopy(result['data']['resource_binding'])
    admitted = queue._pending.pop().params
    job = queue.submit(admitted)
    admitted['prompt'] = 'EDIT'
    admitted['steps'] = 2
    admitted['resource_selection']['apply_trigger_words'] = False
    admitted['resource_binding']['application']['trigger_words'][0]['word'] = 'EDIT'
    admitted['resource_binding']['application']['parameters'][0]['sources'][0]['source_field'] = 'height'
    assert queue.get_job_status(job)['resource_binding'] == binding
    _, graph = compile_job()
    assert graph['6']['inputs']['text'] == 'WORD, cup' and graph['3']['inputs']['steps'] == 27


@pytest.mark.parametrize('explicit_null', [False, True])
def test_old_artifact_application_absent_or_null_reads_through_real_routes(rig, explicit_null):
    from app.core import recording
    old = {'schema_version': 1, 'template': 'default', 'model_family': 'sdxl',
        'checkpoint': {'resource_id': rig.checkpoint, 'locator': 'selected.safetensors',
                       'sha256': 'a' * 64, 'sha256_verified': None}, 'loras': []}
    if explicit_null: old['application'] = None
    with rig.factory() as db:
        recording.save('legacy.png', job_id='old-binding', prompt='old', db=db)
        artifact = db.query(GeneratedArtifact).filter_by(job_id='old-binding').one()
        artifact.metadata_json = json.dumps({'resource_binding': old})
        artifact_id = artifact.id
        db.commit()
    status = rig.client.get('/api/generate/job/old-binding').json()
    assert status['status'] == 'completed'
    assert status['resource_binding'] == {**old, 'application': None}
    detail = rig.client.get(f'/api/gallery/artifacts/{artifact_id}').json()
    assert json.loads(detail['metadata_json'])['resource_binding'] == old


def test_old_binding_without_application_is_readable_and_new_schema_is_closed(rig):
    from app.services.resource_generation import binding_snapshot, artifact_binding
    from pydantic import ValidationError
    old = {'schema_version': 1, 'template': 'default', 'model_family': 'sdxl',
        'checkpoint': {'resource_id': rig.checkpoint, 'locator': 'selected.safetensors',
                       'sha256': 'a' * 64, 'sha256_verified': None}, 'loras': []}
    assert binding_snapshot(old)['application'] is None
    assert artifact_binding(json.dumps({'resource_binding': old}))['application'] is None
    app = {'apply_trigger_words': True, 'apply_recommended_parameters': True,
           'trigger_words': [], 'parameters': [], 'skipped': []}
    for bad in ({**app, 'raw': 'held-auth'}, {**app, 'apply_trigger_words': None},
                {**app, 'parameters': [{'parameter': 'seed', 'value': 3, 'sources': []}]},
                {**app, 'parameters': [{'parameter': 'steps', 'value': True,
                    'sources': [{'resource_id': 1, 'source_field': 'steps'}]}]},
                {**app, 'parameters': [{'parameter': 'steps', 'value': 151,
                    'sources': [{'resource_id': 1, 'source_field': 'steps'}]}]},
                {**app, 'parameters': [{'parameter': 'sampler_name', 'value': 'Mystery',
                    'sources': [{'resource_id': 1, 'source_field': 'sampler'}]}]},
                {**app, 'parameters': [{'parameter': 'width', 'value': 512,
                    'sources': [{'resource_id': 1, 'source_field': 'held-auth'}]}]},
                {**app, 'skipped': [{'parameter': 'steps', 'resource_id': 1, 'reason': 'raw-text'}]}):
        with pytest.raises(ValidationError): binding_snapshot({**old, 'application': bad})
