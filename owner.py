"""One shop's owner: the person, not the agent. A shop's own program, server.py, never loads its owner's key.

The owner signs three things: a slip, which says what the agent may do and until when, a yes or no to each deal, and
papers such as a return note. Stop is just a new slip that allows nothing. The newest slip wins.
In the demo one person plays all the owners, so start.py and screen.py do hold their keys.
"""

import time
from pathlib import Path

import files
from keys import Refused, load_key, public_half, sign
from settings import DAYS_A_SLIP_LASTS, RECORD_ADDRESS
from settle import Story
from web import talk


class Owner:
    def __init__(self, key, profile, agent_key, record_address=RECORD_ADDRESS):
        self.key, self.profile, self.agent_key, self.record_address = key, profile, agent_key, record_address

    def tell_record(self, action, body):
        talk("the record", "POST", f"{self.record_address}/{action}", json=body)

    def story(self):
        return Story(talk("the record", "GET", f"{self.record_address}/lines"))

    def allow(self, rupees):
        """Sign a new slip: this agent may work for me, on deals up to this amount, until this day."""
        slip = {
            "profile": {**self.profile, "may_cancel_up_to": rupees},
            "public_key": self.agent_key,
            "owner_key": public_half(self.key),
            "signed_at": time.time(),
            "until": time.time() + DAYS_A_SLIP_LASTS * 24 * 60 * 60,
        }
        self.tell_record("slip", {**slip, "signature": sign(self.key, slip)})

    def start(self):
        self.allow(self.profile["may_cancel_up_to"])

    def stop(self):
        self.allow(0)

    def has_pressed_stop(self):
        story, name = self.story(), self.profile["name"]
        return name in story.slips and story.limit(name) == 0

    def find(self, deal_id):
        """A deal as it stands on the record."""
        case = self.story().deals().get(deal_id)
        if not case:
            raise Refused("there is no such deal")
        return case["deal"]

    def say_yes(self, checked):
        """`checked` is the deal our agent looked at. We sign only if the record shows us the very same one."""
        if self.find(checked["id"]) != checked:
            raise Refused("the record shows us another deal than it showed our agent")
        self.sign(checked, "yes")

    def sign_paper(self, text):
        return sign(self.key, {"paper": text})

    def say_no(self, deal_id):
        self.sign(self.find(deal_id), "no")

    def sign(self, deal, answer):
        self.tell_record("answer", {"deal": deal["id"], "shop": self.profile["name"], "answer": answer, "signature": sign(self.key, {answer: deal})})


def key_of(name):
    """One owner has one key, however many shops they own."""
    return load_key(Path("data") / "owners" / f"{name}.key")


def owner_of(folder):
    """The owner of a demo shop."""
    profile = files.read(Path("shops") / folder / "profile.json")
    return Owner(key_of(profile["owner"]), profile, public_half(load_key(Path("data") / folder / "private.key")))
