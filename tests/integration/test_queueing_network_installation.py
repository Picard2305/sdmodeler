"""Separate wheel environment smoke test, not an editable-source import."""
import os
from pathlib import Path
import subprocess

import pytest


def test_installed_network_api(tmp_path):
    python=os.environ.get("SDMODELER_WHEEL_PYTHON")
    if not python:
        pytest.skip("set SDMODELER_WHEEL_PYTHON to the fresh wheel environment interpreter")
    source=Path(__file__).resolve().parents[2]
    code="""
from pathlib import Path
import sys
from sdmodeler import queueing as q
assert not Path(q.__file__).is_relative_to(Path(sys.argv[1]))
r=q.simulate_reflected_network([0,1], [[4,0]], [10,10], [[0,1],[.5,0]], [0,0],
 arrival_kind=q.ArrivalKind.ADMITTED_SCHEDULE, schedule_id='synthetic')
assert r.interval_removal.tolist()==[[8,8]]
assert q.audit_network_conservation(r.time_seconds,r.external_arrival_rates,r.capacity_spec,
 r.routing_matrix,r.queue_depth,r.interval_removal,r.interval_unused,
 r.interval_routed_arrivals,r.interval_exits).passed
"""
    p=subprocess.run([python,"-c",code,str(source)],cwd=tmp_path,capture_output=True,text=True)
    assert p.returncode==0,p.stdout+p.stderr
