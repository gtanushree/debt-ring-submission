"""Puts one shop's agent on the web: two addresses for other agents, the rest for its owner only."""

import os
import sys
from pathlib import Path

from fastapi import Depends, Header

import reader
from a2a_format import a2a_card, in_a2a_format, letter_inside
from agent import QUESTIONS, Agent
from keys import Refused
from settings import LONGEST_LETTER
from web import new_app, serve


def build(agent, owner_code):
    app = new_app(agent.name, max_body_size=LONGEST_LETTER)

    # For other agents

    @app.get("/.well-known/agent-card.json")
    def card():
        return a2a_card(agent.story().slips[agent.name], QUESTIONS)

    @app.post("/message:send")
    def message(body: dict):
        return in_a2a_format(agent.answer(letter_inside(body)), "ROLE_AGENT")

    # For our owner

    def owner_only(code: str = Header(alias="Owner-Code", default="")):
        if code != owner_code:
            raise Refused("only the owner can do this")

    @app.get("/owner/desk", dependencies=[Depends(owner_only)])
    def desk():
        return {**agent.desk(), "claude": reader.answered}

    @app.post("/owner/find-ring", dependencies=[Depends(owner_only)])
    def find_ring():
        return agent.find_ring()

    @app.post("/owner/check/{deal_id}", dependencies=[Depends(owner_only)])
    def check(deal_id: str):
        return agent.advise(deal_id)

    @app.post("/owner/number", dependencies=[Depends(owner_only)])
    def number(body: dict):
        agent.hear_number(body["quote"], body["rupees"])
        return {"ok": True}

    return app


if __name__ == "__main__":
    shop, port = sys.argv[1], int(sys.argv[2])
    agent = Agent(Path("shops") / shop, Path("data") / shop)
    agent.wake_up()
    serve(build(agent, os.environ["OWNER_CODE"]), port)
