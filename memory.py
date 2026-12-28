"""What every desk said after every press, in order. So the page can tell the whole story again after a refresh or a restart."""

from datetime import datetime
from threading import Lock

import files
from keys import Refused
from settings import in_rupees


class Memory:
    """`ask_desk` asks one shop's agent what its owner should see, `ask_record` reads the record."""

    def __init__(self, file, profiles, ask_desk, ask_record):
        self.file, self.profiles, self.ask_desk, self.ask_record = file, profiles, ask_desk, ask_record
        self.one_at_a_time = Lock()
        self.story = files.read(file)
        if not self.story or set(self.story["shops"]) != set(profiles):
            self.begin()

    def begin(self):
        """A new story. The shop with the first address is where the page begins, so it comes first."""
        folders = sorted(self.profiles, key=lambda folder: self.profiles[folder]["address"])
        now = datetime.now()
        self.story = {
            "recorded": f"{now.day} {now:%b %Y, %H:%M}",
            "shops": {folder: self.profiles[folder]["name"] for folder in folders},
            "diary": {folder: [] for folder in folders},
            "moments": [], "growth": [], "record": [], "attacks": [], "check": None,
            "now": {"desks": {}, "claude": {"live": 0, "saved": 0}},
        }
        first = self.add_moment("open", None)
        self.story["roads_before"] = [{"pair": road["shops"], "rupees": road["rupees"]} for road in first["desks"][folders[0]]["roads"]]
        if not any(desk["questions"] for desk in first["desks"].values()):  # nobody has to be asked, so we are one step further
            self.add_moment("number", None)

    def look(self, name, press, **more):
        """Ask every desk again, and the record. `since` and `upto` say which lines of each diary are new since the last time."""
        with self.one_at_a_time:
            since = self.diary_lengths()
            desks = {folder: self.read_desk(folder) for folder in self.story["shops"]}
            # A program that was killed has forgotten how often it asked Claude, so this number may never go down.
            claude = {way: max(before, sum(desk["claude"][way] for desk in desks.values())) for way, before in self.story["now"]["claude"].items()}
            self.story["record"] = [in_short(number, line) for number, line in enumerate(self.ask_record(), start=1)]
            self.story["now"] = {"name": name, "press": press, "since": since, "upto": self.diary_lengths(), "desks": desks, "claude": claude, **more}
            return self.story["now"]

    def read_desk(self, folder):
        """What this shop says now. A shop that does not answer keeps what it said last."""
        try:
            desk = self.ask_desk(folder)
        except Refused:
            desk = {"asleep": True}
        if desk.get("asleep"):
            return {**self.story["now"]["desks"][folder], "asleep": True}
        ours, theirs = self.story["diary"][folder], desk.pop("diary")
        ours += theirs[theirs.index(ours[-1]) + 1 :] if ours and ours[-1] in theirs else theirs
        return {**desk, "asleep": False}

    def diary_lengths(self):
        return {folder: len(diary) for folder, diary in self.story["diary"].items()}

    def add_moment(self, name, press, **more):
        moment = self.look(name, press, **more)
        self.story["moments"].append(moment)
        self.save()
        return moment

    def add_growth(self, deal):
        """One more ring after the story. `trust_after` is what the first shop now trusts the least trusted one with."""
        step = self.look("growth", "Ask again")
        trust = step["desks"][next(iter(self.story["shops"]))]["trust"]
        self.story["growth"].append({**step, "shops": deal["shops"], "rupees": deal["rupees"], "trust_after": min(trust[shop] for shop in deal["shops"][1:])})
        self.save()

    def add_attack(self, report):
        """The newest report of each attack."""
        self.story["attacks"] = [old for old in self.story["attacks"] if old["attack"] != report["attack"]] + [report]
        self.save()

    def add_check(self, found):
        self.story["check"] = found
        self.save()

    def save(self):
        files.save(self.file, self.story)


def in_short(number, line):
    """One line of the record as the page shows it: who it is about, and what it says."""
    kind, body = line["kind"], line["body"]
    if kind == "slip":
        who, says = body["profile"]["name"], f"may cancel up to {in_rupees(body['profile']['may_cancel_up_to'])}"
    elif kind == "deal":
        who, says = body["shops"][0], f"{in_rupees(body['rupees'])} round {', '.join(shop.split()[0] for shop in body['shops'])}"
    elif kind == "caught":
        who, says = body["from"], "was caught in a lie"
    else:
        who, says = body["shop"], ""
    return {"n": number, "kind": kind, "who": who, "says": says, "hash": line["hash"], "time": line["time"]}
