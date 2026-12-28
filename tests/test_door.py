"""The front door of the live version, online/door.py. Every network in here is a real one, started by start.py in a folder of its own."""

import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import screen
from start import is_taken
from town import free_port

sys.path.insert(0, str(Path(screen.__file__).parent / "online"))

import door

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the door runs in a Linux container. It ends six programs at once, in a way that Windows does not have")


class Street:
    """A door, everybody who comes by, and the ports of all networks so far. Nobody else on this computer uses them."""

    def __init__(self, folder, monkeypatch):
        self.ports = []
        monkeypatch.setattr(door, "port_in", self.any_port)
        self.house = door.House(folder)
        self.page = TestClient(door.build(self.house, "password"), headers={"Door-Key": "password"}, raise_server_exceptions=False)

    def any_port(self, place, port):
        self.ports.append(str(free_port()))
        return self.ports[-1]

    def move_in(self):
        said = self.page.post("/live").json()
        return said.get("code") or said["refused"]

    def press(self, code, address):
        reply = self.page.post(address, headers={"Owner-Code": code})
        return reply.json() if reply.status_code == 200 else reply.json()["refused"]

    def moments(self, code):
        return [moment["name"] for moment in self.page.get("/story", headers={"Owner-Code": code}).json()["moments"]]

    def nobody_else_moves_in(self, monkeypatch):
        monkeypatch.setattr(door, "PLACES", 0)

    def wait_until(self, is_so):
        until = time.time() + 60
        while not is_so():
            assert time.time() < until
            time.sleep(0.1)


@pytest.fixture
def street(tmp_path, monkeypatch):
    """Open the door with this many places."""
    opened = []

    def open_door(places):
        monkeypatch.setattr(door, "PLACES", places)
        opened.append(Street(tmp_path, monkeypatch))
        return opened[0]

    yield open_door
    opened[0].house.close()


def test_every_visitor_has_a_network_of_their_own(street, monkeypatch):
    street = street(places=2)
    first, second = street.move_in(), street.move_in()
    assert street.press(first, "/stop/kaveri") == {"ok": True}
    assert street.moments(first) == ["open", "stopped"] and street.moments(second) == ["open"]

    assert street.move_in() == "All 2 networks are taken right now. Please try again in a few minutes."
    assert street.page.get("/health", headers={"Door-Key": ""}).json() == {"places": 2, "taken": 2}

    assert "switched off" in street.press("another code", "/stop/kaveri") and "switched off" in street.press("", "/stop/kaveri")
    assert street.page.post("/stop/kaveri", headers={"Owner-Code": second, "Door-Key": "a guess"}).json() == {"refused": "this door only opens for our own page"}
    assert street.page.post("/live", headers={"Door-Key": ""}).json() == {"refused": "this door only opens for our own page"}
    assert street.page.post("/check", headers={"Door-Key": ""}, json=[0] * 50_000).status_code == 413  # nobody even reads all of it
    assert street.press(second, "/facts.js") == street.press(second, "/desk/../facts.js") == "there is no such button"
    assert street.moments(second) == ["open"]

    while street.house.find(second).free_hands.acquire(blocking=False):  # as if this visitor pressed a lot of buttons at once
        pass
    assert street.press(second, "/check") == "that is too much at once, so wait a moment"
    assert "lines" in street.press(first, "/check")

    street.nobody_else_moves_in(monkeypatch)
    monkeypatch.setattr(door, "MUST_GO", 0)  # so now both of them were quiet for too long
    street.wait_until(lambda: not any(is_taken(port) for port in street.ports) and not list(street.house.folder.glob("place-*")))
    assert "switched off" in street.press(first, "/check") and "switched off" in street.press(second, "/check")


def test_who_seems_to_have_left_makes_room_and_so_does_a_network_that_dies(street, monkeypatch):
    monkeypatch.setattr(door, "SECONDS_TO_OPEN", 0)
    street = street(places=1)
    assert street.move_in() == "Our server could not start a network. Please try again in a minute."
    monkeypatch.setattr(door, "SECONDS_TO_OPEN", 60)
    street.wait_until(lambda: street.house.next_one() and street.house.next_one().code)

    first, ports = street.move_in(), street.ports[-6:]
    assert street.moments(first) == ["open"] and all(is_taken(port) for port in ports)
    monkeypatch.setattr(door, "MAY_GO", 0)
    second = street.move_in()
    assert street.moments(second) == ["open"] and "switched off" in street.press(first, "/check")
    assert not any(is_taken(port) for port in ports)

    street.nobody_else_moves_in(monkeypatch)
    street.house.find(second).program.kill()  # only start.py. The five programs that it started live on
    street.wait_until(lambda: not any(is_taken(port) for port in street.ports) and not street.house.networks)


def test_the_door_knows_every_button_of_the_screen():
    addresses = re.findall(r'@app\.\w+\("/(.+)"\)', Path(screen.__file__).read_text(encoding="utf-8"))
    assert len(addresses) > 10 and all(door.ADDRESSES.fullmatch(re.sub(r"{\w+}", "word", address)) for address in addresses)


def test_the_door_is_never_too_busy_to_say_that_it_is_well():
    assert door.PLACES * door.PRESSES_AT_ONCE < 40  # so many threads has the door. If /health does not answer, Amazon starts the container again


def test_every_place_has_its_own_ports_in_the_same_order(monkeypatch):
    ports = [door.port_in(place, port) for place in range(door.PLACES) for port in range(8000, 8011)]
    assert ports == sorted(set(ports)) and max(ports) < 32768


def test_without_a_password_the_door_does_not_open():
    program = subprocess.run([sys.executable, door.__file__], env={**os.environ, "DOOR_KEY": ""}, capture_output=True, encoding="utf-8")
    assert program.returncode == 1 and "Choose a password" in program.stderr
