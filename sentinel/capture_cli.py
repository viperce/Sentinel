"""Read-only local loader for bounded synthetic capture assessments."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat

from .capture import (MAX_ARTIFACT_BYTES, MAX_MANIFEST_BYTES, MAX_TOTAL_ARTIFACT_BYTES,
                      assess_capture, parse_manifest)
from .report import write_new


def _read_regular(path: Path, maximum: int) -> bytes:
    """Read a bounded regular leaf without following a leaf symlink.

    Nonblocking open prevents a FIFO from stalling before its type is checked.
    Parent directories remain trusted operator choices; this is not a defense
    against an owner changing the storage environment concurrently.
    """
    if path.is_symlink():
        raise ValueError("capture input must not be a symbolic link")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags)
    try:
        details = os.fstat(descriptor)
        if not stat.S_ISREG(details.st_mode) or details.st_size > maximum:
            raise ValueError("capture input must be a bounded regular file")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            data = stream.read(maximum + 1)
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if len(data) > maximum:
        raise ValueError("capture input exceeds its byte limit")
    return data


def load_assessment(manifest_path: Path, artifact_directory: Path) -> dict:
    """Load only explicitly named artifacts; never scan a directory or URL."""
    raw_manifest = _read_regular(manifest_path, MAX_MANIFEST_BYTES)
    manifest = parse_manifest(raw_manifest)
    declarations = [stage["artifact"] for stage in manifest["stages"].values()
                    if stage["artifact"] is not None]
    if declarations and (artifact_directory.is_symlink() or not artifact_directory.is_dir()):
        raise ValueError("capture artifacts require an explicit directory")
    artifacts = {}
    total = 0
    for item in declarations:
        # parse_manifest accepts only opaque ASCII IDs without dots or slashes.
        # No path inside telemetry or a manifest is interpreted as a filename.
        data = _read_regular(artifact_directory / (item["id"] + ".jsonl"),
                             min(MAX_ARTIFACT_BYTES, item["bytes"]))
        total += len(data)
        if total > MAX_TOTAL_ARTIFACT_BYTES:
            raise ValueError("capture artifacts exceed the total byte limit")
        artifacts[item["id"]] = data
    result = assess_capture(manifest, artifacts)
    result["manifest_file_sha256"] = hashlib.sha256(raw_manifest).hexdigest()
    return result


def configure(commands) -> None:
    group = commands.add_parser("capture", help="Assess declared synthetic capture measurements without live collection")
    subcommands = group.add_subparsers(dest="capture_command", required=True)
    assess = subcommands.add_parser("assess", help="Verify local fixture fingerprints and compare declared observations")
    assess.add_argument("--manifest", required=True, type=Path)
    assess.add_argument("--artifacts", required=True, type=Path, help="Directory containing declared ID.jsonl artifacts")
    assess.add_argument("--output", type=Path, help="Optional new JSON output; existing paths are refused")
    bridge = subcommands.add_parser("from-ledger", help="Derive a synthetic Sentinel sample from a verified collection ledger")
    bridge.add_argument("--database", required=True, type=Path)
    bridge.add_argument("--request", required=True, type=Path, help="Explicit synthetic declaration bound to expected snapshot hashes")
    bridge.add_argument("--output", required=True, type=Path, help="New bundle directory under an existing parent")
    verify = subcommands.add_parser("verify-bundle", help="Check a completed bundle's byte and internal provenance consistency")
    verify.add_argument("--bundle", required=True, type=Path)


def run(args) -> int:
    if args.capture_command == "verify-bundle":
        from .bundle_verify import verify_bundle
        result = verify_bundle(args.bundle)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0
    if args.capture_command == "from-ledger":
        from .bridge import convert_ledger
        from .bridge_contract import MAX_REQUEST_BYTES
        request = _read_regular(args.request, MAX_REQUEST_BYTES)
        result = convert_ledger(args.database, request, args.output)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0
    result = load_assessment(args.manifest, args.artifacts)
    rendered = json.dumps(result, indent=2, ensure_ascii=True) + "\n"
    if args.output is not None:
        write_new(args.output, rendered)
    print(rendered, end="")
    return 0
