"""A practice town: a real record and real shops, each on its own port, for the tests and the attacks. Claude is never called."""

import socket
import threading
import time

import uvicorn
from nacl.signing import SigningKey

import files
import record
import server
from agent import Agent
from keys import load_key, public_half, write_letter
from owner import Owner
from settle import new_deal
from web import talk


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Town:
    def __init__(self, folder):
        self.folder, self.servers, self.agents = folder, [], {}
        self.record = record.Record(folder / "record.jsonl")
        self.record_address = self.serve(record.build(self.record), free_port())

    def serve(self, app, port):
        web = uvicorn.Server(uvicorn.Config(app, port=port, log_level="error"))
        threading.Thread(target=web.run, daemon=True).start()
        while not web.started:
            time.sleep(0.005)
        self.servers.append(web)
        return f"http://127.0.0.1:{port}"

    def add(self, name, totals, may_cancel_up_to=10_00_000):
        """Open a shop whose notes already say `totals`: (who owes, who is owed) -> rupees."""
        port, folder = free_port(), self.folder / name
        folder.mkdir()
        profile = {"name": name, "owner": f"{name}'s owner", "sells": "things", "address": f"http://127.0.0.1:{port}", "may_cancel_up_to": may_cancel_up_to}
        files.save(folder / "profile.json", profile)
        (folder / "notes.txt").write_text("")
        agent = Agent(folder, folder / "data", self.record_address)
        agent.owner = Owner(load_key(folder / "owner.key"), profile, public_half(agent.key), self.record_address)
        agent.book.from_notes = lambda: totals
        agent.book.entries = []
        self.serve(server.build(agent, "owner-code"), port)
        agent.owner.start()
        self.agents[name] = agent
        return agent

    def owe(self, *debts, **limits):
        """Open every shop in `debts`, a list of (who owes, who is owed, rupees). Both shops agree on each of them."""
        for name in dict.fromkeys(name for owes, owed, _ in debts for name in (owes, owed)):
            totals = {(owes, owed): rupees for owes, owed, rupees in debts if name in (owes, owed)}
            self.add(name, totals, limits.get(name, 10_00_000))
        return self.agents

    def close(self):
        for web in self.servers:
            web.should_exit = True


class FakeShop:
    """A name and two fresh keys. That is all it takes to open one."""

    def __init__(self, name, record_address):
        self.name, self.key, self.record_address = name, SigningKey.generate(), record_address
        profile = {"name": name, "owner": "nobody", "sells": "nothing", "address": "", "may_cancel_up_to": 1_00_000}
        self.owner = Owner(SigningKey.generate(), profile, public_half(self.key), record_address)

    def tell_record(self, action, body):
        talk("the record", "POST", f"{self.record_address}/{action}", json=write_letter(self.key, self.name, "the record", body))


def finish_deal(shops, rupees, deal_id):
    """Put one finished deal on the record, signed by every owner in it. The record cannot know if the goods were real."""
    ring = [shop.name for shop in shops]
    deal = {**new_deal(ring, [f"old bill {n + 1}" for n in range(len(ring))], rupees), "id": deal_id}
    shops[0].tell_record("deal", {"deal": deal})
    for shop in shops:
        shop.owner.sign(deal, "yes")
