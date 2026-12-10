"""Shared Civitai locator parsing and secret redaction for acquisition."""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Mapping
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse, unquote_plus

# civitai.red is Civitai's mature-content site; its pages share civitai.com IDs
# and are canonicalized to civitai.com, the only host the provider calls.
_BROWSER_HOSTS = frozenset({"civitai.com", "www.civitai.com", "civitai.red", "www.civitai.red"})


_CDN_HOSTS = frozenset({"image.civitai.com", "images.civitai.com"})


_IDENTITY_QUERY = {
    "imageId": "image_id",
    "postId": "post_id",
    "modelId": "model_id",
    "modelVersionId": "model_version_id",
}


_SENSITIVE_KEYS = {
    "authorization",
    "api_key",
    "apikey",
    "access_token",
    "token",
    "secret",
    "password",
}


_QUERY_VALUE = re.compile(r"([?&])([^=&#\s]+)=([^&#\s]*)")


def _redact_query(match: re.Match[str]) -> str:
    key = unquote_plus(match[2]).lower().replace('-', '_')
    sensitive = key in _SENSITIVE_KEYS or key in {
        'signature', 'sig', 'policy', 'key_pair_id', 'expires', 'awsaccesskeyid', 'credential',
    } or key.startswith(('x_amz_', 'x_goog_', 'x_bz_'))
    return f"{match[1]}{match[2]}=[REDACTED]" if sensitive else match[0]


@dataclass(frozen=True)
class CivitaiLocator:
    kind: str
    canonical_url: str
    image_id: int | None = None
    post_id: int | None = None
    model_id: int | None = None
    model_version_id: int | None = None
    media_url: str | None = None


class AcquisitionError(RuntimeError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        provenance: Mapping[str, Any] | None = None,
        secrets: tuple[str, ...] = (),
    ) -> None:
        self.code = code
        self.provenance = redact_secrets(dict(provenance or {}), secrets=secrets)
        super().__init__(f"{code}: {redact_secrets(message, secrets=secrets)}")


def redact_secrets(value: Any, *, secrets: tuple[str, ...] = (), redact_query: bool = True) -> Any:
    """Redact authorization-like keys and supplied secret substrings recursively."""

    if isinstance(value, Mapping):
        output = {}
        for key, item in value.items():
            if str(key).lower().replace("-", "_") in _SENSITIVE_KEYS:
                output[key] = "[REDACTED]"
            else:
                output[key] = redact_secrets(item, secrets=secrets, redact_query=redact_query)
        return output
    if isinstance(value, list):
        return [redact_secrets(item, secrets=secrets, redact_query=redact_query) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_secrets(item, secrets=secrets, redact_query=redact_query) for item in value)
    if isinstance(value, str):
        redacted = value
        from urllib.parse import quote
        for secret in dict.fromkeys(variant for value in secrets for variant in (value,quote(value,safe=''))):
            if secret:
                redacted = redacted.replace(secret, "[REDACTED]")
        return _QUERY_VALUE.sub(_redact_query, redacted) if redact_query else redacted
    return value


def _positive_int(raw: Any, field: str) -> int:
    if isinstance(raw, bool):
        raise ValueError(f"{field} must be a positive integer")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str) and re.fullmatch(r"[1-9][0-9]*", raw.strip()):
        value = int(raw.strip())
    else:
        raise ValueError(f"{field} must be a positive integer")
    if value <= 0:
        raise ValueError(f"{field} must be a positive integer")
    return value


def _query_identity(parsed_query: str) -> dict[str, int]:
    query = parse_qs(parsed_query, keep_blank_values=True)
    identities: dict[str, int] = {}
    unknown = sorted(set(query) - set(_IDENTITY_QUERY))
    if unknown:
        raise ValueError("unsupported Civitai identity query parameter: " + ", ".join(unknown))
    for query_name, field in _IDENTITY_QUERY.items():
        values = query.get(query_name)
        if not values:
            continue
        if len(values) != 1:
            raise ValueError(f"{query_name} must appear exactly once")
        identities[field] = _positive_int(values[0], query_name)
    return identities


def _canonical_query(identities: Mapping[str, int], *, path_fields: set[str]) -> str:
    query_items = []
    for query_name, field in _IDENTITY_QUERY.items():
        if field in identities and field not in path_fields:
            query_items.append((query_name, str(identities[field])))
    return urlencode(query_items)


def _parse_civitai_locator(locator: int | str) -> CivitaiLocator:
    """Parse and canonicalize one supported Civitai locator."""

    if isinstance(locator, int) and not isinstance(locator, bool):
        image_id = _positive_int(locator, "image_id")
        return CivitaiLocator(kind="image", image_id=image_id, canonical_url=f"https://civitai.com/images/{image_id}")
    if not isinstance(locator, str):
        raise ValueError("locator must be a positive image ID or supported Civitai URL")
    raw = locator.strip()
    if re.fullmatch(r"[+-]?[0-9]+", raw):
        image_id = _positive_int(raw, "image_id")
        return CivitaiLocator(kind="image", image_id=image_id, canonical_url=f"https://civitai.com/images/{image_id}")
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL port is invalid") from exc
    if parsed.scheme != "https" or parsed.username or parsed.password or port is not None:
        raise ValueError("locator URL must be HTTPS without userinfo or port")
    if host in _CDN_HOSTS:
        if not parsed.path or parsed.path == "/":
            raise ValueError("Civitai CDN URL must include a media path")
        canonical = urlunparse(("https", host, parsed.path, "", parsed.query, ""))
        return CivitaiLocator(kind="cdn", canonical_url=canonical, media_url=canonical)
    if host not in _BROWSER_HOSTS:
        raise ValueError("locator host is not allowlisted")

    path = parsed.path.rstrip("/")
    identities = _query_identity(parsed.query)
    path_fields: set[str] = set()
    kind = ""
    match = re.fullmatch(r"/images/([1-9][0-9]*)", path)
    if match:
        kind = "image"
        identities.setdefault("image_id", int(match.group(1)))
        if identities["image_id"] != int(match.group(1)):
            raise ValueError("image_id conflicts between URL path and query")
        path_fields.add("image_id")
    match = match or re.fullmatch(r"/posts/([1-9][0-9]*)", path)
    if match and not kind:
        kind = "post"
        identities.setdefault("post_id", int(match.group(1)))
        if identities["post_id"] != int(match.group(1)):
            raise ValueError("post_id conflicts between URL path and query")
        path_fields.add("post_id")
    model_match = None if kind else re.fullmatch(r"/models/([1-9][0-9]*)(?:/([A-Za-z0-9][A-Za-z0-9._~-]*))?", path)
    if model_match:
        kind = "model"
        identities.setdefault("model_id", int(model_match.group(1)))
        if identities["model_id"] != int(model_match.group(1)):
            raise ValueError("model_id conflicts between URL path and query")
        path_fields.add("model_id")
    download_match = None if kind else re.fullmatch(r"/api/download/models/([1-9][0-9]*)", path)
    if download_match:
        kind = "model"
        identities.setdefault("model_version_id", int(download_match.group(1)))
        if identities["model_version_id"] != int(download_match.group(1)):
            raise ValueError("model_version_id conflicts between URL path and query")
        path_fields.add("model_version_id")
    if not kind:
        raise ValueError("unsupported Civitai locator path")
    allowed_identity_fields = {
        "image": {"image_id"},
        "post": {"post_id"},
        "model": {"model_id", "model_version_id"},
    }[kind]
    cross_kind_fields = sorted(set(identities) - allowed_identity_fields)
    if cross_kind_fields:
        raise ValueError(
            f"{kind} locator cannot carry cross-kind identity query fields: "
            + ", ".join(cross_kind_fields)
        )

    canonical_host = "civitai.com"
    canonical = urlunparse(
        ("https", canonical_host, path, "", _canonical_query(identities, path_fields=path_fields), "")
    )
    return CivitaiLocator(
        kind=kind,
        canonical_url=canonical,
        image_id=identities.get("image_id"),
        post_id=identities.get("post_id"),
        model_id=identities.get("model_id"),
        model_version_id=identities.get("model_version_id"),
    )


def parse_civitai_locator(locator: int | str) -> CivitaiLocator:
    """Public locator boundary: unsupported input is always a redacted structured error."""
    try:
        return _parse_civitai_locator(locator)
    except AcquisitionError:
        raise
    except (TypeError, ValueError) as exc:
        raise AcquisitionError("unsupported_locator", str(exc)) from exc
