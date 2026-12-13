"""Storage backend abstraction supporting private Vercel Blob and local temporary staging."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import os
from pathlib import Path
import re
from typing import Protocol
from urllib.parse import urlparse

from app.core.exceptions import FileSecurityError, NotFoundAppError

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


class VercelPrivateBlobStorage:
    """Vercel Blob backend enforcing access='private' for all uploaded files and reports."""

    def __init__(self, token: str) -> None:
        if not token or not token.strip():
            raise ValueError("BLOB_READ_WRITE_TOKEN is required for VercelPrivateBlobStorage.")
        self._token = token.strip()

    @property
    def mode(self) -> str:
        return "vercel_blob"

    def _ensure_token_env(self) -> None:
        # vercel-blob reads BLOB_READ_WRITE_TOKEN from environment if not already exported.
        if not os.environ.get("BLOB_READ_WRITE_TOKEN"):
            os.environ["BLOB_READ_WRITE_TOKEN"] = self._token

    def put_bytes(
        self,
        pathname: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> StoredBlob:
        from vercel.blob import sync as vercel_blob

        self._ensure_token_env()
        safe_key = _sanitize_pathname(pathname)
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

        self._ensure_token_env()
        try:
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

        self._ensure_token_env()
        try:
            vercel_blob.delete_blob(storage_ref)
        except Exception as exc:
            logger.warning("Private Vercel Blob cleanup warning: %s", exc)


def create_blob_storage_backend(
    base_temp_dir: Path,
    blob_read_write_token: str | None = None,
) -> BlobStorageBackend:
    """Select private Vercel Blob in cloud environments or isolated local staging in dev."""
    if blob_read_write_token and blob_read_write_token.strip():
        return VercelPrivateBlobStorage(blob_read_write_token.strip())
    return LocalFileBlobStorage(base_temp_dir)
