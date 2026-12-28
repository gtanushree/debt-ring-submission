"""Promises from the README, as tests. Run `uv run pytest tests/test_promises.py -v` and read the names."""

import json
import threading
import time

import httpx
import pytest

import bills
import reader
import settle
from book import Book
from conftest import does_it_come_back, say_yes, state_of
from keys import Refused, is_signed, is_written_by, load_key, public_half, sign, write_letter
from owner import Owner
from settings import LONGEST_LETTER
from test_ring import STORY, approve_all, left
from town import FakeShop

REAL_ASK_CLAUDE = reader.ask_claude


@pytest.fixture
def agents(network):
    return network.owe(*STORY)


@pytest.fixture
def letters(monkeypatch):
    """The sender of every letter that any agent sends."""
    sent, real = [], httpx.Client.send

    def spy(client, request, **what):
        if "message:send" in str(request.url):
            sent.append(json.loads(request.content)["message"]["parts"][0]["data"]["from"])
        return real(client, request, **what)

    monkeypatch.setattr(httpx.Client, "send", spy)
    return sent


# The owner holds the power

def test_an_agent_cannot_raise_its_own_limit(network):
    balaji = network.owe(*STORY, Balaji=10_000)["Balaji"]
    greedy = Owner(balaji.key, balaji.profile, public_half(balaji.key), network.record_address)
    with pytest.raises(Refused, match="only the owner"):
        greedy.allow(99_99_999)
    assert balaji.story().limit("Balaji") == 10_000


def test_agents_alone_cannot_cancel_a_rupee(network, agents):
    before, deal = left(agents), agents["Meera"].find_ring()
    for name, agent in agents.items():
        body = {"deal": deal["id"], "shop": name, "answer": "yes", "signature": sign(agent.key, {"yes": deal})}
        assert httpx.post(f"{network.record_address}/answer", json=body).status_code == 403
    assert left(agents) == before


def test_an_owner_can_say_no_and_the_deal_dies_at_once(agents):
    before, deal = left(agents), agents["Meera"].find_ring()
    say_yes(agents["Meera"], deal["id"])
    agents["Kaveri"].owner.say_no(deal["id"])
    with pytest.raises(Refused, match="refused"):
        agents["Balaji"].owner.say_yes(deal)
    assert left(agents) == before
    approve_all(agents, agents["Meera"].find_ring())  # nobody has to wait ten minutes to try again
    assert left(agents) != before


def test_nobody_outside_the_ring_can_kill_a_deal(network, agents):
    outsider, deal = network.add("Outsider", {}), agents["Meera"].find_ring()
    with pytest.raises(Refused, match="no such deal for this shop"):
        outsider.owner.say_no(deal["id"])
    network.record.add("no", {"deal": deal["id"], "shop": "Outsider", "signature": sign(outsider.owner.key, {"no": deal})})
    approve_all(agents, deal)
    assert state_of(deal, agents["Meera"]) == "done"


def test_the_profile_on_the_web_is_signed_by_the_owner(agents):
    kaveri = agents["Kaveri"]
    card = httpx.get(f"{kaveri.profile['address']}/.well-known/agent-card.json").json()
    slip = dict(card["capabilities"]["extensions"][0]["params"])
    signature = slip.pop("signature")
    assert is_signed(public_half(kaveri.owner.key), slip, signature) and slip["profile"] == kaveri.profile
    assert not is_signed(public_half(kaveri.owner.key), {**slip, "profile": {**slip["profile"], "may_cancel_up_to": 1}}, signature)


def test_a_slip_runs_out(agents, monkeypatch):
    real = time.time
    monkeypatch.setattr(settle.time, "time", lambda: real() + 31 * 24 * 60 * 60)
    with pytest.raises(Refused, match="run out"):
        agents["Meera"].ask("Kaveri", {})


# Stop means silence

def test_a_stopped_agent_sends_nothing_and_signs_nothing(agents, letters):
    agents["Meera"].owner.stop()
    with pytest.raises(Refused):
        agents["Meera"].find_ring()
    with pytest.raises(Refused):
        bills.agree_with(agents["Meera"], "Kaveri")
    assert "Meera" not in letters and not agents["Meera"].book.bills


def test_stop_works_in_the_middle_of_a_search(network, letters):
    agents = network.owe(("Meera", "Royal", 90_000), *STORY)
    slow = agents["Royal"].answer
    agents["Royal"].answer = lambda letter: time.sleep(1) or slow(letter)
    search = threading.Thread(target=lambda: pytest.raises(Refused, agents["Meera"].find_ring))
    search.start()
    time.sleep(0.5)
    agents["Meera"].owner.stop()
    sent = letters.count("Meera")
    search.join()
    assert letters.count("Meera") == sent and not agents["Meera"].book.bills


def test_nobody_listens_to_an_agent_that_ignores_stop(agents):
    meera = agents["Meera"]
    question = does_it_come_back(meera, ["Meera", "Kaveri"])
    meera.owner.stop()
    letter = write_letter(meera.key, "Meera", "Kaveri", question)
    with pytest.raises(Refused, match="the owner of Meera has pressed Stop"):
        agents["Kaveri"].answer(letter)


def test_a_signed_bill_stays_and_an_open_deal_dies_on_stop(agents):
    before, deal = left(agents), agents["Meera"].find_ring()
    kept = dict(agents["Meera"].book.bills)
    for name in ("Kaveri", "Balaji"):
        say_yes(agents[name], deal["id"])
    agents["Meera"].owner.stop()
    assert state_of(deal, agents["Meera"]) == "stopped"
    assert agents["Meera"].book.bills == kept and left(agents) == before


# Whoever runs the record cannot act as an owner

def forged(thief, agent, limit=10**9, **change):
    slip = {"profile": {**agent.profile, "may_cancel_up_to": limit}, "public_key": public_half(thief), "owner_key": public_half(thief), "signed_at": time.time() + 9, "until": time.time() + 99_999, **change}
    return {**slip, "signature": sign(thief, slip)}


def test_the_record_cannot_swap_a_shops_key(network, agents, tmp_path):
    deal, thief = agents["Meera"].find_ring(), load_key(tmp_path / "thief.key")
    approve_all(agents, deal)
    network.record.add("slip", forged(thief, agents["Kaveri"]))
    network.record.add("slip", forged(thief, agents["Kaveri"], owner_key=public_half(agents["Kaveri"].owner.key)))
    assert agents["Meera"].story().slips["Kaveri"]["public_key"] == public_half(agents["Kaveri"].key)
    assert state_of(deal, agents["Meera"]) == "done"


def test_the_record_cannot_undo_a_stop(network, agents):
    old = next(line["body"] for line in network.record.lines if line["body"]["profile"]["name"] == "Balaji")
    agents["Balaji"].owner.stop()
    network.record.add("slip", old)  # it can only repeat an old slip, and an old slip never wins
    assert "pressed Stop" in agents["Meera"].story().silenced("Balaji")


def test_a_yes_that_the_record_adds_after_a_stop_is_too_late(network, agents):
    deal = agents["Meera"].find_ring()
    say_yes(agents["Meera"], deal["id"])
    say_yes(agents["Kaveri"], deal["id"])
    kept_back = sign(agents["Balaji"].owner.key, {"yes": deal})
    agents["Balaji"].owner.stop()
    network.record.add("yes", {"deal": deal["id"], "shop": "Balaji", "signature": kept_back})
    assert state_of(deal, agents["Meera"]) == "stopped"


def test_the_record_cannot_undo_a_finished_deal_by_writing_it_again(network, agents):
    deal = agents["Meera"].find_ring()
    approve_all(agents, deal)
    before = left(agents)
    network.record.add("deal", deal)
    network.record.add("deal", {**deal, "rupees": 1})
    assert left(agents) == before


def test_a_new_agent_key_does_not_undo_finished_deals(network, agents, tmp_path):
    deal = agents["Meera"].find_ring()
    approve_all(agents, deal)
    agents["Kaveri"].owner.agent_key = public_half(load_key(tmp_path / "new.key"))
    agents["Kaveri"].owner.start()
    assert state_of(deal, agents["Meera"]) == "done"


# Who is who

@pytest.mark.parametrize("name", ["Kaveri  Fabrics", "kaveri fabrics", "Kaveri Fabrics.", "Kaveri-Fabrics", "KaveriFabrics", "Kaveri Fabrlcs", "Kaver1 Fabrics", "Kaveri Fabrics\x7f"])
def test_a_name_that_looks_like_ours_is_taken(network, name):
    network.add("Kaveri Fabrics", {})
    with pytest.raises(Refused, match="looks just like Kaveri Fabrics|cannot use that name"):
        FakeShop(name, network.record_address).owner.start()


def test_other_shops_can_still_join(network):
    for name in ("Kaveri Fabrics", "Kaveri Fabrics 2", "Kavya Fabrics", "Fabrics"):
        FakeShop(name, network.record_address).owner.start()


def test_an_impostor_who_joins_first_is_not_the_kaveri_we_know(network, tmp_path):
    meera = network.add("Meera", {("Meera", "Kaveri"): 42_000, ("Balaji", "Meera"): 60_000})
    network.add("Balaji", {("Kaveri", "Balaji"): 45_000, ("Balaji", "Meera"): 60_000})
    network.add("Kaveri", {("Meera", "Kaveri"): 42_000, ("Kaveri", "Balaji"): 45_000})  # the impostor, with its own keys
    meera.book.contacts = {"Kaveri": public_half(load_key(tmp_path / "the-real-suresh.key"))}  # from the bill book
    with pytest.raises(Refused, match="no ring"):
        meera.find_ring()
    assert any("not the Kaveri we know" in entry["text"] for entry in meera.diary)


def test_a_ring_with_one_owner_behind_two_shops_is_refused(network, agents):
    kaveri, balaji = agents["Kaveri"], agents["Balaji"]
    Owner(kaveri.owner.key, {**balaji.profile, "name": "Second"}, public_half(balaji.key), network.record_address).allow(1_000)
    with pytest.raises(Refused, match="same owner"):
        kaveri.tell_record("deal", {"deal": settle.new_deal(["Kaveri", "Second"], ["a", "b"], 5)})


def test_made_up_deals_never_reach_the_owners_desk(network, agents):
    stranger = network.add("Stranger", {})
    for _ in range(5):
        stranger.tell_record("deal", {"deal": settle.new_deal(["Stranger", "Kaveri"], ["x", "y"], 5)})
    assert agents["Kaveri"].desk()["deals"] == []
    real = agents["Meera"].find_ring()
    copied = settle.new_deal(["Stranger", "Kaveri"], ["x", real["bills"][0]], 5)  # it read a real bill's number on the record
    stranger.tell_record("deal", {"deal": copied})
    assert [deal["id"] for deal in agents["Kaveri"].desk()["deals"]] == [real["id"]]


def test_a_restart_does_not_undo_a_stop(agents):
    owner = agents["Kaveri"].owner
    assert not owner.has_pressed_stop()
    owner.stop()
    assert owner.has_pressed_stop()
    owner.start()
    assert not owner.has_pressed_stop()


def test_the_diary_survives_a_restart(network, agents):
    agents["Meera"].find_ring()
    again = type(agents["Meera"])(network.folder / "Meera", network.folder / "Meera" / "data", network.record_address)
    assert again.diary == agents["Meera"].diary != []


def test_the_owner_is_told_what_a_deal_costs(agents):
    agents["Meera"].find_ring()
    kaveri = agents["Kaveri"]
    assert kaveri.desk()["deals"][0]["for_you"] == ["You give up ₹42,000 that Meera owes you.", "You owe Balaji ₹42,000 less.", "You pay nothing."]
    kaveri.book.from_notes = lambda: {("Meera", "Kaveri"): 50_000}
    assert kaveri.desk()["deals"][0]["for_you"][0] == "Your notes say Meera owes Kaveri ₹50,000. The bill you both signed says ₹42,000."


# Claude reads the sentence, our code reads the number

@pytest.mark.parametrize("words, rupees", [
    ("kaveri se cloth aaya, 50k ka bill", 50_000), ("8 hazaar ka maal wapas", 8_000), ("saath hazaar dena hai", 60_000),
    ("saat hazaar dena hai", 7_000), ("50,000/- udhaar", 50_000), ("dedh lakh", 1_50_000), ("1,26,000", 1_26_000), ("kaveri ke saath baat ki", 0),
])
def test_our_own_code_reads_the_number(words, rupees):
    assert reader.number_in(words) == rupees


@pytest.fixture
def balaji_misread(monkeypatch, tmp_path):
    """Claude reads "saath hazaar" as 7,000. In our own test this happened 8 times out of 10."""
    wrong = reader.Notes(entries=[reader.Entry(shop="Meera", change="i_owe_more", rupees=7_000, quote="saath hazaar dena hai")])
    monkeypatch.setattr(reader, "ask_claude", lambda *_: wrong)
    (tmp_path / "notes.txt").write_text("21 nov meera se staff uniform liya, saath hazaar dena hai")
    (tmp_path / "contacts.json").write_text('{"Meera": "her key"}')
    return lambda: Book("Balaji", tmp_path, tmp_path)


def test_a_misread_number_goes_to_the_owner_and_not_into_the_books(balaji_misread):
    book = balaji_misread()
    assert book.accounts(settle.Story()) == {}
    assert [(q["claude_read"], q["rupees"]) for q in book.questions] == [(7_000, 60_000)]


def test_the_owners_answer_is_used_and_remembered(balaji_misread):
    book = balaji_misread()
    book.from_notes()
    book.owner_says("saath hazaar dena hai", 60_000)
    assert balaji_misread().accounts(settle.Story()) == {("Balaji", "Meera"): 60_000}  # a new Book, as after a restart


def test_an_owner_who_picked_the_wrong_number_can_still_change_it(balaji_misread):
    book = balaji_misread()
    book.from_notes()
    book.owner_says("saath hazaar dena hai", 7_000)
    assert book.accounts(settle.Story()) == {("Balaji", "Meera"): 7_000}
    book.owner_says("saath hazaar dena hai", 60_000)
    assert book.accounts(settle.Story()) == {("Balaji", "Meera"): 60_000}


def test_a_wrong_number_from_an_owner_ends_in_a_no_and_not_in_a_wrong_deal(agents):
    agents["Meera"].book.from_notes = lambda: {("Meera", "Kaveri"): 42_000, ("Balaji", "Meera"): 7_000}
    with pytest.raises(Refused, match="no ring"):
        agents["Meera"].find_ring()
    assert any("the book of Meera says only ₹7,000" in entry["text"] for entry in agents["Meera"].diary)


@pytest.mark.parametrize("words, rupees", [("something else", 60_000), ("saath hazaar dena hai", -5), ("saath hazaar dena hai", "60000"), ("saath hazaar dena hai", 1.5)])
def test_only_a_real_answer_to_a_real_question_is_taken(balaji_misread, words, rupees):
    book = balaji_misread()
    book.from_notes()
    with pytest.raises(Refused, match="not an answer"):
        book.owner_says(words, rupees)


def read_as(monkeypatch, notes, *entries):
    """What our code makes of `notes` when Claude answers with these (rupees, words)."""
    answer = reader.Notes(entries=[reader.Entry(shop="Kaveri", change="i_owe_more", rupees=rupees, quote=quote) for rupees, quote in entries])
    monkeypatch.setattr(reader, "ask_claude", lambda *_: answer)
    return [(entry["line"], entry["rupees"], entry["sure"]) for entry in reader.read_notes("Meera", notes, {"Kaveri"})]


def test_the_same_purchase_on_two_days_counts_twice_but_one_line_only_once(monkeypatch):
    notes, words = "12 nov kaveri se dhaaga 5,000\n19 nov kaveri se dhaaga 5,000", (5_000, "kaveri se dhaaga 5,000")
    both = [("12 nov kaveri se dhaaga 5,000", 5_000, True), ("19 nov kaveri se dhaaga 5,000", 5_000, True)]
    assert read_as(monkeypatch, notes, words, words) == both
    assert [sure for _, _, sure in read_as(monkeypatch, notes, words, words, words)] == [True, True, False]  # Claude said it once too often


def test_words_that_are_not_in_our_notes_go_to_the_owner(balaji_misread, monkeypatch):
    """One letter copied wrong must not make a debt disappear without a word."""
    book = balaji_misread()
    wrong = reader.Notes(entries=[reader.Entry(shop="Meera", change="i_owe_more", rupees=60_000, quote="staf uniform liya, 60 hazaar")])
    monkeypatch.setattr(reader, "ask_claude", lambda *_: wrong)
    assert book.accounts(settle.Story()) == {} and book.questions[0]["line"] == "staf uniform liya, 60 hazaar"
    book.owner_says("staf uniform liya, 60 hazaar", 60_000)
    assert book.accounts(settle.Story()) == {("Balaji", "Meera"): 60_000}
    book.owner_says("staf uniform liya, 60 hazaar", 0)  # or: leave that out
    assert book.accounts(settle.Story()) == {} and not book.questions


def test_the_owner_hears_about_a_shop_we_have_not_met(network, agents, monkeypatch):
    stranger = reader.Notes(entries=[reader.Entry(shop="Sharma Threads", change="i_owe_more", rupees=900, quote="900")])
    monkeypatch.setattr(reader, "ask_claude", lambda *_: stranger)
    meera = restart(network, "Meera")
    meera.book.notes = "sharma se dhaaga, 900 baki"
    meera.wake_up()
    assert meera.diary[-1]["text"] == "Left out what our notes say about Sharma Threads. We have not met."


@pytest.fixture
def no_key(monkeypatch):
    """The real ask_claude, which without a key can only use the kept answers."""
    monkeypatch.setattr(reader, "ask_claude", REAL_ASK_CLAUDE)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ASK_LIVE", raising=False)


def test_changing_a_number_needs_no_key(no_key):
    note = (reader.ANSWERS.parent / "shops" / "kaveri" / "notes.txt").read_text().replace("50,000", "55,000")
    read = reader.read_notes("Kaveri Fabrics", note, {"Meera Garments", "Balaji Packaging"})
    assert [entry["rupees"] for entry in read] == [55_000, 45_000] and all(entry["sure"] for entry in read)


def test_changing_a_number_works_without_internet_too(no_key, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")  # nobody is there
    test_changing_a_number_needs_no_key(no_key)


def test_new_words_without_a_key_are_refused_in_plain_words(no_key):
    with pytest.raises(Refused, match="Claude cannot be reached"):
        reader.read_notes("Meera Garments", "kaveri se 2 hazaar ka dhaaga liya", {"Kaveri Fabrics"})


def test_a_shop_that_cannot_read_its_notes_says_so_and_stays_open(no_key, network):
    agents = network.owe(*STORY)
    kaveri = agents["Kaveri"]
    del kaveri.book.from_notes
    kaveri.book.entries, kaveri.book.notes, kaveri.book.contacts = None, "naya likha hua, 5 hazaar", {}
    assert "Claude cannot be reached" in kaveri.desk()["trouble"]
    with pytest.raises(Refused, match="cannot read its notes"):
        agents["Meera"].ask("Kaveri", does_it_come_back(agents["Meera"], ["Meera", "Kaveri"]))


# The owner can see what happened

def test_the_diary_says_how_every_deal_ended(network, agents):
    done, refused, stopped = [agents["Meera"].find_ring() for _ in range(3)]
    approve_all(agents, done)
    agents["Kaveri"].owner.say_no(refused["id"])
    agents["Balaji"].owner.stop()
    ring = "Meera > Kaveri > Balaji"
    for agent in agents.values():
        agent.story()
        assert [entry["text"] for entry in agent.diary[-3:]] == [
            f"Done: ₹42,000 is off every bill in {ring}. Nobody paid anything.",
            f"No deal in {ring}: the owner of Kaveri said no.",
            f"No deal in {ring}: the owner of Balaji took back permission.",
        ]


def test_after_a_restart_the_owner_hears_only_what_is_new(network, agents):
    first, second = agents["Meera"].find_ring(), agents["Meera"].find_ring()
    agents["Kaveri"].owner.say_no(first["id"])
    agents["Meera"].story()
    before = len(agents["Meera"].diary)
    agents["Kaveri"].owner.say_no(second["id"])  # while Meera's program is closed
    again = restart(network, "Meera")
    again.story()
    assert [entry["text"] for entry in again.diary[before:]] == ["No deal in Meera > Kaveri > Balaji: the owner of Kaveri said no."]


def test_a_refused_letter_is_in_the_owners_diary(network, agents):
    fake = write_letter(load_key(network.folder / "stranger.key"), "Kaveri", "Meera", {"question": "does this come back?", "path": ["Kaveri", "Meera"], "smallest": 1})
    with pytest.raises(Refused):
        agents["Meera"].answer(fake)
    assert agents["Meera"].diary[-1]["text"] == "Refused a letter that says it is from Kaveri: the signature does not match the key of Kaveri."


def test_a_copied_letter_does_not_work_after_a_restart_either(network, agents):
    balaji = agents["Balaji"]
    letter = write_letter(balaji.key, "Balaji", "Meera", does_it_come_back(balaji, ["Balaji", "Meera"]))
    assert agents["Meera"].answer(letter)
    for meera in (agents["Meera"], restart(network, "Meera")):
        with pytest.raises(Refused, match="already used once"):
            meera.answer(letter)


@pytest.mark.parametrize("name", ["x" * 100_000, "\\ud800", "two\\u2028lines", "two\\nlines"])
def test_a_strangers_rubbish_cannot_break_the_owners_screen_or_a_restart(network, agents, name):
    rubbish = '{"message": {"parts": [{"data": {"from": "%s", "time": NaN, "signature": "00", "body": {}}}]}}' % name
    address = agents["Meera"].profile["address"]
    httpx.post(f"{address}/message:send", content=rubbish, headers={"content-type": "application/json"})
    desk = httpx.get(f"{address}/owner/desk", headers={"Owner-Code": "owner-code"})
    assert desk.status_code == 200 and len(desk.text) < 5_000
    assert restart(network, "Meera").diary == agents["Meera"].diary


def test_a_huge_letter_is_refused_unread(network, agents):
    """Three letters of 25 MB once made every press take ten seconds, because the diary kept them."""
    before = list(agents["Meera"].diary)
    huge = {"message": {"parts": [{"data": {"from": "Kaveri", "body": {"question": "x" * LONGEST_LETTER}}}]}}
    assert httpx.post(f"{agents['Meera'].profile['address']}/message:send", json=huge).status_code == 413
    assert httpx.post(f"{network.record_address}/deal", json={"id": "x" * 2 * LONGEST_LETTER}).status_code == 413
    assert agents["Meera"].diary == before


# Killed in the middle of something

def restart(network, name):
    return type(network.agents[name])(network.folder / name, network.folder / name / "data", network.record_address)


@pytest.mark.parametrize("file", ["diary.jsonl", "bills.json", "last-line.txt"])
def test_a_shop_killed_while_writing_a_file_starts_again(network, agents, file):
    agents["Meera"].find_ring()
    file = network.folder / "Meera" / "data" / file
    half = file.read_text()[:-9]
    file.with_suffix(".new").write_text(half)  # bills.json: killed before the new file took the old one's place
    if file.suffix == ".jsonl":
        file.write_text(half)
    again = restart(network, "Meera")
    assert again.book.bills == agents["Meera"].book.bills
    assert again.diary == agents["Meera"].diary[: len(again.diary)] and len(again.diary) >= len(agents["Meera"].diary) - 1
    again.note("still works")
    assert restart(network, "Meera").diary[-1]["text"] == "still works"


def test_a_record_killed_while_writing_a_line_starts_again(network, agents):
    file, lines = network.record.file, list(network.record.lines)
    file.write_text(file.read_text()[:-9])
    again = type(network.record)(file)
    assert again.lines == lines[:-1]
    again.add("slip", agents["Balaji"].story().slips["Balaji"])
    assert len(type(network.record)(file).lines) == len(lines)


@pytest.mark.parametrize("change", [{"may_cancel_up_to": "lots"}, {"may_cancel_up_to": 1e9}, {"owner": "x" * 3_000}])
def test_a_slip_that_is_not_filled_in_properly_is_refused(agents, change):
    owner = agents["Kaveri"].owner
    owner.profile = {**owner.profile, **change}
    with pytest.raises(Refused):
        owner.start()
    assert agents["Meera"].find_ring()


def test_a_shop_cannot_bury_us_in_made_up_rings(agents):
    kaveri = agents["Kaveri"]
    many = [{"shops": ["Meera", "Kaveri", f"Ghost {n}"], "rupees": 42_000} for n in range(5_000)]
    kaveri.answer = lambda letter: write_letter(kaveri.key, "Kaveri", "Meera", {"rings": many})
    with pytest.raises(Refused, match="no ring"):
        agents["Meera"].find_ring()
    assert len(agents["Meera"].diary) < 100


def test_every_letter_is_in_both_diaries_and_still_carries_its_real_signature(agents):
    agents["Meera"].find_ring()
    letters = [(name, entry["letter"]) for name, agent in agents.items() for entry in agent.diary if entry["letter"]]
    for name, letter in letters:
        assert is_written_by(public_half(agents[letter["from"]].key), letter)
        assert sum(other == letter for _, other in letters) == 2


# A bill can be cancelled only as far as it goes

def test_two_deals_can_share_a_bill_but_never_promise_more_than_is_left(agents):
    first, second = agents["Meera"].find_ring(), agents["Meera"].find_ring()
    for deal, rupees in ((first, 30_000), (second, 20_000)):
        deal |= {"id": f"for-{rupees}", "rupees": rupees}
        agents["Meera"].tell_record("deal", {"deal": deal})
    say_yes(agents["Meera"], "for-30000")
    with pytest.raises(Refused, match="already promised"):
        say_yes(agents["Meera"], "for-20000")
    agents["Kaveri"].owner.say_no("for-30000")
    say_yes(agents["Meera"], "for-20000")


def test_a_seller_must_answer_with_a_number_we_can_use(agents):
    kaveri = agents["Kaveri"]
    for number in ("a lot", 41_000, None, 50_000.5):
        kaveri.answer = lambda letter: write_letter(kaveri.key, "Kaveri", "Meera", {"we_say": number})
        with pytest.raises(Refused, match="did not give a number"):
            bills.agree_with(agents["Meera"], "Kaveri")
