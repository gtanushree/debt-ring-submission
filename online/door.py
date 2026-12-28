"""The front door of the live version. Every visitor gets a network of their own: a record, a screen and four shops.

A network is a copy of this project in its own folder, on its own ports, started by the same start.py as on a laptop.
So nobody can see or disturb somebody else's. The door starts networks in advance, sends every press to the right one,
and switches off the ones that nobody uses any more.

    DOOR_KEY=... python online/door.py     opens on port 8080, for everybody who knows that password
"""

import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import suppress
from pathlib import Path
from threading import Event, Lock, Semaphore, Thread
from typing import Any

import httpx
import uvicorn
from fastapi import Body, Depends, Header, Request, Response
from fastapi.responses import JSONResponse

PROJECT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT))  # the files we share with the other programs are one folder up

from keys import Refused
from web import client, new_app

PLACES = 5                         # each network needs up to 280 MB, and our server has 2 GB
MAY_GO, MUST_GO = 5 * 60, 20 * 60  # seconds without a request: then it goes if somebody needs the place, or in any case
SECONDS_TO_OPEN = 180              # normally it takes less than ten, but a start that is only slow must not be thrown away
PRESSES_AT_ONCE = 6                # from one visitor. The door has 40 threads for everybody, and 5 x 6 leaves some free for /health
# The addresses of screen.py. Not its files: the page comes from Cloudflare.
ADDRESSES = re.compile(r"shops|attacks|story|record|check|fresh|(desk|find-ring|number|stop|start|grow|attack)/[\w-]+|(yes|no|plug)/[\w-]+/[\w-]+")

waking_up = Lock()  # one network at a time, because six programs that start need the whole processor


def port_in(place, port):
    """8001 becomes 20001 in the first place and 20101 in the second. From 32768 on, Linux could give a port to somebody else."""
    return port + 12_000 + 100 * place


class Network:
    """One copy of the project, and the start.py that runs it."""

    def __init__(self, folder, place):
        self.folder, self.place = folder, place
        self.program = self.address = self.code = None  # until it is open
        self.tried = Event()  # we tried to open it, and it worked if there is a code
        self.has_visitor = False
        self.last_request = time.time()
        self.free_hands = Semaphore(PRESSES_AT_ONCE)

    def open(self):
        """Start it, and wait until its screen answers. The link that start.py prints holds the address and the owner's code."""
        with waking_up:
            try:
                self.copy_project()
                said = self.folder / "start.log"
                with said.open("w") as log:  # a group of its own, so that we can end all six programs at once. They need no password and no key
                    self.program = subprocess.Popen([sys.executable, "start.py", "--fresh"], cwd=self.folder, stdout=log, stderr=log,
                                                    start_new_session=True, env={**os.environ, "DOOR_KEY": "", "ANTHROPIC_API_KEY": ""})
                until = time.time() + SECONDS_TO_OPEN
                while not self.code and self.program.poll() is None and time.time() < until:
                    time.sleep(0.1)
                    if link := re.search(r"(http://127\.0\.0\.1:\d+)/#(\w+)", said.read_text(encoding="utf-8")):
                        with suppress(httpx.HTTPError):  # the link is printed a moment before the screen opens
                            client.get(link[1])
                            self.address, self.code = link.groups()
                if not self.code:
                    print(f"A network did not open:\n{said.read_text(encoding='utf-8')}", flush=True)
            finally:
                self.tried.set()

    def copy_project(self):
        shutil.copytree(PROJECT, self.folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("data", "tests", "research", "online", ".*", "__pycache__"))
        for file in [self.folder / "settings.py", *self.folder.glob("shops/*/profile.json")]:
            moved = re.sub(r"(127\.0\.0\.1:|PAGE_PORT = )(\d+)", lambda found: f"{found[1]}{port_in(self.place, int(found[2]))}", file.read_text(encoding="utf-8"))
            file.write_text(moved, encoding="utf-8")

    def is_dead(self):
        return self.tried.is_set() and (not self.code or self.program.poll() is not None)

    def quiet_for(self):
        return time.time() - self.last_request

    def switch_off(self):
        """Not a polite goodbye: all six programs end at once, and their folder goes too."""
        self.tried.wait()  # if it is still opening, we first let it finish
        if self.program:
            with suppress(ProcessLookupError):  # they were gone already
                os.killpg(self.program.pid, signal.SIGKILL)
            self.program.wait()
        shutil.rmtree(self.folder, ignore_errors=True)  # should a file stay behind, that does no harm: the next network here starts fresh


class House:
    """All the networks: who moves in, and who has to go."""

    def __init__(self, folder):
        self.folder, self.networks, self.changing, self.is_open = folder, {}, Lock(), True
        Thread(target=self.look_after, daemon=True).start()

    def look_after(self):
        while True:
            with self.changing:
                if not self.is_open:
                    return
                self.tidy_up()
            time.sleep(1)

    def tidy_up(self):
        """Switch off what died and what was quiet for too long. Then fill every empty place, long before a visitor needs it:
        a start takes the whole processor for some seconds, and then the agents of everybody else are slow."""
        for place, network in list(self.networks.items()):
            if network.is_dead() or (network.has_visitor and network.quiet_for() > MUST_GO):
                self.networks.pop(place).switch_off()
        for place in range(PLACES):
            if place not in self.networks:
                network = self.networks[place] = Network(self.folder / f"place-{place}", place)
                Thread(target=network.open, daemon=True).start()

    def next_one(self):
        """A network that nobody lives in, if there is one. Better one that is open already."""
        empty = [network for network in self.networks.values() if not network.has_visitor]
        open_already = [network for network in empty if network.code]
        return next(iter(open_already or empty), None)

    def welcome(self):
        """Give a visitor a network. In a full house, whoever seems to have left must go first."""
        with self.changing:
            self.tidy_up()
            if not self.next_one():
                quietest = min(self.networks.values(), key=lambda network: network.last_request)
                if quietest.quiet_for() < MAY_GO:
                    raise Refused(f"All {PLACES} networks are taken right now. Please try again in a few minutes.")
                self.networks.pop(quietest.place).switch_off()
                self.tidy_up()
            network = self.next_one()
            network.has_visitor, network.last_request = True, time.time()
        network.tried.wait()
        if not network.code:
            raise Refused("Our server could not start a network. Please try again in a minute.")
        return network.code

    def find(self, code):
        return next((network for network in list(self.networks.values()) if network.code == code), None)

    def close(self):
        with self.changing:
            self.is_open = False
            for network in self.networks.values():
                network.switch_off()


def build(house, door_key):
    # A press is short. It is read before anybody asks for the password, so without a limit a stranger could fill our memory.
    app = new_app("the door", max_body_size=20_000)

    def worker_only(key: str = Header(alias="Door-Key", default="")):
        """Our Worker at Cloudflare knows the password. Nobody else can use this door, even if they find it."""
        if not secrets.compare_digest(key.encode(), door_key.encode()):
            raise Refused("this door only opens for our own page")

    @app.get("/health")
    @app.get("/live", dependencies=[Depends(worker_only)])  # the page asks this before it offers to run live
    def how_full():
        return {"places": PLACES, "taken": sum(network.has_visitor for network in list(house.networks.values()))}

    @app.post("/live", dependencies=[Depends(worker_only)])
    def live():
        return {"code": house.welcome()}

    @app.api_route("/{address:path}", methods=["GET", "POST"], dependencies=[Depends(worker_only)])
    def pass_on(address: str, request: Request, what: Any = Body(default=None), code: str = Header(alias="Owner-Code", default="")):
        """A visitor looks at something, or presses a button. The screen program of their own network answers."""
        network = house.find(code)
        if not network:  # 410 means gone. Then the page offers a new one
            return JSONResponse({"refused": "This network is switched off. That happens when nobody uses it for a while."}, status_code=410)
        if not ADDRESSES.fullmatch(address):
            raise Refused("there is no such button")
        if not network.free_hands.acquire(blocking=False):
            raise Refused("that is too much at once, so wait a moment")
        network.last_request = time.time()
        try:  # for a minute, because the Worker does not wait longer
            reply = client.request(request.method, f"{network.address}/{address}", headers={"Owner-Code": code}, json=what, timeout=60)
        except httpx.HTTPError:
            raise Refused("your network did not answer") from None
        finally:
            network.free_hands.release()
        return Response(reply.content, reply.status_code, media_type="application/json")

    return app


if __name__ == "__main__":
    if not os.environ.get("DOOR_KEY"):
        raise SystemExit("Choose a password and put it in DOOR_KEY. Our Worker at Cloudflare must know the same one.")
    house = House(Path(tempfile.mkdtemp()))
    try:
        # The load balancer before us keeps a connection for a minute. We keep it longer, so it never uses one that we just closed.
        uvicorn.run(build(house, os.environ["DOOR_KEY"]), host="0.0.0.0", port=8080, log_level="warning", timeout_keep_alive=75)
    finally:
        house.close()
