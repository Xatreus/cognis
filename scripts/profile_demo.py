"""Measure local fixture operations in a fresh SQLite store without provider traffic."""

import json
import os
import platform
import sqlite3
import tempfile
import time
from pathlib import Path
from statistics import median
from unittest.mock import patch

from app.assessment import jobs, queries
from app.assessment.reports import render
from app.storage.evaluations import initialize_store


def main():
    with (
        tempfile.TemporaryDirectory() as directory,
        patch.dict(
            os.environ,
            {
                "COGNIS_DATABASE_PATH": str(Path(directory) / "perf.db"),
                "COGNIS_DATABASE_URL": "",
                "COGNIS_MODE": "demo",
                "COGNIS_TENANT_CONCURRENCY": "1",
                "COGNIS_JOB_DEADLINE_SECONDS": "60",
            },
        ),
    ):
        initialize_store()
        durations = []
        for i in range(10):
            start = time.perf_counter()
            job = jobs.create("fixture", "improved" if i % 2 else "baseline")["id"]
            jobs.transition("fixture", job, "approve")
            task = jobs.claim()
            while jobs.advance(*task):
                pass
            durations.append((time.perf_counter() - start) * 1000)
            if jobs.detail("fixture", job)["state"] != "completed":
                raise RuntimeError("Incomplete measurement")
            if not i:
                baseline = job

        def measure(fn):
            samples = []
            for _ in range(10):
                start = time.perf_counter()
                fn()
                samples.append((time.perf_counter() - start) * 1000)
            return round(median(samples), 2)

        def report():
            return render(jobs.export_data("fixture", baseline), "html")[0]

        print(
            json.dumps(
                {
                    "host": platform.system(),
                    "python": platform.python_version(),
                    "sqlite": sqlite3.sqlite_version,
                    "samples": 10,
                    "median_ms": {
                        "one_full_job": round(median(durations), 2),
                        "metrics": measure(lambda: queries.metrics("fixture")),
                        "findings_page": measure(lambda: queries.findings("fixture", 15, 0)),
                        "html": measure(report),
                    },
                    "html_bytes": len(report().encode()),
                }
            )
        )


if __name__ == "__main__":
    main()
