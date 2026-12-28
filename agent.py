"""One shop's agent. It runs on its own, keeps its own key and its own accounts, and answers to one owner.

It can talk and agree bills, but only while its owner's slip allows it. It cannot approve a deal: owner.py does that.
"""

import time
from threading import Lock

import bills
import files
import loops
import trust
import words
from a2a_format import in_a2a_format, letter_inside, what_it_says
from book import Book
from keys import Refused, load_key, open_letter, write_letter
from settings import LETTER_IS_FRESH_FOR, MINUTES_TO_SIGN, RECORD_ADDRESS, SECONDS_TO_ANSWER, in_rupees
from settle import Story, covers, new_deal
from web import talk

# What another agent may ask us: what the question must hold, and the function that answers it.
QUESTIONS = {
    "does this come back?": ({"path": list, "smallest": int, "ticket": dict}, loops.carry_on_searching),
    "sign our bill": ({"bill": dict}, bills.sign_our_bill),
    "agree your bill": ({"ring": list, "receipt": dict}, bills.carry_on_agreeing),
}


class Agent:
    def __init__(self, shop_folder, data_folder, record_address=RECORD_ADDRESS):
        data_folder.mkdir(parents=True, exist_ok=True)
        self.profile = files.read(shop_folder / "profile.json")
        self.name = self.profile["name"]
        self.key = load_key(data_folder / "private.key")
        self.book = Book(self.name, shop_folder, data_folder)
        self.record_address = record_address
        self.so_far, self.told = Story(), 0  # what the record told us up to now, and how much of it our owner has heard
        self.last_line = data_folder / "last-line.txt"  # the fingerprint of that line, for after a restart
        self.diary_file = data_folder / "diary.jsonl"
        self.diary = files.read_lines(self.diary_file)
        self.met = {}     # the shops our last search came across: each one's profile, and what we trust it with
        self.offers = []  # the rings our last search brought back, best first
        self.seen = {entry["letter"]["signature"] for entry in self.diary if entry["letter"]}  # every letter works once, also after a restart
        self.signing, self.writing, self.reading = Lock(), Lock(), Lock()  # each lets one thing happen at a time

    def note(self, text, letter=None):
        """What happened and why, for the owner. Kept in a file, so a restart does not wipe it."""
        text = text.encode(errors="replace").decode()  # a stranger's name may hold half a character, which no screen can show
        entry = {"time": time.time(), "shop": self.name, "text": text, "letter": letter}
        with self.writing:
            files.add_line(self.diary_file, entry)
            self.diary.append(entry)

    def wake_up(self):
        """Before we open: read our notes, and tell the owner how that went."""
        self.note("Woke up again. Read our diary, our bills and the record." if self.diary else "Opened for the first time.")
        self.book.from_notes()
        if self.book.trouble:
            self.note(f"We cannot read our notes: {self.book.trouble}.")
        else:
            waiting = len(self.book.questions)
            unclear = f"{waiting} of them waits for our owner." if waiting else "Every one is clear."
            self.note(f"Read our notes. {len(self.book.entries)} lines are about other shops. {unclear}")
        if self.book.not_met:
            self.note(f"Left out what our notes say about {' and '.join(self.book.not_met)}. We have not met.")

    # Talking to the record

    def story(self):
        """Read on from the last line we saw. Everything we ever saw must still be there."""
        with self.reading:
            seen = self.last_line.read_text() if self.last_line.exists() else ""
            new = talk("the record", "GET", f"{self.record_address}/lines", params={"after": self.so_far.newest})
            if seen not in [self.so_far.newest, *(line["hash"] for line in new)]:
                raise Refused("someone has tampered with the record")
            for line in new:
                self.so_far.play(line)
                if line["hash"] == seen or not self.diary:  # up to here it is old news
                    self.told = len(self.so_far.happened)
            self.last_line.write_text(self.so_far.newest)
            for what, about in self.so_far.happened[self.told:]:
                self.tell_the_news(what, about)
            self.told = len(self.so_far.happened)
            return self.so_far

    def tell_the_news(self, what, about):
        """A deal of ours ended, or a shop was caught. Our owner reads it here first."""
        if what == "caught":
            self.note(f"{about} lied about a job, and its own letter proves it. Every road to it is gone.")
        elif self.name in about["shops"]:
            ring = " > ".join(about["shops"])
            if what == "done":
                self.note(f"Done: {in_rupees(about['rupees'])} is off every bill in {ring}. Nobody paid anything.")
            else:
                self.note(f"No deal in {ring}: {what}.")

    def pen(self):
        """Our key, but only while our owner's slip allows it. Every signature we make starts here, so Stop means silence."""
        if reason := self.story().silenced(self.name):
            raise Refused(reason)
        return self.key

    def tell_record(self, action, body):
        letter = write_letter(self.pen(), self.name, "the record", body)
        # If we stop waiting, the letter is already too old to be used.
        talk("the record", "POST", f"{self.record_address}/{action}", wait=LETTER_IS_FRESH_FOR, json=letter)

    # Talking to other agents

    def look_up(self, shop):
        """Find a shop on the record, and check that it is the shop we know and not a stranger using its name."""
        story = self.story()
        if reason := story.silenced(shop):
            raise Refused(reason)
        slip = story.slips[shop]
        if self.book.contacts.get(shop, slip["owner_key"]) != slip["owner_key"]:
            raise Refused(f"this is not the {shop} we know: its owner has a different key")
        return slip

    def read_profile(self, shop):
        """Open a shop's public page before we deal with it. It must show the very slip its owner signed for the record."""
        slip = self.look_up(shop)
        can, shown = what_it_says(talk(shop, "GET", f"{slip['profile']['address']}/.well-known/agent-card.json", wait=2))
        if shown != slip:
            raise Refused("its public profile is not the one its owner signed")
        if "sign our bill" not in can:
            raise Refused("its agent cannot sign bills")
        return {**slip["profile"], "can": can}

    def ask(self, shop, body, wait=SECONDS_TO_ANSWER):
        """Send another agent a signed letter and return its answer. Letters travel in A2A's message format."""
        slip = self.look_up(shop)
        letter = write_letter(self.pen(), self.name, shop, body)
        self.note(f"Asked {shop}: {words.of_question(body)}", letter)
        message = {"json": in_a2a_format(letter, "ROLE_USER"), "headers": {"A2A-Version": "1.0"}}
        reply = letter_inside(talk(shop, "POST", f"{slip['profile']['address']}/message:send", wait, **message))
        answer = open_letter(reply, shop, self.name, slip["public_key"], self.seen)
        if type(answer) is not dict:
            raise Refused(f"{shop} sent something we cannot read")
        self.note(f"{shop} answered: {words.of_answer(answer)}", reply)
        if lie := self.story().lie_in(reply):
            self.tell_record("caught", {"letter": reply})
            raise Refused(f"{lie}. Its own letter is now on the record")
        return answer

    def answer(self, letter):
        """Someone wrote to us. Check who they are before reading a word."""
        sender = letter["from"]
        try:
            self.pen()  # a stopped agent does not even open its letters
            body = open_letter(letter, sender, self.name, self.look_up(sender)["public_key"], self.seen)
            needs, answer_it = QUESTIONS.get(body.get("question"), ({}, None))
            if not answer_it or any(type(body.get(field)) is not kind for field, kind in needs.items()):
                raise Refused("we do not understand the question")
            self.note(f"{sender} asked: {words.of_question(body)}", letter)
            answer = answer_it(self, sender, body)
        except Refused as reason:
            self.note(f"Refused a letter that says it is from {sender}: {reason}."[:300])
            raise
        reply = write_letter(self.pen(), self.name, sender, answer)
        self.note(f"Answered {sender}: {words.of_answer(answer)}", reply)
        return reply

    # What the owner can do

    def find_ring(self):
        """Look for rings, choose one, get every bill in it agreed, and put the deal in front of the owners."""
        rings = loops.find_rings(self, [self.name], loops.new_ticket(self))
        self.note(f"Asked around. {len(rings)} ring{'' if len(rings) == 1 else 's'} came back to us.")
        self.offers = offers = loops.best_first(self, rings)
        loops.tell_the_owner(self, offers)
        for ring in offers:
            if not ring["rupees"]:
                continue
            deal = new_deal(ring["shops"], [], ring["rupees"])
            try:
                receipts = bills.agree_round(self, deal["shops"], deal["rupees"], deal["id"])
                deal["bills"] = bills.bill_numbers(receipts, deal)
                self.check(deal)
                self.tell_record("deal", {"deal": deal})
            except Exception as reason:  # a ring that fails, however it fails, must not stop us trying the next
                self.note(f"Gave up on the ring {' > '.join(ring['shops'])}: {reason}.")
                continue
            self.note(f"The deal is on the record: {in_rupees(deal['rupees'])} off all {len(receipts)} bills, if all {len(receipts)} owners say yes within {MINUTES_TO_SIGN} minutes.")
            return deal
        raise Refused("no ring could be agreed")

    def too_much(self, ring, rupees, story, deal_id):
        """Why we will not tie up this many rupees with these shops, or None if we will."""
        shop, free = trust.weakest_link(self.name, ring, story, but_not=deal_id)
        if rupees <= free:
            return None
        trusted, waiting = trust.trust_of(self.name, story).get(shop, 0), story.waiting(self.name, shop, but_not=deal_id)
        already = f", {in_rupees(waiting)} is already waiting in other deals" if waiting else ""
        return f"we trust {shop} with {in_rupees(trusted)}{already}, and this deal is for {in_rupees(rupees)}"

    def check(self, deal):
        """Is this deal safe for us? If not, say what is wrong with it."""
        story = self.story()
        if problem := story.problem_with(deal, self.name, self.book.bills) or self.too_much(deal["shops"], deal["rupees"], story, deal["id"]):
            raise Refused(problem)

    def advise(self, deal_id):
        """Our owner is about to say yes. Return the deal if it is safe, or say why not."""
        case = self.story().deals().get(deal_id)
        if not case:
            raise Refused("there is no such deal")
        try:
            if case["state"] != "open":
                raise Refused(f"this deal is {case['state']}")
            self.check(case["deal"])
        except Refused as reason:
            self.note(f"Told our owner not to sign: {reason}.")
            raise
        self.note("Checked the deal for our owner. It is safe to say yes.")
        return case["deal"]

    def hear_number(self, quote, rupees):
        """Our owner tells us what a line in the notes really says."""
        self.book.owner_says(quote, rupees)
        self.note(f"Our owner says “{quote}” means {in_rupees(rupees)}." if rupees else f"Our owner says to leave “{quote}” out.")

    def in_plain_words(self, deal, noted):
        """What this deal does to our owner, and where a signed bill differs from our own notes."""
        ring, me, lines = deal["shops"], deal["shops"].index(self.name), []
        for bill in (self.book.bills[deal["bills"][me]], self.book.bills[deal["bills"][me - 1]]):
            our_number = noted.get((bill["owes"], bill["owed"]), bill["rupees"])
            if our_number != bill["rupees"]:
                lines.append(f"Your notes say {bill['owes']} owes {bill['owed']} {in_rupees(our_number)}. The bill you both signed says {in_rupees(bill['rupees'])}.")
        return [
            *lines,
            f"You give up {in_rupees(deal['rupees'])} that {ring[me - 1]} owes you.",
            f"You owe {ring[(me + 1) % len(ring)]} {in_rupees(deal['rupees'])} less.",
            "You pay nothing.",
        ]

    def desk(self):
        """Everything our owner needs to see. If our notes cannot be read, the owner still sees the rest."""
        story, noted = self.story(), self.book.from_notes()
        accounts = {} if self.book.trouble else self.book.accounts(story)
        # a deal is real for us only if it uses two of our own bills, in the right places
        real = [case for case in story.deals().values() if sum(covers(case["deal"], bill) for bill in self.book.bills.values()) == 2]
        return {
            "shop": self.name,
            "profile": self.profile,
            "can": list(QUESTIONS),
            "key": story.slips[self.name]["public_key"],
            "owner_key": story.slips[self.name]["owner_key"],
            "silenced": story.silenced(self.name),
            "notes": self.book.notes,
            "read": self.book.entries,
            "questions": self.book.questions,
            "papers": self.book.papers,
            "trouble": self.book.trouble,
            "accounts": [{"owes": owes, "owed": owed, "rupees": rupees} for (owes, owed), rupees in accounts.items()],
            "trust": trust.trust_of(self.name, story),
            "roads": [{"shops": sorted(pair), "rupees": rupees} for pair, rupees in trust.roads(story).items()],
            "met": self.met,
            "offers": self.offers,
            "deals": [{**case["deal"], "state": case["state"], "said_yes": sorted(case["yes"]), "for_you": self.in_plain_words(case["deal"], noted)} for case in real],
            "diary": self.diary[-300:],
        }
