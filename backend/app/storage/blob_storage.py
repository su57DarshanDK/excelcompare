"""Storage backend abstraction supporting private Vercel Blob and local temporary staging."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import logging
import os
from pathlib import Path
import re
from typing import Iterator, Protocol
from urllib.parse import urlparse

from app.core.exceptions import (
    FileSecurityError,
    NotFoundAppError,
    ServiceUnavailableError,
)

logger = logging.getLogger(__name__)

_SAFE_PATHNAME_RE = re.compile(r"^[A-Za-z0-9_./-]{1,256}$")


@dataclass(frozen=True)
class StoredBlob:
    """Reference to an uploaded or exported object stored privately."""

    mode: str
    pathname: str
    storage_ref: str


class BlobStorageBackend(Protocol):
    """Protocol for private file storage backends."""

    @property
    def mode(self) -> str:
        """Identifier of active storage mode ('vercel_blob' or 'local_temp')."""

    def put_bytes(
        self,
        pathname: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> StoredBlob:
        """Store bytes privately and return an opaque internal storage reference."""

    def get_bytes(self, storage_ref: str) -> bytes:
        """Retrieve private object bytes for internal server-side processing only."""

    def delete(self, storage_ref: str) -> None:
        """Best-effort delete of an expired or replaced private object."""


def _sanitize_pathname(pathname: str) -> str:
    cleaned = pathname.strip().lstrip("/")
    if not cleaned or ".." in cleaned or not _SAFE_PATHNAME_RE.match(cleaned):
        raise FileSecurityError(
            "Invalid internal storage object key.",
            code="INVALID_STORAGE_PATH",
        )
    return cleaned


def validate_vercel_private_blob_url(blob_url: str) -> str:
    """Ensure a client-supplied Vercel Blob URL points strictly to a private HTTPS Blob host."""
    raw = (blob_url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme != "https" or not parsed.netloc:
        raise FileSecurityError(
            "Uploaded workbook blob URL must use HTTPS.",
            code="INVALID_BLOB_URL",
        )
    host = parsed.netloc.lower()
    if not (
        host.endswith(".private.blob.vercel-storage.com")
        or host == "blob.vercel-storage.com"
    ):
        raise FileSecurityError(
            "Uploaded workbook blob URL is not an authorized private Vercel Blob host.",
            code="UNAUTHORIZED_BLOB_HOST",
        )
    return raw


class LocalFileBlobStorage:
    """Local filesystem storage backend for development and automated tests."""

    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir

    @property
    def mode(self) -> str:
        return "local_temp"

    def _resolve_path(self, pathname: str) -> Path:
        safe = _sanitize_pathname(pathname)
        root = self._base_dir.resolve()
        target = (root / safe).resolve()
        if not str(target).startswith(str(root)):
            raise FileSecurityError(
                "Attempted path traversal outside staging root.",
                code="INVALID_STORAGE_PATH",
            )
        return target

    def put_bytes(
        self,
        pathname: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> StoredBlob:
        _ = content_type
        target = self._resolve_path(pathname)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        try:
            os.chmod(target, 0o600)
        except OSError:
            pass
        safe_key = _sanitize_pathname(pathname)
        return StoredBlob(mode=self.mode, pathname=safe_key, storage_ref=safe_key)

    def get_bytes(self, storage_ref: str) -> bytes:
        target = self._resolve_path(storage_ref)
        if not target.exists():
            raise NotFoundAppError(
                message="Staged file could not be located in workspace.",
                code="WORKBOOK_NOT_FOUND",
            )
        return target.read_bytes()

    def delete(self, storage_ref: str) -> None:
        if not storage_ref:
            return
        try:
            target = self._resolve_path(storage_ref)
            target.unlink(missing_ok=True)
        except Exception as exc:
            logger.debug("Ignoring local cleanup warning for %s: %s", storage_ref, exc)


class UnconfiguredBlobStorage:
    """Fail-closed storage placeholder used when production lacks Vercel Blob credentials."""

    def __init__(
        self,
        reason: str = (
            "Private Vercel Blob storage is not configured. Configure BLOB_READ_WRITE_TOKEN "
            "or BLOB_STORE_ID with Vercel OIDC."
        ),
    ) -> None:
        self._reason = reason

    @property
    def mode(self) -> str:
        return "unconfigured"

    @property
    def auth_mode(self) -> str:
        return "unconfigured"

    def put_bytes(
        self,
        pathname: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> StoredBlob:
        _ = (pathname, content, content_type)
        raise ServiceUnavailableError(
            message=self._reason,
            code="BLOB_STORAGE_UNCONFIGURED",
        )

    def get_bytes(self, storage_ref: str) -> bytes:
        _ = storage_ref
        raise ServiceUnavailableError(
            message=self._reason,
            code="BLOB_STORAGE_UNCONFIGURED",
        )

    def delete(self, storage_ref: str) -> None:
        _ = storage_ref
        raise ServiceUnavailableError(
            message=self._reason,
            code="BLOB_STORAGE_UNCONFIGURED",
        )


class VercelPrivateBlobStorage:
    """Vercel Blob backend enforcing access='private' via RW token or Vercel OIDC."""

    def __init__(
        self,
        token: str | None = None,
        *,
        store_id: str | None = None,
        oidc_token: str | None = None,
        oidc_token_file: str | None = None,
    ) -> None:
        cleaned_token = (token or "").strip() or None
        cleaned_store = (store_id or "").strip() or None
        cleaned_oidc = (oidc_token or "").strip() or None
        cleaned_oidc_file = (oidc_token_file or "").strip() or None

        if not cleaned_token and not cleaned_store:
            raise ValueError(
                "Either BLOB_READ_WRITE_TOKEN or BLOB_STORE_ID (with Vercel OIDC) "
                "is required for VercelPrivateBlobStorage."
            )
        self._token = cleaned_token
        self._store_id = cleaned_store
        self._oidc_token = cleaned_oidc
        self._oidc_token_file = cleaned_oidc_file

    @property
    def mode(self) -> str:
        return "vercel_blob"

    @property
    def auth_mode(self) -> str:
        if self._store_id and (
            self._oidc_token
            or self._oidc_token_file
            or os.environ.get("VERCEL_OIDC_TOKEN")
            or os.environ.get("VERCEL_OIDC_TOKEN_FILE")
            or not self._token
        ):
            return "oidc"
        return "read_write_token"

    @contextmanager
    def _scoped_credentials_env(self) -> Iterator[None]:
        # vercel-blob inspects BLOB_STORE_ID + OIDC context first, then BLOB_READ_WRITE_TOKEN.
        updates = {}
        if self._token and not os.environ.get("BLOB_READ_WRITE_TOKEN"):
            updates["BLOB_READ_WRITE_TOKEN"] = self._token
        if self._store_id and not os.environ.get("BLOB_STORE_ID"):
            updates["BLOB_STORE_ID"] = self._store_id
        if self._oidc_token and not os.environ.get("VERCEL_OIDC_TOKEN"):
            updates["VERCEL_OIDC_TOKEN"] = self._oidc_token
        if self._oidc_token_file and not os.environ.get("VERCEL_OIDC_TOKEN_FILE"):
            updates["VERCEL_OIDC_TOKEN_FILE"] = self._oidc_token_file

        previous = {key: os.environ.get(key) for key in updates}
        for key, value in updates.items():
            os.environ[key] = value
        try:
            yield
        finally:
            for key, prev_value in previous.items():
                if prev_value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = prev_value

    def put_bytes(
        self,
        pathname: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> StoredBlob:
        from vercel.blob import sync as vercel_blob

        safe_key = _sanitize_pathname(pathname)
        with self._scoped_credentials_env():
            result = vercel_blob.put_blob(
                safe_key,
                content,
                access="private",
                content_length=len(content),
                content_type=content_type,
                add_random_suffix=False,
                allow_overwrite=True,
            )
        return StoredBlob(
            mode=self.mode,
            pathname=result.pathname,
            storage_ref=result.url,
        )

    def get_bytes(self, storage_ref: str) -> bytes:
        from vercel.blob import sync as vercel_blob

        try:
            with self._scoped_credentials_env():
                downloaded = vercel_blob.get_blob(storage_ref, access="private")
            return downloaded.body
        except Exception as exc:
            logger.warning("Private Vercel Blob read failed: %s", exc)
            raise NotFoundAppError(
                message="Staged file could not be retrieved from private storage.",
                code="WORKBOOK_NOT_FOUND",
            ) from exc

    def delete(self, storage_ref: str) -> None:
        if not storage_ref:
            return
        from vercel.blob import sync as vercel_blob

        try:
            with self._scoped_credentials_env():
                vercel_blob.delete_blob(storage_ref)
        except Exception as exc:
            logger.warning("Private Vercel Blob cleanup warning: %s", exc)


def create_blob_storage_backend(
    base_temp_dir: Path,
    blob_read_write_token: str | None = None,
    *,
    blob_store_id: str | None = None,
    vercel_oidc_token: str | None = None,
    vercel_oidc_token_file: str | None = None,
    is_production: bool = False,
    is_vercel: bool = False,
    allow_unconfigured_in_production: bool = True,
) -> BlobStorageBackend:
    """Select private Vercel Blob in cloud environments or isolated local staging in dev."""
    cleaned_token = (blob_read_write_token or "").strip() or None
    cleaned_store = (blob_store_id or "").strip() or None
    cleaned_oidc = (vercel_oidc_token or "").strip() or None
    cleaned_oidc_file = (vercel_oidc_token_file or "").strip() or None

    has_oidc_env = bool(cleaned_oidc or (cleaned_oidc_file and Path(cleaned_oidc_file).is_file()))
    # On Vercel runtime, BLOB_STORE_ID can pair with per-request x-vercel-oidc-token headers.
    can_use_oidc = bool(cleaned_store and (has_oidc_env or is_vercel))

    if cleaned_token or can_use_oidc:
        return VercelPrivateBlobStorage(
            token=cleaned_token,
            store_id=cleaned_store if can_use_oidc else None,
            oidc_token=cleaned_oidc,
            oidc_token_file=cleaned_oidc_file,
        )

    if is_production:
        reason = (
            "BLOB_STORE_ID is set without Vercel OIDC token or BLOB_READ_WRITE_TOKEN."
            if cleaned_store
            else (
                "Private Vercel Blob storage is not configured. Configure "
                "BLOB_READ_WRITE_TOKEN or BLOB_STORE_ID with Vercel OIDC."
            )
        )
        if not allow_unconfigured_in_production:
            raise ServiceUnavailableError(message=reason, code="BLOB_STORAGE_UNCONFIGURED")
        return UnconfiguredBlobStorage(reason=reason)

    return LocalFileBlobStorage(base_temp_dir)
