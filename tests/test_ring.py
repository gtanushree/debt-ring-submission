"""The happy path, and everything that must never go wrong with it."""

import random

import pytest

import reader
import settle
from conftest import say_yes, signed_paper
from keys import Refused

STORY = [("Meera", "Kaveri", 42_000), ("Kaveri", "Balaji", 45_000), ("Balaji", "Meera", 60_000)]
RETURN_NOTE = "8 hazaar ka maal wapas, ab 42,000 baki"


def left(agents):
    """Every debt that is still open, as each pair of shops sees it."""
    return {pair: rupees for agent in agents.values() for pair, rupees in agent.book.accounts(agent.story()).items()}


def approve_all(agents, deal):
    for shop in deal["shops"]:
        say_yes(agents[shop], deal["id"])


def test_three_shops_cancel_the_smallest_debt_all_the_way_round(network):
    agents = network.owe(*STORY)
    deal = agents["Meera"].find_ring()
    assert deal["shops"] == ["Meera", "Kaveri", "Balaji"] and deal["rupees"] == 42_000
    approve_all(agents, deal)
    assert left(agents) == {("Kaveri", "Balaji"): 3_000, ("Balaji", "Meera"): 18_000}


def test_nothing_changes_until_the_last_owner_says_yes(network):
    agents = network.owe(*STORY)
    before, deal = left(agents), agents["Meera"].find_ring()
    say_yes(agents["Meera"], deal["id"])
    say_yes(agents["Kaveri"], deal["id"])
    assert left(agents) == before


def test_stop_kills_a_deal_that_is_waiting_for_signatures(network):
    agents = network.owe(*STORY)
    before, deal = left(agents), agents["Meera"].find_ring()
    say_yes(agents["Meera"], deal["id"])
    agents["Balaji"].owner.stop()
    with pytest.raises(Refused, match="this deal is stopped"):
        say_yes(agents["Kaveri"], deal["id"])
    assert left(agents) == before
    with pytest.raises(Refused):
        agents["Meera"].find_ring()
    agents["Balaji"].owner.start()
    approve_all(agents, agents["Meera"].find_ring())
    assert left(agents) != before


def test_a_deal_dies_at_its_deadline(network, monkeypatch):
    monkeypatch.setattr(settle, "MINUTES_TO_SIGN", 0)
    agents = network.owe(*STORY)
    deal = agents["Meera"].find_ring()
    with pytest.raises(Refused, match="expired"):
        say_yes(agents["Meera"], deal["id"])


def test_nobody_is_told_that_a_dead_deal_is_safe(network, monkeypatch):
    agents = network.owe(*STORY)
    deal, meera = agents["Meera"].find_ring(), agents["Meera"]
    agents["Balaji"].owner.say_no(deal["id"])
    with pytest.raises(Refused, match="this deal is refused"):
        meera.advise(deal["id"])
    assert meera.diary[-1]["text"] == "Told our owner not to sign: this deal is refused."


def test_no_ring_when_the_debts_do_not_come_back(network):
    agents = network.owe(("Meera", "Kaveri", 100), ("Kaveri", "Balaji", 100))
    with pytest.raises(Refused, match="no ring"):
        agents["Meera"].find_ring()


def test_the_strictest_owner_sets_the_limit(network):
    agents = network.owe(*STORY, Balaji=10_000)
    deal = agents["Meera"].find_ring()
    assert deal["rupees"] == 10_000


def test_a_second_ring_is_tried_when_the_first_cannot_be_agreed(network):
    agents = network.owe(("Kaveri", "Royal", 90_000), ("Royal", "Meera", 90_000), *STORY)
    agents["Royal"].book.from_notes = lambda: {("Kaveri", "Royal"): 95_000, ("Royal", "Meera"): 90_000}
    assert agents["Meera"].find_ring()["shops"] == ["Meera", "Kaveri", "Balaji"]
    assert any("Gave up on the ring Meera > Kaveri > Royal" in entry["text"] for entry in agents["Meera"].diary)


def test_a_bill_promised_to_one_deal_cannot_be_promised_to_another(network):
    agents = network.owe(*STORY)
    first, second = agents["Meera"].find_ring(), agents["Meera"].find_ring()
    say_yes(agents["Meera"], first["id"])
    with pytest.raises(Refused, match="already promised"):
        say_yes(agents["Meera"], second["id"])


def disagree(network, monkeypatch, paper_signed_by):
    """Meera says 42,000 because she sent goods back. Kaveri says 50,000."""
    agents = network.owe(*STORY)
    agents["Kaveri"].book.from_notes = lambda: {("Meera", "Kaveri"): 50_000, ("Kaveri", "Balaji"): 45_000}
    agents["Meera"].book.papers = [signed_paper(agents[paper_signed_by], RETURN_NOTE)]
    explained = reader.Explanation(rupees_taken_off=8_000, taken_off_quote="8 hazaar ka maal wapas", rupees_left=42_000, left_quote="ab 42,000 baki", reason="Goods were sent back.")
    monkeypatch.setattr(reader, "ask_claude", lambda *_: explained)
    return agents


def test_a_signed_paper_settles_a_disagreement(network, monkeypatch):
    agents = disagree(network, monkeypatch, paper_signed_by="Kaveri")
    assert agents["Meera"].find_ring()["rupees"] == 42_000


def test_a_paper_kaveri_never_signed_settles_nothing(network, monkeypatch):
    agents = disagree(network, monkeypatch, paper_signed_by="Meera")
    with pytest.raises(Refused, match="no ring"):
        agents["Meera"].find_ring()


@pytest.mark.parametrize("words", [
    "5 hazaar ka maal wapas, ab 42,000 baki",  # another amount came off
    "8 hazaar ka maal wapas, ab 40,000 baki",  # another amount is left
    "maal mil gaya, sab theek",  # nothing about the bill
])
def test_a_paper_that_does_not_fit_the_gap_settles_nothing(network, monkeypatch, words):
    agents = disagree(network, monkeypatch, paper_signed_by="Kaveri")
    agents["Meera"].book.papers = [signed_paper(agents["Kaveri"], words)]
    with pytest.raises(Refused, match="no ring"):
        agents["Meera"].find_ring()


def test_claude_can_misread_a_paper_or_talk_about_old_amounts_and_the_owner_reads_the_truth(monkeypatch):
    paper = "8 hazaar ka maal wapas, ab saath hazaar baki"
    said = {"rupees_taken_off": 8_000, "taken_off_quote": "8 hazaar ka maal wapas", "left_quote": "ab saath hazaar baki"}

    def settles(**claude):
        monkeypatch.setattr(reader, "ask_claude", lambda *_: reader.Explanation(**said, **claude))
        return reader.explain_gap("Meera", "Kaveri", "Meera", 68_000, 60_000, paper)

    settled, why = settles(rupees_left=7_000, reason="Goods were sent back.")
    assert not settled and "Claude read another number there than our own code" in why
    assert settles(rupees_left=60_000, reason="Goods worth 8,000 were sent back.") == (True, "Goods worth 8,000 were sent back.")
    settled, why = settles(rupees_left=60_000, reason="Goods worth 5,000 were sent back.")
    assert settled and "5,000" not in why


@pytest.mark.parametrize("seed", range(6))
def test_no_shop_is_ever_richer_or_poorer(network, seed):
    """Random debts, random rings: what a shop is owed minus what it owes must never move."""
    dice, names = random.Random(seed), ["A", "B", "C", "D", "E"]
    pairs = dice.sample([(x, y) for x in names for y in names if x != y], 7)
    agents = network.owe(*[(owes, owed, dice.randint(1, 500)) for owes, owed in pairs])

    def worth():
        debts = left(agents)
        return {name: sum(r for (_, owed), r in debts.items() if owed == name) - sum(r for (owes, _), r in debts.items() if owes == name) for name in agents}

    start = worth()
    for name in agents:
        try:
            approve_all(agents, agents[name].find_ring())
        except Refused:
            continue
        assert worth() == start
