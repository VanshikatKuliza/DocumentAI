"""
GCS staging helpers for URL-based pipeline endpoints.

Downloads a file from an HTTP/S3 presigned URL and stages it in
gs://<GCS_STAGING_BUCKET>/<GCS_STAGING_PREFIX>/<uuid>/<filename>
so Document AI can read it via gcsDocument (avoids 20 MB inline limit).
"""
from __future__ import annotations

import mimetypes
import os
import re
import uuid
from typing import Tuple
from urllib.parse import unquote, urlparse

import requests

import config


_MIME_TO_EXT = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/tiff": ".tiff",
    "image/tif": ".tiff",
}

_SUPPORTED_MIMES = set(_MIME_TO_EXT.keys())


def detect_mime_and_extension(content_type: str | None, url: str) -> Tuple[str, str]:
    """
    Resolve MIME type from the Content-Type header, falling back to the URL path.
    Returns (mime_type, extension). Raises ValueError for unsupported types.
    """
    if content_type:
        mime = content_type.split(";")[0].strip().lower()
        if mime in _SUPPORTED_MIMES:
            return mime, _MIME_TO_EXT[mime]

    # Fallback: guess from URL path (before query string)
    path = urlparse(url).path
    guessed, _ = mimetypes.guess_type(path)
    if guessed and guessed in _SUPPORTED_MIMES:
        return guessed, _MIME_TO_EXT[guessed]

    raise ValueError(
        f"Unsupported file type. Content-Type={content_type!r}. "
        "Supported: PDF, PNG, JPG, TIFF."
    )


def safe_filename_from_url(url: str, ext: str) -> str:
    """Derive a safe filename from the URL path, keeping the correct extension."""
    path = unquote(urlparse(url).path)
    basename = os.path.basename(path) or "document"
    # Strip existing extension and replace with the detected one
    name = re.sub(r"\.[^.]+$", "", basename) or "document"
    name = re.sub(r"[^\w\-.]", "_", name)[:80]
    return f"{name}{ext}"


def stage_bytes(content: bytes, filename: str, content_type: str) -> Tuple[str, str]:
    """
    Upload bytes to GCS staging bucket.
    Returns (gcs_uri, object_name).
    Raises RuntimeError if GCS_STAGING_BUCKET is not configured.
    """
    from google.cloud import storage

    bucket_name = config.GCS_STAGING_BUCKET
    if not bucket_name:
        raise RuntimeError(
            "GCS_STAGING_BUCKET is not set. "
            "Set it in your environment or .env file."
        )

    prefix = (config.GCS_STAGING_PREFIX or "document-ai-staging").rstrip("/")
    object_name = f"{prefix}/{uuid.uuid4().hex}/{filename}"

    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(object_name)
    blob.upload_from_string(content, content_type=content_type)

    gcs_uri = f"gs://{bucket_name}/{object_name}"
    print(f"Staged: {gcs_uri}")
    return gcs_uri, object_name


def download_and_stage_url(url: str, timeout: int = 60) -> Tuple[str, str, str]:
    """
    HTTP GET url (follow redirects), detect mime, stage in GCS.

    Returns:
        (gcs_uri, object_name, mime_type)

    Raises:
        requests.RequestException  on network failure
        ValueError                 on unsupported file type or non-2xx response
        RuntimeError               if staging bucket is not configured
    """
    response = requests.get(url, timeout=timeout, allow_redirects=True)
    if not (200 <= response.status_code < 300):
        raise ValueError(f"Failed to download file: HTTP {response.status_code}")

    mime_type, ext = detect_mime_and_extension(
        response.headers.get("content-type"), url
    )
    filename = safe_filename_from_url(url, ext)
    gcs_uri, object_name = stage_bytes(response.content, filename, content_type=mime_type)
    return gcs_uri, object_name, mime_type


def delete_staged_object(object_name: str) -> None:
    """Delete a previously staged GCS object (best-effort, never raises)."""
    try:
        from google.cloud import storage

        bucket_name = config.GCS_STAGING_BUCKET
        if not bucket_name:
            return
        client = storage.Client()
        client.bucket(bucket_name).blob(object_name).delete()
        print(f"Deleted staged object: {object_name}")
    except Exception as e:
        print(f"Warning: could not delete staged object {object_name}: {e}")
