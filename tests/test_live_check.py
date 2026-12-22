"""The live check must not write the postcode it searched."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "live_check.py"
spec = importlib.util.spec_from_file_location("live_check", SCRIPT)
live_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live_check)

LABEL = live_check.POSTCODE_LABEL
REPORT = '''Sent: {"postcode": "OX4 1AA"}
Got back: {"postcode": "ox41aa", "also": "OX4  1AA", "address": "12 Example Road, Oxford, OX4 1AA"}'''


@pytest.mark.parametrize("searched", ["OX4 1AA", "ox4 1aa", " OX41AA "])
def test_every_spelling_of_the_searched_postcode_becomes_the_label(searched):
    out = live_check.hide_postcode(REPORT, searched)
    assert out.count(LABEL) == 4
    assert "OX4" not in out.upper() and "1AA" not in out.upper()


def test_other_text_and_longer_codes_are_left_alone():
    text = 'Oxford City Council, OX4 1AAB, XOX4 1AA, OX4 1AB, dates 2018-11-19'
    assert live_check.hide_postcode(text, "OX4 1AA") == text


def test_the_script_has_no_postcode_of_its_own():
    assert not hasattr(live_check, "DEFAULT_POSTCODE")
    env = {k: v for k, v in os.environ.items() if k != "HMO_API_KEY"}
    run = subprocess.run([sys.executable, str(SCRIPT)], check=False, capture_output=True, text=True, env=env, timeout=30)
    assert run.returncode == 2 and "Give one postcode" in run.stdout
