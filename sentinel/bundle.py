"""Bounded, no-overwrite publication of an already validated capture bundle.

A new directory is reserved before writing any members. Its existence does not
mean publication succeeded: readers must require the completion marker and
verify its complete byte inventory. Only that marker is published atomically,
using a no-replacement hard link after the four member files have been synced.

This module does not verify ledger provenance, JSON semantics, source identity
or synthetic status. Those checks belong to the bridge before publication.
Caller-selected parents are trusted; hostile filesystem-owner races and crash
durability are not established by these local consistency checks.
"""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
import os
from pathlib import Path
import stat


BUNDLE_SCHEMA_VERSION = 1
MEMBER_LIMITS = {
    "manifest.json": 64 * 1024,
    "measurements.jsonl": 1024 * 1024,
    "provenance.json": 16 * 1024 * 1024,
    "assessment.json": 1024 * 1024,
}
MAX_TOTAL_BYTES = 20 * 1024 * 1024
COMPLETION_FILE = "completion.json"
_PENDING_COMPLETION = ".completion.pending"


class BundleError(ValueError):
    """Publication refused or failed before a completed bundle was published."""

    def __init__(self, message: str, *, cleanup_complete: bool | None = None):
        self.cleanup_complete = cleanup_complete
        if cleanup_complete is False:
            message += "; incomplete output remains and requires inspection"
        super().__init__(message)


def _identity(path: Path, *, directory: bool = False) -> tuple[int, int] | None:
    try:
        info = path.lstat()
    except OSError:
        return None
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        return None
    return info.st_dev, info.st_ino


def _write_owned(path: Path, data: bytes, owned: dict[str, tuple[int, int]]) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        info = os.fstat(descriptor)
        owned[path.name] = (info.st_dev, info.st_ino)
        if os.name == "posix":
            os.fchmod(descriptor, 0o600)
        offset = 0
        while offset < len(data):
            count = os.write(descriptor, data[offset:])
            if count <= 0:
                raise OSError("incomplete bundle member write")
            offset += count
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _unlink_owned(path: Path, identity: tuple[int, int]) -> bool:
    if _identity(path) != identity:
        return False
    try:
        path.unlink()
    except OSError:
        return False
    return True


def _cleanup(path: Path, directory_identity: tuple[int, int] | None,
             owned: dict[str, tuple[int, int]]) -> bool:
    if directory_identity is None:
        return False
    if _identity(path, directory=True) != directory_identity:
        return False
    complete = True
    for name, identity in owned.items():
        complete = _unlink_owned(path / name, identity) and complete
    if _identity(path, directory=True) != directory_identity:
        return False
    try:
        path.rmdir()  # Never recurse into unexpected or competing content.
    except OSError:
        complete = False
    return complete


def _sync_directory(path: Path) -> bool:
    if not hasattr(os, "O_DIRECTORY"):
        return False
    descriptor = None
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        os.fsync(descriptor)
        return True
    except OSError:
        return False
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass


def _completion_owned(path: Path, directory_identity: tuple[int, int] | None,
                      owned: dict[str, tuple[int, int]]) -> bool:
    """Recognize marker creation even if the link call reported an error."""
    pending = owned.get(_PENDING_COMPLETION)
    return (pending is not None and directory_identity is not None
            and _identity(path, directory=True) == directory_identity
            and _identity(path / COMPLETION_FILE) == pending)


def _prepare(files: Mapping[str, bytes]) -> tuple[dict[str, bytes], dict, bytes]:
    if not isinstance(files, Mapping) or set(files) != set(MEMBER_LIMITS):
        raise BundleError("bundle requires the exact four declared members")
    members, inventory = {}, {}
    total = 0
    for name, maximum in MEMBER_LIMITS.items():
        data = files[name]
        if type(data) is not bytes or len(data) > maximum:
            raise BundleError("bundle member has an unsupported type or size")
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise BundleError("bundle exceeds its combined byte limit")
        members[name] = data
        inventory[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    marker = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "bundle_format": "sentinel-capture-bridge",
        "status": "complete",
        "members": inventory,
        "total_member_bytes": total,
        "byte_inventory_only": True,
    }
    encoded = (json.dumps(marker, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    return members, marker, encoded


def publish_bundle(path: Path, files: Mapping[str, bytes]) -> dict:
    """Publish four already validated byte members into one new directory.

    The parent must already exist. An existing destination of any type is
    refused, including an empty directory or dangling symlink. Before the final
    marker is published, failure cleanup removes only recorded owned file
    inodes and the owned directory if empty. It never recursively deletes data.

    A completed marker contains only byte fingerprints, not a claim that the
    contents are authenticated or semantically correct. Directory-sync and
    pending-marker cleanup problems after publication return explicit warnings
    while retaining the valid completed result. Unsupported hard-link marker
    publication fails closed rather than replacing an existing destination.
    An interrupted call that can observe its completed marker preserves the
    files and re-raises the interrupt with ``bundle_published = True``.
    """
    members, marker, marker_bytes = _prepare(files)
    path = Path(path).absolute()
    if not path.parent.is_dir():
        raise BundleError("bundle requires an existing trusted parent directory")
    result = {
        "status": "published",
        "bundle_schema_version": BUNDLE_SCHEMA_VERSION,
        "completion_file": COMPLETION_FILE,
        "completion_sha256": hashlib.sha256(marker_bytes).hexdigest(),
        "members": marker["members"],
        "total_member_bytes": marker["total_member_bytes"],
        "directory_synced": False,
        "parent_directory_synced": False,
        "staging_removed": False,
        "warnings": [],
    }
    directory_identity = None
    reserved = False
    owned: dict[str, tuple[int, int]] = {}
    published = False
    try:
        try:
            path.mkdir(mode=0o700)  # Exclusive reservation; never exist_ok=True.
        except OSError:
            raise BundleError("bundle destination must be a new directory") from None
        reserved = True
        directory_identity = _identity(path, directory=True)
        if directory_identity is None:
            raise BundleError("bundle directory reservation could not be verified")
        if os.name == "posix":
            path.chmod(0o700)
        for name, data in members.items():
            _write_owned(path / name, data, owned)
        _write_owned(path / _PENDING_COMPLETION, marker_bytes, owned)
        try:
            os.link(path / _PENDING_COMPLETION, path / COMPLETION_FILE, follow_symlinks=False)
        except (OSError, NotImplementedError) as error:
            # A reported link error is not proof that no name was published.
            # If our already synced marker inode is observably present, keep
            # the complete result rather than deleting its inventoried files.
            if _completion_owned(path, directory_identity, owned):
                result["warnings"].append("completion_link_status_recovered")
            elif isinstance(error, FileExistsError):
                raise BundleError("bundle completion destination appeared and was preserved") from None
            else:
                raise BundleError("bundle requires safe no-replacement completion publication") from None
        published = True
    except BaseException as error:
        if not published:
            published = _completion_owned(path, directory_identity, owned)
        if not published:
            cleaned = _cleanup(path, directory_identity, owned) if reserved else True
            if not isinstance(error, Exception):
                raise  # Interrupted runs may be inspected; do not report success.
            message = str(error) if isinstance(error, BundleError) else "bundle creation failed before completion"
            raise BundleError(message, cleanup_complete=cleaned) from None
        error.bundle_published = True
        raise

    # A valid marker has been published. Later housekeeping never deletes it or
    # represents the complete result as an unpublished destination.
    try:
        result["staging_removed"] = _unlink_owned(path / _PENDING_COMPLETION, owned[_PENDING_COMPLETION])
        if not result["staging_removed"]:
            result["warnings"].append("completion_staging_cleanup_failed")
        result["directory_synced"] = _sync_directory(path)
        if not result["directory_synced"]:
            result["warnings"].append("bundle_directory_sync_unavailable")
        result["parent_directory_synced"] = _sync_directory(path.parent)
        if not result["parent_directory_synced"]:
            result["warnings"].append("parent_directory_sync_unavailable")
    except BaseException as error:
        error.bundle_published = True
        raise
    return result
