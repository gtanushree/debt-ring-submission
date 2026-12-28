"""The owners' screen. It has no facts of its own: everything it shows comes from a shop's own agent or from the record.
What they said after each press is kept by `memory.py`.

In the demo one person plays all four owners, so this program holds all four owners' keys. In real life each owner has
their own screen and their own key. The code in the link keeps other websites from pressing these buttons.
"""

import mimetypes
import time
from pathlib import Path
from threading import Event, Lock

from fastapi import Depends, Header, Request
from fastapi.staticfiles import StaticFiles

import attacks
import check
from keys import Refused
from memory import Memory
from owner import owner_of
from settings import RECORD_ADDRESS, in_rupees
from web import new_app, talk


class Page(StaticFiles):
    """The files of the page. The browser must ask each time whether a file is new, so a change shows after one refresh."""

    def file_response(self, *what, **more):
        reply = super().file_response(*what, **more)
        reply.headers["Cache-Control"] = "no-cache"
        return reply


def change_one_digit(record):
    """Change the first digit of the newest deal in this copy of the record. Returns the number before and after."""
    deals = [line["body"] for line in record if line["kind"] == "deal"]
    if not deals:
        raise Refused("there is no deal on the record yet")
    before = str(deals[-1]["rupees"])
    after = ("9" if before[0] != "9" else "1") + before[1:]
    deals[-1]["rupees"] = int(after)
    return before, after


def build(programs, profiles, owner_code, begin_again, memory_file=Path("data/story.json")):
    answering = Lock()  # one yes at a time: the agent checks, the owner signs, and nothing comes in between
    beginning_again, open_for_work = Lock(), Event()
    open_for_work.set()
    being_answered = []  # one entry for every request we are busy with

    def owner_only(request: Request, code: str = Header(alias="Owner-Code", default="")):
        """Every button and every number below asks for the code. While everything starts again, looking waits and pressing is refused."""
        if code != owner_code:
            raise Refused("only the owner can do this")
        if request.method == "GET":
            open_for_work.wait()
        being_answered.append(request)
        try:
            if not open_for_work.is_set():
                raise Refused("everything is starting again, so wait a moment")
            yield
        finally:
            being_answered.remove(request)

    app = new_app("the screen", dependencies=[Depends(owner_only)])

    def ask_agent(folder, method, page, **what):
        profile = profiles[folder]
        return talk(profile["name"], method, f"{profile['address']}/owner/{page}", wait=90, headers={"Owner-Code": owner_code}, **what)

    def lines():
        return talk("the record", "GET", f"{RECORD_ADDRESS}/lines")

    def owner_name(folder):
        return profiles[folder]["owner"]

    # Looking

    @app.get("/shops")
    def shops():
        return profiles

    @app.get("/attacks")
    def attack_names():
        return attacks.BUTTONS

    @app.get("/desk/{folder}")
    def desk(folder: str):
        """What this one shop knows, from its own agent. If that program is dead, say so."""
        if programs.running[folder].poll() is not None:
            return {"shop": profiles[folder]["name"], "profile": profiles[folder], "asleep": True}
        return ask_agent(folder, "GET", "desk")

    memory = Memory(memory_file, profiles, desk, lines)

    @app.get("/story")
    def story():
        """Everything that happened so far, and in `now` what every desk says at this second. If the record is dead, `now` is what they said last."""
        try:
            memory.look("now", None)
        except Refused:
            pass
        return memory.story

    @app.get("/record")
    def record():
        return lines()

    # An owner presses a button

    @app.post("/find-ring/{folder}")
    def find_ring(folder: str):
        try:
            deal = ask_agent(folder, "POST", "find-ring")
        except Refused as reason:  # why no ring worked is in the diary, and the page shows that too
            memory.add_moment("asked", "Ask around", refused=str(reason))
            raise
        memory.add_moment("asked", "Ask around")
        return deal

    @app.post("/number/{folder}")
    def number(folder: str, body: dict):
        ask_agent(folder, "POST", "number", json=body)
        memory.add_moment("number", in_rupees(body["rupees"]), answered={"folder": folder, "quote": body["quote"], "rupees": body["rupees"]})
        return {"ok": True}

    def say_yes(folder, deal_id):
        with answering:
            owner_of(folder).say_yes(ask_agent(folder, "POST", f"check/{deal_id}"))

    @app.post("/yes/{folder}/{deal_id}")
    def yes(folder: str, deal_id: str):
        say_yes(folder, deal_id)
        case = owner_of(folder).story().deals()[deal_id]
        memory.add_moment("done" if case["state"] == "done" else f"yes-{len(case['yes'])}", f"{owner_name(folder)} says yes")
        return {"ok": True}

    @app.post("/no/{folder}/{deal_id}")
    def no(folder: str, deal_id: str):
        owner_of(folder).say_no(deal_id)
        memory.add_moment("no", f"{owner_name(folder)} says no")
        return {"ok": True}

    @app.post("/stop/{folder}")
    def stop(folder: str):
        owner_of(folder).stop()
        memory.add_moment("stopped", f"{owner_name(folder)} presses Stop")
        return {"ok": True}

    @app.post("/start/{folder}")
    def start(folder: str):
        owner_of(folder).start()
        memory.add_moment("started", f"{owner_name(folder)} presses Start")
        return {"ok": True}

    @app.post("/grow/{folder}")
    def grow(folder: str):
        """Look for the next ring, and let every owner in it say yes."""
        deal = ask_agent(folder, "POST", "find-ring")
        folder_of = {profile["name"]: folder for folder, profile in profiles.items()}
        for shop in deal["shops"]:
            say_yes(folder_of[shop], deal["id"])
        memory.add_growth(deal)
        return {"ok": True}

    @app.post("/fresh")
    def fresh():
        """Stop every program, forget everything and begin again. This screen stays up, and its link stays the same."""
        if not beginning_again.acquire(blocking=False):
            raise Refused("everything is starting again, so wait a moment")
        open_for_work.clear()
        try:
            programs.pull_every_plug()  # so whoever is still busy with a search gets no answer, and gives up at once
            while len(being_answered) > 1:  # the one is us
                time.sleep(0.05)
            begin_again()
            memory.begin()
        finally:
            open_for_work.set()
            beginning_again.release()
        return {"ok": True}

    # Trying to break it

    @app.post("/plug/{folder}/{way}")
    def plug(folder: str, way: str):
        """Kill one shop's program, or start it again and wait until it answers."""
        if way == "out":
            programs.pull_the_plug(folder)
            memory.add_moment("plug-out", f"Pull the plug of {profiles[folder]['name']}")
        else:
            programs.plug_in(folder)
            programs.wait_until_open(folder)
            memory.add_moment("plug-in", "Plug it back in")
        return {"ok": True}

    @app.post("/attack/{name}")
    def attack(name: str):
        report = attacks.run(name)
        memory.add_attack(report)
        return report

    @app.post("/check")
    def check_record():
        """Let the checker read the record, and then a copy in which one digit was changed."""
        real, copy = lines(), lines()
        good, _ = check.check(real)
        before, after = change_one_digit(copy)
        bent, bent_line = check.check(copy)
        found = {"lines": len(real), "good": good, "bent": bent, "bent_line": bent_line, "bent_from": before, "bent_to": after}
        memory.add_check(found)
        return found

    mimetypes.add_type("text/css", ".css")  # on Windows, other programs can change what Python believes here
    app.mount("/", Page(directory=Path(__file__).parent / "page", html=True))
    return app
