"""CLI for the explicit, versioned collection ledger; legacy commands stay stable."""
from __future__ import annotations

import json
from pathlib import Path

from . import journal
from .collection import load_config
from .collection_report import render
from .replay import parse_timestamp
from .report import write_new


def configure(commands) -> None:
    group = commands.add_parser("collection", help="Versioned offline provenance and collection-health lab")
    subcommands = group.add_subparsers(dest="collection_command", required=True)
    for command, help_text in (("register", "Register an expected source before receiving evidence"),
                               ("configure", "Append a configuration version at an expected source revision"),
                               ("retire", "End an active collection expectation while retaining its history"),
                               ("reactivate", "Restore a collection expectation and await new evidence"),
                               ("import", "Import a local file and persist success or failure accounting"),
                               ("sources", "Inspect current source revisions and historical configurations"),
                               ("status", "Evaluate collection freshness at an explicit or current clock"),
                               ("verify", "Check evidence, lineage and durable receipt consistency"),
                               ("report", "Write a static collection/evidence report"),
                               ("export", "Export verified envelopes, attempts and findings"),
                               ("backup", "Create a consistent copy of the collection ledger"),
                               ("upgrade", "Verify and copy a legacy collection ledger into a new lifecycle ledger")):
        p = subcommands.add_parser(command, help=help_text)
        p.add_argument("--database", required=True, type=Path)
        if command in {"register", "configure", "import"}:
            p.add_argument("--config", required=True, type=Path)
        if command == "import":
            p.add_argument("--input", required=True, type=Path)
        if command in {"sources", "status", "verify", "report", "export", "retire", "reactivate"}:
            p.add_argument("--scope", required=True)
        if command in {"retire", "reactivate"}:
            p.add_argument("--source", required=True)
        if command in {"configure", "retire", "reactivate"}:
            p.add_argument("--expected-revision", required=True, type=int,
                           help="Current source revision from collection sources; stale revisions are refused")
            p.add_argument("--reason", required=True, help="Brief non-sensitive explanation retained in the local audit")
            p.add_argument("--actor", default="local-operator",
                           help="Local operator assertion, not authenticated identity (default: local-operator)")
        if command in {"report", "export", "backup", "upgrade"}:
            p.add_argument("--output", required=True, type=Path)
        if command != "backup":
            p.add_argument("--at", type=parse_timestamp, help="Aware RFC3339 evaluation/import time for reproducible offline experiments")


def run(args) -> int:
    command = args.collection_command
    if command == "register":
        result = journal.register(args.database, load_config(args.config), now=args.at)
    elif command == "configure":
        result = journal.configure(args.database, load_config(args.config), expected_revision=args.expected_revision,
                                   reason=args.reason, actor=args.actor, now=args.at)
    elif command in {"retire", "reactivate"}:
        operation = journal.retire if command == "retire" else journal.reactivate
        result = operation(args.database, args.scope, args.source, expected_revision=args.expected_revision,
                           reason=args.reason, actor=args.actor, now=args.at)
    elif command == "import":
        result = journal.collect(args.database, load_config(args.config), args.input, now=args.at)
    elif command == "backup":
        journal.backup(args.database, args.output)
        result = {"status": "backup_created", "mode": "offline-collection-lab"}
    elif command == "upgrade":
        from .migration import migrate
        result = migrate(args.database, args.output, now=args.at)
    else:
        view = journal.snapshot(args.database, args.scope, now=args.at)
        if command == "sources":
            result = {"status": "verified", "mode": "offline-collection-lab", "scope": args.scope,
                      "database_schema_version": view["database_schema_version"],
                      "lifecycle_supported": "current_sources" in view,
                      "sources": view["sources"], "current_sources": view.get("current_sources", []),
                      "configuration_versions": view.get("configuration_versions", []),
                      "lifecycle_events": view.get("lifecycle_events", []),
                      "health": view["health"], "state_sha256": view["state_sha256"]}
        elif command == "status":
            result = view["health"]
        else:
            if command == "report":
                write_new(args.output, render(view))
            elif command == "export":
                write_new(args.output, json.dumps(view, indent=2, ensure_ascii=True) + "\n")
            result = {"status": "verified" if command == "verify" else "written",
                      "mode": "offline-collection-lab", "scope": args.scope,
                      "original_observations": len(view["events"]), "delivery_records": len(view["envelopes"]),
                      "attempts": len(view["attempts"]), "findings": len(view["findings"]),
                      "evaluation_id": view["evaluation_id"], "state_sha256": view["state_sha256"]}
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 2 if result.get("status") in {"rejected", "failed"} else 0
