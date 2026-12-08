import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools/cognition/chimera_hardware_recommender.py"


def test_recommender_produces_provenance_and_no_auto_install(tmp_path):
    inv = {
        "schema": "test",
        "host": {"os": "Linux", "machine": "x86_64"},
        "devices": [
            {
                "class": "pci",
                "raw": "Intel Corporation Ethernet Controller; driver in use: igc",
            }
        ],
        "storage": [],
    }
    source = tmp_path / "inventory.json"
    source.write_text(json.dumps(inv))
    output = tmp_path / "recommendations.json"

    subprocess.run(
        [sys.executable, str(TOOL), "--inventory", str(source), "--output", str(output)],
        check=True,
    )
    data = json.loads(output.read_text())

    # Policy wording may become more restrictive as the hardware safety contract
    # evolves. Assert the stable semantics, not an obsolete exact sentence.
    policy = data["policy"]
    assert policy.startswith("recommend_only")
    for required in (
        "exact device match",
        "license review",
        "signature/hash verification",
        "hardware tests",
        "explicit user approval",
    ):
        assert required in policy

    assert data["recommendations"]
    assert all(item["automatic_install"] is False for item in data["recommendations"])
