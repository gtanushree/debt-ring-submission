"""People trying to cheat."""

import re

import httpx
import pytest

import agent
import web
from conftest import does_it_come_back
from keys import Refused, load_key, open_letter, public_half, sign, write_letter
from owner import Owner
from settle import Story
from test_ring import STORY


@pytest.fixture
def agents(network):
    return network.owe(*STORY)


@pytest.fixture
def stranger(tmp_path):
    return load_key(tmp_path / "stranger.key")


def test_nobody_can_join_under_a_name_that_is_taken(agents, stranger):
    with pytest.raises(Refused, match="different key"):
        Owner(stranger, agents["Kaveri"].profile, public_half(stranger), agents["Kaveri"].record_address).start()


def test_a_letter_with_the_wrong_signature_is_never_read(agents, stranger):
    letter = write_letter(stranger, "Kaveri", "Meera", {"question": "does this come back?", "path": ["Kaveri", "Meera"], "smallest": 1})
    with pytest.raises(Refused, match="does not match"):
        agents["Meera"].answer(letter)


def test_a_letter_works_once_and_only_for_its_reader(agents):
    kaveri = agents["Kaveri"]
    letter, public_key, seen = write_letter(kaveri.key, "Kaveri", "Meera", "hello"), public_half(kaveri.key), set()
    assert open_letter(letter, "Kaveri", "Meera", public_key, seen) == "hello"
    with pytest.raises(Refused, match="already used"):
        open_letter(letter, "Kaveri", "Meera", public_key, seen)
    with pytest.raises(Refused, match="written to Meera"):
        open_letter(letter, "Kaveri", "Balaji", public_key, set())


def test_a_changed_letter_is_refused(agents):
    letter = write_letter(agents["Kaveri"].key, "Kaveri", "Meera", {"rupees": 1})
    letter["body"]["rupees"] = 2
    with pytest.raises(Refused, match="does not match"):
        open_letter(letter, "Kaveri", "Meera", public_half(agents["Kaveri"].key), set())


def test_a_shop_that_owes_us_nothing_cannot_ask_about_our_debts(network, agents):
    nosy = network.add("Nosy", {("Nosy", "Meera"): 5_000})
    with pytest.raises(Refused, match="no business asking"):
        nosy.ask("Meera", does_it_come_back(nosy, ["Nosy", "Meera"]))


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"rupees": 42_001}, "more than is left"),
        ({"rupees": -5}, "not above zero"),
        ({"rupees": 1_000_001}, "more than the owner of"),
        ({"bills": ["made", "up", "bills"]}, "never signed"),
        ({"shops": ["Kaveri", "Meera", "Balaji"]}, "bill I never signed|do not owe the next|does not owe me"),
    ],
)
def test_an_agent_never_signs_an_unfair_deal(agents, change, reason):
    meera, deal = agents["Meera"], agents["Meera"].find_ring()
    problem = meera.story().problem_with({**deal, "id": "bad", **change}, "Meera", meera.book.bills)
    assert re.search(reason, problem or "it would have signed")


def test_a_signature_for_one_deal_does_not_count_for_another(agents):
    meera = agents["Meera"]
    first, second = meera.find_ring(), meera.find_ring()
    with pytest.raises(Refused, match="not for this deal"):
        meera.owner.tell_record("answer", {"deal": second["id"], "shop": "Meera", "answer": "yes", "signature": sign(meera.owner.key, {"yes": first})})


def test_changing_the_record_is_noticed(network, agents):
    lines = network.record.lines
    assert Story(lines).newest == lines[-1]["hash"]
    for changed in ([{**lines[0], "time": 0}, *lines[1:]], lines[1:]):
        with pytest.raises(Refused, match="tampered"):
            Story(changed)


@pytest.mark.parametrize("rewrite", [lambda lines: lines.pop(), lambda lines: lines.clear(), lambda lines: lines[-1].update(hash="another")])
def test_a_record_that_forgets_or_changes_what_it_showed_us_is_refused(network, agents, rewrite):
    agents["Meera"].story()
    rewrite(network.record.lines)
    if network.record.lines:
        with pytest.raises(Refused, match="tampered"):
            agents["Meera"].story()
    with pytest.raises(Refused):
        agents["Meera"].find_ring()


def test_only_the_owner_can_use_the_owners_pages(agents):
    address = agents["Kaveri"].profile["address"]
    assert httpx.get(f"{address}/owner/desk").status_code == 403
    for button in ("find-ring", "check/anything"):
        assert httpx.post(f"{address}/owner/{button}").status_code == 403


@pytest.mark.parametrize("nonsense", [5, None, "hello", [], {}, {"from": 5}, {"from": "Meera", "body": 3}, {"from": ["Meera"], "to": {}, "time": "now"}])
def test_nonsense_gets_a_plain_no_and_the_next_letter_is_read(agents, nonsense, capfd):
    reply = httpx.post(f"{agents['Kaveri'].profile['address']}/message:send", json={"message": {"parts": [{"data": nonsense}]}})
    assert reply.json()["refused"] and "Traceback" not in capfd.readouterr().err
    assert "rings" in agents["Meera"].ask("Kaveri", does_it_come_back(agents["Meera"], ["Meera", "Kaveri"]))


def test_a_proxy_on_this_laptop_does_not_get_between_our_programs():
    assert not web.client.trust_env


def test_teaching_the_agents_a_new_question_takes_one_line(agents, monkeypatch):
    monkeypatch.setitem(agent.QUESTIONS, "what do you sell?", ({}, lambda us, sender, body: {"we_sell": us.profile["sells"]}))
    assert agents["Meera"].ask("Kaveri", {"question": "what do you sell?"}) == {"we_sell": "things"}


def test_an_ordinary_a2a_hello_is_told_why_we_do_not_answer(agents):
    hello = {"message": {"messageId": "1", "role": "ROLE_USER", "parts": [{"text": "hello"}]}}
    reply = httpx.post(f"{agents['Kaveri'].profile['address']}/message:send", json=hello)
    assert (reply.status_code, reply.json()) == (403, {"refused": "we read only signed letters"})


def test_notes_from_claude_must_quote_the_real_notes(monkeypatch):
    import reader

    invented = reader.Entry(shop="Kaveri", change="i_owe_more", rupees=500_000, quote="5 lakh dena hai")
    real = reader.Entry(shop="Kaveri", change="i_owe_more", rupees=50_000, quote="50k ka bill")
    monkeypatch.setattr(reader, "ask_claude", lambda *_: reader.Notes(entries=[invented, real]))
    read = reader.read_notes("Meera", "kaveri se 50k ka bill", {"Kaveri"})
    assert [(entry["rupees"], entry["sure"]) for entry in read] == [(500_000, False), (50_000, True)]  # the owner is asked about the first
