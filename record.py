"""The shared record: who has joined, every deal, every owner's yes or no, and every proven lie.

Lines are only ever added. Each line carries the fingerprint of the line before it,
so changing an old line breaks every line after it and any agent can notice.
The record holds no private keys. It sees who is in a ring and how much is cancelled, never the notes, bills or papers.
"""

import sys
import time
from pathlib import Path
from threading import Lock

from fastapi.responses import JSONResponse

import files
import settle
from keys import Refused, as_bytes, fingerprint, is_signed, open_letter
from settings import LONGEST_LETTER, MINUTES_TO_SIGN
from web import new_app, serve


def looks(name):
    """Two names that look the same come out the same. Capitals, spaces and dots do not count, and l, i and 1 are one letter."""
    letters = "".join(letter for letter in name.lower() if letter.isalnum())
    for one, other in (("rn", "m"), ("vv", "w"), ("0", "o"), ("1", "l"), ("i", "l")):
        letters = letters.replace(one, other)
    return letters


class Record:
    def __init__(self, file):
        self.file = file
        self.lines = files.read_lines(file)
        self.story = settle.Story(self.lines)
        self.names = {looks(name): name for name in self.story.slips}
        self.seen = set()
        self.lock = Lock()  # one change at a time, so two last signatures cannot race

    def add(self, kind, body):
        line = {"time": max(time.time(), self.story.clock), "kind": kind, "body": body, "previous": self.story.newest}
        line["hash"] = fingerprint(line)
        self.story.play(line)  # first, so that a line nobody can play is never written down
        files.add_line(self.file, line)
        self.lines.append(line)

    def read(self, letter):
        """Check which agent wrote this letter. Returns the shop's name and what it says."""
        shop = letter.get("from")
        if reason := self.story.silenced(shop):
            raise Refused(reason)
        return shop, open_letter(letter, shop, "the record", self.story.slips[shop]["public_key"], self.seen)

    def add_slip(self, slip):
        """A new shop, a new limit, a Stop or a Start. They are all a slip, and only the owner can sign one."""
        name = slip["profile"]["name"]
        if type(name) is not str or not name.isascii() or not name.isprintable() or looks(name) in ("", "therecord", "everyone"):
            raise Refused("a shop cannot use that name")
        if len(as_bytes(slip)) > 2_000:
            raise Refused("that slip is too long")
        if self.names.get(looks(name), name) != name:
            raise Refused(f"that name looks just like {self.names[looks(name)]}")
        if not self.story.counts(slip):
            raise Refused(f"only the owner of {name} can sign a new slip for it. This one has a different key, is an old one, or is not filled in properly")
        self.add("slip", slip)
        self.names[looks(name)] = name

    def open_deal(self, letter):
        shop, body = self.read(letter)
        deal = body["deal"]
        if problem := settle.badly_drawn(deal):
            raise Refused(problem)
        if shop not in deal["shops"]:
            raise Refused("you are not in that ring")
        if deal["id"] in self.story.cases:
            raise Refused("that deal is already here")
        if deal["sign_before"] > time.time() + MINUTES_TO_SIGN * 60:
            raise Refused("the deadline is too far away")
        if problem := self.story.not_allowed(deal):
            raise Refused(problem)
        self.add("deal", deal)

    def add_answer(self, body):
        """An owner says yes or no to one exact deal."""
        shop, answer, case = body["shop"], body["answer"], self.story.deals().get(body["deal"])
        if not case or shop not in case["deal"]["shops"] or answer not in ("yes", "no"):
            raise Refused("there is no such deal for this shop")
        if case["state"] != "open":
            raise Refused(f"this deal is {case['state']}")
        if not is_signed(self.story.slips[shop]["owner_key"], {answer: case["deal"]}, body["signature"]):
            raise Refused("that signature is not for this deal, or not from the owner")
        if answer == "no" or shop not in case["yes"]:
            self.add(answer, {"deal": body["deal"], "shop": shop, "signature": body["signature"]})

    def add_proof(self, letter):
        """An agent hands in a letter that proves its own writer lied. We check that ourselves, and take each letter only once."""
        _, body = self.read(letter)
        proof = body["letter"]
        if not self.story.lie_in(proof):
            raise Refused("that letter does not prove a lie")
        if proof["signature"] in self.story.proofs:
            raise Refused("that letter is already on the record")
        self.add("caught", proof)


def build(record):
    app = new_app("the record", max_body_size=2 * LONGEST_LETTER)  # a whole letter that proves a lie must fit in
    actions = {"slip": record.add_slip, "deal": record.open_deal, "answer": record.add_answer, "caught": record.add_proof}

    @app.get("/open")
    def is_open():
        return {"open": True}

    @app.get("/lines")
    def lines(after: str = ""):
        """The lines after the one with this fingerprint. If we have no such line, everything."""
        places = [n for n, line in enumerate(record.lines, start=1) if line["hash"] == after]
        return JSONResponse(record.lines[places[0]:] if places else record.lines)

    @app.post("/{action}")
    def act(action: str, letter: dict):
        if action not in actions:
            raise Refused(f"the record cannot {action}")
        with record.lock:
            actions[action](letter)
        return {"ok": True}

    return app


if __name__ == "__main__":
    try:
        record = Record(Path(sys.argv[1]))
    except Refused as reason:
        raise SystemExit(f"The record does not open: {reason}.")
    serve(build(record), int(sys.argv[2]))
