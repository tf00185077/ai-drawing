import hashlib

import pytest

from app.services import file_digest_cache


def test_recipe_submit_digest_lookup_never_streams_a_model(tmp_path, monkeypatch):
    model = tmp_path / "base.safetensors"
    model.write_bytes(b"registered checkpoint")
    cache = tmp_path / "digests.json"
    digest = hashlib.sha256(model.read_bytes()).hexdigest()

    def forbidden_stream(_path):
        pytest.fail("recipe submission must never open a model file to hash it")

    with monkeypatch.context() as override:
        override.setattr(file_digest_cache, "_stream_sha256", forbidden_stream)
        assert file_digest_cache.cached_sha256_for(model, cache_file=cache) is None
    assert file_digest_cache.sha256_for(model, cache_file=cache) == digest
    with monkeypatch.context() as override:
        override.setattr(file_digest_cache, "_stream_sha256", forbidden_stream)
        assert file_digest_cache.cached_sha256_for(model, cache_file=cache) == digest
        model.write_bytes(b"changed checkpoint with another size")
        with pytest.raises(file_digest_cache.FileDigestChangedError):
            file_digest_cache.cached_sha256_for(model, cache_file=cache)


def test_changed_file_is_not_cached_during_measurement(tmp_path, monkeypatch):
    model = tmp_path / "base.safetensors"
    model.write_bytes(b"original")
    cache = tmp_path / "digests.json"
    stream = file_digest_cache._stream_sha256

    def stream_then_replace(path):
        measured = stream(path)
        path.write_bytes(b"replacement with another size")
        return measured

    with monkeypatch.context() as override:
        override.setattr(file_digest_cache, "_stream_sha256", stream_then_replace)
        with pytest.raises(file_digest_cache.FileDigestChangedError):
            file_digest_cache.sha256_for(model, cache_file=cache)
    assert not cache.exists()
