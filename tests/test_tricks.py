"""Tricks that worked against our first version. Each one must fail now, and leave everyone's money where it was."""

import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from starlette.responses import StreamingResponse

import bills
import keys
import loops
import reader
import settle
import town
from conftest import does_it_come_back, say_yes, signed_paper
from keys import Refused, open_letter, public_half, sign, write_letter
from owner import Owner
from test_ring import RETURN_NOTE, STORY, approve_all, left


@pytest.fixture
def agents(network):
    return network.owe(*STORY)


def open_and_sign(deal, *cheats):
    """What a cheat would do: skip every check of its own and sign anyway."""
    cheats[0].tell_record("deal", {"deal": deal})
    for cheat in cheats:
        cheat.owner.say_yes(deal)


def bill_from(buyer, seller, rupees, key=None, **extra):
    bill = {"id": "b1", "owes": buyer.name, "owed": seller.name, "rupees": rupees} | extra
    return {**bill, "signatures": {buyer.name: sign(key or buyer.key, {"bill": bill})}}


# Making a debt disappear

def test_two_cheats_cannot_cancel_a_bill_they_are_not_both_on(network, agents):
    deal = agents["Meera"].find_ring()
    puppet, before = network.add("Puppet", {}), left(agents)
    open_and_sign(settle.new_deal(["Balaji", "Puppet"], [deal["bills"][2], "x"], 60_000), agents["Balaji"], puppet)
    assert left(agents) == before


def test_a_bill_in_the_wrong_place_of_a_ring_is_not_touched(agents):
    meera, deal = agents["Meera"], agents["Meera"].find_ring()
    bill = meera.book.signed_bill("Meera", "Kaveri", meera.story())
    assert settle.covers(deal, bill)
    assert not settle.covers({**deal, "bills": deal["bills"][::-1]}, bill)


@pytest.mark.parametrize("number", [float("nan"), 42_000.5, -5, 0, True, "42000"])
def test_the_record_only_takes_whole_rupees(agents, number):
    deal = agents["Meera"].find_ring()
    try:
        agents["Meera"].tell_record("deal", {"deal": {**deal, "id": "bad", "rupees": number}})
    except (Refused, ValueError):
        pass
    assert list(agents["Kaveri"].story().deals()) == [deal["id"]]


def test_a_signed_bill_cannot_be_replaced(agents):
    agents["Meera"].find_ring()
    book, story = agents["Kaveri"].book, agents["Kaveri"].story()
    bill = book.signed_bill("Meera", "Kaveri", story)
    with pytest.raises(Refused, match="already signed"):
        book.keep({**bill, "owes": "Nosy", "rupees": 1}, story)
    with pytest.raises(Refused, match="already signed"):
        book.keep({**bill, "id": "another"}, story)
    assert book.bills[bill["id"]] == bill


def test_two_clicks_at_once_still_make_one_bill_for_each_debt(agents):
    with ThreadPoolExecutor() as clicks:
        deals = list(clicks.map(lambda _: agents["Meera"].find_ring(), range(2)))
    assert [len(agent.book.bills) for agent in agents.values()] == [2, 2, 2]
    approve_all(agents, deals[0])
    assert left(agents) == {("Kaveri", "Balaji"): 3_000, ("Balaji", "Meera"): 18_000}


def test_a_return_our_notes_already_took_off_is_not_taken_off_twice(agents, monkeypatch):
    meera, kaveri = agents["Meera"], agents["Kaveri"]
    line = {"shop": "Meera", "sure": True, "quote": "", "line": ""}
    kaveri.book.entries = [{**line, "change": "they_owe_more", "rupees": 50_000}, {**line, "change": "they_owe_less", "rupees": 8_000}]
    del kaveri.book.from_notes  # use the real one
    paper = signed_paper(kaveri, RETURN_NOTE)
    with pytest.raises(Refused, match="already took that off"):
        bills.sign_our_bill(kaveri, "Meera", {"bill": bill_from(meera, kaveri, 34_000), "paper": paper})


def test_a_new_bill_cannot_borrow_the_number_of_a_finished_deal(network, agents):
    """Every finished deal is taken off the bill with its number. So a new bill with an old number would be gone at birth."""
    town.finish_deal(list(agents.values()), 42_000, "long ago")  # its bills are called "old bill 1", 2 and 3
    meera, kaveri, before = agents["Meera"], agents["Kaveri"], left(agents)
    with pytest.raises(Refused, match="already used that bill number"):
        bills.sign_our_bill(kaveri, "Meera", {"bill": bill_from(meera, kaveri, 42_000, id="old bill 1")})
    assert left(agents) == before


def test_a_seller_who_says_no_again_and_again_never_collects_a_second_bill(agents):
    kaveri, collected = agents["Kaveri"], []

    def say_no(letter):
        collected.append(letter["body"]["bill"])
        raise Refused("not today")

    kaveri.answer = say_no
    for _ in range(3):
        with pytest.raises(Refused, match="not today"):
            bills.agree_with(agents["Meera"], "Kaveri")
    assert len(collected) == 3 and collected[0] == collected[1] == collected[2]


# Tricking a shop into signing

def test_nothing_is_signed_while_our_owner_still_has_a_question_about_that_shop(agents):
    """Kaveri is sure of ₹50,000 and has asked its owner about one more line. Meera wants it signed before the owner looks."""
    meera, kaveri = agents["Meera"], agents["Kaveri"]
    line = {"shop": "Meera", "change": "they_owe_more"}
    kaveri.book.entries = [
        {**line, "rupees": 50_000, "sure": True, "quote": "50,000/- udhaar", "line": "12/11 cotton, 50,000/- udhaar"},
        {**line, "rupees": 30_000, "sure": False, "quote": "tees hazaar", "line": "15/11 silk, tees hazaar"},
    ]
    del kaveri.book.from_notes  # use the real one
    with pytest.raises(Refused, match="has no bill for Meera"):
        bills.sign_our_bill(kaveri, "Meera", {"bill": bill_from(meera, kaveri, 50_000)})
    kaveri.hear_number("tees hazaar", 30_000)
    assert bills.sign_our_bill(kaveri, "Meera", {"bill": bill_from(meera, kaveri, 80_000)})["bill"]["rupees"] == 80_000


def test_a_seller_signs_only_its_own_number(agents):
    meera, kaveri = agents["Meera"], agents["Kaveri"]
    with pytest.raises(Refused, match="the book of Kaveri says only"):
        bills.sign_our_bill(kaveri, "Meera", {"bill": bill_from(meera, kaveri, 45_000)})
    assert bills.sign_our_bill(kaveri, "Meera", {"bill": bill_from(meera, kaveri, 41_000)}) == {"we_say": 42_000}


def test_nothing_extra_can_be_slipped_into_a_bill(agents):
    meera, kaveri = agents["Meera"], agents["Kaveri"]
    with pytest.raises(Refused, match="not a plain bill"):
        bills.sign_our_bill(kaveri, "Meera", {"bill": bill_from(meera, kaveri, 42_000, terms="Kaveri also owes 5 lakh")})


def test_a_bill_signed_with_the_wrong_key_is_refused(agents):
    meera, kaveri = agents["Meera"], agents["Kaveri"]
    with pytest.raises(Refused, match="did not sign the bill"):
        bills.sign_our_bill(kaveri, "Meera", {"bill": bill_from(meera, kaveri, 42_000, key=agents["Balaji"].key)})


def test_the_seller_checks_who_really_signed_a_paper(agents):
    meera, kaveri = agents["Meera"], agents["Kaveri"]
    forged = {**signed_paper(meera, RETURN_NOTE), "signed_by": "Kaveri"}
    with pytest.raises(Refused, match="no signed paper"):
        bills.sign_our_bill(kaveri, "Meera", {"bill": bill_from(meera, kaveri, 34_000), "paper": forged})


@pytest.mark.parametrize("shops, order, reason", [
    (["Kaveri", "Meera", "Balaji"], [2, 0, 1], "do not owe the next"),
    (["Meera", "Kaveri", "Balaji"], [0, 1, 0], "does not owe me"),
])
def test_a_ring_drawn_the_wrong_way_round_is_not_signed(agents, shops, order, reason):
    meera, deal = agents["Meera"], agents["Meera"].find_ring()
    bad = {**deal, "id": "bad", "shops": shops, "bills": [deal["bills"][n] for n in order]}
    assert reason in (meera.story().problem_with(bad, "Meera", meera.book.bills) or "it would have signed")


# Pressing someone else's Stop

@pytest.mark.parametrize("name", ["the record", "Everyone", " ", "...", "Shop\x00", 5])
def test_some_names_cannot_be_used(network, agents, name):
    key = keys.load_key(network.folder / "stranger.key")
    stranger = Owner(key, {"name": name}, public_half(key), network.record_address)
    with pytest.raises(Refused, match="cannot use that name"):
        stranger.allow(1)


def test_a_stopped_shop_answers_nobody(agents):
    agents["Kaveri"].owner.stop()
    with pytest.raises(Refused, match="pressed Stop"):
        agents["Meera"].ask("Kaveri", does_it_come_back(agents["Meera"], ["Meera", "Kaveri"]))


# Spying

def test_a_stranger_learns_no_amounts(network, agents):
    nosy = network.add("Nosy", {})
    with pytest.raises(Refused, match="does not owe us"):
        nosy.ask("Kaveri", {"question": "agree your bill", "ring": ["Balaji", "Nosy", "Kaveri"], "receipt": {"rupees": 10**12}})


def test_a_shop_that_owes_one_rupee_learns_only_one_rupee(network):
    agents = network.owe(*STORY, ("Nosy", "Kaveri", 1), ("Balaji", "Nosy", 9_000))
    answer = agents["Nosy"].ask("Kaveri", does_it_come_back(agents["Nosy"], ["Nosy", "Kaveri"], 10**12))
    assert [ring["rupees"] for ring in answer["rings"]] == [1]


def test_nobody_can_search_in_another_shops_name(network):
    """Asking "does it come back to Balaji?", then "to Meera?", and so on, would draw the whole map."""
    nosy = network.owe(*STORY, ("Nosy", "Kaveri", 1_00_000))["Nosy"]
    for name in ("Meera", "Balaji"):
        with pytest.raises(Refused, match=f"says it is from Nosy, not from {name}"):
            nosy.ask("Kaveri", does_it_come_back(nosy, [name, "Nosy", "Kaveri"], 10**12))
    forged = {**loops.new_ticket(nosy), "from": "Meera"}
    with pytest.raises(Refused, match="does not match the key of Meera"):
        nosy.ask("Kaveri", {**does_it_come_back(nosy, ["Meera", "Nosy", "Kaveri"]), "ticket": forged})


def test_only_the_shop_before_us_can_ask_us_to_agree(agents):
    with pytest.raises(Refused, match="not the shop before us"):
        agents["Meera"].ask("Balaji", {"question": "agree your bill", "ring": ["Meera", "Kaveri", "Balaji"], "receipt": {"rupees": 1}})


def test_a_refusal_that_travels_carries_no_amounts(agents):
    """Balaji and Kaveri disagree. Meera may know that, but not what stands in their books."""
    agents["Balaji"].book.from_notes = lambda: {("Kaveri", "Balaji"): 44_500, ("Balaji", "Meera"): 60_000}
    with pytest.raises(Refused, match="no ring"):
        agents["Meera"].find_ring()
    assert any("the book of Balaji says only ₹44,500" in entry["text"] for entry in agents["Kaveri"].diary)
    assert agents["Meera"].diary[-1]["text"] == "Gave up on the ring Meera > Kaveri > Balaji: Kaveri could not agree its own bill."
    assert not any("44,500" in entry["text"] for entry in agents["Meera"].diary)


# Breaking the network for everyone

def test_one_line_that_nobody_can_play_is_never_written_down(network, agents):
    """It would stop every shop, every owner and the record itself, for good."""
    key = keys.load_key(network.folder / "stranger.key")
    slip = {"profile": {"name": "Zed", "may_cancel_up_to": 1}, "owner_key": public_half(key), "signed_at": time.time(), "until": time.time() + 9e6}
    fakes = [town.FakeShop(name, network.record_address) for name in ("Fake A", "Fake B")]
    for fake in fakes:
        fake.owner.start()
    deal = {**settle.new_deal([], ["x", "y"], 1), "shops": {"Fake A": 1, "Fake B": 2}}
    lines = len(network.record.lines)
    with pytest.raises(Refused, match="not filled in properly"):
        agents["Meera"].owner.tell_record("slip", {**slip, "signature": sign(key, slip)})
    with pytest.raises(Refused, match="not filled in properly"):
        fakes[0].tell_record("deal", {"deal": deal})
    assert len(network.record.lines) == lines and all(agent.desk() for agent in agents.values())


def test_a_shop_that_answers_one_letter_a_second_is_left_behind(network, monkeypatch):
    agents = network.owe(("Meera", "Royal", 90_000), ("Royal", "Meera", 80_000), *STORY)

    def one_letter_at_a_time():
        for _ in range(60):
            yield b" "
            time.sleep(0.2)

    page = next(route for route in network.servers[2].config.app.routes if route.path == "/.well-known/agent-card.json")
    page.app = StreamingResponse(one_letter_at_a_time(), media_type="application/json")
    began = time.time()
    assert agents["Meera"].find_ring()["shops"] == ["Meera", "Kaveri", "Balaji"]
    assert time.time() - began < 6 and any("Royal took too long" in entry["text"] for entry in agents["Meera"].diary)


def test_a_liar_further_along_cannot_bury_the_real_ring(network):
    agents = network.owe(("Kaveri", "Royal", 1), *STORY)
    fakes = [{"shops": ["Meera", "Kaveri", "Royal", f"Ghost {n}"], "rupees": 1} for n in range(500)]
    agents["Royal"].answer = lambda letter: write_letter(agents["Royal"].key, "Royal", letter["from"], {"rings": fakes})
    assert agents["Meera"].find_ring()["shops"] == ["Meera", "Kaveri", "Balaji"]


def test_a_deal_with_a_hole_in_it_is_turned_away(agents):
    deal = agents["Meera"].find_ring()
    broken = {field: value for field, value in deal.items() if field != "bills"}
    with pytest.raises(Refused, match="not filled in"):
        agents["Meera"].tell_record("deal", {"deal": {**broken, "id": "bad"}})
    assert all(agent.desk() for agent in agents.values())


@pytest.mark.parametrize("change", [{"rupees": 2_000_000}, {"shops": ["Meera", "Meera", "Balaji"]}, {"sign_before": 9e12}])
def test_the_record_has_its_own_limits(agents, change):
    deal = agents["Meera"].find_ring()
    with pytest.raises(Refused):
        agents["Meera"].tell_record("deal", {"deal": {**deal, "id": "bad", **change}})


@pytest.mark.parametrize("rubbish", [{}, {"rings": 5}, {"rings": [{"shops": ["Kaveri", "Ghost"], "rupees": 9}]}, {"rings": [{}]}])
def test_a_shop_that_answers_rubbish_does_not_stop_the_search(network, rubbish):
    agents = network.owe(("Meera", "Royal", 90_000), *STORY)
    agents["Royal"].answer = lambda letter: write_letter(agents["Royal"].key, "Royal", "Meera", rubbish)
    assert agents["Meera"].find_ring()["shops"] == ["Meera", "Kaveri", "Balaji"]


def test_a_shop_that_crashes_does_not_stop_the_search(network):
    agents = network.owe(("Meera", "Royal", 90_000), *STORY)
    agents["Royal"].answer = lambda letter: 1 / 0
    assert agents["Meera"].find_ring()["shops"] == ["Meera", "Kaveri", "Balaji"]


def test_our_notes_are_read_only_once(network, monkeypatch):
    agents, readings = network.owe(*STORY), []
    monkeypatch.setattr(reader, "read_notes", lambda *_: readings.append(1) or [])
    agents["Meera"].book.entries = None
    del agents["Meera"].book.from_notes
    agents["Meera"].desk()
    network.add("Stranger", {})
    agents["Meera"].desk()
    assert len(readings) == 1


# Rewriting history

def test_a_yes_that_the_record_kept_back_cannot_wake_a_dead_deal(network, agents, monkeypatch):
    """Balaji's owner signs in time, the record says nothing, the deal dies and a new one is made. Then the record writes the old yes down."""
    old = agents["Meera"].find_ring()
    for name in ("Meera", "Kaveri"):
        say_yes(agents[name], old["id"])
    kept_back, signed_at, later = sign(agents["Balaji"].owner.key, {"yes": old}), time.time(), time.time() + 11 * 60
    monkeypatch.setattr(time, "time", lambda: later)
    approve_all(agents, agents["Meera"].find_ring())
    before = left(agents)

    late = {"time": signed_at, "kind": "yes", "body": {"deal": old["id"], "shop": "Balaji", "signature": kept_back}, "previous": network.record.lines[-1]["hash"]}
    network.record.lines.append({**late, "hash": keys.fingerprint(late)})
    with pytest.raises(Refused, match="tampered"):  # the clock went back
        agents["Meera"].story()

    network.record.lines.pop()
    network.record.add("yes", late["body"])  # with the time it really is now, it is too late
    assert left(agents) == before


def test_the_record_cannot_give_a_deal_more_time_than_the_rules_do(network, agents):
    """If it could, it could also call an old deal still open when a newer one is long finished."""
    deal = {**agents["Meera"].find_ring(), "id": "endless", "sign_before": time.time() + 99_999.0}
    network.record.add("deal", deal)
    assert "endless" not in agents["Meera"].story().cases


def test_an_owner_signs_only_what_their_agent_checked(network, agents):
    """The record shows Meera's agent a good deal, and her Yes button a bad one with the same number."""
    meera = agents["Meera"]
    deal = meera.find_ring()
    lines = [{**line, "body": {**deal, "shops": ["Meera", "Balaji"], "bills": ["x", deal["bills"][2]], "rupees": 60_000}} if line["kind"] == "deal" else dict(line) for line in network.record.lines]
    for line, before in zip(lines, [{"hash": ""}, *lines]):
        line["previous"] = before["hash"]
        line["hash"] = keys.fingerprint({field: value for field, value in line.items() if field != "hash"})
    checked = meera.advise(deal["id"])
    network.record.lines[:] = lines
    with pytest.raises(Refused, match="another deal than it showed our agent"):
        meera.owner.say_yes(checked)


def test_a_signature_has_only_one_spelling(agents):
    """ab and AB are the same bytes. If both counted, a stranger could send a copied letter a second time."""
    kaveri, seen = agents["Kaveri"], set()
    letter = write_letter(kaveri.key, "Kaveri", "Meera", "hello")
    open_letter(letter, "Kaveri", "Meera", public_half(kaveri.key), seen)
    for spelling in (letter["signature"].upper(), " " + letter["signature"]):
        with pytest.raises(Refused, match="does not match"):
            open_letter({**letter, "signature": spelling}, "Kaveri", "Meera", public_half(kaveri.key), seen)


def test_a_shorter_record_is_noticed_even_after_a_restart(network, agents):
    meera = agents["Meera"]
    meera.story()
    network.record.lines.pop()
    restarted = type(meera)(network.folder / "Meera", network.folder / "Meera" / "data", network.record_address)
    with pytest.raises(Refused, match="tampered"):
        restarted.story()


def test_an_old_letter_is_refused(agents, monkeypatch):
    kaveri = agents["Kaveri"]
    letter = write_letter(kaveri.key, "Kaveri", "Meera", "hello")
    monkeypatch.setattr(keys, "LETTER_IS_FRESH_FOR", -1)
    with pytest.raises(Refused, match="too old"):
        open_letter(letter, "Kaveri", "Meera", public_half(kaveri.key), set())


def test_approving_twice_is_harmless(agents):
    deal = agents["Meera"].find_ring()
    say_yes(agents["Meera"], deal["id"])
    say_yes(agents["Meera"], deal["id"])
    assert agents["Meera"].story().deals()[deal["id"]]["yes"] == {"Meera"}
