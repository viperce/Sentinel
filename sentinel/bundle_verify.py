"""Read-only, bounded internal consistency checks for completed bridge bundles.

Only the completion marker and its four fixed members are opened. Unlisted
directory entries are neither discovered nor assessed. This does not reopen a
ledger, authenticate a source or prove a synthetic declaration. Parent paths
remain trusted; rereading the marker is not a hostile-writer snapshot guarantee.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import stat
from typing import Any

from .bridge_contract import validate_provenance
from .bundle import BUNDLE_SCHEMA_VERSION, COMPLETION_FILE, MAX_TOTAL_BYTES, MEMBER_LIMITS
from .capture_cli import _read_regular
from .replay import strict_json_loads

MAX_COMPLETION_BYTES = 16_384
_HASH = re.compile(r"[0-9a-f]{64}\Z")


class BundleVerificationError(ValueError):
    """The observed member bytes do not form a complete consistent bundle."""


def _directory_identity(path: Path) -> tuple[int, int]:
    try:
        info = path.lstat()
    except OSError:
        raise BundleVerificationError("bundle directory is unavailable") from None
    if not stat.S_ISDIR(info.st_mode):
        raise BundleVerificationError("bundle requires a non-symbolic directory")
    return info.st_dev, info.st_ino


def _integer(raw: Any, maximum: int) -> int:
    if type(raw) is not int or not 0 <= raw <= maximum:
        raise BundleVerificationError("invalid bounded bundle inventory value")
    return raw


def _marker(raw: bytes) -> dict:
    try:
        marker = strict_json_loads(raw, max_bytes=MAX_COMPLETION_BYTES)
    except ValueError:
        raise BundleVerificationError("invalid bounded bundle completion JSON") from None
    fields = {"schema_version", "bundle_format", "status", "members", "total_member_bytes",
              "byte_inventory_only"}
    if (not isinstance(marker, dict) or set(marker) != fields
            or type(marker["schema_version"]) is not int or marker["schema_version"] != BUNDLE_SCHEMA_VERSION
            or marker["bundle_format"] != "sentinel-capture-bridge" or marker["status"] != "complete"
            or marker["byte_inventory_only"] is not True):
        raise BundleVerificationError("invalid bundle completion contract")
    inventory = marker["members"]
    if not isinstance(inventory, dict) or set(inventory) != set(MEMBER_LIMITS):
        raise BundleVerificationError("bundle completion requires exactly four fixed members")
    total = 0
    for name, maximum in MEMBER_LIMITS.items():
        item = inventory[name]
        if (not isinstance(item, dict) or set(item) != {"bytes", "sha256"}
                or not isinstance(item["sha256"], str) or _HASH.fullmatch(item["sha256"]) is None):
            raise BundleVerificationError("invalid bundle member descriptor")
        total += _integer(item["bytes"], maximum)
        if total > MAX_TOTAL_BYTES:
            raise BundleVerificationError("bundle inventory exceeds combined byte limit")
    if _integer(marker["total_member_bytes"], MAX_TOTAL_BYTES) != total:
        raise BundleVerificationError("bundle total differs from its member inventory")
    return marker


def verify_bundle(path: Path) -> dict:
    """Check a completed bundle's observed bytes without any ledger access.

    The directory must already exist and must not be a leaf symlink. Members
    are bounded regular files, read only by their fixed names. The marker must
    remain byte-identical through validation, and the directory identity is
    rechecked. These checks do not guarantee an atomic view against a hostile
    owner rewriting files concurrently. A successful result is explicitly only
    internal consistency; unknown coverage and asserted lineage remain intact.
    """
    if not isinstance(path, Path):
        raise BundleVerificationError("bundle verification requires an explicit directory path")
    before = _directory_identity(path)
    try:
        marker_bytes = _read_regular(path / COMPLETION_FILE, MAX_COMPLETION_BYTES)
        marker = _marker(marker_bytes)
        members = {}
        total = 0
        for name, maximum in MEMBER_LIMITS.items():
            expected = marker["members"][name]
            data = _read_regular(path / name, min(maximum, expected["bytes"]))
            total += len(data)
            if (len(data) != expected["bytes"] or total > MAX_TOTAL_BYTES
                    or hashlib.sha256(data).hexdigest() != expected["sha256"]):
                raise BundleVerificationError("bundle member bytes differ from completion inventory")
            members[name] = data
        provenance = validate_provenance(members["provenance.json"],
                                         manifest_bytes=members["manifest.json"],
                                         measurements=members["measurements.jsonl"],
                                         assessment_bytes=members["assessment.json"])
        after_marker = _read_regular(path / COMPLETION_FILE, MAX_COMPLETION_BYTES)
        if after_marker != marker_bytes or _directory_identity(path) != before:
            raise BundleVerificationError("bundle completion or directory changed during verification")
    except OSError:
        raise BundleVerificationError("a declared bundle input is unavailable") from None
    snapshot, accounting = provenance["snapshot"], provenance["accounting"]
    return {
        "status": "bundle_consistent", "verification": "internal_consistency", "ledger_reverified": False,
        "scope": provenance["request"]["scope"], "source": provenance["request"]["source"],
        "measurements": accounting["selected_measurements"], "retained_attempts": accounting["attempts_total"],
        "state_sha256": snapshot["state_sha256"], "evaluation_id": snapshot["evaluation_id"],
        "coverage": "unknown", "real_capture_executed": False,
        "completion_sha256": hashlib.sha256(marker_bytes).hexdigest(),
    }
