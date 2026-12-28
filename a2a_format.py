"""A2A is the open standard for how agents introduce themselves and talk. We use its two basics:
a public profile at /.well-known/agent-card.json, and messages sent to /message:send.
"""

import uuid

from keys import Refused


def in_a2a_format(letter, role):
    return {"message": {"messageId": uuid.uuid4().hex, "role": role, "parts": [{"data": letter, "mediaType": "application/json"}]}}


def letter_inside(message):
    try:
        return message["message"]["parts"][0]["data"]
    except (IndexError, KeyError, TypeError):
        raise Refused("we read only signed letters") from None


def a2a_card(slip, questions):
    """The shop's profile in A2A's Agent Card layout, so any A2A agent can read it. It carries the slip the owner signed."""
    profile = slip["profile"]
    return {
        "name": profile["name"],
        "description": f"Settles debts for {profile['name']}, which sells {profile['sells']}.",
        "version": "1.0",
        "provider": {"organization": profile["name"], "url": profile["address"]},
        "supportedInterfaces": [{"url": profile["address"], "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"}],
        "capabilities": {"extensions": [{"uri": "urn:debt-ring:slip", "description": "What the owner allows, signed by the owner. We answer only signed letters", "params": slip}]},
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": [
            {"id": question, "name": question, "description": f"Answers a signed letter asking: {question}", "tags": ["debt"]}
            for question in questions
        ],
    }


def what_it_says(card):
    """The other way round: what this agent can do, and the slip its owner signed."""
    return [skill["name"] for skill in card["skills"]], card["capabilities"]["extensions"][0]["params"]
