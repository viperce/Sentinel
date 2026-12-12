"""Read-only development checks; run with Python 3.11+ from any directory.

This checks metadata and parses the committed synthetic fixtures. It neither
installs dependencies nor contacts upstream systems, builds packages, starts
services, validates image provenance, or certifies a deployment. Run the actual
regression suite separately: python -m unittest discover -s tests -v
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
import re
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

from sentinel import __version__
from sentinel.adapters import load_batch, load_config
from sentinel.collection import load_batch as load_collection_batch, load_config as load_collection_config
from sentinel.replay import load_events, strict_json_loads

SHA1 = re.compile(r"[0-9a-f]{40}\Z")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_source(source: object) -> None:
    require(isinstance(source, dict), "candidate source must be an object")
    require(isinstance(source.get("repository"), str)
            and source["repository"].startswith("https://github.com/"),
            "candidate source requires a GitHub repository URL")
    require(isinstance(source.get("tag"), str) and bool(source["tag"]),
            "candidate source requires its reviewed tag")
    for field in ("commit_sha", "tag_object_sha"):
        value = source.get(field)
        require(isinstance(value, str) and SHA1.fullmatch(value) is not None,
                f"candidate source has an invalid {field}")


def check_candidates() -> None:
    manifest = strict_json_loads((ROOT / "deployment/candidates.json").read_bytes(), max_bytes=1_048_576)
    require(isinstance(manifest, dict), "candidate manifest must be an object")
    require(type(manifest.get("manifest_schema_version")) is int
            and manifest["manifest_schema_version"] == 1, "unsupported candidate manifest schema")
    date.fromisoformat(manifest["reviewed_at"])
    require(manifest.get("production_ready") is False, "candidate manifest cannot claim production readiness")
    profiles = manifest.get("profiles")
    require(isinstance(profiles, list) and len(profiles) == 3, "expected three laboratory profiles")
    require(all(isinstance(p, dict) and isinstance(p.get("id"), str) for p in profiles),
            "each profile needs an identifier")
    require({p["id"] for p in profiles} == {"offline-core", "wazuh-baseline", "passive-sensor"},
            "laboratory profile identifiers are missing, duplicated or unknown")
    for profile in profiles:
        if profile["id"] == "offline-core":
            require(profile.get("status") == "experimental_offline_ready", "offline profile status mismatch")
            require(all(profile.get(k) is False for k in
                        ("requires_network", "requires_root", "starts_listener", "production_ready")),
                    "offline profile must remain local and experimental")
            continue
        require(profile.get("status") == "not_deployable", "upstream candidates still require laboratory validation")
        gates = profile.get("remaining_gates")
        require(isinstance(gates, list) and gates and all(isinstance(g, str) and g.strip() for g in gates),
                "unvalidated candidates must state their remaining gates")
        check_source(profile.get("source"))
        if "engine_source" in profile:
            check_source(profile["engine_source"])
        for item in profile.get("reviewed_files", []):
            require(isinstance(item, dict) and isinstance(item.get("blob_sha"), str)
                    and SHA1.fullmatch(item["blob_sha"]) is not None, "invalid reviewed file blob SHA")
        for image in profile.get("images", []):
            require(isinstance(image, dict) and isinstance(image.get("tag_reference"), str),
                    "invalid candidate image record")
            value = image.get("manifest_digest")
            require(value is None or (isinstance(value, str) and DIGEST.fullmatch(value) is not None),
                    "image digest must be null or a full SHA-256 digest")
            require(value is not None or image.get("status") == "unverified",
                    "image without a verified digest must stay unverified")
    print("Candidate manifest: 3 profiles; upstream deployments remain gated.")


def check_metadata() -> None:
    with (ROOT / "pyproject.toml").open("rb") as stream:
        project = tomllib.load(stream)["project"]
    require(project.get("name") == "sentinel-lab-prototype", "unexpected development package name")
    require(project.get("version") == __version__, "package and module versions differ")
    require(project.get("requires-python") == ">=3.11", "supported Python floor changed")
    require(project.get("dependencies") == [], "runtime dependency policy changed")
    print(f"Development metadata: version {__version__}; no external runtime dependencies.")


def check_fixtures() -> None:
    events = load_events(ROOT / "fixtures/synthetic-events.jsonl")
    require(bool(events), "replay fixture is empty")
    print(f"Synthetic replay fixture: {len(events)} events parsed.")
    for fixture, config in (("normalized-health.jsonl", "health-source.json"),
                            ("wazuh-windows.jsonl", "wazuh-source.json")):
        batch = load_batch(ROOT / "fixtures" / fixture, load_config(ROOT / "examples" / config))
        require(not batch.rejections and bool(batch.events), f"fixture/config pairing failed: {fixture}")
        print(f"{fixture}: {len(batch.events)} unique events, "
              f"{batch.counts['duplicates']} duplicates, {batch.counts['skipped']} explicit skips.")
    for name, configuration in (("wazuh", "wazuh"), ("forwarder", "forwarder"), ("health", "health"), ("rejected", "wazuh")):
        config = load_collection_config(ROOT / "examples" / f"collection-{configuration}.json")
        batch = load_collection_batch(ROOT / "fixtures/collection" / f"{name}.jsonl", config)
        require(batch.counts["rejected"] == (1 if name == "rejected" else 0),
                f"collection fixture rejection contract failed: {name}")
        print(f"collection/{name}.jsonl: {batch.counts['unique']} original observations, "
              f"{batch.counts['accepted']} parsed occurrences, {batch.counts['rejected']} rejected.")
    load_collection_config(ROOT / "examples/collection-expected.json")


def main() -> int:
    try:
        check_metadata()
        check_candidates()
        check_fixtures()
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Project check failed: {exc}", file=sys.stderr)
        return 1
    print("Development checks passed. Run the unittest suite separately; no VM or CI execution is implied.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
