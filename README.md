# Sentinel — development foundation (working repository: Priory-Sentinel)

Status: 0.0.2-dev, offline prototype only. No production deployment is authorised or implemented.

Goal: build a general-purpose, locally hosted, affordable, reproducible security and network monitoring platform with independently replaceable upstream components. This is an original integration project, not a copy of SIEMonster's proprietary software.

## Quick offline check

Requires Python 3.11+; no external dependencies, credentials, network access or administrator rights.

```sh
python3 -m unittest discover -s tests -v
python3 -m sentinel.replay fixtures/synthetic-events.jsonl
```

The replay accepts a small synthetic normalized event format and emits JSON findings. It neither reads live services nor changes systems. This is a proof of the evidence-correlation contract, not a security detection product. Actual Wazuh and other adapters are not implemented.

The v2 experimental event format requires a scope field and identifies evidence by scope, source instance and event ID. This is not OCSF-compliant yet and is not a tenant access-control implementation. Version 1 fixtures require migration.

## Start here

- [Architecture decisions](docs/ARCHITECTURE.md)
- [Comparative research](docs/RESEARCH-2026-12-11.md)
- [Benchmark and release gates](docs/BENCHMARKS.md)
- [Project charter](docs/CHARTER.md)
- [Component evaluation register](docs/COMPONENTS.md)
- [Development roadmap and acceptance gates](docs/ROADMAP.md)
- [Security boundaries](docs/SECURITY.md)
- [Test record](docs/TEST-RESULTS.md)

Do not put credentials, real customer logs, personal information, network configurations or private keys in the repository, including private repositories. Treat the prototype as non-production. All upstream licences remain applicable; no upstream code is bundled. Choose a licence for the original integration code only after owner review.
