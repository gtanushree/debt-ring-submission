"""What a letter says, in words an owner can read. Only for the diary and the screen: agents read the letter itself."""

from settings import in_rupees


def of_question(body):
    if body["question"] == "does this come back?":
        return f"does the money you owe come back to {body['path'][0]}?"
    if body["question"] == "sign our bill":
        paper = " Here is a paper your owner signed." if "paper" in body else ""
        return f"please sign our bill. We owe you {in_rupees(body['bill']['rupees'])}.{paper}"
    if body["question"] == "agree your bill":
        return f"we signed for {in_rupees(body['receipt']['rupees'])} off our bill. Please do the same with the next shop."
    return body["question"]


def of_answer(body):
    if "rings" in body:
        return "yes, it comes back." if body["rings"] else "no, it does not come back."
    if "we_say" in body:
        return f"our book says {in_rupees(body['we_say'])}."
    if "bill" in body:
        return f"signed. The bill is {in_rupees(body['bill']['rupees'])}."
    if "receipts" in body:
        return f"done. {len(body['receipts'])} of our bills signed for, each by both shops."
    return "something we do not understand."
