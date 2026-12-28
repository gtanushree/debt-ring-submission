"""How two shops agree on one bill, and then all the shops of a ring on one deal.

A bill counts only when both shops have signed it. If their numbers differ, the lower one wins only
with a paper to prove it, and that paper must be signed by the owner it goes against.
"""

import reader
from keys import Refused, is_signed, sign
from settings import in_rupees
from settle import fits, pairs, without_signatures

BILL = {"id": str, "owes": str, "owed": str, "rupees": int, "signatures": dict}  # what is written on a bill, and nothing else


# Two shops, one bill

def with_our_signature(agent, kind, form):
    """The same bill or receipt with our signature added. We never write on the letter it came in."""
    plain = without_signatures(form)
    return {**plain, "signatures": {**form.get("signatures", {}), agent.name: sign(agent.pen(), {kind: plain})}}


def agree_with(agent, seller):
    """We owe `seller`. Get one bill that both of us have signed."""
    story = agent.story()
    if bill := agent.book.signed_bill(agent.name, seller, story):
        return bill

    we_say = agent.book.accounts(story)[agent.name, seller]
    bill = {"id": agent.book.next_number(seller), "owes": agent.name, "owed": seller, "rupees": we_say}
    request = {"question": "sign our bill", "bill": with_our_signature(agent, "bill", bill)}
    answer = agent.ask(seller, request)

    if "we_say" in answer:
        they_say = answer["we_say"]
        if type(they_say) is not int or they_say <= we_say:
            raise Refused(f"{seller} did not give a number we can use")
        agent.note(f"{seller} says {in_rupees(they_say)}. Our book says {in_rupees(we_say)}. Looking for a paper that {seller} signed.")
        paper = find_proof(agent, agent.book.papers, seller, agent.name, they_say, we_say, story)
        answer = agent.ask(seller, {**request, "paper": paper})

    signed = answer.get("bill")
    if not signed or without_signatures(signed) != {**bill, "id": signed["id"]} or not agent.story().both_signed("bill", signed):
        raise Refused(f"{seller} still does not agree on the bill")
    agent.book.keep(signed, story)
    return signed


def find_proof(agent, papers, seller, buyer, high, low, story):
    """A paper that explains why the bill is lower. The seller's owner must have signed it, and it must say that `low` is left."""
    for paper in papers:
        if not is_signed(story.slips[seller]["owner_key"], {"paper": paper["text"]}, paper["signature"]):
            continue
        settles, reason = reader.explain_gap(agent.name, seller, buyer, high, low, paper["text"])
        title = paper["text"].split(".")[0]
        agent.note(f"“{title}…” {'settles it' if settles else 'does not settle it'}. {reason}")
        if settles:
            return paper
    raise Refused(f"{agent.name} has no signed paper to explain the {in_rupees(high - low)} gap")


def sign_our_bill(agent, buyer, request):
    """`buyer` owes us and wants our signature. We sign our own number, or a lower one we can check."""
    with agent.signing:  # one at a time, so two questions cannot make two bills
        story, bill = agent.story(), request["bill"]
        if already := agent.book.signed_bill(buyer, agent.name, story):
            return {"bill": already}
        if not fits(bill, BILL) or (bill["owes"], bill["owed"]) != (buyer, agent.name):
            raise Refused("that is not a plain bill between the two of us")
        if story.left_on(bill) != bill["rupees"]:
            raise Refused("a finished deal already used that bill number")

        we_say, they_say = agent.book.accounts(story).get((buyer, agent.name)), bill["rupees"]
        if not we_say:
            raise Refused(f"the book of {agent.name} has no bill for {buyer}")
        if they_say > we_say:
            raise Refused(f"the book of {agent.name} says only {in_rupees(we_say)}")
        if they_say < we_say:
            if "paper" not in request:
                return {"we_say": we_say}
            if (buyer, we_say - they_say) in agent.book.taken_off:
                raise Refused(f"the book of {agent.name} already took that off")
            find_proof(agent, [request["paper"]], agent.name, buyer, we_say, they_say, story)
            agent.note(f"Checked it: our owner's signature is real, and it explains the {in_rupees(we_say - they_say)} exactly. We now agree on {in_rupees(they_say)}.")

        bill = with_our_signature(agent, "bill", bill)
        if not story.both_signed("bill", bill):
            raise Refused(f"{buyer} did not sign the bill")
        agent.book.keep(bill, story)
        return {"bill": bill}


# All the way round the ring

def receipt_for(deal_id, rupees, bill):
    """What both shops sign when they agree that a deal may take this much off their bill. It never shows the bill's own amount."""
    return {"deal": deal_id, "rupees": rupees, "bill": bill["id"], "owes": bill["owes"], "owed": bill["owed"]}


def agree_round(agent, ring, rupees, deal_id):
    """Agree our bill with the next shop and pass the job on. Returns a receipt for every bill from here on."""
    next_shop = ring[(ring.index(agent.name) + 1) % len(ring)]
    receipt = with_our_signature(agent, "receipt", receipt_for(deal_id, rupees, agree_with(agent, next_shop)))
    receipts = agent.ask(next_shop, {"question": "agree your bill", "ring": ring, "receipt": receipt}).get("receipts")
    if not receipts or type(receipts) is not list:  # never pass on rubbish under our own signature
        raise Refused(f"{next_shop} handed back no receipts")
    return receipts


def carry_on_agreeing(agent, sender, request):
    """The shop before us did its part. Sign its receipt too, then do ours. The job is done when it is back where it began."""
    ring, story = request["ring"], agent.story()
    if agent.name not in ring or ring[ring.index(agent.name) - 1] != sender:
        raise Refused("you are not the shop before us in this ring")
    if not agent.book.accounts(story).get((sender, agent.name)):
        raise Refused(f"{sender} does not owe us, so it has no business asking")

    receipt, bill = request["receipt"], agent.book.signed_bill(sender, agent.name, story)
    plain = without_signatures(receipt)
    if not bill or plain != receipt_for(plain["deal"], plain["rupees"], bill) or not 0 < plain["rupees"] <= story.left_on(bill):
        raise Refused(f"that receipt does not fit our bill with {sender}")
    if problem := agent.too_much(ring, plain["rupees"], story, plain["deal"]):
        raise Refused(problem)
    receipt = with_our_signature(agent, "receipt", receipt)
    if not story.both_signed("receipt", receipt):
        raise Refused(f"{sender} did not sign its receipt")

    if agent.name == ring[0]:
        return {"receipts": [receipt]}
    try:
        return {"receipts": [receipt, *agree_round(agent, ring, plain["rupees"], plain["deal"])]}
    except Refused as reason:  # our owner reads the reason. The shop before us does not: it may hold amounts that are not its business
        agent.note(f"Could not agree our own bill: {reason}.")
        raise Refused(f"{agent.name} could not agree its own bill") from None


def bill_numbers(receipts, deal):
    """The bills this deal is about, once every receipt is for this deal, this amount and the right two shops."""
    wanted = [(deal["id"], deal["rupees"], owes, owed) for owes, owed in pairs(deal["shops"])]
    if [(receipt["deal"], receipt["rupees"], receipt["owes"], receipt["owed"]) for receipt in receipts] != wanted:
        raise Refused("those are not the receipts for this deal")
    return [receipt["bill"] for receipt in receipts]
