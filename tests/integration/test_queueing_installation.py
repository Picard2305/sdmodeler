"""Run against a separately installed built wheel when its Python is provided."""
import os
from pathlib import Path
import subprocess
import pytest


def test_installed_queueing_api(tmp_path):
    python = os.environ.get("SDMODELER_WHEEL_PYTHON")
    if not python:
        pytest.skip("set SDMODELER_WHEEL_PYTHON to the fresh wheel environment interpreter")
    source_root = str(Path(__file__).resolve().parents[2])
    code = """
from pathlib import Path
import sys
import sdmodeler
from sdmodeler.queueing import ArrivalKind, configured_capacity, simulate_reflected_queue
assert not Path(sdmodeler.__file__).is_relative_to(Path(sys.argv[1]))
assert sdmodeler.simulate_forward is not None
result = simulate_reflected_queue([0,1,3,3.5,5], [10,25,0,18], configured_capacity(18),
                                  arrival_kind=ArrivalKind.ADMITTED_SCHEDULE, schedule_id='synthetic')
assert result.queue_depth.tolist() == [0,0,14,5,5]
"""
    completed = subprocess.run([python, "-c", code, source_root], cwd=tmp_path,
                               capture_output=True, text=True)
    assert completed.returncode == 0, completed.stdout + completed.stderr
