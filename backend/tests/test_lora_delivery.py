import hashlib
import json
import os
import struct
from pathlib import Path

import pytest

from app.services.lora_delivery import DeliveryError, publish_final, validate_final


@pytest.mark.parametrize(
    ("alpha_name", "paired"),
    [
        pytest.param("lora_unet_attn.alpha", True, id="paired-alpha"),
        pytest.param("lora_unet_other.alpha", False, id="orphan-alpha"),
    ],
)
def test_validate_final_requires_a_matching_weight_pair_for_scalar_alpha(tmp_path, alpha_name, paired):
    header = {
        "lora_unet_attn.lora_down.weight": {"dtype": "F16", "shape": [2, 3], "data_offsets": [0, 12]},
        "lora_unet_attn.lora_up.weight": {"dtype": "F16", "shape": [4, 2], "data_offsets": [12, 28]},
        alpha_name: {"dtype": "F32", "shape": [], "data_offsets": [28, 32]},
    }
    encoded = json.dumps(header).encode()
    encoded += b" " * (-len(encoded) % 8)
    content = struct.pack("<Q", len(encoded)) + encoded + bytes(28) + struct.pack("<f", 2.0)
    path = tmp_path / "trained.safetensors"
    path.write_bytes(content)

    if paired:
        assert validate_final(path, tmp_path) == hashlib.sha256(content).hexdigest()
    else:
        with pytest.raises(DeliveryError) as error:
            validate_final(path, tmp_path)
        assert error.value.code == "invalid_lora_output"


def _publication_fixture(tmp_path):
    artifacts = tmp_path / 'artifacts'
    artifacts.mkdir()
    source = artifacts / 'trained.safetensors'
    header = json.dumps({
        'test.lora_A.weight': {'dtype': 'F16', 'shape': [1, 1], 'data_offsets': [0, 2]},
        'test.lora_B.weight': {'dtype': 'F16', 'shape': [1, 1], 'data_offsets': [2, 4]},
    }).encode()
    content = struct.pack('<Q', len(header)) + header + bytes(4)
    source.write_bytes(content)
    identity = {'job_id': 'job-1', 'sha256': hashlib.sha256(content).hexdigest()}
    publish_root = tmp_path / 'loras'
    target = publish_root / 'AI-Drawing' / 'run-1' / source.name
    return source, content, identity, publish_root, target


def test_rejected_publication_link_preserves_ownership_for_same_job_retry(tmp_path, monkeypatch):
    source, content, identity, publish_root, target = _publication_fixture(tmp_path)
    marker = target.with_name('registration.json')
    artifacts = source.parent

    def deny_link(*args, **kwargs):
        raise PermissionError('test destination rejects hard links')

    with monkeypatch.context() as failure:
        failure.setattr(os, 'link', deny_link)
        with pytest.raises(DeliveryError) as error:
            publish_final(source, artifacts=artifacts, publish_root=publish_root,
                          locator='run-1', identity=identity)

    assert error.value.code == 'lora_publication_unavailable'
    assert list(target.parent.iterdir()) == [marker]
    assert json.loads(marker.read_text(encoding='utf-8')) == identity
    assert source.read_bytes() == content

    published = publish_final(source, artifacts=artifacts, publish_root=publish_root,
                              locator='run-1', identity=identity)
    assert published == ('AI-Drawing/run-1/trained.safetensors', str(target))
    assert target.read_bytes() == content

    monkeypatch.setattr(os, 'link', deny_link)
    assert publish_final(source, artifacts=artifacts, publish_root=publish_root,
                         locator='run-1', identity=identity) == published


@pytest.mark.parametrize('link_fails', [True, False], ids=['publication-fails', 'final-is-verified'])
def test_blocked_stage_cleanup_preserves_publication_outcome(tmp_path, monkeypatch, caplog, link_fails):
    from app.services.lora_resource_admission import measure_file

    source, content, identity, publish_root, target = _publication_fixture(tmp_path)
    marker = target.with_name('registration.json')
    stage = target.with_name(f'.{target.name}.copying')
    unlink = Path.unlink

    def deny_stage_cleanup(path, *args, **kwargs):
        if path == stage:
            raise PermissionError('test denies stage cleanup')
        return unlink(path, *args, **kwargs)

    def deny_link(*args, **kwargs):
        raise PermissionError('test destination rejects hard links')

    with monkeypatch.context() as faults:
        faults.setattr(Path, 'unlink', deny_stage_cleanup)
        if link_fails:
            faults.setattr(os, 'link', deny_link)
            with pytest.raises(DeliveryError) as error:
                publish_final(source, artifacts=source.parent, publish_root=publish_root,
                              locator='run-1', identity=identity)
            assert error.value.code == 'lora_publication_unavailable'
            assert not target.exists()
        else:
            assert publish_final(source, artifacts=source.parent, publish_root=publish_root,
                                 locator='run-1', identity=identity) == (
                'AI-Drawing/run-1/trained.safetensors', str(target),
            )
            assert target.stat().st_nlink == 2
            assert measure_file(target, identity['sha256']).evidence.sha256 == identity['sha256']

    assert 'cleanup' in caplog.text.lower()
    assert json.loads(marker.read_text(encoding='utf-8')) == identity
    assert source.read_bytes() == stage.read_bytes() == content


@pytest.mark.parametrize('fault', ['open', 'write', 'fsync'])
def test_unavailable_registration_marker_allows_same_job_retry(tmp_path, monkeypatch, fault):
    source, content, identity, publish_root, target = _publication_fixture(tmp_path)
    marker = target.with_name('registration.json')
    original_open = Path.open
    original_dump = json.dump

    def fail_open(path, *args, **kwargs):
        if path == marker:
            raise PermissionError('test marker open failure')
        return original_open(path, *args, **kwargs)

    def fail_write(value, stream, *args, **kwargs):
        if Path(stream.name) == marker:
            stream.write('{"job_id":')
            raise OSError('test partial marker write')
        return original_dump(value, stream, *args, **kwargs)

    def fail_fsync(descriptor):
        raise OSError('test marker sync failure')

    with monkeypatch.context() as failure:
        if fault == 'open':
            failure.setattr(Path, 'open', fail_open)
        elif fault == 'write':
            failure.setattr(json, 'dump', fail_write)
        else:
            failure.setattr(os, 'fsync', fail_fsync)
        with pytest.raises(DeliveryError) as error:
            publish_final(source, artifacts=source.parent, publish_root=publish_root,
                          locator='run-1', identity=identity)

    assert error.value.code == 'lora_publication_unavailable'
    assert not target.parent.exists()
    assert source.read_bytes() == content

    locator, installed = publish_final(source, artifacts=source.parent, publish_root=publish_root,
                                       locator='run-1', identity=identity)
    assert (locator, installed) == ('AI-Drawing/run-1/trained.safetensors', str(target))
    assert target.read_bytes() == content
    assert json.loads(marker.read_text(encoding='utf-8')) == identity
