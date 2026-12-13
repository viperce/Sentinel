"""Offline Sentinel development commands. No network listeners or live actions."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sqlite3
import sys

from .adapters import load_batch, load_config
from .evidence import backup, ingest, snapshot
from .report import render, write_new
from .collection_cli import configure as configure_collection, run as run_collection
from .capture_cli import configure as configure_capture, run as run_capture
from .librenms_cli import configure as configure_librenms, run as run_librenms
from .execution_provenance_cli import configure as configure_provenance, run as run_provenance


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("import", help="Validate and atomically import an offline JSONL file")
    p.add_argument("--config", required=True, type=Path)
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--database", required=True, type=Path)
    p = commands.add_parser("report", help="Write a self-contained report for one scope")
    p.add_argument("--database", required=True, type=Path)
    p.add_argument("--scope", required=True)
    p.add_argument("--output", required=True, type=Path)
    p = commands.add_parser("export", help="Export verified normalized evidence and provenance")
    p.add_argument("--database", required=True, type=Path)
    p.add_argument("--scope", required=True)
    p.add_argument("--output", required=True, type=Path)
    p = commands.add_parser("verify", help="Check stored evidence and recompute one scope's findings")
    p.add_argument("--database", required=True, type=Path)
    p.add_argument("--scope", required=True)
    p = commands.add_parser("backup", help="Create a consistent new SQLite backup")
    p.add_argument("--database", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    configure_collection(commands)
    configure_capture(commands)
    configure_librenms(commands)
    configure_provenance(commands)
    args = parser.parse_args(argv)
    try:
        if args.command == "collection":
            return run_collection(args)
        elif args.command == "capture":
            return run_capture(args)
        elif args.command == "librenms":
            return run_librenms(args)
        elif args.command == "provenance":
            return run_provenance(args)
        elif args.command == "import":
            batch = load_batch(args.input, load_config(args.config))
            if batch.rejections:
                print(json.dumps({"status": "rejected", "counts": batch.counts,
                                  "skipped": batch.skipped, "rejections": batch.rejections,
                                  "database_changed": False}, indent=2))
                return 2
            result = ingest(args.database, batch)
        elif args.command == "backup":
            backup(args.database, args.output)
            result = {"status": "backup_created", "mode": "offline-lab"}
        else:
            view = snapshot(args.database, args.scope)
            if args.command == "report":
                write_new(args.output, render(view))
            elif args.command == "export":
                write_new(args.output, json.dumps(view, indent=2, ensure_ascii=True) + "\n")
            result = {"status": "verified" if args.command == "verify" else "written",
                      "mode": "offline-lab", "scope": args.scope, "events": len(view["events"]),
                      "findings": len(view["findings"]), "evaluation_id": view["evaluation_id"]}
    except (OSError, ValueError, TypeError, KeyError, OverflowError, sqlite3.Error):
        # Fixed message avoids leaking local filenames, payload fragments or SQL.
        print("Operation failed: check input format, source mapping, evidence integrity, output availability and offline limits.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
