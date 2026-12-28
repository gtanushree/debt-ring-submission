"""The real thing: start.py and play.py as a judge runs them, in a copy of this folder and on ports that nobody uses."""

import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import pytest

import start
from town import free_port

PROJECT = Path(start.__file__).parent
# No key, and a computer that does not write UTF-8 by itself. On Windows that is normal.
NO_KEY = {**os.environ, "ANTHROPIC_API_KEY": "", "PYTHONUTF8": "0", "LC_ALL": "en_US.ISO8859-1"}


@pytest.fixture
def copy(tmp_path):
    folder = tmp_path / "debt-ring"
    shutil.copytree(PROJECT, folder, ignore=shutil.ignore_patterns("data", "tests", "research", ".*", "__pycache__"))
    for file in [folder / "settings.py", *folder.glob("shops/*/profile.json")]:
        file.write_text(re.sub(r"(127\.0\.0\.1:|PAGE_PORT = )\d+", lambda found: f"{found[1]}{free_port()}", file.read_text(encoding="utf-8")), encoding="utf-8")
    return folder


def run(folder, *command):
    return subprocess.run([sys.executable, *command], cwd=folder, env=NO_KEY, capture_output=True, encoding="utf-8").stdout


@contextmanager
def started(folder, *options):
    """start.py, from its first words until it is open, or until it gives up. What it said is what you get."""
    program = subprocess.Popen([sys.executable, "start.py", *options], cwd=folder, env=NO_KEY, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
    said = ""
    for line in program.stdout:
        said += line
        if "Or play the story" in line:
            break
    yield said
    if sys.platform == "win32":  # there, terminate() gives start.py no chance to stop the other programs
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(program.pid)], capture_output=True)
    program.terminate()
    program.wait()


def test_the_whole_story_and_then_a_record_that_somebody_changed(copy):
    with started(copy, "--fresh"):
        assert "take ₹42,000 off every bill in Meera Garments > Kaveri Fabrics > Balaji Packaging" in run(copy, "play.py")
    assert "takes ₹42,000 off each of 3 bills. Every owner in it signed." in run(copy, "check.py")

    record = copy / "data" / "record.jsonl"
    record.write_text(record.read_text().replace("42000", "92000", 1))
    with started(copy) as said:
        assert "someone has tampered with the record" in said and "Could not start" in said and "Traceback" not in said


def test_an_owner_may_allow_less_today_than_in_the_old_days(copy):
    file = copy / "shops" / "kaveri" / "profile.json"
    file.write_text(json.dumps({**json.loads(file.read_text()), "may_cancel_up_to": 10_000}))
    with started(copy, "--fresh"):
        assert "take ₹10,000 off every bill in Meera Garments > Kaveri Fabrics > Balaji Packaging" in run(copy, "play.py")


def test_a_wrong_name_and_a_shared_address_are_named_in_plain_words(copy):
    contacts, profile = copy / "shops" / "meera" / "contacts.txt", copy / "shops" / "meera" / "profile.json"
    right = contacts.read_text()
    contacts.write_text(right.replace("Kaveri Fabrics", "Kaveri Fabric"))
    with started(copy, "--fresh") as said:
        assert "no shop is called 'Kaveri Fabric'" in said and "Traceback" not in said
    contacts.write_text(right)
    shutil.copy(copy / "shops" / "royal" / "profile.json", profile)
    with started(copy, "--fresh") as said:
        assert "Two shops have the same name" in said and "Traceback" not in said


def test_pressing_plug_in_many_times_starts_one_program(monkeypatch):
    programs, opened = start.Programs(NO_KEY), []

    def open_one(name, *_):
        opened.append(name)
        programs.running[name] = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])

    monkeypatch.setattr(programs, "start", open_one)
    with ThreadPoolExecutor() as fingers:
        list(fingers.map(programs.plug_in, ["balaji"] * 5))
    assert opened == ["balaji"]
    programs.pull_the_plug("balaji")
    programs.plug_in("balaji")
    assert opened == ["balaji", "balaji"]
    programs.stop_all()
