"""Strict single-owner attempt journal. Unfinished intent is a no-resend hold.

Provisioning is an explicit offline action for a new history, never a loader
fallback or migration. Restoring old state requires a separate owner decision;
no local journal can detect a consistently rolled-back filesystem checkpoint.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import stat
import uuid

from .config import path_key

if os.name == 'nt':
    import msvcrt
    from . import windows_ledger
else:
    import fcntl


class StoreError(Exception):
    pass


def _path(path, binding):
    p = Path(path)
    if not p.is_absolute() or not p.parent.is_dir():
        raise StoreError('absolute existing state root required')
    try:
        for component in (*p.parents, p):
            try:
                info = component.lstat()
            except FileNotFoundError:
                if component == p:
                    continue  # Fresh provisioning checks absence inside the owner lock.
                raise
            if _is_link(info):
                raise StoreError('state path aliases forbidden')
        p = p.resolve()
    except OSError as exc:
        raise StoreError('state path unavailable') from exc
    if set(binding) != {'cwd', 'root', 'config', 'source'} or not all(isinstance(v,str) and v for v in binding.values()):
        raise StoreError('state binding required')
    if (path_key(Path.cwd().resolve()) != path_key(binding['cwd'])
            or path_key(p.parent) != path_key(binding['root'])):
        raise StoreError('cwd/state root binding mismatch')
    return p


def _is_link(info):
    return (stat.S_ISLNK(info.st_mode)
            or bool(getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT))


def _open_file(path, *, owner=False):
    if os.name == 'nt':
        fd = windows_ledger.open_state_file(path, owner)
    else:
        flags = os.O_RDWR | os.O_CREAT if owner else os.O_RDONLY
        fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        opened = os.fstat(fd)
        named = path.lstat()
        if (_is_link(named) or _is_link(opened) or not stat.S_ISREG(opened.st_mode)
                or opened.st_nlink != 1 or not os.path.samestat(opened, named)):
            raise OSError('expected a single regular state file')
        return fd
    except BaseException:
        os.close(fd)
        raise


def _read_file(path):
    with os.fdopen(_open_file(path), 'rb') as stream:
        return stream.read(), os.fstat(stream.fileno())


def _encode(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':')).encode('utf-8')


def _atomic(path, data):
    return _atomic_bytes(path, _encode(data))


def _atomic_bytes(path, raw):
    temporary = path.parent / ('.'+path.name+'.'+uuid.uuid4().hex+'.tmp')
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0)
    fd = os.open(temporary, flags, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            identity = os.fstat(stream.fileno())
        if os.name == 'nt':
            windows_ledger.durable_replace(temporary, path)
        else:
            os.replace(temporary, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        return hashlib.sha256(raw).hexdigest(), identity
    finally:
        temporary.unlink(missing_ok=True)


class AttemptStore:
    @classmethod
    def provision(cls, path, *, binding):
        path = _path(path, binding)
        # Same ownership lock as loader; never replace an existing history.
        lock = cls._acquire(path)
        try:
            anchor=path.with_name(path.name+'.checkpoint')
            if os.path.lexists(path) or os.path.lexists(anchor): raise StoreError('history already exists')
            data={'schema_version':1,'ledger_id':str(uuid.uuid4()),'binding':binding,'attempts':{}}
            digest, _ = _atomic(path,data)
            _atomic(anchor,{'sha256':digest})
        except OSError as exc:
            raise StoreError('state provisioning failed') from exc
        finally:
            os.close(lock)  # Closing releases flock or the Windows byte-range lock.

    @staticmethod
    def _acquire(path):
        lock_path=path.with_name(path.name+'.owner')
        fd=None
        try:
            fd = _open_file(lock_path, owner=True)
            if os.name == 'nt':
                # Windows supports locking past EOF on the existing empty sidecar.
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except OSError as exc:
            if fd is not None:os.close(fd)
            raise StoreError('state owner unavailable') from exc

    def __init__(self, path, *, binding):
        self._path = _path(path,binding)
        self._anchor=self._path.with_name(self._path.name+'.checkpoint')
        self._binding=deepcopy(binding)
        self._lock=self._acquire(self._path)
        self._failed=False
        try:
            self._data, self._identity = self._load()
        except BaseException:
            self.close();raise

    def _load(self):
        try:
            raw, identity = _read_file(self._path)
            checkpoint, _ = _read_file(self._anchor)
        except OSError as exc:
            raise StoreError("state files unavailable") from exc
        return self.decode_pair(raw, checkpoint, self._binding), identity

    @staticmethod
    def decode_pair(raw, checkpoint, expected_binding=None):
        """Share strict validation between startup and offline ownership transfer."""
        try:
            anchor = json.loads(checkpoint)
            if anchor != {'sha256':hashlib.sha256(raw).hexdigest()}:raise ValueError()
            data=json.loads(raw)
            binding = data['binding'].copy()
            if (set(binding) != {"cwd", "root", "config", "source"}
                    or not all(isinstance(v, str) and v for v in binding.values())):
                raise ValueError()
            expected = (expected_binding if expected_binding is not None else binding).copy()
            for name in ('cwd', 'root'):
                binding[name] = path_key(binding[name])
                expected[name] = path_key(expected[name])
            if data.get('schema_version') != 1 or binding != expected or not isinstance(data.get('ledger_id'),str) or not data['ledger_id']:
                raise ValueError()
            attempts=data['attempts']
            if not isinstance(attempts,dict):raise ValueError()
            for aid,a in attempts.items():
                if (not isinstance(aid,str) or not isinstance(a,dict)
                    or a.get('status') not in ('intent','complete')
                    or not all(isinstance(a.get(k),str) and a[k] for k in ('key','job_id','destination','epoch'))
                    or type(a.get('sequence')) is not int or a['sequence']<1
                    or not isinstance(a.get('message_ids'),list)
                    or not all(isinstance(m,str) and m for m in a['message_ids'])
                    or (a['status']=='complete' and (type(a.get('artifact_count')) is not int or a['artifact_count']<0 or not a['message_ids']))):
                    raise ValueError()
            return data
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
            raise StoreError('state missing, corrupt, legacy or incorrectly bound') from exc

    def _check(self):
        if self._failed or self._lock is None:raise StoreError('state held after I/O/close')
        try:
            _path(self._path,self._binding)
            data, identity = self._load()
            owner = self._path.with_name(self._path.name+'.owner')
            if (not os.path.samestat(os.fstat(self._lock), owner.lstat())
                    or not os.path.samestat(identity, self._identity) or data != self._data):
                raise StoreError('state replacement/restore hold')
        except (OSError,StoreError) as exc:
            self._failed=True
            raise StoreError('state changed; hold') from exc

    def _save(self,data):
        self._check()
        try:
            digest, identity = _atomic(self._path,data)
            _atomic(self._anchor,{'sha256':digest})
            self._identity = identity
            self._data=data
        except (OSError,ValueError,TypeError) as exc:
            self._failed=True
            raise StoreError('state persistence failed; hold') from exc

    @property
    def uncertain_count(self):
        self._check()
        return sum(a['status']!='complete' for a in self._data['attempts'].values())

    def get(self,key):
        self._check()
        matches=[a for a in self._data['attempts'].values() if a['key']==key]
        if any(a['status']!='complete' for a in matches):raise StoreError('unfinished attempt hold')
        if not matches:return None
        a=max(matches,key=lambda a:a['sequence'])
        return tuple(a['message_ids']),a['artifact_count']

    def begin(self,key,*,job_id,destination,epoch,force=False):
        prior=self.get(key)
        # Any hold closes this owner, including attempts for a different key.
        if self.uncertain_count:raise StoreError('unfinished attempt hold')
        if prior and not force:raise StoreError('completed attempt exists')
        aid=str(uuid.uuid4());data=deepcopy(self._data)
        data['attempts'][aid]={'sequence':len(data['attempts'])+1,'key':key,'job_id':job_id,'destination':destination,
                              'epoch':epoch,'status':'intent','message_ids':[]}
        self._save(data)
        return aid

    def receipt(self,attempt,message_id):
        if not isinstance(message_id,str) or not message_id:raise StoreError('missing external receipt; hold')
        data=deepcopy(self._data);data['attempts'][attempt]['message_ids'].append(message_id)
        self._save(data)

    def complete(self,attempt,artifact_count):
        data=deepcopy(self._data);a=data['attempts'][attempt]
        if not a['message_ids'] or type(artifact_count) is not int or artifact_count<0:
            raise StoreError('incomplete receipt; hold')
        a.update(status='complete',artifact_count=artifact_count)
        self._save(data)

    def close(self):
        if self._lock is not None:
            os.close(self._lock)
            self._lock = None

    def __enter__(self):return self
    def __exit__(self,*args):self.close()
