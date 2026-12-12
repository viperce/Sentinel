"""Read-only local file admission for synthetic LibreNMS recordings."""
from __future__ import annotations

import json
from pathlib import Path

from .capture_cli import _read_regular
from .librenms import (MAX_BODY_BYTES, MAX_MANIFEST_BYTES, RecordingError,
                      assess_recording, parse_manifest)
from .report import write_new


def load_recording(manifest_path: Path, artifact_directory: Path) -> dict:
    """Read only declared flat regular files beneath an explicit trusted root.

    The root and file leaves cannot be symlinks. As for existing offline tools,
    operator-selected parent directories must be trusted and stable; this does
    not defend against their owner replacing a directory concurrently.
    """
    try:
        raw = _read_regular(manifest_path, MAX_MANIFEST_BYTES)
        manifest = parse_manifest(raw)
        if artifact_directory.is_symlink() or not artifact_directory.is_dir():
            raise RecordingError("artifact_directory_invalid")
        bodies = {}
        for attempt in manifest["attempts"]:
            body = attempt["body"]
            if body is not None and body["path"] not in bodies:
                # The manifest forbids nested paths, URLs and traversal before I/O.
                bodies[body["path"]] = _read_regular(artifact_directory / body["path"],
                                                    min(body["bytes"], MAX_BODY_BYTES))
        return assess_recording(raw, bodies)
    except RecordingError:
        raise
    except (OSError, ValueError) as exc:
        raise RecordingError("recording_input_unavailable") from exc


def configure(commands) -> None:
    group = commands.add_parser("librenms", help="Validate local synthetic LibreNMS recordings without polling")
    subcommands = group.add_subparsers(dest="librenms_command", required=True)
    assess = subcommands.add_parser("assess", help="Preserve recorded attempts and project valid device/fault observations")
    assess.add_argument("--manifest", required=True, type=Path)
    assess.add_argument("--artifacts", required=True, type=Path, help="Directory containing declared flat JSON body files")
    assess.add_argument("--output", type=Path, help="Optional new JSON assessment; existing paths are refused")


def run(args) -> int:
    result = load_recording(args.manifest, args.artifacts)
    rendered = json.dumps(result, indent=2, ensure_ascii=True, sort_keys=True) + "\n"
    if args.output is not None:
        write_new(args.output, rendered)
    print(rendered, end="")
    return 0
