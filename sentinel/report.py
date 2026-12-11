"""Self-contained, escaped HTML report. No scripts, external assets or services."""
from __future__ import annotations

from collections import Counter
from html import escape
import os
from pathlib import Path
from typing import Any

from .adapters import canonical_json, digest_json


def _safe(value: Any) -> str:
    return escape(str(value), quote=True)


def _anchor(reference: dict) -> str:
    return "event-" + digest_json({k: reference[k] for k in ("scope", "source", "event_id")})


def render(snapshot: dict) -> str:
    scope = snapshot["scope"]
    events = snapshot["events"]
    findings = snapshot["findings"]
    imports = snapshot["imports"]
    if any(event["scope"] != scope for event in events) or any(finding["scope"] != scope for finding in findings):
        raise ValueError("report contains a different scope")
    counts = Counter()
    for batch in imports:
        counts.update(batch["counts"])
    cards = []
    for finding in findings:
        links = " ".join(
            f'<a href="#{_anchor(ref)}">{_safe(ref["source"])} / {_safe(ref["event_id"])}</a>'
            for ref in finding["evidence_refs"])
        cards.append(f'''<article class="finding">
<div class="label">REVIEW · {_safe(finding["rule"])} · RULE {_safe(finding["rule_version"])}</div>
<h3>{_safe(finding["asset"])}</h3>
<p>{_safe(finding["interpretation"])}</p>
<p class="meta">{_safe(finding.get("principal", "No account identity attached"))} · {_safe(finding["timestamp"])}</p>
<details><summary>Evidence ({len(finding["evidence_refs"])})</summary><div class="evidence-links">{links}</div></details>
<p class="fingerprint">{_safe(finding["finding_id"])}</p></article>''')
    rows = []
    for event in events:
        rows.append(f'<tr id="{_anchor(event)}">' + "".join(
            f'<td>{_safe(event[key])}</td>' for key in ("timestamp", "kind", "asset", "principal", "source", "event_id")) + "</tr>")
    import_rows = []
    for batch in imports:
        counter = batch["counts"]
        import_rows.append("<tr>" + "".join(f"<td>{_safe(value)}</td>" for value in (
            batch["adapter"], batch["source"], counter["records"], counter["accepted"],
            counter["unique"], counter["duplicates"], counter["skipped"], counter["rejected"],
            counter["timestamp_precision_reductions"])) + "</tr>")
    no_findings = '<p class="empty">No example-rule findings in these imported records. Live monitoring coverage is unknown.</p>'
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Sentinel · Offline evidence report</title>
<style>
:root{{color-scheme:light;--ink:#163047;--muted:#546879;--line:#d6e2e8;--teal:#087e8b;--paper:#f3f7fa}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:15px/1.6 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:1280px;margin:auto;padding:42px 28px 70px}}header{{padding:32px;border-radius:18px;background:#112b3d;color:#f5fbff}}
.label{{font-size:11px;letter-spacing:.13em;font-weight:750;color:#197b86}}header .label{{color:#77e0da}}
h1{{font-size:38px;line-height:1.1;margin:12px 0}}h2{{font-size:22px;margin:36px 0 14px}}h3{{margin:10px 0;font-size:19px}}
.scope{{color:#d3e6ef}}.notice{{margin:20px 0;padding:18px 22px;background:#fff5da;border:1px solid #e7cc79;border-radius:12px}}
.stats{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin:24px 0}}
.stat,.finding{{background:white;border:1px solid var(--line);border-radius:12px;padding:22px}}.stat b{{display:block;font-size:30px;color:var(--teal)}}
.stat span,.meta{{color:var(--muted)}}.findings{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}
.fingerprint{{font:11px/1.5 ui-monospace,monospace;color:var(--muted);overflow-wrap:anywhere}}summary{{cursor:pointer;font-weight:650}}
.evidence-links{{display:flex;flex-direction:column;padding:10px 0;gap:7px;overflow-wrap:anywhere}}a{{color:#00697b}}
.table-wrap{{overflow:auto;background:white;border:1px solid var(--line);border-radius:12px}}table{{width:100%;border-collapse:collapse;font-size:12px}}
th,td{{text-align:left;vertical-align:top;padding:12px;border-bottom:1px solid var(--line)}}th{{background:#eaf1f5;white-space:nowrap}}
td{{overflow-wrap:anywhere;max-width:300px}}tr:target{{background:#fff1bb}}footer{{margin-top:30px;font-size:12px;color:var(--muted)}}
.empty{{padding:24px;border:1px dashed #9ab2c3;border-radius:12px}}@media(max-width:760px){{main{{padding:20px 14px}}.stats{{grid-template-columns:repeat(2,1fr)}}.findings{{grid-template-columns:1fr}}h1{{font-size:30px}}}}
</style></head><body><main>
<header><div class="label">SENTINEL / DEVELOPMENT LAB</div><h1>Evidence before action.</h1>
<p class="scope">Scope: <strong>{_safe(scope)}</strong> · Local file analysis · Experimental rules</p></header>
<div class="notice"><strong>Offline demonstration — live coverage is unknown.</strong><br>
This report describes imported files. It does not establish that a network is safe, that collection is complete, or that an account is compromised.
Rejected imports are refused before storage; inspect the import command output for failed attempts.</div>
<section class="stats"><div class="stat"><b>{len(events)}</b><span>Unique retained events</span></div>
<div class="stat"><b>{len(findings)}</b><span>Findings for review</span></div>
<div class="stat"><b>{counts["skipped"]}</b><span>Explicitly unsupported records</span></div>
<div class="stat"><b>{len(imports)}</b><span>Committed input batches</span></div></section>
<h2>Findings and supporting evidence</h2><section class="findings">{"".join(cards) or no_findings}</section>
<h2>Import accounting</h2><p>Counts are per committed batch. Reimported overlapping files may contain the same events; the retained event count above is deduplicated.
Unsupported records are outside this adapter's narrow coverage. Timestamp precision reductions are recorded explicitly.</p>
<div class="table-wrap"><table><thead><tr><th>Adapter</th><th>Source</th><th>Records</th><th>Accepted</th><th>Unique in batch</th><th>Duplicates</th><th>Skipped</th><th>Rejected</th><th>Precision reductions</th></tr></thead>
<tbody>{"".join(import_rows)}</tbody></table></div>
<h2>Normalized evidence</h2><p>Evidence links lead to the exact source and event identifier. A SHA-256 fingerprint of each original input line is retained in the local database and JSON export; raw source payloads are not copied into this report.</p>
<div class="table-wrap"><table><thead><tr><th>Time (UTC)</th><th>Kind</th><th>Asset</th><th>Principal</th><th>Source</th><th>Event ID</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<footer>Experimental Sentinel · No scripts, external assets or live actions. Scope separates correlation namespaces; it is not multi-user access control.
<p>Evaluation: <span class="fingerprint">{_safe(snapshot["evaluation_id"])}</span></p></footer>
</main></body></html>'''


def write_new(path: Path, text: str) -> None:
    """Write an explicitly selected new local artifact, refusing overwrites."""
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())
