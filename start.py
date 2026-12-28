"""Start the record, every shop's agent and the owners' screen. Press Ctrl+C to stop them all.

    uv run start.py           carry on from last time
    uv run start.py --fresh   forget everything and begin again

This needs no key: it uses the answers Claude gave before, and the screen says so. With a key in a file called .env:

    uv run --env-file .env start.py --live    let Claude read everything again
"""

import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from threading import Lock

import files
import screen
from agent import Agent
from keys import Refused, public_half
from owner import key_of, owner_of
from settings import PAGE_PORT, RECORD_ADDRESS
from town import finish_deal
from web import serve, talk

SHOPS, DATA = Path("shops"), Path("data")
READY = DATA / "ready"  # written when the very first start is complete
FOLDERS = sorted(folder.name for folder in SHOPS.glob("*/"))
PROFILES = {folder: files.read(SHOPS / folder / "profile.json") for folder in FOLDERS}


def look_up(name, shops):
    """Find a shop by a name that somebody typed in one of the files, and say it plainly if there is none."""
    if name not in shops:
        raise Refused(f"no shop is called '{name}'. Look for that name in contacts.txt, papers.json and past-deals.json")
    return shops[name]


# What happened before our story starts. In real life these things are already there.

def sign_old_papers():
    """The return note was signed in November. Here that owner signs it again, with the key this demo made for them."""
    owners = {profile["name"]: owner_of(folder) for folder, profile in PROFILES.items()}
    for file in SHOPS.glob("*/papers.json"):
        papers = files.read(file)
        for paper in papers:
            paper["signature"] = look_up(paper["signed_by"], owners).sign_paper(paper["text"])
        files.save(DATA / file.parent.name / "papers.json", papers)


def write_down_contacts():
    """Shops that trade have met, and wrote down each other's owner key, the way it is printed on a bill book."""
    owner_keys = {profile["name"]: public_half(key_of(profile["owner"])) for profile in PROFILES.values()}
    for folder in FOLDERS:
        names = [line.strip() for line in (SHOPS / folder / "contacts.txt").read_text(encoding="utf-8").splitlines()]
        files.save(DATA / folder / "contacts.json", {name: look_up(name, owner_keys) for name in names if name})


def play_past_deals():
    """Three made-up deals from earlier months, so the shops already know each other. Really signed, by every owner in them."""
    shops = {}
    for folder in FOLDERS:
        agent = Agent(SHOPS / folder, DATA / folder)
        agent.owner = owner_of(folder)
        agent.owner.allow(10_00_000)  # the limit of those months. An owner may allow less today
        shops[agent.name] = agent
    for old in files.read(SHOPS / "past-deals.json", []):
        finish_deal([look_up(name, shops) for name in old["shops"]], old["rupees"], old["id"])
    for agent in shops.values():
        agent.story()  # they have all seen this, so it is not news on the first day


# The programs

class Programs:
    """The record and every shop, each a program of its own, so that any one of them can die alone."""

    def __init__(self, environment):
        self.environment, self.running, self.plugging = environment, {}, Lock()

    def start(self, name, *command):
        self.running[name] = subprocess.Popen([sys.executable, *command], env=self.environment)

    def plug_in(self, folder):
        """Start one shop's program, but never a second one beside it: both would want the same address."""
        with self.plugging:
            if folder not in self.running or self.running[folder].poll() is not None:
                self.start(folder, "server.py", folder, port_of(PROFILES[folder]["address"]))

    def pull_the_plug(self, folder):
        """Not a polite goodbye: the program gets no chance to save anything."""
        self.running[folder].kill()
        self.running[folder].wait()

    def pull_every_plug(self):
        for name in self.running:
            self.pull_the_plug(name)

    def wait_until_open(self, folder):
        shop = PROFILES[folder]
        wait_for(self.running[folder], shop["name"], shop["address"], seconds=90)  # Claude may be reading its notes first
        talk(shop["name"], "GET", f"{shop['address']}/.well-known/agent-card.json")  # if something is wrong, its agent says what

    def stop_all(self):
        for program in self.running.values():
            program.terminate()


def port_of(address):
    return address.rsplit(":")[-1]


def is_taken(address):
    """Is any program listening at this address?"""
    with socket.socket() as probe:
        probe.settimeout(0.5)  # Windows would knock for two seconds at a closed door
        return probe.connect_ex(("127.0.0.1", int(port_of(address)))) == 0


def wait_for(program, name, address, seconds):
    """Wait until this program listens, or until it is clear that it never will."""
    until = time.time() + seconds
    while not is_taken(address):
        if program.poll() is not None or time.time() > until:
            raise Refused(f"{name} did not open")
        time.sleep(0.1)


def start_everything(programs):
    for folder in FOLDERS:
        (DATA / folder).mkdir(parents=True, exist_ok=True)
    sign_old_papers()
    write_down_contacts()

    programs.start("record", "record.py", str(DATA / "record.jsonl"), port_of(RECORD_ADDRESS))
    wait_for(programs.running["record"], "the record", RECORD_ADDRESS, seconds=60)
    if not READY.exists():
        play_past_deals()
        READY.touch()
    for folder in FOLDERS:
        owner = owner_of(folder)
        if not owner.has_pressed_stop():  # a restart must not undo a Stop
            owner.start()

    for folder in FOLDERS:
        programs.plug_in(folder)
    for folder, shop in PROFILES.items():
        programs.wait_until_open(folder)
        print(f"{shop['name']} is open at {shop['address']}", flush=True)
    (DATA / "owner-code.txt").write_text(programs.environment["OWNER_CODE"])  # for play.py


def begin_again(programs):
    """Stop every program, forget everything and start as if for the first time. The button on the screen does this."""
    programs.pull_every_plug()
    shutil.rmtree(DATA, ignore_errors=True)
    start_everything(programs)


def look_for_mistakes():
    """What often goes wrong before a start, in plain words."""
    for field in ("name", "address"):
        if len({profile[field] for profile in PROFILES.values()}) < len(PROFILES):
            raise SystemExit(f"Two shops have the same {field}. Look in their profile.json.")
    addresses = [RECORD_ADDRESS, f"http://127.0.0.1:{PAGE_PORT}", *(profile["address"] for profile in PROFILES.values())]
    if taken := ",".join(port_of(address) for address in addresses if is_taken(address)):
        raise SystemExit(f"Something is already running on port {taken}, maybe an old Debt Ring. Press Ctrl+C in its window. "
                         f"If that window is gone, this ends it (on Windows, end Python in the Task Manager):\n\n    kill $(lsof -ti tcp:{taken} -sTCP:LISTEN)\n")


if __name__ == "__main__":
    look_for_mistakes()
    if "--fresh" in sys.argv or not READY.exists():  # a first start that was cut short has only half the old deals
        shutil.rmtree(DATA, ignore_errors=True)

    # In real life every owner has their own code and their own screen. In the demo one person plays all four.
    owner_code = secrets.token_hex(8)
    programs = Programs({**os.environ, "OWNER_CODE": owner_code, "ASK_LIVE": "yes" if "--live" in sys.argv else ""})
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())
    try:
        start_everything(programs)
        print(f"\nOpen the screen:  http://127.0.0.1:{PAGE_PORT}/#{owner_code}\nOr play the story here, in another window:  uv run play.py\n", flush=True)
        serve(screen.build(programs, PROFILES, owner_code, lambda: begin_again(programs)), PAGE_PORT)
    except KeyboardInterrupt:
        pass
    except (Refused, OSError, ValueError) as reason:
        raise SystemExit(f"Could not start: {reason}. Undo your last change, or begin again with:  uv run start.py --fresh")
    finally:
        programs.stop_all()
