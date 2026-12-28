"""A shop's own accounts: what its notes say, what its owner said about them, and the bills it has signed."""

import files
import reader
from keys import Refused, fingerprint


class Book:
    def __init__(self, shop, shop_folder, data_folder):
        self.shop = shop
        self.notes = (shop_folder / "notes.txt").read_text(encoding="utf-8")
        self.contacts = files.read(data_folder / "contacts.json", {})  # the shops we trade with: name -> its owner's public key
        self.papers = files.read(data_folder / "papers.json", [])
        self.file = data_folder / "bills.json"
        self.bills = files.read(self.file, {})
        self.said_file = data_folder / "owner-said.json"
        self.owner_said = files.read(self.said_file, {})
        self.entries, self.trouble = None, None
        self.not_met = []       # shops in our notes that we have no contact for
        self.questions = []     # lines where Claude and our own code read a different number
        self.taken_off = set()  # (shop, rupees) our own notes already took off its bill

    # Our notes

    def read(self):
        """Let Claude read our notes. Done once, before the shop opens, because it takes a few seconds."""
        try:
            read = reader.read_notes(self.shop, self.notes, self.contacts)
            self.entries = [entry for entry in read if entry["shop"] in self.contacts]
            self.not_met = sorted({entry["shop"] for entry in read} - set(self.contacts))
        except Refused as reason:
            self.entries, self.trouble = [], str(reason)

    def from_notes(self):
        """What our notes add up to: (who owes, who is owed) -> rupees.

        We do not guess. If one line about a shop waits for our owner, our whole account with that shop waits.
        """
        if self.entries is None:
            self.read()
        totals, questions = {}, []
        for entry in self.entries:
            amount = self.owner_said.get(self.about(entry), entry["rupees"] if entry["sure"] else None)
            if amount is None:
                questions.append(entry)
                continue
            pair = (self.shop, entry["shop"]) if entry["change"].startswith("i_owe") else (entry["shop"], self.shop)
            totals[pair] = totals.get(pair, 0) + (amount if entry["change"].endswith("more") else -amount)
            if entry["change"] == "they_owe_less":
                self.taken_off.add((entry["shop"], amount))
        self.questions = questions
        unclear = {entry["shop"] for entry in questions}
        return {pair: rupees for pair, rupees in totals.items() if not unclear & set(pair)}

    def about(self, entry):
        """What our owner's answer is kept under: the whole line, because Claude may quote a word more or less next time."""
        return f"{entry['shop']}, {entry['change']}: {entry['line']}"

    def owner_says(self, words, rupees):
        """Our owner told us which number is right for these words, or 0 to leave them out. They may change their mind until the bill is signed."""
        question = next((entry for entry in self.entries if entry["quote"] == words and not entry["sure"]), None)
        if not question or type(rupees) is not int or rupees < 0:
            raise Refused("that is not an answer to one of our questions")
        self.owner_said[self.about(question)] = rupees
        files.save(self.said_file, self.owner_said)

    # Our bills

    def keep(self, bill, story):
        """One open bill for each debt, and a signed bill never changes. A bill with nothing left on it is closed."""
        kept = self.bills.get(bill["id"]) or self.signed_bill(bill["owes"], bill["owed"], story)
        if kept and kept != bill:
            raise Refused("we already signed a bill for that debt, or with that number")
        self.bills[bill["id"]] = bill
        files.save(self.file, self.bills)

    def next_number(self, seller):
        """The number of our next bill with this seller. The same debt always gets the same number,
        so a seller who says no three times and keeps all three still holds one bill, not three."""
        earlier = sorted(bill["id"] for bill in self.bills.values() if (bill["owes"], bill["owed"]) == (self.shop, seller))
        return fingerprint([self.shop, seller, earlier])[:8]

    def signed_bill(self, owes, owed, story):
        return next((bill for bill in self.bills.values() if (bill["owes"], bill["owed"]) == (owes, owed) and story.left_on(bill) > 0), None)

    def accounts(self, story):
        """Who owes whom right now. A bill both shops signed beats our own notes."""
        now = dict(self.from_notes())
        if self.trouble:
            raise Refused(f"{self.shop} cannot read its notes: {self.trouble}")
        for bill in self.bills.values():
            now[bill["owes"], bill["owed"]] = story.left_on(bill)
        return {pair: rupees for pair, rupees in now.items() if rupees > 0}
