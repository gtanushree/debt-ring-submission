"""The owners' screen: it asks for the code, it remembers what the desks said, and it can begin again without leaving half a network."""

import json
import re
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import attacks
import make_recording
import screen
import start
from keys import Refused, is_written_by
from memory import Memory
from test_ring import STORY

CODE = {"Owner-Code": "owner-code"}


class FakePrograms:
    """The agents of a practice town run inside the test, so here a shop only pretends to be dead."""

    def __init__(self, folders):
        self.running, self.dead = {folder: self.program(folder) for folder in folders}, set()

    def program(self, folder):
        return type("Program", (), {"poll": lambda _: 1 if folder in self.dead else None})()

    def pull_the_plug(self, folder):
        self.dead.add(folder)

    def plug_in(self, folder):
        self.dead.discard(folder)

    def wait_until_open(self, folder):
        pass

    def pull_every_plug(self):
        self.dead.update(self.running)


class Desk:
    """The page, as far as the screen program can see it."""

    def __init__(self, network, monkeypatch, tmp_path, debts=STORY):
        self.agents = network.owe(*debts)
        self.folders = {name.lower(): agent for name, agent in self.agents.items()}
        monkeypatch.setattr(screen, "owner_of", lambda folder: self.folders[folder].owner)
        monkeypatch.setattr(screen, "RECORD_ADDRESS", network.record_address)
        self.programs, self.file, self.begin_again = FakePrograms(self.folders), tmp_path / "story.json", self.wake_everybody
        self.open()

    def open(self):
        profiles = {folder: agent.profile for folder, agent in self.folders.items()}
        app = screen.build(self.programs, profiles, "owner-code", lambda: self.begin_again(), self.file)
        self.page = TestClient(app, headers=CODE, raise_server_exceptions=False)

    def wake_everybody(self):
        self.programs.dead.clear()

    def press(self, address, **body):
        reply = self.page.post(address, json=body)
        return reply.json() if reply.status_code == 200 else reply.json()["refused"]

    def story(self):
        return self.page.get("/story").json()

    def names(self):
        return [moment["name"] for moment in self.story()["moments"]]

    def ask_and_say_yes(self, how_many=3):
        deal = self.press("/find-ring/meera")
        for shop in deal["shops"][:how_many]:
            assert self.press(f"/yes/{shop.lower()}/{deal['id']}") == {"ok": True}
        return deal


@pytest.fixture
def desk(network, monkeypatch, tmp_path):
    return Desk(network, monkeypatch, tmp_path)


def in_the_background(work):
    """Start this now, and give back a function that waits for its answer."""
    answer = []
    thread = threading.Thread(target=lambda: answer.append(work()))
    thread.start()

    def wait():
        thread.join(20)
        return answer[0]

    return wait


# The code

@pytest.mark.parametrize("method, address", [("GET", "/story"), ("GET", "/attacks"), ("GET", "/desk/meera"), ("POST", "/fresh"), ("POST", "/grow/meera"), ("POST", "/stop/meera")])
def test_nothing_works_without_the_owners_code(desk, method, address):
    for code in ({}, {"Owner-Code": "wrong"}):
        reply = TestClient(desk.page.app).request(method, address, headers=code)
        assert (reply.status_code, reply.json()) == (403, {"refused": "only the owner can do this"})
    assert desk.names() == ["open", "number"] and not desk.programs.dead


# What the screen remembers

def test_every_press_is_a_moment_and_growth_is_not(desk):
    desk.ask_and_say_yes()
    assert desk.names() == ["open", "number", "asked", "yes-1", "yes-2", "done"]
    assert desk.press("/grow/meera") == "no ring could be agreed"
    desk.press("/stop/balaji")
    desk.press("/start/balaji")
    assert desk.names()[-2:] == ["stopped", "started"] and desk.story()["growth"] == []


def test_growing_adds_the_next_ring(network, monkeypatch, tmp_path):
    desk = Desk(network, monkeypatch, tmp_path, [*STORY, ("Meera", "Royal", 5_000), ("Royal", "Balaji", 6_000)])
    desk.ask_and_say_yes()
    assert desk.press("/grow/meera") == {"ok": True}
    [step] = desk.story()["growth"]
    assert (step["shops"], step["rupees"]) == (["Meera", "Royal", "Balaji"], 5_000)
    assert step["trust_after"] == min(step["desks"]["meera"]["trust"][shop] for shop in ("Royal", "Balaji"))
    assert desk.names()[-1] == "done"


def test_a_dead_shop_keeps_what_it_said_last(desk):
    said = desk.story()["now"]["desks"]["balaji"]
    desk.press("/plug/balaji/out")
    asleep = desk.story()["now"]["desks"]["balaji"]
    assert asleep == {**said, "asleep": True} and asleep["accounts"]
    desk.press("/plug/balaji/in")
    assert desk.story()["now"]["desks"]["balaji"]["asleep"] is False and desk.names()[-2:] == ["plug-out", "plug-in"]


def test_a_search_that_fails_is_remembered_with_its_reason(desk):
    desk.press("/stop/balaji")
    assert desk.press("/find-ring/meera") == "no ring could be agreed"
    asked = desk.story()["moments"][-1]
    assert (asked["name"], asked["refused"]) == ("asked", "no ring could be agreed")
    assert asked["upto"]["meera"] > asked["since"]["meera"]


def test_the_story_is_still_there_when_the_screen_starts_again(desk):
    desk.ask_and_say_yes(how_many=2)
    before = desk.story()["moments"]
    desk.open()
    assert desk.story()["moments"] == before


def test_a_long_diary_is_remembered_whole(tmp_path):
    """A desk shows only its last 300 lines. The lines before them must not get lost, and none may count twice."""
    diary = [{"time": n} for n in range(200)]
    said = {"diary": [], "roads": [], "questions": [], "claude": {"live": 1, "saved": 0}}
    memory = Memory(tmp_path / "story.json", {"a": {"name": "A", "address": "1"}}, lambda _: {**said, "diary": diary[-300:]}, list)
    for _ in range(3):
        diary += [{"time": len(diary) + n} for n in range(200)]
        moment = memory.add_moment("asked", None)
    assert memory.story["diary"]["a"] == diary and (moment["since"]["a"], moment["upto"]["a"]) == (600, 800)


def test_claudes_answers_are_not_forgotten_with_a_dead_program(tmp_path):
    said, answers = {"roads": [], "questions": ["?"]}, iter([5, 1])
    memory = Memory(tmp_path / "story.json", {"a": {"name": "A", "address": "1"}}, lambda _: {**said, "diary": [], "claude": {"live": next(answers), "saved": 0}}, list)
    assert memory.look("now", None)["claude"]["live"] == 5


def test_the_check_finds_the_digit_it_changed(desk):
    assert desk.press("/check") == "there is no deal on the record yet"
    desk.ask_and_say_yes()
    found = desk.press("/check")
    line = desk.story()["record"][found["bent_line"] - 1]
    assert found["lines"] == len(desk.story()["record"]) and line["kind"] == "deal" and (found["bent_from"], found["bent_to"]) == ("42000", "92000")
    assert "Every owner in it signed" in found["good"][-1] and "was changed" in found["bent"][0]


# The attacks

def test_the_words_on_the_buttons_are_what_the_attacks_do(desk):
    words = desk.page.get("/attacks").json()
    assert list(words) == list(attacks.ATTACKS)
    assert words["fake-reviews"] == f"Open {attacks.FAKE_SHOPS} fake shops" and words["impersonation"] == "Pretend to be Kaveri"


def test_a_second_run_of_an_attack_replaces_the_first(desk, monkeypatch):
    seconds = iter([1, 2, 3])
    monkeypatch.setattr(attacks, "run", lambda name: {"attack": name, "seconds": next(seconds)})
    for name in ("bad-work", "impersonation", "bad-work"):
        desk.press(f"/attack/{name}")
    assert [(report["attack"], report["seconds"]) for report in desk.story()["attacks"]] == [("impersonation", 2), ("bad-work", 3)]


def test_the_report_says_who_owed_whom_in_the_practice_town():
    report = attacks.run("bribed-friend")
    assert [tuple(debt.values()) for debt in report["debts"]] == attacks.DEBTS
    assert {"shops": [attacks.BALAJI, attacks.ROYAL], "rupees": 2_000} in report["roads"]


# Beginning again

def test_begin_again_forgets_everything(desk):
    desk.ask_and_say_yes()
    desk.press("/plug/balaji/out")
    assert desk.press("/fresh") == {"ok": True}
    story = desk.story()
    assert [moment["name"] for moment in story["moments"]] == ["open", "number"]
    assert not any(shop["asleep"] for shop in story["now"]["desks"].values())


def test_while_it_begins_again_looking_waits_and_pressing_is_refused(desk):
    may_go_on, begun = threading.Event(), []

    def slowly():
        begun.append(1)
        may_go_on.wait(20)
        desk.wake_everybody()

    desk.begin_again = slowly
    first = in_the_background(lambda: desk.press("/fresh"))
    while not begun:
        time.sleep(0.01)
    looking = in_the_background(desk.story)
    assert desk.press("/fresh") == desk.press("/stop/meera") == "everything is starting again, so wait a moment"
    may_go_on.set()
    assert first() == {"ok": True} and [moment["name"] for moment in looking()["moments"]] == ["open", "number"]
    assert len(begun) == 1


def test_it_waits_for_a_press_that_is_still_going_on(desk, monkeypatch):
    happened, busy = [], threading.Event()

    def slow_attack(name):
        busy.set()
        time.sleep(0.5)
        happened.append("the attack ended")
        return {"attack": name}

    def begin_again():
        happened.append("began again")
        desk.wake_everybody()

    monkeypatch.setattr(attacks, "run", slow_attack)
    desk.begin_again = begin_again
    attack = in_the_background(lambda: desk.press("/attack/bad-work"))
    busy.wait(20)
    assert desk.press("/fresh") == {"ok": True} and attack()
    assert happened == ["the attack ended", "began again"] and desk.story()["attacks"] == []


def test_if_a_program_does_not_start_the_button_still_works(desk):
    def broken():
        raise Refused("Meera did not open")

    desk.begin_again = broken
    assert desk.press("/fresh") == "Meera did not open"
    desk.begin_again = desk.wake_everybody
    assert desk.press("/fresh") == {"ok": True}


def test_begin_again_stops_every_program_before_it_forgets(monkeypatch, tmp_path):
    programs, happened = start.Programs({}), []
    programs.running = {"record": None, "meera": None}
    data = tmp_path / "data"
    (data / "owners").mkdir(parents=True)
    monkeypatch.setattr(start, "DATA", data)
    monkeypatch.setattr(programs, "pull_the_plug", lambda name: happened.append((name, data.exists())))
    monkeypatch.setattr(start, "start_everything", lambda _: happened.append(("start", data.exists())))
    start.begin_again(programs)
    assert happened == [("record", True), ("meera", True), ("start", False)]


# The recording

def test_the_recorded_stop_and_record_are_from_the_right_moment(monkeypatch):
    monkeypatch.setattr(make_recording, "screen", lambda *_: {})
    moments = [{"name": name, "upto": {"a": n}} for n, name in enumerate(("asked", "yes-1", "yes-2", "done"))]
    run = make_recording.put_together({"now": {}, "check": {"lines": 1}, "record": ["one", "two"], "moments": moments}, {"name": "stopped", "since": {"a": 7}, "upto": {"a": 9}})
    assert run["moments"][-1] == {"name": "stopped", "since": {"a": 2}, "upto": {"a": 2}}
    assert run["record"] == ["one"] and "now" not in run


# The page itself is not Python, so these tests look at its files.

HOME = Path(__file__).parent.parent
# The page finds a few facts by their words in the diary. Whoever changes one of these sentences must change the page too.
SENTENCES = {
    "agent.py": ["say yes within {MINUTES_TO_SIGN} minutes", "Gave up on the ring ", "Refused a letter"],
    "bills.py": ["settles it", "does not settle it", "Checked it: "],
    "loops.py": ["we trust every shop in it with"],
    "words.py": ["please sign our bill"],
    "attacks.py": [" deals of {in_rupees(rupees)}", "Refused: "],
}


def test_the_programs_still_write_the_sentences_that_the_page_looks_for():
    missing = [(file, sentence) for file, sentences in SENTENCES.items() for sentence in sentences if sentence not in (HOME / file).read_text(encoding="utf-8")]
    assert not missing


def test_every_letter_in_the_recording_carries_a_real_signature():
    """Nobody can write or change a letter in recording.js without the key of the shop that sent it."""
    text = (HOME / "page" / "recording.js").read_text(encoding="utf-8")
    run = json.loads(text[text.index("{") : text.rindex("}") + 1])
    keys = {desk["shop"]: desk["key"] for desk in run["moments"][0]["desks"].values()}
    letters = [entry["letter"] for diary in run["diary"].values() for entry in diary if entry.get("letter")]
    assert letters and all(is_written_by(keys[letter["from"]], letter) for letter in letters)


def test_the_page_loads_every_script_that_is_there():
    named = re.findall(r'<script src="([^"]+)"', (HOME / "page" / "index.html").read_text(encoding="utf-8"))
    assert all((HOME / "page" / name).exists() for name in named)
    assert {file.name for file in (HOME / "page").glob("*.js")} <= set(named)


def test_a_change_in_a_page_file_shows_after_one_refresh(desk):
    assert desk.page.get("/index.html").headers["cache-control"] == "no-cache"


def test_if_the_record_is_dead_the_page_still_gets_the_story(desk, monkeypatch):
    desk.ask_and_say_yes(1)
    before = desk.story()
    monkeypatch.setattr(screen, "RECORD_ADDRESS", "http://127.0.0.1:9")  # nobody lives there
    assert desk.story()["moments"] == before["moments"]
