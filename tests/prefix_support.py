"""Disposable migration-prefix mutation helpers for independent regressions.

These helpers intentionally repair the existing row/current-state hashes after
changing one retained relationship. They never call the candidate verifier to
manufacture an expected fingerprint and do not claim source authentication.
"""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3

from sentinel.adapters import canonical_json, digest_json


def row_document(conn, table, scope):
    assert table in {"scope_state", "legacy_scope_state"}
    row = conn.execute(f"SELECT document FROM {table} WHERE scope=?", (scope,)).fetchone()
    return json.loads(row[0])


def replace_state_component(conn, scope, field, values):
    state = row_document(conn, "scope_state", scope)
    state[field] = digest_json(values)
    conn.execute("UPDATE scope_state SET document=?,sha256=? WHERE scope=?",
                 (canonical_json(state), digest_json(state), scope))


def archive_replacement(path: Path, scope: str, change_archive=lambda value: None,
                        change_entry=lambda value: None):
    """Prepare archive/manifest documents without modifying the database."""
    with sqlite3.connect(path) as conn:
        archived = row_document(conn, "legacy_scope_state", scope)
        manifest = json.loads(conn.execute("SELECT document FROM migration_manifest").fetchone()[0])
    change_archive(archived)
    entry = manifest["legacy_scopes"][scope]
    entry["state_sha256"] = digest_json(archived)
    entry["evaluation_id"] = archived["evaluation_id"]
    change_entry(entry)
    return archived, manifest


def rewrite_archive(path: Path, scope: str, change_archive=lambda value: None,
                    change_entry=lambda value: None):
    """Rehash archive, manifest and all current migration-hash components."""
    archived, manifest = archive_replacement(path, scope, change_archive, change_entry)
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE legacy_scope_state SET document=?,sha256=? WHERE scope=?",
                     (canonical_json(archived), digest_json(archived), scope))
        conn.execute("UPDATE migration_manifest SET document=?,sha256=?",
                     (canonical_json(manifest), digest_json(manifest)))
        for (name,) in conn.execute("SELECT scope FROM scope_state").fetchall():
            replace_state_component(conn, name, "migration_sha256", manifest)
    return deepcopy(archived), deepcopy(manifest)


def archived_rows(path: Path):
    with sqlite3.connect(path) as conn:
        return conn.execute("SELECT scope,document,sha256 FROM legacy_scope_state ORDER BY scope").fetchall()
