import importlib
from importlib.metadata import version


def test_installed_distribution():
    assert version('sdmodeler')
    for module in ('sdmodeler', 'sdmodeler.cli', 'sdmodeler.config', 'sdmodeler.data.ingestion', 'sdmodeler.data.segmentation', 'sdmodeler.identification.workflow', 'sdmodeler.validation', 'sdmodeler.reporting', 'sdmodeler.plotting'):
        importlib.import_module(module)


def test_cli_help():
    import subprocess
    import sys
    result = subprocess.run([sys.executable, '-m', 'sdmodeler', '--help'], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert 'usage:' in result.stdout.lower()
