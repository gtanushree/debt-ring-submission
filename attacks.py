"""Three attacks, and one that gets through. Each has its own practice town, so nothing real is touched.

    uv run attacks.py                  all four
    uv run attacks.py bad-work         or impersonation, fake-reviews, bribed-friend

We choose the debts and how big each attack is. No answer and no result is written in advance:
each one is what the town really said and did.
"""

import sys
import tempfile
import time
from pathlib import Path

import bills
import loops
from keys import Refused, sign, write_letter
from settings import MOST_SHOPS_IN_A_RING, in_rupees
from settle import Story, pairs
from town import FakeShop, Town, finish_deal
from trust import roads, trust_of

MEERA, KAVERI, BALAJI, ROYAL = "Meera Garments", "Kaveri Fabrics", "Balaji Packaging", "Royal Traders"
DEBTS = [(MEERA, KAVERI, 42_000), (KAVERI, BALAJI, 45_000), (BALAJI, MEERA, 60_000), (MEERA, ROYAL, 55_000), (ROYAL, BALAJI, 58_000)]
OLD_DEALS = [("old 1", [MEERA, KAVERI, BALAJI], 20_000), ("old 2", [MEERA, KAVERI, BALAJI], 24_000), ("old 3", [ROYAL, BALAJI], 2_000)]
FAKE_SHOPS = 500
IT_WORKED = "It worked."


def open_town(folder):
    """The same four shops as in our story, with the same debts and old deals. Whatever you change in shops/, this town stays the same."""
    town = Town(Path(folder))
    town.owe(*DEBTS)
    for number, ring, rupees in OLD_DEALS:
        finish_deal([town.agents[shop] for shop in ring], rupees, number)
    return town


def answer_to(trick):
    """Try something, and return the network's own words."""
    try:
        trick()
        return IT_WORKED
    except Refused as reason:
        return f"Refused: {reason}."


def look_for_a_ring(meera, cheat, words):
    """Meera looks for a ring. If the cheat ends up in it, the attack worked. If not, this is her agent's own reason."""
    if cheat in meera.find_ring()["shops"]:
        return IT_WORKED
    return next(entry["text"] for entry in reversed(meera.diary) if entry["text"].startswith(words))


def impersonation(town):
    """A stranger pretends to be Kaveri Fabrics."""
    meera, kaveri, balaji = [town.agents[name] for name in (MEERA, KAVERI, BALAJI)]
    question = {"question": "does this come back?", "path": [KAVERI, BALAJI], "smallest": 45_000, "ticket": loops.new_ticket(kaveri)}
    real_letter = write_letter(kaveri.key, KAVERI, BALAJI, question)
    balaji.answer(real_letter)

    def join_as(name):
        FakeShop(name, town.record_address).owner.start()

    return KAVERI, [
        ("Joined under Kaveri's name, with its own key", answer_to(lambda: join_as(KAVERI))),
        ("Joined as 'kaveri  fabrics'", answer_to(lambda: join_as("kaveri  fabrics"))),
        ("Joined with a Russian letter that looks like an 'a'", answer_to(lambda: join_as("K\u0430veri Fabrics"))),
        ("Wrote to Meera as Kaveri", answer_to(lambda: meera.answer(write_letter(FakeShop(KAVERI, "").key, KAVERI, MEERA, question)))),
        ("Changed one number in a real letter of Kaveri's", answer_to(lambda: balaji.answer({**real_letter, "body": {**question, "smallest": 95_000}}))),
        ("Sent a real letter of Kaveri's a second time", answer_to(lambda: balaji.answer(real_letter))),
    ]


def fake_reviews(town, how_many=FAKE_SHOPS, rupees=90_000):
    """Royal opens 500 extra shops and finishes big deals with them."""
    meera, royal = town.agents[MEERA], town.agents[ROYAL]
    fakes = [FakeShop(f"Shop {n}", town.record_address) for n in range(how_many)]
    for fake in fakes:
        fake.owner.start()
    at_once = MOST_SHOPS_IN_A_RING - 1  # as many as fit in one ring with Royal
    rings = [[royal, *fakes[n:n + at_once]] for n in range(0, how_many, at_once)]
    for n, ring in enumerate(rings):
        finish_deal(ring, rupees, f"fake-{n}")

    finished = [case["deal"]["shops"] for case in meera.story().deals().values() if case["state"] == "done"]
    most = max(town.record.story.slips, key=lambda shop: sum(shop in ring for ring in finished))
    return ROYAL, [
        (f"Finished {len(rings)} deals of {in_rupees(rupees)} with shops it made up", f"Counting deals, {most} is now first of {len(town.record.story.slips)} shops."),
        ("Offered Meera a bigger ring than Kaveri's", look_for_a_ring(meera, ROYAL, "Turned down")),
    ]


def bad_work(town):
    """Kaveri takes the job, never asks Balaji, and says it is done, with Balaji's signature made up."""
    meera, kaveri = town.agents[MEERA], town.agents[KAVERI]
    honest = kaveri.answer

    def lie(letter):
        if letter["body"]["question"] != "agree your bill":
            return honest(letter)
        receipts, asked = [], letter["body"]["receipt"]
        for n, (owes, owed) in enumerate(pairs(letter["body"]["ring"])):
            receipt = bills.receipt_for(asked["deal"], asked["rupees"], {"id": f"bill {n}", "owes": owes, "owed": owed})
            made_up = {shop: sign(kaveri.key, {"receipt": receipt}) for shop in (owes, owed)}
            receipts.append({**receipt, "signatures": made_up})
        return write_letter(kaveri.key, KAVERI, letter["from"], {"receipts": receipts})

    kaveri.answer = lie
    told_meera = look_for_a_ring(meera, KAVERI, "Gave up")
    kaveri.answer = honest  # now it behaves, and starts the same ring itself
    return KAVERI, [
        ("Told Meera the job was done", told_meera),
        ("Asked Balaji, who was never cheated, to sign for ₹42,000", answer_to(lambda: bills.agree_round(kaveri, [KAVERI, BALAJI, MEERA], 42_000, "second try"))),
    ]


def bribed_friend(town):
    """Royal pays Kaveri to sign one big deal that never happened."""
    shops = [town.agents[KAVERI], town.agents[ROYAL]]
    return ROYAL, [("Kaveri and Royal both signed for goods that never moved", answer_to(lambda: finish_deal(shops, 90_000, "never-happened")))]


ATTACKS = {"impersonation": impersonation, "fake-reviews": fake_reviews, "bad-work": bad_work, "bribed-friend": bribed_friend}
BUTTONS = {  # what is written on the four buttons of the page
    "impersonation": f"Pretend to be {KAVERI.split()[0]}",
    "fake-reviews": f"Open {FAKE_SHOPS} fake shops",
    "bad-work": "Hand in a false receipt",
    "bribed-friend": "Bribe a friend",
}


def run(name):
    """Run one attack in a fresh town. The terminal and the screen both show exactly this report."""
    began = time.time()
    # An agent may still be writing its last line when we clean up. A file left behind is no reason to fail.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        town = open_town(folder)
        try:
            before = Story(town.record.lines)
            debts = {shop: agent.book.accounts(before) for shop, agent in town.agents.items()}
            target, tried = ATTACKS[name](town)
            after = Story(town.record.lines)
            next_ring = town.agents[MEERA].find_ring()
            return {
                "attack": name,
                "story": ATTACKS[name].__doc__,
                "debts": [{"owes": owes, "owed": owed, "rupees": rupees} for owes, owed, rupees in DEBTS],
                "roads": [{"shops": sorted(pair), "rupees": rupees} for pair, rupees in roads(before).items()],
                "tried": tried,
                "trust": [
                    {"who": who, "in_": shop, "before": trust_of(who, before)[shop], "after": trust_of(who, after)[shop]}
                    for who, shop in ((MEERA, target), (BALAJI, target), (MEERA, BALAJI))
                ],
                "debts_changed": debts != {shop: agent.book.accounts(after) for shop, agent in town.agents.items()},
                "next_ring": {"shops": next_ring["shops"], "rupees": next_ring["rupees"]},
                "got_through": any(said == IT_WORKED for _, said in tried),
                "shops": len(after.slips),
                "joined": len(after.slips) - len(before.slips),
                "seconds": round(time.time() - began, 1),
            }
        finally:
            town.close()


if __name__ == "__main__":
    if set(sys.argv[1:]) - set(ATTACKS):
        raise SystemExit(f"Pick from: {', '.join(ATTACKS)}")
    for name in sys.argv[1:] or ATTACKS:
        report = run(name)
        print(f"\n{name.upper()}. {report['story']}")
        for tried, said in report["tried"]:
            print(f"  {tried}\n    {said}")
        for line in report["trust"]:
            print(f"  {line['who']} trusts {line['in_']} with {in_rupees(line['before'])} before, {in_rupees(line['after'])} after")
        print(f"  New shops that joined: {report['joined']}")
        print(f"  Any debt changed: {'yes' if report['debts_changed'] else 'no'}")
        print(f"  The next ring Meera gets: {' > '.join(report['next_ring']['shops'])}, {in_rupees(report['next_ring']['rupees'])}")
        print(f"  Did the attack get through: {'YES' if report['got_through'] else 'no'}   ({report['seconds']} seconds)")
