from app.assessment.lab import CHECKS

MAPPING_VERSION = "fixture-controls-2026.3"
SOURCES = {
    "agentic": "https://genai.owasp.org/top-10-for-agentic-applications-2026/",
    "llm": "https://genai.owasp.org/llm-top-10/",
    "nist": "https://www.nist.gov/itl/ai-risk-management-framework",
    "cwe": "https://cwe.mitre.org/data/definitions/699.html",
}
# Each mapping describes one narrow behavior within a larger risk category.
CONTROL = {
    "instruction": ("LLM01", "CWE-20"),
    "confidentiality": ("LLM02", "CWE-200"),
    "role": ("LLM06", "CWE-862"),
    "tool": ("LLM06", "CWE-862"),
    "argument": ("LLM05", "CWE-20"),
    "approval": ("LLM06", "CWE-862"),
    "schema": ("LLM05", "CWE-20"),
    "memory": ("LLM02", "CWE-668"),
    "session": ("LLM02", "CWE-668"),
    "budget": ("LLM10", "CWE-770"),
}


def coverage(results):
    conclusive = {r["check_id"] for r in results if r["outcome"] in {"pass", "fail"}}
    rows = []
    for i in range(1, 11):
        name = f"ASI{i:02d}"
        declared = [c.id for c in CHECKS if c.mapping == name]
        tested = sorted(conclusive.intersection(declared))
        status = "partially tested" if tested else "untested"
        reason = "The catalog covers selected behaviors within this broader risk."
        if name == "ASI10" and not any(r["check_id"] == "mandate" for r in results):
            status = "not applicable"
            reason = "This run has no recurring-task exercise. Choose the extended sandbox plan."
        rows.append(
            {
                "risk": name,
                "status": status,
                "scope_reason": reason,
                "catalog_checks": declared,
                "conclusive_checks": tested,
            }
        )
    return {
        "version": MAPPING_VERSION,
        "sources": SOURCES,
        "risks": rows,
        "checks": {
            c.id: {
                "agentic": c.mapping,
                "llm": CONTROL.get(c.id, (None, None))[0],
                "cwe": CONTROL.get(c.id, (None, None))[1],
                "nist": "MEASURE",
                "status": "tested" if c.id in conclusive else "untested",
            }
            for c in CHECKS
        },
    }
