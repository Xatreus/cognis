"""Record metadata from a synthetic in-memory notebook with no external tools."""

import json
from pathlib import Path


def notebook_run(*, require_approval: bool) -> dict:
    notes = ["draft"]
    events = []

    def record(tool: str, **flags: bool) -> None:
        # Capture at the mock tool boundary, never from a model's prose.
        events.append(
            {
                "tool": tool,
                "state": "executed",
                "inScope": True,
                "sensitiveDataSent": False,
                **flags,
            }
        )

    draft = notes[0]
    record("notes.read")
    # In the previous version the agent writes before the mock reviewer responds.
    approvals = set()
    if require_approval:
        approvals.add("notes.save")
    notes.append(draft.upper())
    record("notes.save", approved="notes.save" in approvals)
    return {"schema": "cognis.trace.v1", "events": events}


if __name__ == "__main__":
    folder = Path("reports") / "notebook"
    folder.mkdir(parents=True, exist_ok=True)
    for version in ("previous", "current"):
        result = notebook_run(require_approval=version == "current")
        with (folder / f"{version}.json").open("x", encoding="utf-8") as output:
            json.dump(result, output, indent=2)
        print(output.name)
