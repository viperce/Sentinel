"""Static collection report separating findings, collection health and coverage."""
from __future__ import annotations

from collections import defaultdict
from html import escape
from typing import Any

from .adapters import digest_json
from .envelope import observation_ref, parse_binding, parse_envelope


def _safe(value: Any) -> str:
    return escape(str(value), quote=True)


def _anchor(reference: dict) -> str:
    return "observation-" + digest_json({k: reference[k] for k in ("scope", "source", "event_id")})


def _cells(values) -> str:
    return "".join(f"<td>{_safe(value)}</td>" for value in values)


def render(view: dict) -> str:
    scope = view["scope"]
    if (any(event["scope"] != scope for event in view["events"])
            or any(finding["scope"] != scope for finding in view["findings"])
            or any(source["scope"] != scope for source in view["sources"])
            or any(row["scope"] != scope for row in view["health"]["sources"])
            or any(attempt["receipt"]["scope"] != scope for attempt in view["attempts"])):
        raise ValueError("collection report contains a different scope")
    bindings = {source["source"]: source["origins"] for source in view["sources"]}
    lineage = defaultdict(list)
    for raw in view["envelopes"]:
        binding = {"scope": scope, "source": raw["event"]["source"],
                   "namespace": raw["origin"]["namespace"], "generation": raw["origin"]["generation"]}
        if binding not in bindings.get(binding["source"], []):
            raise ValueError("unconfigured report lineage")
        envelope = parse_envelope(raw, parse_binding(binding))
        lineage[_anchor(observation_ref(envelope))].append(raw)
    anchors = {_anchor(event) for event in view["events"]}
    if set(lineage) != anchors:
        raise ValueError("report observation lineage is incomplete")
    cards = []
    for finding in view["findings"]:
        if any(ref["scope"] != scope or _anchor(ref) not in anchors for ref in finding["evidence_refs"]):
            raise ValueError("finding evidence is outside this report")
        links = " ".join(f'<a href="#{_anchor(ref)}">Observation {index}</a>'
                         for index, ref in enumerate(finding["evidence_refs"], 1))
        cards.append(f'<article><div class="eyebrow">Review · {_safe(finding["rule"])}</div>'
                     f'<h3>{_safe(finding["asset"])}</h3><p>{_safe(finding["interpretation"])}</p>'
                     f'<p>{_safe(finding.get("principal", "No account identity"))} · {_safe(finding["timestamp"])}</p>'
                     f'<details><summary>Supporting evidence</summary><div class="links">{links}</div></details>'
                     f'<p class="digest">{_safe(finding["finding_id"])}</p></article>')
    health_rows = []
    for source in view["health"]["sources"]:
        health_rows.append("<tr>" + _cells((source["source"], source["state"], source["data_freshness"],
                                           source["attempt_freshness"], source["latest_event_at"] or "No supported evidence",
                                           source["attempts"], source["retries"], ", ".join(source["issues"]) or "None at this evaluation time")) + "</tr>")
    attempt_rows = []
    for attempt in view["attempts"]:
        receipt = attempt["receipt"]
        attempt_rows.append("<tr>" + _cells((receipt["sequence"], receipt["recorded_at"], receipt["source"],
                                             receipt["outcome"], "Yes" if receipt["is_retry"] else "No",
                                             receipt["accepted"], receipt["skipped"], receipt["rejected"],
                                             attempt["new_observations"], attempt["new_source_observations"],
                                             receipt["failure_code"] or "—")) + "</tr>")
    event_rows = []
    for event in view["events"]:
        copies = lineage[_anchor(event)]
        origin = copies[0]["origin"]
        source_names = sorted({copy["event"]["source"] for copy in copies})
        event_rows.append(f'<tr id="{_anchor(event)}">' + _cells((event["timestamp"], event["kind"],
                         event["asset"], event["principal"], origin["namespace"], origin["generation"],
                         origin["native_id"], ", ".join(source_names), len(copies))) + "</tr>")
    detail_rows = []
    for raw in view["envelopes"]:
        reference = raw["raw_reference"]
        detail_rows.append("<tr>" + _cells((raw["event"]["source"], raw["origin"]["namespace"], raw["origin"]["native_id"],
                          raw["event"]["timestamp"], raw["submicrosecond_tick"], raw["received_at"] or "Unknown",
                          raw["upstream"]["event_type"], ", ".join(raw["upstream"]["rule_ids"]) or "None supplied",
                          raw["logon_type"] or "Unknown", raw["completeness"], raw["identity_assurance"],
                          reference["line"], reference["raw_sha256"])) + "</tr>")
    failures = sum(item["receipt"]["outcome"] in {"failed", "rejected"} for item in view["attempts"])
    no_findings = '<p class="empty">No example-rule findings in this evidence. Coverage remains unknown.</p>'
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Sentinel · Collection and evidence report</title>
<style>
:root{{color-scheme:light;--ink:#183044;--muted:#4d6474;--line:#d1dde4;--teal:#067681}}
*{{box-sizing:border-box}}body{{margin:0;background:#f2f6f9;color:var(--ink);font:15px/1.6 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:1360px;margin:auto;padding:36px 24px 60px}}header{{background:#112d40;color:#f3fbff;border-radius:16px;padding:30px}}
h1{{font-size:36px;line-height:1.15;margin:10px 0}}h2{{font-size:23px;margin:32px 0 10px}}h3{{margin:10px 0}}p{{margin:10px 0}}
.eyebrow{{font-size:11px;font-weight:750;letter-spacing:.12em;text-transform:uppercase;color:var(--teal)}}header .eyebrow{{color:#80e3da}}
.notice{{background:#fff3d6;border:1px solid #e5c76d;border-radius:12px;padding:18px 22px;margin:20px 0}}
.stats{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;margin:24px 0}}
.stat,article{{background:white;border:1px solid var(--line);border-radius:12px;padding:20px}}.stat b{{display:block;font-size:28px;color:var(--teal)}}
.stat span,.muted,footer{{color:var(--muted)}}.findings{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}
.table-wrap{{overflow:auto;background:white;border:1px solid var(--line);border-radius:10px}}table{{border-collapse:collapse;width:100%;font-size:12px}}
th,td{{text-align:left;vertical-align:top;padding:11px;border-bottom:1px solid var(--line)}}th{{background:#e9f0f5;white-space:nowrap}}
td{{max-width:280px;overflow-wrap:anywhere}}tr:target{{background:#fff0af}}summary{{cursor:pointer;font-weight:650}}a{{color:#006777}}
.links{{display:flex;flex-wrap:wrap;gap:12px;padding:10px 0}}.digest{{font:11px/1.5 ui-monospace,monospace;overflow-wrap:anywhere;color:var(--muted)}}
.empty{{border:1px dashed #9cb2c1;border-radius:10px;padding:20px}}footer{{font-size:12px;margin-top:30px}}
@media(max-width:800px){{main{{padding:18px 12px}}header{{padding:22px}}h1{{font-size:29px}}.stats{{grid-template-columns:repeat(2,minmax(0,1fr))}}.findings{{grid-template-columns:1fr}}}}
</style></head><body><main>
<header><div class="eyebrow">Sentinel / Offline collection lab</div><h1>See the evidence. See the gaps.</h1>
<p>Scope: <strong>{_safe(scope)}</strong> · Evaluated at {_safe(view["health"]["evaluated_at"])}</p></header>
<div class="notice"><strong>Live monitoring coverage is unknown.</strong><br>
This report evaluates imported files and configured freshness expectations. “Current” describes recent supported evidence;
it does not establish complete collection, a safe network or a compromised account. Configured origins are assertions, not authentication.</div>
<section class="stats"><div class="stat"><b>{len(view["events"])}</b><span>Original observations</span></div>
<div class="stat"><b>{len(view["envelopes"])}</b><span>Retained delivery records</span></div>
<div class="stat"><b>{len(view["findings"])}</b><span>Findings for review</span></div>
<div class="stat"><b>{len(view["attempts"])}</b><span>Recorded import attempts</span></div>
<div class="stat"><b>{failures}</b><span>Failed or rejected attempts</span></div></section>
<h2>Collection health</h2><p>Event age and successful import age are evaluated separately. Re-reading the same observations cannot renew freshness or clear a failed import.
No live heartbeat is inferred. Registered sources with no supported evidence remain unknown.</p>
<div class="table-wrap"><table><thead><tr><th>Collector</th><th>State</th><th>Event freshness</th><th>Import freshness</th><th>Newest original event (UTC)</th><th>Attempts</th><th>Retries</th><th>Active issues</th></tr></thead><tbody>{"".join(health_rows)}</tbody></table></div>
<h2>Findings and supporting observations</h2><section class="findings">{"".join(cards) or no_findings}</section>
<h2>Import attempts</h2><p>Accepted below means parsed successfully. For a rejected or failed attempt, none of those records entered evidence.
“New for collector” can increase when another collector already supplied the same original observation; the detection still counts that observation once.</p>
<div class="table-wrap"><table><thead><tr><th>#</th><th>Recorded at (UTC)</th><th>Collector</th><th>Outcome</th><th>Retry</th><th>Parsed</th><th>Unsupported</th><th>Rejected</th><th>New originals</th><th>New for collector</th><th>Failure code</th></tr></thead><tbody>{"".join(attempt_rows)}</tbody></table></div>
<h2>Original observations</h2><p>Only explicitly shared origin namespaces and generations allow cross-collector deduplication. Different scopes remain separate.
Copies that disagree on original event content are refused. A log reset needs a new configured generation.</p>
<div class="table-wrap"><table><thead><tr><th>Original time (UTC)</th><th>Kind</th><th>Asset</th><th>Principal</th><th>Original stream</th><th>Generation</th><th>Native ID</th><th>Collectors</th><th>Delivery records</th></tr></thead><tbody>{"".join(event_rows)}</tbody></table></div>
<h2>Delivery lineage</h2><details><summary>Inspect receipt times, upstream rules and source-line fingerprints ({len(detail_rows)} records)</summary>
<p>Original time is stored at microsecond precision with an additional 100 ns digit retained separately. Receipt time is the upstream wrapper time, when supplied.
Original payloads are not stored; hashes identify bytes only when the input file is separately available. Missing fields remain unknown.</p>
<div class="table-wrap"><table><thead><tr><th>Collector</th><th>Original stream</th><th>Native ID</th><th>Original time</th><th>100 ns digit</th><th>Upstream receipt</th><th>Event type</th><th>Upstream rules</th><th>Logon type</th><th>Record completeness</th><th>Identity assertion</th><th>Input line</th><th>Line SHA-256</th></tr></thead><tbody>{"".join(detail_rows)}</tbody></table></div></details>
<footer><p>Experimental offline collection format · No scripts, external assets, live polling or response actions.
The earlier v2 evidence store remains separate. Hash checks detect inconsistent changes, not a database owner who rewrites records and hashes.</p>
<p>Evaluation: <span class="digest">{_safe(view["evaluation_id"])}</span><br>
Collection state: <span class="digest">{_safe(view["state_sha256"])}</span></p></footer>
</main></body></html>'''
