"""Actual controlled process death, fresh SQLite readers and live lock refusal."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(__file__).with_name('durable_download_process.py')


def child(tmp_path, mode):
    receipt = tmp_path / (mode + '-receipt.json')
    state = tmp_path / (mode + '-state')
    env = {k: os.environ[k] for k in ('PATH', 'TMPDIR', 'AI_DRAWING_TEST_SITES', 'PYTEST_DISABLE_PLUGIN_AUTOLOAD', 'PYTHONDONTWRITEBYTECODE') if k in os.environ}
    env['AI_DRAWING_TEST_ROOT'] = str(state)
    env['TMPDIR'] = str(tmp_path)
    log = (tmp_path / (mode + '-child.log')).open('w')
    process = subprocess.Popen([sys.executable, '-I', '-S', '-B', str(ROOT / 'tools/offline_pytest.py'),
        '--script', str(SCRIPT.with_name('download_backend_process.py') if mode.startswith('backend-') else SCRIPT), str(tmp_path / 'lifecycle.db'), mode, str(receipt)], env=env, stdout=log, stderr=subprocess.STDOUT)
    return process, receipt, log


def ready(process, receipt, log):
    deadline = time.monotonic() + 8
    while not receipt.exists() and process.poll() is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert receipt.exists(), Path(log.name).read_text()
    return json.loads(receipt.read_text())


def invoke(tmp_path, mode):
    process, receipt, log = child(tmp_path, mode)
    try:
        assert process.wait(timeout=8) == 0, Path(log.name).read_text()
        return json.loads(receipt.read_text())
    finally:
        if process.poll() is None: process.kill(); process.wait(timeout=5)
        log.close()


@pytest.mark.parametrize('boundary', ['queued', 'published'])
def test_dead_owner_is_interrupted_once_without_replay_or_file_inference(tmp_path, boundary):
    process, receipt, log = child(tmp_path, boundary)
    try:
        admitted = ready(process, receipt, log)
        identity = admitted['job_id']
        before = invoke(tmp_path, 'read')['jobs'][0]
        assert before['job_id'] == identity
        assert before['status'] == ('queued' if boundary == 'queued' else 'running')
        live = invoke(tmp_path, 'reconcile')
        assert live['error']['code'] == 'download_owner_live_or_uncertain'
        assert invoke(tmp_path, 'read')['jobs'][0] == before
        target = tmp_path / 'models/process.safetensors'
        assert target.exists() is (boundary == 'published')
        # Kill only the disposable process returned by this fixture. wait()
        # confirms its actual exit; the next kernel lock acquisition is the
        # production proof that no supported thread worker can still execute.
        process.kill()
        assert process.wait(timeout=5) != 0
        first = invoke(tmp_path, 'reconcile')['jobs'][0]
        assert first['job_id'] == identity and first['status'] == 'failed'
        assert first['error']['code'] == 'download_interrupted'
        assert first['components'][0]['status'] == 'failed'
        assert first['components'][0]['downloaded_bytes'] == (0 if boundary == 'queued' else 21)
        second = invoke(tmp_path, 'reconcile')['jobs'][0]
        assert second == first
        assert target.exists() is (boundary == 'published')
        if boundary == 'published': assert target.read_bytes() == b'actual isolated bytes'
        print('DURABLE_PROCESS=' + json.dumps({'boundary': boundary, 'job_id': identity,
            'before': before, 'after': first, 'repeat_exact': second == first, 'exit': process.returncode}))
    finally:
        if process.poll() is None: process.kill(); process.wait(timeout=5)
        log.close()


def test_backend_lifespan_restart_interrupts_queued_and_running_once_and_keeps_completed(tmp_path):
    process, receipt, log = child(tmp_path, 'backend-start')
    try:
        before = ready(process, receipt, log)
        complete, queued, running = before['jobs']
        assert [j['status'] for j in before['jobs']] == ['completed', 'queued', 'running']
        assert running['components'][0]['downloaded_bytes'] == 1024 * 1024
        final = tmp_path / 'models' / 'complete.safetensors'
        partial = tmp_path / 'models' / 'running.safetensors.part'
        kept = {p: p.read_bytes() for p in (final, partial)}
        requests = (tmp_path / 'body-requests.txt').read_text()
        assert len(requests.splitlines()) == 2
        process.kill()
        assert process.wait(timeout=5) != 0
        restarted = invoke(tmp_path, 'backend-restart')
        assert restarted['jobs'][0] == complete
        for old, current in zip((queued, running), restarted['jobs'][1:]):
            assert current['job_id'] == old['job_id']
            assert current['status'] == current['components'][0]['status'] == 'failed'
            assert current['error']['code'] == current['components'][0]['error']['code'] == 'download_interrupted'
            assert current['components'][0]['downloaded_bytes'] == old['components'][0]['downloaded_bytes']
            assert current['finished_at'] and current['error']['hint']
        # Each invoke is a fresh actual Backend lifespan, not service-only reconciliation.
        assert invoke(tmp_path, 'backend-restart') == restarted
        assert {p: p.read_bytes() for p in kept} == kept
        assert (tmp_path / 'body-requests.txt').read_text() == requests
        assert not (tmp_path / 'replay-attempt.txt').exists()
    finally:
        if process.poll() is None: process.kill(); process.wait(timeout=5)
        log.close()
