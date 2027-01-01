"""Contract checks for the public API discovery index and offline examples."""
import importlib
import inspect
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
INDEX = json.loads((ROOT / "docs/public-api.json").read_text(encoding="utf-8"))


def test_generated_index_is_current():
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/generate_public_api.py"), "--check"],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


@pytest.mark.parametrize("entry", INDEX["modules"], ids=lambda entry: entry["module"])
def test_index_has_complete_ordered_exports_and_metadata(entry):
    module = importlib.import_module(entry["module"])
    assert entry["exports"] == list(module.__all__)
    assert list(entry["symbols"]) == entry["exports"]
    assert len(entry["exports"]) == len(set(entry["exports"]))
    assert (ROOT / "docs" / entry["source"]).is_file()
    for name, record in entry["symbols"].items():
        assert record["summary"] and record["constraints"] and record["category"]
        assert (ROOT / "docs" / record["implementation"]).is_file()
        assert record["examples"]
        assert all((ROOT / "docs" / path).is_file() for path in record["examples"])
        if record["signature"] is not None:
            actual = inspect.signature(getattr(module, name))
            assert [p["name"] for p in record["parameters"]] == list(actual.parameters)
        else:
            assert record["kind"] in {"type_alias", "enum", "exception"}
            assert record["parameters"] is None


def test_index_does_not_invent_missing_annotations():
    symbols = INDEX["modules"][1]["symbols"]
    assert symbols["ArrayLike"]["kind"] == "type_alias"
    assert symbols["NetworkNumericalError"]["signature"] is None
    assert symbols["ArrivalKind"]["enum_values"]["ADMITTED_SCHEDULE"] == "ADMITTED_SCHEDULE"
    params = symbols["simulate_reflected_network"]["parameters"]
    assert params[0]["name"] == "time" and params[0]["annotation"] is None


@pytest.mark.parametrize("name", ["public_api_quickstart.py", "queue_evaluation.py", "queue_forecast.py"])
def test_offline_examples(name, tmp_path):
    proc = subprocess.run([sys.executable, str(ROOT / "examples" / name)],
                          cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
