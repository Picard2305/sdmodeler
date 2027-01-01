import json
from pathlib import Path
import subprocess
import sys

import sdmodeler.queueing as queueing


def test_public_api_index():
    root=Path(__file__).resolve().parents[2]
    index=json.loads((root/"docs/public-api.json").read_text())
    exported=next(v["exports"] for v in index["modules"] if v["module"]=="sdmodeler.queueing")
    assert set(exported)==set(queueing.__all__)


def test_example(tmp_path):
    root=Path(__file__).resolve().parents[2]
    p=subprocess.run([sys.executable,str(root/"examples/queue_network.py")],cwd=tmp_path,capture_output=True,text=True)
    assert p.returncode==0,p.stderr
    assert p.stdout.strip()=="[[0.0, 0.0], [5.0, 5.0], [10.0, 10.0]]"
