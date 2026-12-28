"""Something we left out of the screen, but which our rules can already do.

After the ring, Kaveri still owes Balaji ₹3,000 and Balaji owes Meera ₹18,000. If Kaveri pays ₹3,000 straight to Meera,
that one payment clears both debts. No new rule is needed: the payment is a bill that Meera owes Kaveri, and that makes a new ring.
"""

from keys import sign
from test_ring import STORY, approve_all, left


def test_one_small_payment_clears_two_debts(network):
    agents = network.owe(*STORY)
    approve_all(agents, agents["Meera"].find_ring())
    assert left(agents) == {("Kaveri", "Balaji"): 3_000, ("Balaji", "Meera"): 18_000}

    kaveri, meera = agents["Kaveri"], agents["Meera"]
    paid = {"id": "cash-1", "owes": "Meera", "owed": "Kaveri", "rupees": 3_000}
    receipt = {**paid, "signatures": {shop.name: sign(shop.pen(), {"bill": paid}) for shop in (meera, kaveri)}}
    for shop in (meera, kaveri):
        shop.book.keep(receipt, shop.story())

    approve_all(agents, meera.find_ring())
    assert left(agents) == {("Balaji", "Meera"): 15_000}
