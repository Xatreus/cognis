import json

from app.releasegate import main


def test_gate_exit_codes_and_report(tmp_path):
    path = tmp_path / "gate.json"
    assert (
        main(
            [
                "--target",
                "improved",
                "--baseline",
                "baseline",
                "--require",
                "approval",
                "--output",
                str(path),
            ]
        )
        == 0
    )
    data = json.loads(path.read_text())
    assert data["summary"]["score"] == 100
    assert data["frameworks"]["version"]
    assert main(["--target", "baseline", "--output", str(path)]) == 1
    assert main(["--target", "improved", "--output", str(tmp_path / "missing" / "gate.json")]) == 2
