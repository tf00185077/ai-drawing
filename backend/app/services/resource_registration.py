"""One selected read-only file, one durable job, one existing resource authority."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import threading
import time
import uuid

from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.db.models import (DownloadedResource, DownloadClaim, ResourceRegistrationJob as Job,
    ResourceRegistrationKey as Key, ResourceRegistrationClaim as Claim)
from app.schemas.resource_registration import RegistrationSnapshot
from app.schemas.resources import MeasuredEvidence
from app.services import download_jobs as durable
from app.services.civitai_provider import CivitaiProviderError
from app.services.registration_metadata import lookup
from app.services.resource_generation import _locator, ResourceSelectionError
from app.services.resource_records import publish_metadata, assert_identity, ResourceIdentityConflict, safe_evidence

ACTIVE = ('queued','running')
JOB_ID = re.compile(r'reg_[0-9a-f]{32}\Z')
MESSAGES = {
    'invalid_resource_registration':'Use the documented closed registration request.',
    'resource_registration_unavailable':'The selected file is unavailable or has no unique configured loader locator.',
    'resource_registration_changed':'The selected file changed; its measured proof is no longer valid.',
    'resource_registration_size_limit':'The selected file exceeds the configured per-file maximum.',
    'resource_registration_timeout':'The registration deadline was reached.',
    'resource_registration_not_found':'No public Civitai version matches the measured full hash.',
    'resource_registration_provider_failed':'Public Civitai metadata is unavailable.',
    'resource_registration_metadata_invalid':'Provider metadata does not uniquely verify the selected model.',
    'resource_registration_restricted':'Provider safety or availability prevents this registration.',
    'resource_registration_identity_conflict':'Existing resource identity or location conflicts with this selection.',
    'resource_registration_idempotency_conflict':'The idempotency key is bound to a different admitted selection.',
    'resource_registration_active':'The selected resource already has an active operation.',
    'resource_registration_busy':'One local registration worker is already active.',
    'resource_registration_owner_unavailable':'Exclusive Backend ownership could not be proven.',
    'resource_registration_interrupted':'The previous Backend exited before finalizing registration. No work was replayed.',
    'resource_registration_failed':'Registration could not finish safely.',
    'resource_registration_job_not_found':'The registration job was not found.',
}


def error(code, job_id=None):
    hint = 'Read the same registration job before using a fresh key for an explicit new attempt.'
    if job_id: hint = f'Read the same job {job_id} before using a fresh key for an explicit new attempt.'
    exc = CivitaiProviderError(code, MESSAGES[code], hint)
    exc.job_id = job_id
    return exc


def reason(code, job_id=None):
    return {**error(code,job_id).to_dict(), 'job_id':job_id}


class Deadline:
    def __init__(self, deadline): self.deadline=deadline
    def remaining(self):
        value=self.deadline-time.monotonic()
        if value <= 0: raise error('resource_registration_timeout')
        return value


def file_identity(info):
    return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns,info.st_mode]


def path_key(path):
    return 'path:'+durable.digest(os.path.normcase(os.path.realpath(path)))


def check_registration_claims(db, keys):
    claim=db.query(Claim).filter(Claim.claim_key.in_(keys)).first()
    if claim is not None: raise error('resource_registration_active',claim.job_id)


def download_conflict(db, keys):
    claim=db.query(DownloadClaim).filter(DownloadClaim.claim_key.in_(keys)).first()
    if claim is not None: raise error('resource_registration_active',claim.job_id)


def reconcile(db, token):
    # Only shared kernel-lock ownership change may declare abandonment.
    for job in db.query(Job).filter(Job.status.in_(ACTIVE),Job.owner_token != token).all():
        job.status=job.stage='interrupted'
        job.finished_at=job.updated_at=datetime.utcnow()
        job.error_json=json.dumps(reason('resource_registration_interrupted',job.id))
        db.execute(delete(Claim).where(Claim.job_id==job.id))


def status(db, job_id):
    if not isinstance(job_id,str) or JOB_ID.fullmatch(job_id) is None:
        raise error('invalid_resource_registration')
    job=db.get(Job,job_id)
    if job is None: raise error('resource_registration_job_not_found',job_id)
    def timestamp(value): return value.isoformat()+'Z' if value else None
    return RegistrationSnapshot(job_id=job.id,status=job.status,stage=job.stage,resource_id=job.resource_id,
        hashed_bytes=job.hashed_bytes,total_bytes=job.total_bytes,created_at=timestamp(job.created_at),
        started_at=timestamp(job.started_at),updated_at=timestamp(job.updated_at),finished_at=timestamp(job.finished_at),
        error=json.loads(job.error_json) if job.error_json else None).model_dump()


def admit_file(request, settings):
    try:
        path=Path(os.path.abspath(request.local_path))
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or path.suffix.lower() != '.safetensors': raise ValueError()
        configured=getattr(settings,'comfyui_'+('checkpoints' if request.resource_type=='checkpoint' else 'loras')+'_dir')
        _locator(str(path),configured)
        if safe_evidence(str(path)) != str(path): raise ValueError()
        maximum=getattr(settings,'civitai_download_max_bytes',None)
        if type(maximum) is not int or maximum <= 0: raise ValueError()
        if info.st_size > maximum: raise error('resource_registration_size_limit')
        canonical=os.path.realpath(path)
        if file_identity(path.lstat()) != file_identity(info): raise error('resource_registration_changed')
        return path,canonical,file_identity(info),configured
    except (OSError,ValueError,TypeError,AttributeError,ResourceSelectionError):
        raise error('resource_registration_unavailable') from None


def start(db, request):
    settings=get_settings()
    deadline=time.monotonic()+900
    path,canonical,proof,configured=admit_file(request,settings)
    selection=durable.digest([request.resource_type,os.path.normcase(canonical),request.include_nsfw,proof])
    key=durable.digest(request.idempotency_key)
    admission=Deadline(min(deadline,time.monotonic()+1))
    try:
        token=durable.owner_for(db.get_bind(),admission)
        with durable.transaction(db,admission):
            known=db.get(Key,key)
            if known is not None:
                if known.selection_digest != selection: raise error('resource_registration_idempotency_conflict',known.job_id)
                return status(db,known.job_id)
            claim=db.get(Claim,path_key(canonical))
            if claim is not None:
                job=db.get(Job,claim.job_id)
                if job is None or job.status not in ACTIVE or job.selection_digest != selection:
                    raise error('resource_registration_active',claim.job_id)
                db.add(Key(key_digest=key,job_id=job.id,selection_digest=selection))
                return status(db,job.id)
            download_conflict(db,[path_key(canonical)])
            # The slot is durable and serializes independent connections too.
            active=db.query(Job).filter(Job.status.in_(ACTIVE)).first()
            if active is not None: raise error('resource_registration_busy',active.id)
            job=Job(id='reg_'+uuid.uuid4().hex,selection_digest=selection,owner_token=token,
                status='queued',stage='queued',hashed_bytes=0,total_bytes=proof[2],updated_at=datetime.utcnow())
            db.add(job); db.flush()
            db.add(Key(key_digest=key,job_id=job.id,selection_digest=selection))
            db.add(Claim(claim_key=path_key(canonical),job_id=job.id))
            job_id=job.id
    except CivitaiProviderError as exc:
        if exc.code in MESSAGES: raise
        raise error('resource_registration_owner_unavailable') from None
    factory=sessionmaker(bind=db.get_bind())
    def run():
        with factory() as session:
            work(session,job_id,token,path,proof,configured,request.resource_type,request.include_nsfw,deadline,settings)
    try:
        threading.Thread(target=run,name='resource-registration-'+job_id,daemon=True).start()
    except Exception:
        fail(db,job_id,token,'resource_registration_failed')
    db.expire_all()
    return status(db,job_id)


def fence(db,job_id,token):
    job=db.query(Job).filter_by(id=job_id,owner_token=token).populate_existing().one_or_none()
    if (job is None or job.status not in ACTIVE or db.query(Claim).filter_by(job_id=job_id).count()==0):
        raise error('resource_registration_interrupted',job_id)
    return job


def update(db,job_id,token,budget,stage,hashed=None):
    with durable.transaction(db,budget):
        job=fence(db,job_id,token)
        job.status='running'; job.stage=stage; job.started_at=job.started_at or datetime.utcnow()
        job.updated_at=datetime.utcnow()
        if hashed is not None: job.hashed_bytes=hashed


def stable(path,fd,proof,configured):
    try:
        if file_identity(os.fstat(fd)) != proof or file_identity(path.lstat()) != proof: raise ValueError()
        _locator(str(path),configured)
    except (OSError,ValueError,ResourceSelectionError):
        raise error('resource_registration_changed') from None


def matching_row(db, path, identity):
    candidates=[]
    # Resolve only stored row locators, never scan or read another model body.
    for row in db.query(DownloadedResource).populate_existing().all():
        same_path=bool(row.local_path and os.path.normcase(os.path.realpath(row.local_path)) == os.path.normcase(os.path.realpath(path)))
        same_id=(row.provider=='civitai' and row.version_id==identity['version_id']
                 and row.civitai_file_id==identity['civitai_file_id'])
        same_hash=bool(row.sha256 and row.sha256.lower()==identity['sha256'])
        if same_id or same_hash:
            if not same_path: raise error('resource_registration_identity_conflict')
        if same_path:
            try: assert_identity(row,identity)
            except ResourceIdentityConflict: raise error('resource_registration_identity_conflict') from None
            # Legacy explicit identity is evidence even before typed backfill.
            try: notes=json.loads(row.notes) if row.notes else {}
            except (ValueError,TypeError): notes={}
            if isinstance(notes,dict):
                for field,key in [('model_id','civitai_model_id'),('version_id','civitai_model_version_id'),
                                  ('civitai_file_id','civitai_file_id'),('sha256','sha256')]:
                    if notes.get(key) is not None and str(notes[key]).lower()!=identity[field].lower():
                        raise error('resource_registration_identity_conflict')
            if row.status in {'queued','running','downloading'}: raise error('resource_registration_identity_conflict')
            candidates.append(row)
    if len(candidates)>1: raise error('resource_registration_identity_conflict')
    return candidates[0] if candidates else None


def fail(db,job_id,token,code):
    with durable.transaction(db):
        job=db.query(Job).filter_by(id=job_id,owner_token=token).populate_existing().one_or_none()
        if job is None or job.status not in ACTIVE: return
        job.status=job.stage='failed'; job.finished_at=job.updated_at=datetime.utcnow()
        job.error_json=json.dumps(reason(code,job_id))
        db.execute(delete(Claim).where(Claim.job_id==job_id))


def work(db,job_id,token,path,proof,configured,role,include_nsfw,deadline,settings):
    fd=None; budget=Deadline(deadline)
    try:
        update(db,job_id,token,budget,'hashing')
        if file_identity(path.lstat()) != proof: raise error('resource_registration_changed')
        flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
        fd = os.open(path, flags | getattr(os, 'O_BINARY', 0))
        stable(path,fd,proof,configured)
        digest=hashlib.sha256(); count=0
        while True:
            budget.remaining()
            chunk=os.read(fd,1024*1024)
            budget.remaining()
            if not chunk: break
            count+=len(chunk)
            if count>proof[2]: raise error('resource_registration_changed')
            digest.update(chunk)
            update(db,job_id,token,budget,'hashing',count)
        if count!=proof[2]: raise error('resource_registration_changed')
        stable(path,fd,proof,configured)
        update(db,job_id,token,budget,'lookup',count)
        identity,snapshot=lookup(digest.hexdigest(),role,count,include_nsfw,deadline,settings,error)
        budget.remaining()
        update(db,job_id,token,budget,'publication')
        with durable.transaction(db,budget):
            job=fence(db,job_id,token)
            keys=durable.claim_keys(identity,os.path.realpath(path))
            download_conflict(db,keys)
            for key in keys:
                known=db.get(Claim,key)
                if known is not None and known.job_id != job_id: raise error('resource_registration_active',known.job_id)
            stable(path,fd,proof,configured)
            row=matching_row(db,path,identity)
            if row is None:
                row=DownloadedResource(resource_name=path.name,resource_type=role,provider='civitai',
                    source_url=f'https://civitai.com/models/{identity["model_id"]}?modelVersionId={identity["version_id"]}',
                    local_path=str(path),storage_root='checkpoints' if role=='checkpoint' else 'loras',status='installed')
                db.add(row)
            row.file_size=count
            publish_metadata(row,snapshot,identity=identity,measured=MeasuredEvidence(sha256=identity['sha256'],
                size_bytes=count,mtime_ns=proof[3],inode=proof[1]))
            row.source_url=f'https://civitai.com/models/{identity["model_id"]}?modelVersionId={identity["version_id"]}'
            row.status='installed'
            db.flush()
            stable(path,fd,proof,configured)
            job.resource_id=row.id; job.status=job.stage='completed'
            job.finished_at=job.updated_at=datetime.utcnow()
            db.execute(delete(Claim).where(Claim.job_id==job_id))
    except Exception as exc:
        code=exc.code if isinstance(exc,CivitaiProviderError) else 'resource_registration_failed'
        if code=='civitai_timeout': code='resource_registration_timeout'
        if code not in MESSAGES: code='resource_registration_provider_failed'
        fail(db,job_id,token,code)
    finally:
        if fd is not None: os.close(fd)
