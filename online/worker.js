// The front door of the online version. Cloudflare hands out the page by itself, and this file adds what it cannot do:
// send a part of a film, because Safari does not play one without that, and pass a visitor's presses on to our server.

import sizes from './films.json'; // how many bytes each film has. put_online.sh writes it

const PATIENCE = 60_000; // milliseconds. The slowest press starts five programs again, and that takes about ten seconds

export default {
  fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (pathname.endsWith('.mp4')) return sendFilm(request, env);
    if (pathname === '/live' || request.headers.has('Owner-Code')) return askDoor(pathname, request, env);
    return new Response('There is nothing at this address.', { status: 404 });
  },
};

// Every visitor has a network of their own on our server (door.py). The owner's code says which one.
// The password says that it is our page that asks. Only this Worker knows it, so it never reaches a browser.
async function askDoor(pathname, request, env) {
  try {
    const address = new URL(env.DOOR);
    address.pathname = pathname; // only this part. A visitor must not choose who gets the password
    const answer = await fetch(address, {
      method: request.method,
      headers: { 'Door-Key': env.DOOR_KEY, 'Owner-Code': request.headers.get('Owner-Code') || '', 'Content-Type': 'application/json' },
      body: request.body, // what was pressed. door.py refuses it if it is too long
      signal: AbortSignal.timeout(PATIENCE),
    });
    const isFromDoor = (answer.headers.get('Content-Type') || '').includes('json'); // while the door is closed, Amazon answers with a page of its own
    if (isFromDoor) return new Response(answer.body, { status: answer.status, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
    console.log(`Somebody else answered for the door, with status ${answer.status}`);
  } catch (error) {
    console.log(`The door did not answer: ${error.message}`);
  }
  return Response.json({ refused: 'Our server does not answer. Please try again in a minute.' }, { status: 502 });
}

async function sendFilm(request, env) {
  const film = await env.ASSETS.fetch(new Request(request.url)), size = sizes[new URL(request.url).pathname];
  const headers = new Headers(film.headers);
  headers.set('Accept-Ranges', 'bytes');
  const asked = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get('Range') || '');
  if (!film.ok || !size || !asked) return new Response(film.body, { status: film.status, headers });

  const isLastPart = asked[1] === ''; // "bytes=-500" means the last 500
  const from = isLastPart ? Math.max(0, size - Number(asked[2])) : Number(asked[1]);
  const to = isLastPart || asked[2] === '' ? size - 1 : Math.min(size - 1, Number(asked[2]));
  if (from > to) return new Response(null, { status: 416, headers: { 'Content-Range': `bytes */${size}` } });
  headers.set('Content-Range', `bytes ${from}-${to}/${size}`);
  return new Response(cut(film.body, from, to), { status: 206, headers });
}

// The film flows through piece by piece, so many people can watch at once and none of it stays in memory.
function cut(film, from, to) {
  let at = 0;
  return film.pipeThrough(new TransformStream({
    transform(piece, out) {
      const start = Math.max(0, from - at), end = Math.min(piece.byteLength, to + 1 - at);
      if (start < end) out.enqueue(piece.subarray(start, end));
      at += piece.byteLength;
      if (at > to) out.terminate();
    },
  })).pipeThrough(new FixedLengthStream(to - from + 1));
}
