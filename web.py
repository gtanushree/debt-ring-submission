"""How one program talks to another here. `talk` asks. A program made by `new_app` answers, and says in plain words why it refuses.
`serve` opens it on its port."""

import json
import time

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from keys import Refused

# One client for the whole program. It forgets a quiet connection before the other side hangs up on us,
# and goes straight to the other program, also on a laptop that sends its web traffic through a proxy.
client = httpx.Client(limits=httpx.Limits(keepalive_expiry=2), trust_env=False)


def talk(who, method, address, wait=30, **what):
    """Send something and return the answer. If the other side says no, raise its own reason."""
    until, text = time.time() + wait, b""
    try:
        with client.stream(method, address, timeout=wait, **what) as reply:
            for piece in reply.iter_bytes():
                text += piece
                if time.time() > until:  # one letter a second would keep us here for ever
                    raise Refused(f"{who} took too long")
        said = json.loads(text)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError):
        raise Refused(f"{who} did not answer") from None
    if reply.status_code != 200:
        reason = said.get("refused") if type(said) is dict else None
        raise Refused(str(reason or f"{who} could not answer")[:300])
    return said


def new_app(name, **options):
    """A web program that tells the asker why it refuses something, and does not stop when something in it breaks."""
    app = FastAPI(openapi_url=None, **options)  # no public list of our addresses

    @app.exception_handler(Refused)
    def refuse(_: Request, reason: Refused):
        return JSONResponse({"refused": str(reason)}, status_code=403)

    def broke(_: Request, error: Exception):
        print(f"{name} could not work with a request: {type(error).__name__} {error}", flush=True)
        return JSONResponse({"refused": f"something broke at {name}"}, status_code=500)

    for mistake in (AttributeError, KeyError, TypeError, ValueError, Exception):  # the first four are what nonsense from a stranger causes
        app.add_exception_handler(mistake, broke)

    return app


def serve(app, port):
    """Open a program on this computer until somebody stops it. We name the loop, because the one Python picks on Windows trips over a broken connection."""
    uvicorn.run(app, port=port, log_level="warning", loop="asyncio:SelectorEventLoop")
