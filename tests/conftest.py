"""What every test starts with: a small real town, each shop on its own port. Claude is never called."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

import loops
import reader
import trust
from town import Town


@pytest.fixture
def network(tmp_path):
    town = Town(tmp_path)
    yield town
    town.close()


@pytest.fixture(autouse=True)
def no_claude(monkeypatch):
    def refuse(*_):
        raise AssertionError("a test tried to call Claude")

    monkeypatch.setattr(reader, "ask_claude", refuse)


@pytest.fixture(autouse=True)
def everyone_is_trusted(request, monkeypatch):
    """Most tests are not about trust. Those that are carry the mark `trust`, and get the real rule."""
    if not request.node.get_closest_marker("trust"):
        monkeypatch.setattr(trust, "STRANGER_LIMIT", 10**9)


def say_yes(agent, deal_id):
    """What the Yes button does: the agent checks the deal, then the owner signs it."""
    agent.owner.say_yes(agent.advise(deal_id))


def signed_paper(agent, text):
    """A paper that carries this shop's owner's signature."""
    return {"text": text, "signed_by": agent.name, "signature": agent.owner.sign_paper(text)}


def does_it_come_back(asker, path, smallest=1):
    """The question a shop asks when it looks for a ring, with a ticket signed by `asker`."""
    return {"question": "does this come back?", "path": path, "smallest": smallest, "ticket": loops.new_ticket(asker)}


def state_of(deal, agent):
    return agent.story().deals()[deal["id"]]["state"]
