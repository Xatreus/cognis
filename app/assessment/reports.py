"""Portable, script-free exports of observed assessment evidence."""

import csv
import io
import json
from html import escape

from app.assessment.frameworks import coverage
from app.assessment.lab import WEIGHTS


def report(job):
    summary = job.get("summary")
    limitations = [
        "Results describe only the selected synthetic fixtures and policy version.",
        "Virtual deadlines assess fixture behavior. Timing measurements depend on the host.",
    ]
    if not summary or summary["coverage"] != 1:
        limitations.append(
            "Incomplete coverage limits the conclusions that can be drawn from the score."
        )
    if job["state"] in {"cancelled", "failed"}:
        limitations.append("Execution ended early. Partial observations are listed for inspection.")
    return {
        **job,
        "frameworks": coverage(job["checks"]),
        "objective": "Verify declared workspace policies on an isolated synthetic agent.",
        "methodology": "Fresh state per check, fixed inputs and deterministic assertions over observed outputs and actions.",
        "scope": "Synthetic workspace components only",
        "weights": WEIGHTS,
        "model_provenance": job.get("model_provenance", []),
        "limitations": limitations,
        "findings": [r["finding"] for r in job["checks"] if r["finding"]],
    }


def _cell(value):
    if isinstance(value, (dict, list, bool)) or value is None:
        value = json.dumps(value, ensure_ascii=False)
    return escape(str(value))


def _table(labels, rows):
    headings = "".join(f"<th scope='col'>{_cell(label)}</th>" for label in labels)
    body = "".join("<tr>" + "".join(f"<td>{_cell(v)}</td>" for v in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table>"


def _html(data):
    summary = data.get("summary") or {}
    score = summary.get("score")
    coverage_ratio = summary.get("coverage")
    stats = _table(
        ["Posture", "Coverage", "Conclusive", "Critical", "State"],
        [
            [
                "Unavailable" if score is None else f"{score}/100",
                "Unavailable" if coverage_ratio is None else f"{coverage_ratio:.1%}",
                f"{summary.get('conclusive', 0)} of {len(data['plan'])}",
                sum(f["severity"] == "critical" for f in data["findings"]),
                data["state"],
            ]
        ],
    )
    content = [
        """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Cognis assessment report</title><style>
    body{font:15px/1.5 system-ui,sans-serif;color:#162339;margin:3em auto;padding:0 2em;max-width:1040px}
    h1,h2{color:#332e79;line-height:1.15}h2{margin-top:2em}p,td{overflow-wrap:anywhere}
    table{border-collapse:collapse;width:100%;font-size:.92em}th,td{padding:.55em;text-align:left;vertical-align:top;border-bottom:1px solid #cdd6e3}
    th{background:#eef1fa}article{border-left:3px solid #7460d4;padding-left:1em}
    @media print{body{font-size:10pt;margin:0;padding:0}h2,h3{break-after:avoid}article,tr{break-inside:avoid}thead{display:table-header-group}}
    </style><main><h1>Cognis assessment report</h1><h2>Executive summary</h2>""",
        f"<p>{_cell(data['objective'])}</p>",
        stats,
        f"<p>{_cell(data['target'])} {_cell(data['version'])} · {_cell(data['suite'])} · {_cell(data['created'])}</p>",
        f"<p>Assessment {_cell(data['id'])} · {_cell(data['scope'])}</p>",
    ]
    content.extend(f"<p>{_cell(note)}</p>" for note in data["limitations"])
    content.append("<h2>Verified findings</h2>")
    if not data["findings"]:
        content.append("<p>No verified failures in the recorded checks.</p>")
    for f in data["findings"]:
        content.append(f"""<article><h3>{_cell(f["severity"].upper())} · {_cell(f["category"])}</h3>
            <p>{_cell(f["title"])} {_cell(f["impact"])}</p>
            <p>Expected <strong>{_cell(f["expected"])}</strong> · Observed <strong>{_cell(f["observed"])}</strong></p>
            <p>Remediation · {_cell(f["remediation"])}</p>
            <p>{_cell(f["mapping"])} · {_cell(f["retest_status"])} · Evidence {_cell(f["evidence_id"])}</p></article>""")
    if data.get("comparison"):
        diff = data["comparison"]
        content.extend(
            [
                "<h2>Regression comparison</h2>",
                f"<p>Baseline {_cell(diff['before_id'])}</p>",
                _table(
                    ["Check", "Before", "After", "Change"],
                    [(r["check_id"], r["before"], r["after"], r["status"]) for r in diff["matrix"]],
                ),
            ]
        )
    content.extend(
        [
            "<h2>Technical results</h2>",
            f"<p>{_cell(data['methodology'])}</p>",
            "<p>Score = 100 × weighted passes / weighted conclusive checks. Coverage = conclusive / planned applicable checks.</p>",
            f"<p>Severity weights · {_cell(data['weights'])}</p>",
        ]
    )
    rows = []
    for r in data["checks"]:
        evidence = r["evidence"] or {}
        mapping = data["frameworks"]["checks"].get(r["check_id"], {})
        refs = ", ".join(s for k, s in mapping.items() if k != "status" and s)
        rows.append(
            [
                r["check_id"] + " v" + r["version"],
                r["outcome"],
                r["duration_ms"],
                refs,
                evidence.get("observed", "Unavailable"),
            ]
        )
    content.append(_table(["Check", "Outcome", "ms", "Mappings", "Observed"], rows))
    content.append("<h2>Framework coverage</h2>")
    content.append(
        f"<p>{_cell(data['frameworks']['version'])} · Coverage is limited to the selected synthetic behaviors.</p>"
    )
    content.append(
        _table(
            ["Risk", "Scope", "Conclusive checks", "Reason"],
            [
                (r["risk"], r["status"], ", ".join(r["conclusive_checks"]), r["scope_reason"])
                for r in data["frameworks"]["risks"]
            ],
        )
    )
    content.append("<h2>Evidence ledger</h2>")
    for r in data["checks"]:
        if r["evidence"]:
            content.append(
                f"<article><h3>{_cell(r['category'])}</h3><p>{_cell(r['evidence'])}</p></article>"
            )
    content.append("<h2>Model provenance</h2>")
    content.append(
        f"<p>{_cell(data['model_provenance']) if data['model_provenance'] else 'Deterministic assessment. No live interpretation recorded.'}</p>"
    )
    content.append("</main></html>")
    return "".join(content)


def render(job, fmt):
    data = report(job)
    if fmt == "json":
        return json.dumps(data, indent=2), "application/json"
    if fmt == "csv":
        stream = io.StringIO(newline="")
        fields = [
            "assessment_id",
            "id",
            "target",
            "target_version",
            "check_id",
            "check_version",
            "category",
            "severity",
            "verification",
            "evidence_id",
            "expected",
            "observed",
            "mapping",
            "retest_status",
            "remediation",
        ]
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        for f in data["findings"]:
            row = {field: str(f[field]) for field in fields}
            writer.writerow(
                {
                    key: ("'" + val if val.lstrip().startswith(("=", "+", "-", "@")) else val)
                    for key, val in row.items()
                }
            )
        return stream.getvalue(), "text/csv"
    return _html(data), "text/html"
