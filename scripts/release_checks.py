"""Nonpublishing release checks used locally and by GitHub Actions."""
from __future__ import annotations

import argparse
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import venv
from xml.etree import ElementTree
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MIN_TESTS = 118
NETWORK_MODULES = ("network.py", "routing.py", "_network_solver.py", "network_validation.py")
QUEUE_MODULES = ("reflected.py", "capacity.py", "validation.py") + NETWORK_MODULES


def require(condition, message):
    if not condition:
        raise ValueError(message)


def version_from(root=ROOT):
    version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    # This pipeline deliberately handles canonical numeric release versions;
    # prereleases/local versions need a separate deliberately designed policy.
    require(re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", version),
            "expected canonical MAJOR.MINOR.PATCH release version")
    return version


def release_notes(root=ROOT):
    version = version_from(root)
    changelog = (root / "CHANGELOG.md").read_text()
    match = re.search(r"(?m)^## \[" + re.escape(version) + r"\](?:[^\n]*)\n", changelog)
    require(match is not None, f"missing changelog entry for {version}")
    return re.split(r"(?m)^## \[", changelog[match.end():], maxsplit=1)[0].strip()


def metadata(root=ROOT):
    version = version_from(root)
    index = json.loads((root / "docs/public-api.json").read_text())
    require(index["package_version"] == version, "public API index version mismatch")
    citation = (root / "CITATION.cff").read_text()
    # CFF schema is also separately validated with cffconvert.
    require(re.search(r'^version:\s*["\']?' + re.escape(version) + r'["\']?\s*$', citation, re.M),
            "citation version mismatch")
    require(bool(release_notes(root)), "empty release notes")
    return version


def check_publish_confirmation(requested, ref, confirmation, version):
    if requested:
        require(ref == "refs/heads/main", "production publish requires main")
        require(confirmation == version, "explicit confirmation must match package version")


def check_distribution_metadata(data, version):
    message = BytesParser().parsebytes(data)
    require(message["Name"] == "sdmodeler", "distribution name mismatch")
    require(message["Version"] == version, "distribution version mismatch")


def artifacts(dist, root=ROOT):
    version = metadata(root)
    prefix = f"sdmodeler-{version}"
    wheel = dist / f"{prefix}-py3-none-any.whl"
    sdist = dist / f"{prefix}.tar.gz"
    require(dist.is_dir() and {p.name for p in dist.iterdir()} == {wheel.name, sdist.name},
            "expected exactly the version-matched wheel and sdist")
    with zipfile.ZipFile(wheel) as archive:
        for name in QUEUE_MODULES:
            require("sdmodeler/queueing/" + name in archive.namelist(), f"missing wheel module {name}")
        check_distribution_metadata(archive.read(f"{prefix}.dist-info/METADATA"), version)
    with tarfile.open(sdist) as archive:
        names = set(archive.getnames())
        required = ("CITATION.cff", "CHANGELOG.md", "LICENSE", "docs/public-api.json",
                    "docs/release.md", "docs/public-api-index.md", "docs/public-api-notes.json",
                    "scripts/generate_public_api.py", "examples/public_api_quickstart.py",
                    "examples/queue_evaluation.py", "examples/queue_network.py",
                    *("queueing/" + name for name in QUEUE_MODULES))
        for name in required:
            require(f"{prefix}/{name}" in names, f"missing sdist file {name}")
        info = archive.extractfile(f"{prefix}/PKG-INFO")
        require(info is not None, "missing source distribution metadata")
        check_distribution_metadata(info.read(), version)
    for path in (wheel, sdist):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)
    return wheel, sdist


def run(python, *args, cwd=ROOT, env=None):
    subprocess.run([str(python), *map(str, args)], cwd=cwd, env=env, check=True)


def smoke(python, workdir, version):
    code = """
from importlib.metadata import version
from pathlib import Path
import sys
from sdmodeler import queueing as q
assert version('sdmodeler') == sys.argv[1]
assert not Path(q.__file__).is_relative_to(Path(sys.argv[2]))
r=q.simulate_reflected_queue([0,1,3,3.5,5],[10,25,0,18],q.configured_capacity(18),
 arrival_kind=q.ArrivalKind.ADMITTED_SCHEDULE,schedule_id='release-smoke')
assert r.queue_depth.tolist()==[0,0,14,5,5]
r=q.simulate_reflected_network([0,1],[[4,0]],[10,10],[[0,1],[.5,0]],[0,0],
 arrival_kind=q.ArrivalKind.ADMITTED_SCHEDULE,schedule_id='release-network-smoke')
assert r.interval_removal.tolist()==[[8,8]]
assert q.audit_network_conservation(r.time_seconds,r.external_arrival_rates,r.capacity_spec,
 r.routing_matrix,r.queue_depth,r.interval_removal,r.interval_unused,
 r.interval_routed_arrivals,r.interval_exits).passed
"""
    run(python, "-c", code, version, ROOT, cwd=workdir)
    run(python, "-m", "sdmodeler", "--help", cwd=workdir)


def verify_report(report):
    root = ElementTree.parse(report).getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    totals = {k: sum(int(s.attrib[k]) for s in suites) for k in ("tests", "skipped", "failures", "errors")}
    require(totals["tests"] >= MIN_TESTS and not any(totals[k] for k in ("skipped", "failures", "errors")),
            f"incomplete test run: {totals}")
    print("Installed wheel verification:", totals)
    return totals


def verify(dist, installer):
    wheel, sdist = artifacts(dist)
    version = version_from()
    with tempfile.TemporaryDirectory(prefix="sdmodeler-release-") as tmp:
        base = Path(tmp)
        for kind, distribution in (("wheel", wheel), ("sdist", sdist)):
            env = base / kind
            python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            extras = ["pytest"] if kind == "wheel" else []
            if installer == "uv":
                subprocess.run(["uv", "venv", "--python", sys.executable, str(env)], check=True)
                subprocess.run(["uv", "pip", "install", "--python", str(python), str(distribution), *extras], check=True)
                subprocess.run(["uv", "pip", "check", "--python", str(python)], check=True)
                subprocess.run(["uv", "pip", "list", "--python", str(python), "--format", "freeze"], check=True)
            else:
                venv.EnvBuilder(with_pip=True).create(env)
                run(python, "-m", "pip", "install", distribution, *extras)
                run(python, "-m", "pip", "check")
                run(python, "-m", "pip", "list", "--format=freeze")
            smoke(python, base, version)
            if kind == "wheel":
                report = base / "results.xml"
                run(python, "-m", "pytest", "-q", "-rs", f"--junitxml={report}",
                    env={**os.environ, "SDMODELER_WHEEL_PYTHON": str(python)})
                verify_report(report)
            print(f"Fresh {kind} install and smoke checks passed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("metadata", "artifacts", "verify", "notes"))
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--installer", choices=("pip", "uv"), default="pip")
    args = parser.parse_args()
    if args.command == "metadata":
        version = metadata()
        check_publish_confirmation(os.getenv("PUBLISH_REQUESTED", "").lower() == "true",
                                   os.getenv("GITHUB_REF"), os.getenv("CONFIRM_VERSION"), version)
        print(version)
        if output := os.getenv("GITHUB_OUTPUT"):
            with open(output, "a") as stream:
                stream.write(f"version={version}\nartifact=sdmodeler-{version}-distributions\n")
    elif args.command == "artifacts":
        artifacts(args.dist.resolve())
    elif args.command == "verify":
        verify(args.dist.resolve(), args.installer)
    else:
        print(release_notes())


if __name__ == "__main__":
    main()
