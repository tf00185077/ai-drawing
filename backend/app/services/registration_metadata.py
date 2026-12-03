"""Narrow bounded public hash lookup. Never request a model/download body."""
import json
import re
from urllib.parse import urlsplit

from app.services.civitai_provider import ProviderOperation, CivitaiProviderError
from app.services.civitai_discovery import positive, safety, clean
from app.services.civitai_download_policy import selected_size
from app.services.resource_records import provider_snapshot
from app.services.civitai_resource_acquire import _CLEAN_SCAN_STATUSES

MAX_METADATA_BYTES = 2 * 1024 * 1024


class RegistrationMetadataOperation(ProviderOperation):
    def _check_url(self, url):
        origin = super()._check_url(url)
        p = urlsplit(url)
        if (p.hostname not in {'civitai.com', 'www.civitai.com'} or p.query or p.fragment
            or not re.fullmatch(r'/api/v1/(?:model-versions/by-hash/[0-9a-f]{64}|model-versions/[1-9][0-9]*|models/[1-9][0-9]*)', p.path)):
            raise CivitaiProviderError('civitai_redirect_blocked', 'Metadata route is blocked')
        return origin

    def get_json(self, url):
        with self.request('GET', url) as response:
            async def body():
                data = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=64 * 1024):
                    if len(data) + len(chunk) > MAX_METADATA_BYTES:
                        raise CivitaiProviderError('civitai_malformed_response', 'Metadata body exceeds its bound')
                    data.extend(chunk)
                return data
            data = self.run(body())
            self.remaining()
            try: payload = json.loads(data)
            except (ValueError, RecursionError): payload = None
            return response.status_code, payload


def lookup(sha, role, size, include_nsfw, deadline, settings, fail):
    with RegistrationMetadataOperation('metadata', settings=settings) as operation:
        operation.deadline = min(operation.deadline, deadline)
        def fetch(path):
            status, value = operation.get_json('https://civitai.com/api/v1/' + path)
            if status == 404: raise fail('resource_registration_not_found')
            if status in {401,403}: raise fail('resource_registration_restricted')
            if not 200 <= status < 300: raise fail('resource_registration_provider_failed')
            if not isinstance(value, dict): raise fail('resource_registration_metadata_invalid')
            return value
        version = fetch('model-versions/by-hash/' + sha)
        if not positive(version.get('id')) or not positive(version.get('modelId')):
            raise fail('resource_registration_metadata_invalid')
        model = fetch('models/' + str(version['modelId']))
        if positive(model.get('id')) != version['modelId']:
            raise fail('resource_registration_metadata_invalid')
        state = safety(version, model).state
        if state == 'restricted' or (state in {'mature','unknown'} and not include_nsfw):
            raise fail('resource_registration_restricted')
        if model.get('type') != {'checkpoint':'Checkpoint','lora':'LORA'}[role]:
            raise fail('resource_registration_metadata_invalid')
        raw = version.get('files')
        if not isinstance(raw, list) or not 1 <= len(raw) <= 20 or any(not isinstance(f,dict) for f in raw):
            raise fail('resource_registration_metadata_invalid')
        matches = [f for f in raw if isinstance(f.get('hashes'),dict)
                   and isinstance(f['hashes'].get('SHA256'),str) and f['hashes']['SHA256'].lower() == sha]
        if len(matches) != 1: raise fail('resource_registration_metadata_invalid')
        file = matches[0]
        meta = file.get('metadata')
        if (not positive(file.get('id')) or not isinstance(meta,dict)
            or meta.get('format') != 'SafeTensor'
            or str(file.get('virusScanResult','')).strip().lower() not in _CLEAN_SCAN_STATUSES
            or file.get('availability') not in (None,True,'Public')):
            raise fail('resource_registration_metadata_invalid')
        declared = selected_size(file)
        if declared is not None and declared != size: raise fail('resource_registration_metadata_invalid')
        identity = {'provider':'civitai','resource_type':role,'model_id':str(model['id']),
            'version_id':str(version['id']),'civitai_file_id':str(file['id']),'sha256':sha}
        # Only bounded, allowlisted provider fields enter the metadata builder.
        version, model, file = clean(operation, version), clean(operation, model), clean(operation, file)
        air=file.get('air') or version.get('air')
        if isinstance(air,str) and air.strip(): identity['air']=air.strip()[:200]
        keys = {'sampler','scheduler','steps','cfg','cfgScale','width','height','clip_skip','clipSkip'}
        def params(value): return {k:v for k,v in value.items() if k in keys} if isinstance(value,dict) else {}
        bounded = {k:version[k] for k in ('baseModel','trainedWords') if k in version}
        if isinstance(bounded.get('trainedWords'),list): bounded['trainedWords']=bounded['trainedWords'][:32]
        bounded['meta']=params(version.get('meta'))
        selected = {k:file[k] for k in ('size','sizeKB') if k in file}
        selected['metadata']=params(file.get('metadata'))
        snapshot = provider_snapshot(bounded, model, selected)
        # Raw transport and source evidence do not become registration proof.
        snapshot.source_evidence = {}
        operation.remaining()
        return identity, snapshot
