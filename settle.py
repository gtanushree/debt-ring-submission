"""The rules for cancelling debt.

Nobody ever deletes a bill. What is left on a bill is its amount minus every finished deal,
and a deal is finished only when every owner in the ring has said yes. So a ring is cancelled
completely or not at all. The record and every agent run these same rules, each for itself.
"""

import time
import uuid

from keys import Refused, fingerprint, is_signed, is_written_by
from settings import MINUTES_TO_SIGN, MOST_SHOPS_IN_A_RING

# What a slip and a deal look like. Anything else is turned away before anyone works with it.
SLIP = {"profile": dict, "public_key": str, "owner_key": str, "signed_at": float, "until": float, "signature": str}
DEAL = {"id": str, "shops": list, "bills": list, "rupees": int, "sign_before": float}


def fits(thing, shape):
    """True if it has exactly the fields of `shape`, each of the right kind."""
    return type(thing) is dict and {field: type(value) for field, value in thing.items()} == shape


def new_deal(ring, bill_ids, rupees):
    """`ring` lists the shops so that each one owes the next. `bill_ids` are those bills, in the same order."""
    return {
        "id": uuid.uuid4().hex[:8],
        "shops": ring,
        "bills": bill_ids,
        "rupees": rupees,
        "sign_before": time.time() + MINUTES_TO_SIGN * 60,
    }


def pairs(ring):
    """The ring as (who owes, who is owed), all the way round."""
    return list(zip(ring, ring[1:] + ring[:1]))


def badly_drawn(deal):
    """What is wrong with the deal itself, whoever is asking. None if nothing is."""
    if not fits(deal, DEAL) or not all(type(name) is str for name in [*deal["shops"], *deal["bills"]]):
        return "the deal is not filled in properly"
    ring = deal["shops"]
    if not 2 <= len(ring) <= MOST_SHOPS_IN_A_RING or len(set(ring)) != len(ring) or len(deal["bills"]) != len(ring):
        return "the ring is not drawn properly"
    if deal["rupees"] <= 0:
        return "the amount is not above zero"
    return None


def covers(deal, bill):
    """A deal touches a bill only where the bill's own two shops stand next to each other in the ring."""
    for bill_id, (owes, owed) in zip(deal["bills"], pairs(deal["shops"])):
        if (bill["id"], bill["owes"], bill["owed"]) == (bill_id, owes, owed):
            return True
    return False


def without_signatures(form):
    return {field: value for field, value in form.items() if field != "signatures"}


class Story:
    """What the record says, played from the first line to the last like a film. Everyone who plays it sees the same ending.

    Each line must carry the fingerprint of the line before it, and the time on the lines never goes back.
    """

    def __init__(self, lines=()):
        self.slips = {}     # shop -> the newest slip its owner signed
        self.keys = {}      # shop -> every key its owner ever gave its agent, so a new key cannot hide an old lie
        self.cases = {}     # deal id -> the deal, whose owners said yes, and how it ended
        self.happened = []  # in order: ("done", deal), ("caught", shop), or who ended a deal and that deal
        self.proofs = set()
        self.newest, self.clock = "", 0  # the fingerprint and the time of the last line we played
        for line in lines:
            self.play(line)

    def play(self, line):
        plain = {field: value for field, value in line.items() if field != "hash"}
        if line["previous"] != self.newest or line["hash"] != fingerprint(plain) or line["time"] < self.clock:
            raise Refused("someone has tampered with the record")

        kind, body = line["kind"], line["body"]
        if kind == "slip" and self.counts(body):
            shop = body["profile"]["name"]
            self.slips[shop] = body
            self.keys.setdefault(shop, []).append(body["public_key"])
            for case in self.cases.values():  # a Stop, or a lower limit, ends every open deal it no longer allows
                if case["state"] == "open" and shop in case["deal"]["shops"] and self.limit(shop) < case["deal"]["rupees"]:
                    case["state"] = "stopped"
                    self.happened.append((f"the owner of {shop} took back permission", case["deal"]))
        elif kind == "deal" and not badly_drawn(body) and body["sign_before"] <= line["time"] + MINUTES_TO_SIGN * 60:
            # Its deadline is at most ten minutes after this line. As the clock never goes back,
            # nobody can slip a late yes into a dead deal once a newer one is here.
            self.cases.setdefault(body["id"], {"deal": body, "yes": set(), "state": "open"})
        elif kind in ("yes", "no"):
            self.hear(kind, body, line["time"])
        elif kind == "caught" and body["signature"] not in self.proofs and self.lie_in(body):
            self.proofs.add(body["signature"])
            self.happened.append(("caught", body["from"]))
        self.newest, self.clock = line["hash"], line["time"]

    def counts(self, slip):
        """Does this slip count? Whoever signed a shop's first slip is its owner for good, and only a newer slip replaces an older one.

        So nobody else can raise a limit, swap an agent's key or undo a Stop: not the agent, and not the record.
        """
        if not fits(slip, SLIP) or type(slip["profile"].get("name")) is not str or type(slip["profile"].get("may_cancel_up_to")) is not int:
            return False
        before = self.slips.get(slip["profile"]["name"], {"owner_key": slip["owner_key"], "signed_at": 0})
        plain = {field: value for field, value in slip.items() if field != "signature"}
        return slip["owner_key"] == before["owner_key"] and slip["signed_at"] > before["signed_at"] and is_signed(slip["owner_key"], plain, slip["signature"])

    def hear(self, answer, body, when):
        """An owner said yes or no. It counts only if it is really that owner, about this exact deal, and in time."""
        case, shop = self.cases.get(body["deal"]), body["shop"]
        if not case:
            return
        deal = case["deal"]
        if case["state"] != "open" or when > deal["sign_before"] or shop not in deal["shops"]:
            return
        if not is_signed(self.slips[shop]["owner_key"], {answer: deal}, body["signature"]):
            return
        if answer == "no":
            case["state"] = "refused"
            self.happened.append((f"the owner of {shop} said no", deal))
            return
        case["yes"] = case["yes"] | {shop}  # a new set, because somebody may be reading the old one
        if case["yes"] == set(deal["shops"]):
            case["state"] = "done"
            self.happened.append(("done", deal))

    # Reading the story

    def deals(self):
        """Every deal ever offered: id -> {deal, yes, state}. The state is one of: open, done, refused, stopped, expired."""
        now = time.time()
        return {
            deal_id: {**case, "state": "expired"} if case["state"] == "open" and now > case["deal"]["sign_before"] else case
            for deal_id, case in list(self.cases.items())
        }

    def limit(self, shop):
        return self.slips[shop]["profile"]["may_cancel_up_to"]

    def silenced(self, shop):
        """Why this shop's agent may do nothing right now, or None if it may work. Stop is a slip that allows nothing."""
        if shop not in self.slips:
            return f"{shop} has not joined"
        if self.limit(shop) == 0:
            return f"the owner of {shop} has pressed Stop"
        if time.time() > self.slips[shop]["until"]:
            return f"the slip of {shop} has run out"
        return None

    def not_allowed(self, deal):
        """What the owners' slips say against this deal, or None."""
        ring = deal["shops"]
        for shop in ring:
            if reason := self.silenced(shop):
                return reason
            if deal["rupees"] > self.limit(shop):
                return f"it is more than the owner of {shop} allows"
        if len({self.slips[shop]["owner_key"] for shop in ring}) < len(ring):
            return "two shops in this ring have the same owner"
        return None

    def left_on(self, bill):
        """What is still owed on a bill."""
        return bill["rupees"] - sum(case["deal"]["rupees"] for case in self.deals().values() if case["state"] == "done" and covers(case["deal"], bill))

    def promised(self, me, bill, but_not):
        """Rupees of this bill that our owner already said yes to, in other deals that are still open."""
        return sum(
            case["deal"]["rupees"]
            for deal_id, case in self.deals().items()
            if case["state"] == "open" and deal_id != but_not and me in case["yes"] and covers(case["deal"], bill)
        )

    def waiting(self, me, shop, but_not):
        """Rupees our owner already said yes to, in other open deals that this shop is in."""
        return sum(
            case["deal"]["rupees"]
            for deal_id, case in self.deals().items()
            if case["state"] == "open" and deal_id != but_not and me in case["yes"] and shop in case["deal"]["shops"]
        )

    def problem_with(self, deal, me, my_bills):
        """Why this shop must not say yes, or None if the deal is safe for it."""
        if problem := badly_drawn(deal) or self.not_allowed(deal):
            return problem
        ring, rupees = deal["shops"], deal["rupees"]
        if me not in ring:
            return "I am not in this ring"

        place = ring.index(me)
        i_owe = my_bills.get(deal["bills"][place])
        owes_me = my_bills.get(deal["bills"][place - 1])
        if not i_owe or not owes_me:
            return "it uses a bill I never signed"
        if (i_owe["owes"], i_owe["owed"]) != pairs(ring)[place]:
            return "I do not owe the next shop in the ring"
        if (owes_me["owes"], owes_me["owed"]) != pairs(ring)[place - 1]:
            return "the shop before me does not owe me"

        for bill in (i_owe, owes_me):
            left = self.left_on(bill)
            if rupees > left:
                return "it cancels more than is left on the bill"
            if rupees > left - self.promised(me, bill, but_not=deal["id"]):
                return "our owner already promised too much of that bill to another deal. Say no to that one first, or wait until it ends"
        return None

    # Signatures of agents

    def both_signed(self, kind, form):
        """`kind` is "bill" or "receipt". Both name the shop that owes and the shop that is owed, and both must have signed."""
        try:
            for shop in (form["owes"], form["owed"]):
                signature = form["signatures"][shop]
                if not any(is_signed(key, {kind: without_signatures(form)}, signature) for key in self.keys[shop]):
                    return False
            return True
        except (AttributeError, KeyError, TypeError):  # a stranger may send us anything, or a form with a hole in it
            return False

    def lie_in(self, letter):
        """How this letter proves that its own writer lied, or None. Nobody has to believe the shop that shows it to us.

        Handing over a receipt says "both shops signed this". An honest agent checks that before it hands one over.
        """
        writer, body = letter["from"], letter["body"]
        receipts = body.get("receipts") if type(body) is dict else None
        if type(receipts) is not list or not any(is_written_by(key, letter) for key in self.keys.get(writer, [])):
            return None
        if all(self.both_signed("receipt", receipt) for receipt in receipts):
            return None
        return f"{writer} said the job was done, but handed over a receipt without both real signatures"
