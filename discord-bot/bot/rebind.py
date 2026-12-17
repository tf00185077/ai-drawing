"""Offline pair handoff. Startup never initializes, repairs or rebinds a ledger."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import attempt_store as store
from .attempt_store import AttemptStore, StoreError
from .config import ledger_binding, load_config, path_key


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _checkpoint(path):
    return path.with_name(path.name + ".checkpoint")


def _backup_path(path, digest):
    return path.with_name(f"{path.name}.{digest}.bak")


def _pair(path):
    return store._read_file(path)[0], store._read_file(_checkpoint(path))[0]


def _backup(path, raw, checkpoint):
    """Complete a partial backup without overwriting any previous bytes."""
    backup = _backup_path(path, _digest(raw))
    for name, expected in ((backup, raw), (_checkpoint(backup), checkpoint)):
        if not os.path.lexists(name):
            store._atomic_bytes(name, expected)
        if store._read_file(name)[0] != expected:
            raise StoreError("ledger backup verification failed")


def drain_receipt(ledger, release, *, drained):
    """Publish a receipt under the ledger lock. Invalidate it on every startup."""
    try:
        ledger._check()
        receipt = release.drain_receipt
        for part in (*receipt.parents, receipt):
            if os.path.lexists(part) and store._is_link(part.lstat()):
                raise StoreError("drain receipt path aliases forbidden")
        if os.path.lexists(receipt):
            old = json.loads(store._read_file(receipt)[0])
            if not isinstance(old, dict) or set(old) != {"commit", "epoch", "drained"}:
                raise StoreError("unrecognized drain receipt")
        if drained:
            if ledger.uncertain_count:
                raise StoreError("unfinished attempts prevent a clean drain")
            raw, checkpoint = _pair(ledger._path)
            _backup(ledger._path, raw, checkpoint)
            ledger._check()
        store._atomic(receipt, {"commit": release.commit, "epoch": release.epoch, "drained": drained})
    except (OSError, ValueError, RecursionError) as exc:
        raise StoreError("could not confirm ledger drain") from exc


@contextmanager
def _owned(path, target):
    path = store._path(path, target)
    lock = AttemptStore._acquire(path)
    try:
        yield path
    except OSError as exc:
        raise StoreError("ledger handoff incomplete, verify the pair before resuming") from exc
    finally:
        os.close(lock)


def _trial(path, data, target):
    """Open an isolated candidate with the ordinary loader, preserving all attempts."""
    with TemporaryDirectory(dir=path.parent) as directory:
        copy = Path(directory) / path.name
        binding = {**target, "root": path_key(copy.parent.resolve())}
        digest, _ = store._atomic(copy, {**data, "binding": binding})
        store._atomic(_checkpoint(copy), {"sha256": digest})
        with AttemptStore(copy, binding=binding) as trial:
            return trial.uncertain_count


def inspect_pair(path, target):
    with _owned(path, target) as path:
        raw, checkpoint = _pair(path)
        data = AttemptStore.decode_pair(raw, checkpoint)
        return {"ledger": _digest(raw), "checkpoint": _digest(checkpoint),
                "target": _digest(store._encode(target)),
                "changed": sorted(k for k in target if data["binding"][k] != target[k]),
                "unfinished": _trial(path, data, target)}


def rebind(path, target, approved):
    """Only roll forward the exact approved transition, even after loss of power."""
    if (not all(re.fullmatch("[a-f0-9]{64}", approved.get(key, "")) for key in ("ledger", "checkpoint"))
            or approved.get("target") != _digest(store._encode(target))):
        raise StoreError("reviewed pair and candidate binding digests required")
    with _owned(path, target) as path:
        live = _pair(path)
        # The only intermediate state we create is candidate + old checkpoint.
        # Never infer a new history from a half-written or unrelated live pair.
        original = live if _digest(live[0]) == approved["ledger"] else _pair(_backup_path(path, approved["ledger"]))
        raw, checkpoint = original
        if _digest(raw) != approved["ledger"] or _digest(checkpoint) != approved["checkpoint"]:
            raise StoreError("pair differs from reviewed history")
        data = AttemptStore.decode_pair(raw, checkpoint)
        candidate = {**data, "binding": target}
        encoded = store._encode(candidate)
        anchor = {"sha256": _digest(encoded)}
        final = (encoded, store._encode(anchor))
        if live not in (original, (encoded, checkpoint), final):
            raise StoreError("unexpected pair, refusing to replace history")
        _trial(path, data, target)
        _backup(path, raw, checkpoint)
        if live != _pair(path):
            raise StoreError("ownership changed during handoff")
        if live[0] != encoded:
            store._atomic(path, candidate)
        if live[1] != final[1]:
            store._atomic(_checkpoint(path), anchor)
        if _pair(path) != final or AttemptStore.decode_pair(*final, target) != candidate:
            raise StoreError("could not verify installed history")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("inspect")
    apply = commands.add_parser("apply")
    for key in ("ledger", "checkpoint", "target"):
        apply.add_argument("--" + key, required=True)
    args = parser.parse_args()
    config = load_config()
    target = ledger_binding(config)
    try:
        if args.action == "apply":
            rebind(config.delivery_ledger_path, target, vars(args))
        print(json.dumps(inspect_pair(config.delivery_ledger_path, target), sort_keys=True))
    except StoreError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
