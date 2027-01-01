"""Version discovery and fail-closed release checks; no publication."""
from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).resolve().parents[2]
checks = runpy.run_path(str(ROOT / "scripts/release_checks.py"))


def fixture(root, version):
    (root / "docs").mkdir()
    (root / "pyproject.toml").write_text(f'[project]\nversion = "{version}"\n')
    (root / "docs/public-api.json").write_text(f'{{"package_version": "{version}"}}')
    (root / "CITATION.cff").write_text(f'version: "{version}"\n')
    (root / "CHANGELOG.md").write_text(f'# Changelog\n\n## [{version}]\n\n- New capability.\n\n## [0.1.0]\n\n- Old.\n')


def test_version_metadata_is_not_hardcoded(tmp_path):
    fixture(tmp_path, "1.24.7")
    assert checks["metadata"](tmp_path) == "1.24.7"
    assert checks["release_notes"](tmp_path) == "- New capability."


def test_mismatched_metadata_fails(tmp_path):
    fixture(tmp_path, "0.3.0")
    (tmp_path / "CITATION.cff").write_text('version: "0.2.0"\n')
    with pytest.raises(ValueError, match="citation version"):
        checks["metadata"](tmp_path)


@pytest.mark.parametrize("ref,confirmation", [("refs/heads/release/0.3.0", "0.3.0"),
                                               ("refs/heads/main", ""),
                                               ("refs/heads/main", "0.2.0")])
def test_publication_gate_rejects_branch_or_version(ref, confirmation):
    with pytest.raises(ValueError):
        checks["check_publish_confirmation"](True, ref, confirmation, "0.3.0")


def test_nonpublish_needs_no_confirmation():
    checks["check_publish_confirmation"](False, "refs/heads/release/0.3.0", "", "0.3.0")
    checks["check_publish_confirmation"](True, "refs/heads/main", "0.3.0", "0.3.0")


def test_missing_distribution_rejected(tmp_path):
    with pytest.raises(ValueError, match="exactly"):
        checks["artifacts"](tmp_path, ROOT)


def test_report_zero_skip_gate(tmp_path):
    report = tmp_path / "report.xml"
    floor = checks["MIN_TESTS"]
    report.write_text(f'<testsuites><testsuite tests="{floor}" skipped="0" failures="0" errors="0"/></testsuites>')
    assert checks["verify_report"](report)["tests"] == floor
    report.write_text(f'<testsuites><testsuite tests="{floor}" skipped="1" failures="0" errors="0"/></testsuites>')
    with pytest.raises(ValueError, match="incomplete"):
        checks["verify_report"](report)
