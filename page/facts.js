// Where the facts come from: the live network, or the recording of one real run (recording.js).
// The page gets the same facts in the same shape from both. It only sees `facts.run`, `facts.press` and `facts.where`.
// Live, facts.run grows with every press, and `facts.run.now` is what every desk says at this second.
// In the recording facts.run is complete from the start. A press only moves the page forward in it, and `state` in steps.js counts how far.

// Which address belongs to which button. `home` is the shop that looks for a ring, `deal` the newest deal on its desk.
const BUTTONS = {
  number: (folder, quote, rupees) => [`number/${folder}`, { quote, rupees }],
  ask: () => [`find-ring/${home()}`],
  yes: folder => [`yes/${folder}/${newestDeal().id}`],
  no: folder => [`no/${folder}/${newestDeal().id}`],
  'plug-out': folder => [`plug/${folder}/out`],
  'plug-in': folder => [`plug/${folder}/in`],
  stop: folder => [`stop/${folder}`],
  start: folder => [`start/${folder}`],
  check: () => ['check'],
  grow: () => [`grow/${home()}`],
  attack: name => [`attack/${name}`],
  fresh: () => ['fresh'],
};

const facts = { live: false, isOldLink: false, run: RECORDING, press: replay, where };

// Online there is no start.py. There our server can start a network for every visitor: online/door.py.
const isOnline = location.protocol === 'https:';
if (isOnline) addEventListener('hashchange', () => location.reload()); // another code is another network, and no code is the replay
if (isOnline) addEventListener('pageshow', event => { if (event.persisted) location.reload(); }); // the back button can bring back a page that still waits

// The link that start.py prints ends in the owner's code. Without that code, or if nobody answers, we show the recording.
async function openFacts() {
  if (!ownerCode()) return facts;
  try {
    facts.run = await readStory();
    facts.live = true;
    facts.press = pressForReal;
  } catch (reason) {
    if (isOnline) facts.lost = reason;  // the page says it. The recording is already there
    else facts.isOldLink = !reason.gone;  // every start makes a new code, so this one is refused. The page says so above the recording
  }
  return facts;
}

// Is there a server that can start a network for this visitor?
async function hasDoor() {
  return isOnline && !facts.live && ask('GET', 'live').then(() => true, () => false);
}

// Our server gives this visitor a network. With its code behind the #, this page becomes its screen.
async function moveIn(isMeant) {
  const { code } = await ask('POST', 'live');
  if (!isMeant()) return; // Stop was pressed while we waited
  location.href = `${location.pathname}#${code}`;
  await new Promise(() => {}); // the page opens again, and until then it goes on waiting
}

function ownerCode() {
  return location.hash.slice(1);
}

async function pressForReal(name, ...what) {
  const [address, body] = BUTTONS[name](...what);
  let refusal = null;
  try {
    await ask('POST', address, body);
  } catch (reason) {
    refusal = reason;
  }
  if (!refusal?.gone) facts.run = await readStory();  // also after a no, because the agents write down why
  if (refusal) throw refusal;
}

// In the recording everything has already happened. Only a no has to be said again.
async function replay(name) {
  const asked = facts.run.moments.find(moment => moment.name === 'asked');
  if (name === 'ask' && asked.refused) throw new Error(asked.refused);
}

async function readStory() {
  const [story, attackNames] = await Promise.all([ask('GET', 'story'), ask('GET', 'attacks')]);
  return { ...story, live: true, attack_names: attackNames };
}

// Ask the screen program (screen.py). If it refuses, its own reason becomes the error.
async function ask(method, address, body) {
  const headers = { 'Owner-Code': ownerCode(), 'Content-Type': 'application/json' };
  let reply, said;
  try {
    reply = await fetch(address, { method, headers, body: body && JSON.stringify(body) });
    said = await reply.json();
  } catch {
    throw Object.assign(new Error(`Nobody answers any more. ${isOnline ? 'Are you still on the internet?' : 'Is start.py still running?'}`), { gone: !isOnline }); // online, the network is still there when the internet comes back
  }
  const gone = [410, 502].includes(reply.status); // 410: door.py switched this network off. 502: our server does not answer
  if (!reply.ok) throw Object.assign(new Error(said.refused || 'The screen did not understand that.'), { gone });
  return said;
}

function home() {
  return Object.keys(facts.run.shops)[0];
}

// What the desks say now. The recording begins at its first moment.
function desksNow() {
  return (facts.live ? facts.run.now : facts.run.moments[0]).desks;
}

function newestDeal() {
  const deal = desksNow()[home()].deals.at(-1);
  if (!deal) throw new Error('There is no deal to answer yet.');
  return deal;
}

// The moment to show first. After a refresh this is where the story stands.
function where() {
  const desks = Object.values(desksNow()), deals = desksNow()[home()].deals;
  if (desks.some(desk => desk.silenced)) return 'stopped';
  if (desks.some(desk => desk.questions.length)) return 'open';
  if (deals.some(deal => deal.state === 'done')) return 'done';
  if (deals.some(deal => deal.state === 'open')) return 'owners';
  return 'number';
}
