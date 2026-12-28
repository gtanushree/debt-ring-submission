"""The independent checker must agree with our own rules, and must notice every change to the record."""

import os
import random
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

import check
from conftest import say_yes, state_of
from test_ring import STORY, approve_all


@pytest.fixture
def story(network):
    """A record with one finished deal, one refused deal and one that an owner stopped."""
    agents = network.owe(*STORY)
    done, refused, stopped = [agents["Meera"].find_ring() for _ in range(3)]
    approve_all(agents, done)
    agents["Kaveri"].owner.say_no(refused["id"])
    agents["Balaji"].owner.stop()
    return network, agents, done, refused, stopped


def test_the_checker_uses_none_of_our_code():
    imports = [line for line in Path(check.__file__).read_text(encoding="utf-8").splitlines() if line.startswith(("import", "from"))]
    assert imports == ["import hashlib", "import json", "import sys", "import time", "from pathlib import Path", "from nacl.signing import VerifyKey"]


def test_the_checker_and_our_rules_agree(story):
    network, agents, done, refused, stopped = story
    found, changed = check.check(network.record.lines)
    said = {deal["id"]: next(line for line in found if deal["id"] in line) for deal in (done, refused, stopped)}
    assert changed is None and "Every owner in it signed" in said[done["id"]] and state_of(done, agents["Meera"]) == "done"
    assert "the owner of Kaveri said no" in said[refused["id"]] and state_of(refused, agents["Meera"]) == "refused"
    assert "the owner of Balaji took back permission" in said[stopped["id"]] and state_of(stopped, agents["Meera"]) == "stopped"


def test_any_changed_line_is_named(story):
    lines, dice = story[0].record.lines, random.Random(1)
    for number in dice.sample(range(len(lines)), 6):
        copy = deepcopy(lines)
        copy[number]["time"] += 1
        found, changed = check.check(copy)
        assert changed == number + 1 and f"Line {number + 1} was changed" in found[0]


def run(*files):
    said = subprocess.run([sys.executable, check.__file__, *files], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
    return said.returncode, said.stdout + said.stderr


@pytest.mark.parametrize("before, after", [("42000", "92000"), ("42000", "042000"), ('"Balaji"', '"Balaj1"'), ('"previous"', '"previus"'), ('"hash"', '"hsah"')])
def test_it_runs_on_its_own(story, before, after):
    file = story[0].record.file
    wrong, said = run(file)
    assert not wrong and "Each one fits the line before it" in said
    file.write_text(file.read_text().replace(before, after, 1))
    wrong, said = run(file)
    assert wrong and "Trust nothing in this file" in said


def test_a_whole_new_record_is_noticed_by_the_shops_notes(story):
    """Whoever keeps the record can leave out the last deals and give every line its right fingerprint. The shops still know better."""
    network, agents, *_ = story
    notes = [agent.last_line for agent in agents.values()]
    for agent in agents.values():
        agent.story()
    wrong, said = run(network.record.file, *notes)
    assert not wrong and "All 3 are in here" in said

    shorter = network.folder / "shorter.jsonl"
    shorter.write_text("".join(network.record.file.read_text().splitlines(keepends=True)[:4]))
    assert run(shorter)[0] == 0  # it fits together perfectly
    wrong, said = run(shorter, *notes)
    assert wrong and "Somebody put another record in its place" in said


def test_an_open_deal_is_called_open(network):
    agents = network.owe(*STORY)
    deal = agents["Meera"].find_ring()
    say_yes(agents["Meera"], deal["id"])
    assert check.check(network.record.lines)[0][-1] == f"Deal {deal['id']} is still waiting for the owner of Kaveri and Balaji."
