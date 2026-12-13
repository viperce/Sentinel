"""Read-only bounded local admission for optional assessment build declarations."""
from __future__ import annotations

import json
from pathlib import Path

from .capture_cli import _read_regular
from .execution_provenance import (MAX_ASSESSMENT_BYTES, MAX_DESCRIPTOR_BYTES,
                                   MAX_MODULE_BYTES, ProvenanceError,
                                   parse_descriptor, validate_provenance)
from .librenms import MAX_BODY_BYTES, MAX_MANIFEST_BYTES, parse_manifest
from .report import write_new


def _directory(path: Path) -> None:
    if path.is_symlink() or not path.is_dir():
        raise ProvenanceError("input_directory_invalid")


def inspect_local(assessment_path: Path, manifest_path: Path, artifact_directory: Path, *,
                   descriptor_path: Path | None = None, reassess: bool = False,
                   module_directory: Path | None = None) -> dict:
    """Operator-selected roots must have trusted, stable outer parents.

    Only exact descriptor/manifest paths are read. No scan, module import,
    descriptor-directed network lookup, installation or subprocess is performed.
    """
    try:
        raw_descriptor = None if descriptor_path is None else _read_regular(descriptor_path, MAX_DESCRIPTOR_BYTES)
        descriptor = None if raw_descriptor is None else parse_descriptor(raw_descriptor)
        module_files = None
        if module_directory is not None:
            if descriptor is None or descriptor["build"]["status"] != "declared":
                raise ProvenanceError("module_files_invalid")
            _directory(module_directory)
            module_files = {}
            for item in descriptor["build"]["inventory"]["modules"]:
                # Exact frozen inventory paths are flat beneath this explicit root.
                leaf = item["path"].removeprefix("sentinel/")
                module_files[item["path"]] = _read_regular(module_directory / leaf,
                                                          min(item["bytes"], MAX_MODULE_BYTES))
        raw_manifest = _read_regular(manifest_path, MAX_MANIFEST_BYTES)
        manifest = parse_manifest(raw_manifest)
        _directory(artifact_directory)
        bodies = {}
        for attempt in manifest["attempts"]:
            body = attempt["body"]
            if body is not None and body["path"] not in bodies:
                bodies[body["path"]] = _read_regular(artifact_directory / body["path"],
                                                    min(body["bytes"], MAX_BODY_BYTES))
        raw_assessment = _read_regular(assessment_path, MAX_ASSESSMENT_BYTES)
        return validate_provenance(raw_descriptor, raw_assessment, raw_manifest, bodies,
                                   reassess=reassess, module_files=module_files)
    except ProvenanceError:
        raise
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        raise ProvenanceError("provenance_input_unavailable") from exc


def configure(commands) -> None:
    group = commands.add_parser("provenance", help="Inspect optional local assessment build declarations")
    subcommands = group.add_subparsers(dest="provenance_command", required=True)
    inspect = subcommands.add_parser("inspect", help="Bind synthetic LibreNMS artifacts; optionally reassess their complete result")
    inspect.add_argument("--assessment", required=True, type=Path)
    inspect.add_argument("--manifest", required=True, type=Path)
    inspect.add_argument("--artifacts", required=True, type=Path)
    inspect.add_argument("--descriptor", type=Path, help="Optional declared or unknown producer build")
    inspect.add_argument("--reassess", action="store_true", help="Reproduce the complete result with the current verifier")
    inspect.add_argument("--modules", type=Path, help="Optional Sentinel package directory for supplied-file matching only")
    inspect.add_argument("--output", type=Path, help="Optional new JSON output; existing paths are refused")


def run(args) -> int:
    result = inspect_local(args.assessment, args.manifest, args.artifacts,
                           descriptor_path=args.descriptor, reassess=args.reassess,
                           module_directory=args.modules)
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    if args.output is not None:
        write_new(args.output, text)
    print(text, end="")
    return 0
