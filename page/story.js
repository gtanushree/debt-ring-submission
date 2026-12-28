// The story: what every moment says, what it draws, and what its button does.
// MOMENTS, in the middle of this file, is the table of all moments. To change a sentence, look there.

// ---------------------------------------------------------------- where we are in the story

const state = Vue.reactive({
  isOpen: false,       // the facts are there
  stage: 'open',       // the moment we are in: a name in MOMENTS
  ms: 0,               // milliseconds since this moment began. Everything that moves follows from it
  cameFrom: null,      // where the ring stood in the moment before
  desk: null,          // the desk the visitor opened, if it is not the one of this moment
  letter: null,        // the letter the visitor opened
  showsAll: false,     // all the letters, and not only the search
  showsMore: false,    // the second half of a full screen
  isBent: false,       // one digit of the record was changed
  answered: 0,         // recording only: how many questions were answered
  pressedOther: false, // recording only: she pressed the number that nobody pressed in the recorded run
  yes: 0,              // recording only: how many owners said yes. Live, the network knows
  isBack: false,       // recording only: the dead agent runs again
  grown: 0,            // how many deals with the newcomer are done
  saidNo: '',          // the owner who said no
  stoppedFrom: 'open', // the moment in which Stop was pressed
  stoppedClock: 0,     // how far the letters had come by then
  stoppedBy: '',       // and whose desk it was
  returnTo: 'open',    // where the story goes on after the letters or the attacks
  busy: '',            // who is doing what, while we wait for the network
  refused: null,       // the reason, in the agent's own words, and what else can be done
  isGone: false,       // the whole network is dead
  asksFresh: false,    // "Start again" was pressed, and we ask whether that is meant
});

const BIG = { x: 94.8, y: 44, unit: 0.0983, slide: 0.7 };      // the usual place of the ring
const HIGH = { x: 94.8, y: 32.3, unit: 0.067, slide: 0.7 };    // above the white band
const LESS = { x: 96.6, y: 45, unit: 0.088, slide: 0.7 };      // leaves room for the bill that is too high
const PAIR = [{ x: 36, y: 40.1, unit: 0.0588, slide: 0.25 }, { x: 100, y: 40.1, unit: 0.0588, slide: 0.75 }];
const GLIDE = 700;                         // milliseconds a ring needs to its new place
const TURN = { waits: 1100, takes: 2700 }; // the deal: how long the ring waits, and how long pink turns into black
const GROWTH_STEPS = 3;                    // how many deals with the newcomer the story shows

const NUMBER_WORDS = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine'];
const inWords = n => NUMBER_WORDS[n] || String(n);
const lower = text => text[0].toLowerCase() + text.slice(1);
const every = n => n === 2 ? 'both' : `all ${lower(inWords(n))}`;
const upper = text => text[0].toUpperCase() + text.slice(1);
// The programs write straight quotes, the page prints curly ones.
const tidy = text => text.replace(/(^|\s)'/g, '$1‘').replace(/'/g, '’');
const inList = names => names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`;

// ---------------------------------------------------------------- the facts of this moment

const isAttack = () => Boolean(MOMENTS[state.stage].isAttack);
const attackReport = () => facts.run.attacks.find(report => report.attack === state.stage);
const isSearching = stage => ['letters', 'choice'].includes(stage);
const isSettled = stage => ['done', 'paper', 'growth'].includes(stage);
const growthStep = () => facts.run.growth[state.grown - 1];

// What all desks say at this point of the story. Live, that is what they say right now.
function now() {
  if (state.stage === 'growth') return growthStep();
  if (isSearching(state.stage)) return beforeSearch(); // the search is one press, and the page shows it slowly afterwards
  return facts.live ? newest() : recordedNow();
}
// Recording only: the moment after the newest yes. The last yes makes the deal done.
const votesNow = () => !state.yes ? 'asked' : momentNamed(`yes-${state.yes}`) ? `yes-${state.yes}` : 'done';
function recordedNow() {
  const votes = votesNow();
  const names = { argument: 'asked', owners: votes, plug: state.isBack ? 'plug-in' : 'plug-out', done: 'done', paper: 'done', number: 'number' };
  if (state.stage === 'open') return state.answered ? facts.run.moments.filter(moment => moment.answered)[state.answered - 1] : momentNamed('open');
  if (state.stage !== 'stopped') return momentNamed(names[state.stage] || 'open');
  // The recording knows one Stop, after some owners had said yes. Pressed at another time, it leaves everything as it was then.
  if (state.grown) return growthStep();
  if (isSettled(state.stoppedFrom)) return momentNamed('done');
  if (['open', 'number', 'letters', 'choice'].includes(state.stoppedFrom)) return momentNamed(state.stoppedFrom === 'open' ? 'open' : 'number');
  return { ...momentNamed('stopped'), upto: momentNamed(votes).upto };
}

// Before anybody asked around we can only suspect a ring. Afterwards we know the rings that came back.
function ringFor(view) {
  const knowsRings = !['open', 'number'].includes(storyStage()) && lastSearch();
  const deal = knowsRings && dealOf(newest()), found = knowsRings ? [...(deal ? [deal.shops] : []), ...offers().map(offer => offer.shops)] : [];
  const ring = view === 'all' ? found[0] : found.find(shops => shops.includes(nameOf(view)));
  return ring || suspectRing(view === 'all' ? home() : view, now());
}
const storyStage = () => state.stage === 'stopped' ? state.stoppedFrom : state.stage;
const dealNow = () => dealOf(facts.live ? newest() : lastSearch() || newest());
const saidYes = () => { const deal = dealOf(facts.live ? newest() : momentNamed(votesNow())); return deal ? deal.said_yes : []; };
const nextOwner = () => dealNow().shops.find(shop => !saidYes().includes(shop));
// The shop whose plug can be pulled: the last one we wait for.
const lastShop = () => dealNow().shops.at(-1);
// Is the agent of this shop dead? Every ring shows it, except in the practice town of the attacks.
const isDead = shop => facts.live ? !isAttack() && newest().desks[folderOf(shop)].asleep : state.stage === 'plug' && shop === lastShop() && !state.isBack;
const newcomer = () => {
  const deal = dealNow(), other = offers().find(({ shops }) => shops.some(shop => !deal.shops.includes(shop)));
  return other && other.shops.find(shop => !deal.shops.includes(shop));
};

// What one shop has written down by now. Inside the search we go by the clock.
function diaryNow(view) {
  if (view === 'all') return [];
  const diary = facts.run.diary[view];
  if (!isSearching(storyStage())) return diary.slice(0, now().upto[view]);
  const until = state.stage === 'stopped' ? state.stoppedClock : searchEnds();
  return diary.slice(0, lastSearch().upto[view]).filter(entry => entry.time <= until);
}
const searchEnds = () => searchLetters().length ? lastRead(searchLetters()) : Infinity;

// The question to an owner: the first one that waits, or the one she wants to answer again.
// The recording asks in the order in which the questions were answered.
const answers = () => facts.run.moments.filter(moment => moment.answered).map(moment => moment.answered);
function question() {
  const all = questionsAt(now()), recorded = !facts.live && answers()[state.answered];
  const waiting = all.find(one => recorded && one.quote === recorded.quote) || all[0];
  if (waiting) return waiting;
  const folder = folders().find(one => now().desks[one].read.some(entry => !entry.sure));
  return folder && { ...now().desks[folder].read.find(entry => !entry.sure), folder };
}
const viewOf = stage => stage === 'open' && question() ? question().folder : MOMENTS[stage].desk || home();
const viewNow = () => state.desk || viewOf(state.stage);
const isVisiting = () => !isAttack() && state.stage !== 'letters' && viewNow() !== viewOf(state.stage);

// ---------------------------------------------------------------- the letters again, slow enough to read

const TRAVEL = 1200; // how long a letter is on its way

// A letter this desk can read stays for a while, a sealed one passes quicker. Many letters pass quicker still.
function slowTurns() {
  const letters = searchLetters(), stay = letters.map(letter => canRead(home(), letter) ? 2600 : 1700);
  const hurry = Math.min(1, 18000 / stay.reduce((sum, ms) => sum + ms, 0));
  let ends = 0;
  return letters.map((letter, i) => { const from = ends; ends += stay[i] * hurry; return { letter, from, until: ends, travel: TRAVEL * hurry }; });
}
const replayLasts = () => slowTurns().length ? slowTurns().at(-1).until : 0;
// Which letter is on its way, how far it has come (0 to 1), and what the real clock said then.
function replayAt(ms) {
  const turns = slowTurns(), i = turns.findIndex(turn => ms < turn.until);
  if (i < 0) return { letter: null, way: 1, clock: searchEnds() };
  const { letter, from, until, travel } = turns[i], way = progress(ms, from, travel), next = (turns[i + 1] || turns[i]).letter;
  const starts = Math.min(letter.arrives, Math.max(letter.time, ...turns.slice(0, i).map(turn => turn.letter.arrives)));
  if (way < 1) return { letter, way, clock: between(starts, letter.arrives, way) };
  return { letter, way, clock: between(letter.arrives, Math.max(letter.arrives, next.time), progress(ms, from + travel, until - from - travel)) };
}
// With reduced motion the search stands still while the first answer comes home.
function stillPicture() {
  const answer = slowTurns().find(({ letter }) => letter.body.rings && canRead(home(), letter)) || slowTurns()[0];
  return answer ? answer.from + answer.travel * 0.55 : Infinity;
}

// ---------------------------------------------------------------- going from moment to moment

let frame = 0;
// Count the milliseconds of this moment. With reduced motion we jump to the end.
function play(lasts = 0, from = 0) {
  cancelAnimationFrame(frame);
  if (!lasts || matchMedia('(prefers-reduced-motion: reduce)').matches) {
    state.ms = lasts && state.stage === 'letters' ? stillPicture() : Infinity;
    return;
  }
  const began = performance.now() - from;
  const tick = time => {
    const ms = Math.max(0, time - began);
    state.ms = ms < lasts ? ms : Infinity;
    if (ms < lasts) frame = requestAnimationFrame(tick);
  };
  state.ms = from;
  frame = requestAnimationFrame(tick);
}
const lastsNow = () => state.stage === 'letters' ? replayLasts() : MOMENTS[state.stage].lasts;

function go(stage, more = {}) {
  const cameFrom = MOMENTS[state.stage].place;
  Object.assign(
    state,
    {
      stage,
      cameFrom,
      desk: null,
      letter: null,
      showsAll: false,
      showsMore: false,
      isBent: false,
      pressedOther: false,
      saidNo: '',
      isBack: false,
      refused: null,
      asksFresh: false,
      ...more,
    },
  );
  play(state.showsAll || more.isCalm ? 0 : lastsNow());
  remember();
}
// All the letters, and the attacks, are side doors. They remember where the story stood.
function aside(stage, more) {
  const isAway = state.showsAll || isAttack();
  go(stage, { ...more, returnTo: isAway ? state.returnTo : state.stage, isBack: state.isBack });
}
const comeBack = () => go(state.returnTo, { isCalm: true, isBack: state.isBack });
function openLetter(letter) {
  cancelAnimationFrame(frame);
  state.letter = letter;
}
// An open letter holds the replay. Closing it lets the replay go on from there.
function closeLetter() {
  const wasOpen = state.letter;
  state.letter = null;
  if (wasOpen && state.ms < Infinity) play(lastsNow(), state.ms);
}
function openDesk(folder) {
  closeLetter();
  Object.assign(state, { desk: folder, refused: null, asksFresh: false });
}

// After every move: the new words are at the top of a phone, the chosen name is in sight,
// and somebody who uses the keyboard does not lose their place when the button they pressed is gone.
const place = () => [state.stage, state.desk, state.grown, state.showsAll, state.refused, state.asksFresh];
async function keepPlace() {
  await Vue.nextTick();
  scrollTo(0, 0);
  const chosen = document.querySelector('nav .chosen'), next = document.querySelector('.press .main, .answer-arrow, .plug');
  if (chosen) chosen.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  if (next && (document.activeElement === document.body || document.activeElement.disabled)) next.focus({ preventScroll: true });
}

// After a refresh the page comes back to the same moment, if the facts still allow it.
const KEPT = ['stage', 'yes', 'answered', 'grown', 'isBack', 'returnTo', 'stoppedFrom', 'stoppedBy', 'showsAll'];
function remember() {
  sessionStorage.setItem('debt-ring', JSON.stringify([facts.live, Object.fromEntries(KEPT.map(name => [name, state[name]]))]));
}
function whereWeWere() {
  const [wasLive, kept] = JSON.parse(sessionStorage.getItem('debt-ring') || '[]');
  if (!kept || wasLive !== facts.live) return null;
  if (!facts.live) return kept;
  const allows = {
    owners: ['letters', 'choice', 'argument', 'owners', 'plug'],
    done: ['done', 'paper', 'growth'],
    stopped: ['stopped'],
    open: ['open'],
    number: ['number', 'letters', 'choice'],
  }[facts.where()];
  const stage = MOMENTS[kept.stage].isAttack ? kept.returnTo : kept.stage;
  const isThere = { letters: lastSearch(), choice: lastSearch(), paper: facts.run.check, growth: facts.run.growth.length }[stage] ?? true;
  return allows.includes(stage) && isThere ? { ...kept, stage, showsAll: false, grown: facts.run.growth.length } : null;
}

// ---------------------------------------------------------------- pressing real buttons

// `saying` tells who is doing what while we wait. Only one press at a time.
let presses = 0;
async function press(name, what, saying, then, more = {}) {
  if (state.busy) return;
  const mine = ++presses;
  state.busy = saying;
  let refusal = null;
  try { await facts.press(name, ...what); } catch (error) { refusal = error; }
  if (mine !== presses) return; // Stop was pressed while we waited, so this answer comes too late
  state.busy = '';
  state.isGone = Boolean(refusal && refusal.gone);
  if (!refusal || more.goesOn && more.goesOn()) return then();
  Object.assign(state, { refused: { text: tidy(refusal.message), ...more }, desk: null, letter: null });
}
const agentOf = shop => `${short(shop)}’s agent`;

const pressNumber = (one, rupees) => press('number', [one.folder, one.quote, rupees], `${agentOf(nameOf(one.folder))} writes it down`, () => {
  state.answered++;
  if (!questionsAt(now()).length) go('number');
});
const askAround = () => press(
  'ask',
  [],
  `${agentOf(nameOf(home()))} asks around`,
  () => go('letters', { yes: 0 }),
  { goesOn: () => allLetters().length > 0 && lastSearch().refused },
);
function sayYes() {
  const shop = nextOwner(), owner = ownerOf(shop);
  press('yes', [folderOf(shop)], `${owner} signs`, () => {
    const isLast = facts.live ? dealNow().state === 'done' : state.yes + 1 === dealNow().shops.length;
    if (!facts.live) state.yes++;
    if (isLast) go('done');
    else if (state.stage !== 'owners') go('owners');
    remember();
  }, { again: ['Ask around again', askAround] });
}
function sayNo() {
  const shop = nextOwner();
  press('no', [folderOf(shop)], `${ownerOf(shop)} says no`, () => { state.saidNo = ownerOf(shop); });
}
const pullPlug = () => press('plug-out', [folderOf(lastShop())], `${agentOf(lastShop())} is being killed`, () => go('plug'));
const plugIn = () => press('plug-in', [folderOf(lastShop())], `${agentOf(lastShop())} is starting`, () => { state.isBack = true; remember(); });
const checkRecord = () => press('check', [], 'A second program reads every line', () => go('paper'));
const grow = () => press(
  'grow',
  [],
  'The agents ask around, the owners sign',
  () => go('growth', { grown: facts.live ? facts.run.growth.length : state.grown + 1 }),
  { again: ['Try to break it', () => runAttack(firstAttack())] },
);
const attackNames = () => Object.keys(facts.run.attack_names);
const firstAttack = () => attackNames()[0];
const runAttack = name => press('attack', [name], 'A practice town opens for the attack', () => aside(name));

// Stop works at any time, even while we wait for something else.
async function pressStop() {
  if (state.stage === 'stopped') return;
  const view = viewNow(), deal = dealNow(), folder = view !== 'all' && !isAttack() ? view : folderOf(deal ? deal.shops.at(-1) : nameOf(home()));
  const more = {
    stoppedBy: folder,
    stoppedFrom: state.showsAll || isAttack() ? state.returnTo : state.stage,
    stoppedClock: state.stage === 'letters' && !state.showsAll ? replayAt(state.ms).clock : searchEnds(),
  };
  state.busy = '';
  await press('stop', [folder], `${ownerOf(nameOf(folder))} presses Stop`, () => go('stopped', more));
}
function letWork(folder) {
  // A deal that was waiting for signatures is dead now. Everything else goes on where it was.
  const back = ['open', 'letters', 'choice', 'argument', 'owners', 'plug'].includes(state.stoppedFrom) && !(dealNow() && dealNow().state === 'open')
    ? 'number'
    : state.stoppedFrom;
  press(
    'start',
    [folder],
    `${ownerOf(nameOf(folder))} signs a new slip for the agent`,
    () => go(questionsAt(newest()).length ? 'open' : back, { isCalm: back !== 'number' }),
  );
}
function startAgain() {
  if (facts.live) state.asksFresh = true;
  else go('open', { yes: 0, grown: 0, answered: 0 });
}
const forgetAll = () => press(
  'fresh',
  [],
  `${inWords(folders().length)} shops open again`,
  () => go(facts.where(), { yes: 0, grown: 0, answered: 0 }),
);

// ---------------------------------------------------------------- the words of a moment

// head: the big words, one string for each line. size: their size in rem. says: the sentences under them.
// main, no and second are the buttons: [text, what it does].
function say(head, size, says, main, more = {}) {
  const longest = Math.max(1, ...head.map(line => line.length));
  const fits = Math.min(size, (more.room || 62) / (0.36 * longest)); // a long name makes the big words smaller
  return {
    head,
    size: fits.toFixed(2) + 'rem',
    says: says.filter(Boolean),
    main,
    top: MOMENTS[state.stage].hasBand && !isVisiting() ? '50.6rem' : '72.6rem',
    headTop: '10.4rem',
    gap: '2.4rem',
    wide: '51rem',
    indent: '4rem',
    ...more,
  };
}
function wordsNow() {
  if (state.asksFresh) {
    return say(
      ['Start again?'],
      11,
      [
        'Every deal, letter and signature made here will be forgotten.',
        `Then ${lower(inWords(folders().length))} shops open again, as on the first day. That takes about ten seconds.`,
      ],
      ['Yes, forget it all', forgetAll],
      { second: ['Go back', () => { state.asksFresh = false; }] },
    );
  }
  if (state.refused) {
    const back = ['Go back', () => { state.refused = null; }], { again } = state.refused;
    if (state.isGone) return say(['The network', 'is gone.'], 13, [state.refused.text, 'What you see here is what the desks said last.'], back);
    return say(
      ['The answer', 'is no.'],
      13,
      [upper(shorten(state.refused.text)).replace(/[.?]?$/, mark => mark || '.')],
      again || back,
      again && { second: back },
    );
  }
  return isVisiting() ? visitWords() : MOMENTS[state.stage].words();
}

function visitWords() {
  const view = viewNow(), own = viewOf(state.stage);
  const back = [own === 'all' ? `Back to all ${lower(inWords(folders().length))}` : `Back to ${short(nameOf(own))}’s desk`, () => openDesk(null)];
  if (view !== 'all') return say([`This is all ${short(nameOf(view))}’s`, 'agent knows.'], 7.6, [], back);
  return say(
    ['No shop sees', 'all the amounts.', 'You do.'],
    9.6,
    ['Each agent knows its own debts, who is in a ring with it, and the smallest amount on the way. There is no list of all the debts anywhere.'],
    back,
  );
}

// ---------------------------------------------------------------- the ring of a moment

// A ring that would have to cross the words does not travel. It opens where it belongs.
function glide(from, to, ms) {
  const start = Math.abs(from.x - to.x) < 10 ? from : { ...to, unit: to.unit * 0.86 }, t = smooth(progress(ms, 0, GLIDE));
  return Object.fromEntries(Object.keys(to).map(key => [key, between(start[key], to[key], t)]));
}
const allSides = (sides, more) => sides.map(side => ({ ...side, ...more }));

function ringsNow() {
  const moment = MOMENTS[state.stage], view = viewNow(), ms = state.ms, isHidden = Boolean(state.refused || state.asksFresh);
  const sides = isAttack() ? [] : readRing(view, now(), diaryNow(view), ringFor(view));
  // a closed ring reaches down to the notebook
  const hidesNotes = ['open', 'number'].includes(state.stage) && !sides.some(side => side.look === 'missing');
  const target = isVisiting() || isHidden && state.stage === 'choice' ? BIG : hidesNotes ? HIGH : moment.place,
    place = glide(state.cameFrom || moment.place, target, ms);
  if (isAttack()) return [moment.ring(attackReport(), place, ms)];
  if (isVisiting() || isHidden && state.stage === 'choice') return [drawRing(sides, place)];
  return [moment.ring(sides, place, ms)].flat();
}

// An owner who said yes has signed under the shop's name. The others show what we are waiting for.
function signNames(ring) {
  const said = saidYes(), { names } = placesFor(ring.length);
  return {
    under: Object.fromEntries(ring.map(shop => [shop, said.includes(shop) ? '' : ownerOf(shop) === state.saidNo ? 'said no' : 'not signed'])),
    shapes: ring.filter(shop => said.includes(shop)).map(shop => { const { x, y } = names[ring.indexOf(shop)]; return placeHand(ownerHand(shop), x, y + 36, 104, 46, INK); }),
  };
}
function drawVotes(sides, place) {
  const { shops, rupees } = dealNow(), signed = signNames(shops);
  return drawRing(
    allSides(sides, { dealt: rupees }),
    place,
    { ...signed, words: inHole([[`${saidYes().length} of ${shops.length}`, 82, 8], ['have signed', 34, 48, { weight: 500 }]]) },
  );
}

// open: the ring explains itself
function drawOpen(sides, place) {
  const label = (text, y, more) => [text, 30, y, { weight: 700, fill: PAPER, ...more }];
  return drawRing(sides, place, {
    extra: Object.fromEntries(sides.map(({ owes }) => [owes, `owner ${ownerOf(owes)}`])),
    shapes: [shape('M-84 -62h168v42h-168Z', { fill: PINK }), shape('M-84 -14h168v42h-168Z', { fill: INK })],
    words: inHole([
      label('Pink is debt', -31),
      label('Black is trust', 17),
      label('Thicker is', 60, { weight: 500, fill: INK }),
      label('more rupees', 87, { weight: 500, fill: INK }),
    ]),
  });
}
// number: the amount she decided grows on the ring
function drawNumber(sides, place, ms) {
  const { answered } = momentNamed('number') || {}, t = smooth(progress(ms, 200, 1500));
  const shop = answered && (newest().desks[answered.folder].read.find(({ quote }) => quote === answered.quote) || {}).shop,
    me = answered && nameOf(answered.folder);
  return drawRing(
    sides.map(side => [side.owes, side.owed].includes(shop) && [side.owes, side.owed].includes(me)
      ? { ...side, pink: side.pink * t, countPink: counting(0, side.pink, t), isMoving: t < 1 }
      : side),
    place,
  );
}
// letters: while they travel, a desk knows only what has reached its diary by now
function drawSearch(_, place, ms) {
  const view = viewNow(), ring = ringFor(view), play = replayNow(), letter = state.letter || play.letter;
  const diary = view === 'all' ? [] : facts.run.diary[view].filter(entry => entry.time <= play.clock);
  const marks = letter ? drawLetter(letter, state.letter ? 0.5 : play.way, ring) : { words: [] };
  const outside = Object.values(facts.run.shops).filter(shop => !ring.includes(shop)),
    writer = letter && outside.find(shop => [letter.from, letter.to].includes(shop));
  const middle = writer || (outside.length === 1 ? outside[0] : null);
  return drawRing(
    readRing(view, now(), diary, ring),
    place,
    { ...marks, words: [...(middle ? [word(short(middle), 0, 13, 40, { stretch: '100%', ...nameLook(middle) })] : []), ...marks.words] },
  );
}
const replayNow = () => state.stage === 'letters' && !state.showsAll
  ? replayAt(state.ms)
  : { letter: null, way: 1, clock: allLetters().length ? lastRead(allLetters()) : Infinity };

// choice: what each ring offers, and what it is worth to us
function drawOffers(sides, _, ms) {
  const shown = shownOffers();
  if (!shown.length) return drawRing(sides, BIG);
  return shown.map(({ shops, offered, rupees }, i) => {
    const whole = offered * shops.length, worth = rupees * shops.length, place = shown.length === 1 ? PAIR[1] : PAIR[i];
    return drawRing(readRing(home(), now(), facts.run.diary[home()], shops), glide(shown.length === 1 ? BIG : PAIR[1 - i], place, ms - i * 200), {
      under: Object.fromEntries(shops.map(shop => [shop, ''])),
      words: inHole([
        [money(whole), Math.min(59, 530 / money(whole).length), -16],
        [worth === whole ? 'worth all of' : `worth ${money(worth)}`, 38, 32, { weight: 500 }],
        [worth === whole ? 'it to her' : 'to her', 38, 70, { weight: 500 }],
      ]),
    });
  });
}
// argument: the part of the bill that comes off
function drawArgument(sides, place, ms) {
  const { seller, buyer, high, low } = findArgument(),
    falls = smooth(progress(ms, 3500, 900)),
    i = sides.findIndex(side => side.owes === buyer && side.owed === seller);
  if (i < 0) return drawRing(sides, place);
  const { from, to } = placesFor(sides.length).sides[i], inner = HOLE + thick(sides[i].ink + sides[i].pink) + 9, hinge = point(inner, from);
  const gap = shape(
    flatBand(inner, inner + thick(high - low), from, to - 5),
    { stroke: PINK, width: 5, dash: '15 10', move: `rotate(${(-3.4 * falls).toFixed(2)} ${at(hinge)})` },
  );
  const says = falls ? 'comes off' : `in ${short(seller)}’s book`;
  const beside = [
    word(money(high - low), 112, -422, 62, { anchor: 'start', kind: 'out' }),
    word(says, 112, -393, 25, { anchor: 'start', stretch: '100%', weight: 700, kind: 'out' }),
  ];
  return drawRing(sides, place, { shapes: [gap], words: i === 0 ? beside : inHole([[money(high - low), 62, 4], [says, 30, 40, { weight: 500 }]]) });
}
// done: on every side the amount of the deal turns from pink to black, at the same moment
function drawDone(sides, place, ms) {
  const { rupees } = dealNow(),
    t = smooth(progress(ms, TURN.waits, TURN.takes)),
    hasLanded = t === 1,
    isSigned = ms > TURN.waits + TURN.takes + 300 && rupees;
  return drawRing(sides.map(side => turnSide(side, rupees, t, { dealt: hasLanded ? 0 : (1 - t) * rupees, isNew: hasLanded, isMoving: !hasLanded, isSigned })), place,
    { words: inHole([[money(0), 104, 16, { weight: hasLanded ? 800 : 200 }], ['changed hands', 32, 54, { weight: 500 }]]) });
}
// A side while `rupees` of it turn from debt into trust. t is 0 before and 1 after.
function turnSide(side, rupees, t, more) {
  const ink = side.ink - rupees, pink = side.pink + rupees;
  return {
    ...side,
    ink: between(ink, side.ink, t),
    pink: between(pink, side.pink, t),
    countInk: counting(ink, side.ink, t),
    countPink: counting(pink, side.pink, t),
    ...more,
  };
}
// The notes on the left already say what is left of each bill, so the ring does not say it again.
const drawPaper = (sides, place) => drawRing(allSides(sides, { isNew: true, isQuiet: true, isSigned: dealNow().rupees }), place);
function drawGrowth(_, place, ms) {
  const step = growthStep(), t = smooth(progress(ms, 700, 1500)), sides = readRing('all', step, [], step.shops);
  return drawRing(
    sides.map(side => turnSide(side, step.rupees, t, {})),
    place,
    {words: inHole([
      [money(step.trust_after), 84, 8, { weight: weightOf(step.trust_after, 200) }],
      [`trust in ${short(leastTrusted(step))}`, 32, 46, { weight: 500 }],
    ])},
  );
}
// The newcomer in a deal: the shop that the first one trusts least.
function leastTrusted({ shops, desks }) {
  const { trust } = desks[home()];
  return shops.slice(1).reduce((least, shop) => trust[shop] < trust[least] ? shop : least);
}
function drawStopped(sides, place) {
  const deal = dealOf(now()), wasOpen = isTorn(), signed = wasOpen ? signNames(deal.shops) : {}, r = 104, c = r * 0.414;
  const octagon = shape(`M${-c} ${-r}H${c}L${r} ${-c}V${c}L${c} ${r}H${-c}L${-r} ${c}V${-c}Z`, { fill: INK });
  return drawRing(
    allSides(sides, { isQuiet: true }),
    place,
    {
      ...(saidYes().length ? signed : {}),
      shapes: [...(saidYes().length ? signed.shapes || [] : []), octagon],
      words: inHole([['Stopped', 50, 17, { fill: PAPER, stretch: '100%' }]]),
    },
  );
}

// ---------------- the attacks happen in a practice town, with the debts and the trust the report gives

const townSides = ({ debts, roads }, ring) => ring.map(owes => {
  const owed = nextIn(ring, owes);
  return { owes, owed, ink: roadIn(roads, owes, owed), pink: debtIn({ accounts: debts }, owes, owed), look: 'solid' };
});
// The first shop, the one that is attacked or attacks, and the one behind it.
const peopleIn = ({ trust }) => ({ me: trust[0].who, target: trust[0].in_, other: trust[1].who });
const thirdFriend = report => report.debts.map(({ owes }) => owes).find(shop => !Object.values(peopleIn(report)).includes(shop));

function drawFaker(report, place, ms) {
  const { me, target, other } = peopleIn(report);
  return { ...drawRing(townSides(report, [me, target, other]), place, drawRefused(report.tried.length, progress(ms, GLIDE, 2500))), kind: 'far' };
}
const crowdOf = report => ({ shops: report.joined, deals: Number(report.tried[0][0].match(/(\d+) deals/)[1]), rupees: rupeesIn(report.tried[0][0]) });
function drawFakeShops(report, place) {
  const { target } = peopleIn(report), crowd = crowdOf(report), friends = report.trust.filter(({ in_ }) => in_ === target);
  const middle = { x: 34, y: 0 }, spots = [{ x: -318, y: -262 }, { x: -318, y: 262 }], move = `translate(${at(middle)})`;
  const roads = spots.map(({ x, y }) => ({ x: x + 62 - middle.x, y: y * 0.94 })), drawn = drawCrowd(crowd, roads);
  const road = (after, { x, y }) => shape(
    `M${at({ x, y })}L${at({ x: x * 0.17, y: y * 0.17 })}`,
    { stroke: INK, width: (drawn.unitsPerRupee * after).toFixed(2), move },
  );
  const names = friends.flatMap(({ who, after }, i) => [
    word(short(who), spots[i].x, spots[i].y, nameSize(short(who)), { stretch: '100%' }),
    word(money(after), spots[i].x, spots[i].y + 46, 48, { weight: weightOf(after, 200) }),
  ]);
  return {
    ...standAt(place),
    label: `${crowd.shops} fake shops crowd round ${short(target)} in ${crowd.deals} thick little rings. Only hairlines lead from ${short(target)} to ${inList(friends.map(({ who }) => short(who)))}.`,
    shapes: [shape(drawn.ink, { fill: INK, move }), shape(drawn.dots, { fill: INK, move }), ...friends.map(({ after }, i) => road(after, roads[i]))],
    words: [word(short(target), middle.x, 12, 36, { stretch: '100%' }), ...names],
  };
}
function drawLiar(report, place, ms) {
  const { me, target, other } = peopleIn(report), t = progress(ms, 900, 1900), cheated = report.trust.filter(({ before, after }) => after < before);
  const lossOf = side => cheated.find(({ who, in_ }) => [side.owes, side.owed].includes(who) && [side.owes, side.owed].includes(in_));
  const sides = townSides(report, [me, target, other]),
    lost = sides.map(side => lossOf(side) && t > 0 ? { ...side, lost: lossOf(side).before, ink: lossOf(side).after } : side);
  if (t === 0 || !cheated.length) return drawRing(sides, place);
  return drawRing(
    lost,
    place,
    {
      under: { [target]: 'trusted' },
      extra: { [target]: `with ${money(cheated[0].after)}` },
      shapes: dropInk(cheated[0].before, sides.flatMap((side, i) => lossOf(side) ? [i] : []), t),
    },
  );
}
// Real trust on the right, a deal that never happened at the bottom, and what the others now believe on the left.
function drawBribe(report, place, ms) {
  const { me, target } = peopleIn(report), friend = thirdFriend(report), { before, after } = report.trust[0], t = smooth(progress(ms, 900, 1500));
  const ring = [me, friend, target],
    [right] = townSides(report, [me, friend]),
    left = { owes: target, owed: me, ink: between(before, after, t), countInk: counting(before, after, t), pink: 0, look: 'solid', isMoving: true };
  const { from, to } = THREE.sides[1], drawn = [drawSide(right, THREE.sides[0], 0, 3), drawSide(left, THREE.sides[2], 2, 3)];
  return {
    ...standAt(place),
    label: `${short(friend)} has really earned ${money(right.ink)} with ${short(me)}. ${short(friend)} and ${short(target)} signed a deal that never happened. Now ${short(me)} trusts ${short(target)} with ${money(after)}.`,
    shapes: [
      ...drawn.flatMap(side => side.shapes),
      shape(flatBand(HOLE + 1.5, HOLE + thick(right.ink) - 1.5, from, to), { fill: 'url(#stripes)', stroke: INK, width: 3 }),
      shape(`M-92 ${HOLE + 20}h184v70h-184Z`, { fill: GROUND }),
    ],
    words: [
      ...drawn.flatMap(side => side.words),
      ...inHole([['signed, but', 30, HOLE + 50], ['never happened', 30, HOLE + 80]]),
      ...ring.flatMap((shop, i) => drawName(shop, THREE.names[i], {})),
    ],
  };
}

// ---------------------------------------------------------------- what stands beside the ring

const lineHigh = (rupees, unit) => (thick(rupees) * unit).toFixed(2) + 'rem';

// open: two answers, each a pink arrow exactly as thick as its rupees
function openDetails() {
  const one = question();
  if (!one) return null;
  const amounts = [...new Set([one.claude_read, one.rupees])].filter(rupees => rupees > 0), pressed = !facts.live && answers()[state.answered];
  const unit = Math.min(BIG.unit, 17 / thick(amounts.reduce((sum, rupees) => sum + rupees, 0)));
  return {
    held: numberWords(one.quote),
    choices: amounts.map(rupees => ({
      amount: money(rupees), weight: weightOf(rupees), ...answerArrow(rupees, unit),
      who: rupees === one.claude_read ? 'is what\nClaude read' : 'is what our own\nword list says',
      label: `${ownerOf(nameOf(one.folder))} says ${money(rupees)}`,
      // The recording only knows what happened after the number that was really pressed.
      press: () => pressed && pressed.rupees !== rupees ? state.pressedOther = true : pressNumber(one, rupees),
    })),
    says: state.pressedOther
      ? `In this recording ${short(nameOf(one.folder))} pressed ${money(pressed.rupees)}. Press that to go on.`
      : `Nobody guesses. Press what ${short(nameOf(one.folder))} meant.`,
  };
}
function answerArrow(rupees, unit) {
  const high = thick(rupees), head = Math.min(56, Math.max(14, high * 0.4)), rem = high * unit, hasRoom = rem > 9;
  return {
    box: `0 0 540 ${high}`,
    d: `M0 0H${540 - head}L540 ${high / 2}L${540 - head} ${high}H0Z`,
    high: rem.toFixed(2) + 'rem',
    color: hasRoom ? PAPER : INK,
    over: hasRoom ? '0rem' : '9.8rem',
    left: hasRoom ? '1.8rem' : '0',
    up: ((hasRoom ? (rem - 7.75) / 2 : rem + 1.58)).toFixed(2) + 'rem',
  };
}
// open and number: the notebook, and what this desk cannot see
function notesDetails() {
  const view = viewNow(), missing = readRing(view, now(), diaryNow(view), ringFor(view)).find(side => side.look === 'missing');
  const { answered } = !facts.live && state.stage === 'open' ? {} : momentNamed('number') || {};
  return {
    label: `${short(nameOf(view))}’s own notes`,
    lines: readNotes(now().desks[view], state.stage === 'number' && answered && answered.folder === view ? answered.rupees : 0),
    unseen: missing ? `What ${short(missing.owes)} owes ${short(missing.owed)}, ${agentOf(nameOf(view))} cannot see.` : '',
  };
}

// letters: the one that is being read, as a sheet of paper. A desk that has no part in it sees only that it exists.
function letterDetails() {
  const letter = state.letter || replayNow().letter, view = viewNow();
  if (!letter) return null;
  const { from, to } = letter,
    verb = letter.isQuestion ? 'asks' : 'answers',
    isOpen = canRead(view, letter),
    says = isOpen ? sayLetter(letter) : `${short(from)} ${verb} ${short(to)}.`;
  const seconds = time => (time - firstSent(allLetters())).toFixed(3) + ' s';
  return {
    n: letter.n,
    isOpen,
    says,
    who: isOpen ? `${agentOf(from)} ${verb} ${agentOf(to)}` : 'A sealed letter',
    size: says.length > 62 ? '5.4rem' : says.length > 34 ? '6.4rem' : '7.6rem',
    hand: agentHand(from),
    digits: letter.signature.slice(0, 16).match(/.{4}/g).join(' '),
    key: `Checked with ${short(from)}’s key. It is real.`,
    when: `sent at ${seconds(letter.time)}, ${letter.isLost ? 'and nobody read it' : `read at ${seconds(letter.arrives)}`}`,
    why: view === 'all' ? '' : `${agentOf(nameOf(view))} is not part of this letter, so it cannot read it. It can only wait.`,
  };
}

// choice: the ring we chose, and the best one we turned down
function shownOffers() {
  const deal = dealNow(), chosen = deal && offers().find(({ shops }) => shops.join() === deal.shops.join());
  return [...(chosen ? [chosen] : []), ...offers().filter(offer => offer !== chosen)].slice(0, 2);
}
function choiceDetails() {
  const shown = shownOffers(), deal = dealNow(), { met } = lastSearch().desks[home()];
  const isNew = (shop, i) => i === 0 || !shown[0].shops.includes(shop),
    people = shown.map(({ shops }, i) => shops.slice(1).filter(shop => isNew(shop, i)));
  const unit = Math.min(PAIR[0].unit, 6.5 / thick(Math.max(1, ...people.flat().map(shop => met[shop].trust))));
  return {
    hasDeal: Boolean(deal), offers: shown.map((offer, i) => ({
      amount: money(offer.offered),
      bills: `off each\nof ${offer.shops.length} bills`,
      isCrowded: people[i].length > 2 || people[i].some(shop => short(shop).length > 9),
      left: shown.length === 1 || i ? 'calc(68rem + var(--more) * 0.5)' : '4rem',
      because: whyNot(offer, deal, i),
      shops: !deal
        ? []
        : people[i].map(shop => ({
          ...trustBar(met[shop].trust, unit),
          name: short(shop),
          claim: `${met[shop].owner}, sells ${met[shop].sells}. Allows deals up to ${money(met[shop].may_cancel_up_to)}, signed.`,
        })),
    })),
    can: `Each can be asked: ${now().desks[home()].can.map(text => text.replace('?', '')).join(', ')}.`,
    more: offers().length > 2 ? `${inWords(offers().length - 2)} more came back. They are worth less to her.` : '',
  };
}
// Why this ring was not taken: it failed on the way, or it is worth less to us.
function whyNot(offer, deal, i) {
  const failed = gaveUpOn(offer.shops), me = agentOf(nameOf(home()));
  if (failed) return `${me} gave up on this ring. ${upper(failed)}`;
  if (!deal || i === 0) return '';
  if (offer.rupees === offer.offered) return `This one takes less debt away, so ${me} turns it down.`;
  return `${whyLess(offer)}, and it turns ${offer.offered > shownOffers()[0].offered ? 'the bigger ring' : 'this ring'} down.`;
}
// Why less can come off than the ring offered: we do not trust everybody in it that far.
function whyLess(offer) {
  const why = upper(shorten(offer.why)).replace(/^We trust (.+) with only (₹[\d,]+)/, `${agentOf(nameOf(home()))} trusts $1 with $2`);
  return `${why}. So only ${money(offer.rupees)} of each bill can come off`;
}
// Trust as a black bar, exactly as thick as the ring next to it. A thin bar has its number above it.
function trustBar(rupees, unit) {
  const high = thick(rupees) * unit, isThin = high < 3;
  return { amount: money(rupees), weight: weightOf(rupees, 200), high: high.toFixed(2) + 'rem', color: isThin ? INK : PAPER, isThin };
}

function argumentDetails() {
  const { seller, papers, checked } = findArgument(),
    last = papers.findIndex(paper => paper.settles),
    shown = papers.slice(Math.max(0, last - 1), Math.max(0, last - 1) + 2);
  const reason = checked && shorten(checked.slice('Checked it: '.length).split('. ')[0].replace(/^our owner's/, `${ownerOf(seller)}’s`));
  return {
    slips: shown.map(paper => ({
      ...paper,
      small: paper.body.length > 110,
      owner: ownerOf(paper.signedBy),
      hand: ownerHand(paper.signedBy),
      verdict: paper.settles ? 'This settles it.' : 'This does not settle it.',
    })),
    checked: reason ? `${short(seller)}’s own agent checked it before giving in. ${reason}.` : '',
  };
}

// owners: what the deal does to the one who is asked, in the program's own words
function ownerDetails() {
  const shop = nextOwner(), { shops } = dealNow(), says = now().desks[folderOf(shop)].deals.at(-1).for_you.map(shorten);
  const later = shops.filter(one => one !== shop && !saidYes().includes(one)).map(ownerOf), minutes = signMinutes();
  return {
    name: ownerOf(shop), shop, isLong: says.join(' ').length > 175 || shop.length > 22, lines: says.slice(0, -1), last: says.at(-1),
    later: later.length
      ? `Then ${later.join(', then ')}. ${upper(every(shops.length))} within ${minutes} minutes, or nothing happens.`
      : `The last of the ${lower(inWords(shops.length))}. If ${minutes} minutes pass first, nothing happens.`,
  };
}
const signMinutes = () => facts.run.diary[home()].map(({ text }) => text.match(/within (\d+) minutes/)).findLast(Boolean)[1];

// done: the number that starts as the heaviest on the page and ends as a thin one
function doneDetails() {
  const { rupees, shops } = dealNow(),
    t = smooth(progress(state.ms, TURN.waits, TURN.takes)),
    hasLanded = t === 1,
    gone = money(rupees * shops.length);
  const roads = shops.map(shop => trustBetween(now(), shop, nextIn(shops, shop))), isSame = roads.every(road => road === roads[0]);
  return {
    gone, hasLanded, weight: Math.round(between(800, 200, t)), size: (between(18, 23, t) * Math.min(1, 9 / gone.length)).toFixed(2) + 'rem',
    says: [
      `${money(rupees)} on every side ${hasLanded ? 'turned' : 'is turning'} from debt into trust.`,
      ...(hasLanded
        ? [
          `They now trust each other with ${isSame ? '' : 'at least '}${money(Math.min(...roads))}.`,
          `The agents settled it in ${secondsFor(allLetters()).toFixed(2)} seconds. ${inWords(shops.length)} people decided.`,
        ]
        : []),
    ],
  };
}

// paper: one note for each owner, with what came off which bill
function paperDetails() {
  const { rupees, shops } = dealNow(),
    sheet = { off: `${money(rupees)} off each bill`, hands: shops.map(ownerHand), signedBy: `Signed by ${inList(shops.map(ownerOf))}` };
  const billsOf = shop => shops.map(owes => ({ owes, owed: nextIn(shops, owes) })).filter(({ owes, owed }) => [owes, owed].includes(shop)).map(({ owes, owed }) => {
    const left = debtIn(now().desks[folderOf(shop)], owes, owed);
    return { who: `${short(owes)} owes ${short(owed)}`, was: money(left + rupees), left: `${money(left)} left` };
  });
  // Many notes or long numbers have no room side by side. Then one sheet for all holds every bill once.
  const isTooWide = shops.length > 3 || shops.some(shop => billsOf(shop).some(({ who, was, left }) => (was + left).length > 21 || who.length > 22));
  if (isTooWide) return {
    ...sheet,
    isOneSheet: true,
    notes: [{ owner: 'all owners', bills: shops.map(shop => billsOf(shop).find(({ who }) => who.startsWith(`${short(shop)} owes`))) }],
  };
  return { ...sheet, notes: shops.map(shop => ({ owner: ownerOf(shop), bills: billsOf(shop) })) };
}

function growthDetails() {
  const steps = facts.run.growth.slice(0, state.grown), { trust_after: next } = growthStep(), unit = Math.min(BIG.unit, 4 / thick(next));
  const row = (rupees, note, isNext) => ({ amount: money(rupees), note, weight: weightOf(rupees, 200), high: lineHigh(rupees, unit), isNext });
  return { steps: [...steps.map(({ rupees }) => row(rupees, 'off each side')).slice(-3), row(next, 'is the most the next one may be', true)] };
}

// stopped, or an owner said no: the slip that waited for signatures is torn in two
const isTorn = () => state.stage === 'owners'
  ? Boolean(state.saidNo)
  : dealOf(now()) && dealOf(now()).state !== 'done' && dealOf(now()).state !== 'open' && !['open', 'number'].includes(state.stoppedFrom);
function tornDetails() {
  const { rupees, shops } = dealNow(), said = saidYes();
  return {
    label: `The slip for ${money(rupees)}, torn in two`,
    off: `${money(rupees)} off each of ${shops.length} bills`,
    names: shops.map(shop => ({ name: ownerOf(shop), hand: said.includes(shop) ? ownerHand(shop) : { d: '', view: '0 0 1 1' } })),
  };
}

// Another shop's desk: its own notes, its own diary, its own part of the ring.
function visitDetails() {
  const view = viewNow(), ring = ringFor(view), desk = now().desks[view], sides = readRing(view, now(), diaryNow(view), ring);
  const isInRing = ({ owes, owed }) => ring.includes(owes) && nextIn(ring, owes) === owed;
  return {
    unseen: sides.filter(side => side.look === 'missing').map(({ owes, owed }) => `What ${short(owes)} owes ${short(owed)}, it cannot see.`).join(' '),
    notes: readNotes(desk), title: `The last lines of ${short(nameOf(view))}’s own diary`, diary: diaryNow(view).slice(-3).map(({ text }) => text),
    elsewhere: desk.accounts.filter(bill => !isInRing(bill)).map(({ owes, owed, rupees }) => `${short(owes)} also owes ${short(owed)} ${money(rupees)}. That is not part of this ring.`).join(' '),
  };
}
// All desks at once: what each of them can see of the ring.
function unionDetails() {
  return folders().map(folder => {
    const sides = readRing(folder, now(), diaryNow(folder), ringFor('all'));
    return {
      name: short(nameOf(folder)),
      sees: sides.every(side => side.look === 'missing') ? 'sees none of it' : 'sees this',
      ring: drawRing(allSides(sides, { isBare: true }), BIG, { isNameless: true }),
    };
  });
}

// ---------------- the attacks

const attackBars = unit => ['before', 'after'].map(when => {
  const { in_, [when]: rupees } = attackReport().trust[0];
  return { ...trustBar(rupees, unit), says: `trust in ${short(in_)}, ${when}` };
});
function triesDetails() {
  const { tried } = attackReport();
  const firstSentence = text => tidy(text).split('. ')[0].replace(/\.?$/, '.'), onOneLine = text => text.length > 75 ? shorten(text) : text;
  return {
    gap: Math.min(0.55, 10.1 / tried.length - 1.37).toFixed(2) + 'rem',
    lines: tried.map(([what, answer]) => ({ what: tidy(what), answer: onOneLine(firstSentence(answer)) })),
  };
}
function liarDetails() {
  const report = attackReport(), { target, other } = peopleIn(report), knownShop = folderOf(other) && folderOf(target);
  const tries = report.tried.map(([what, answer]) => ({ what: `${short(target)} ${lower(tidy(what))}`, answer: answer.includes(', but ') ? `It ${tidy(answer).split(', but ')[1]}` : tidy(answer) }));
  return {
    hands: knownShop
      ? [
        { says: `${short(other)}’s name, drawn from the wrong key`, hand: drawHand([...deskOf(target).key].reverse().join('')), isFalse: true },
        { says: `The same name, drawn from ${short(other)}’s own key`, hand: agentHand(other) },
      ]
      : [],
    tries,
    next: `The next ring leaves ${short(target)} out and asks ${short(report.next_ring.shops[1])} instead, for only ${money(report.next_ring.rupees)}.`,
  };
}
function bribeDetails() {
  const report = attackReport(), { me, target } = peopleIn(report), { before, after } = report.trust[0], friend = thirdFriend(report);
  const isAll = after === roadIn(report.roads, me, friend);
  return {
    before: money(before),
    after: money(after),
    thin: weightOf(before, 150),
    fat: weightOf(after),
    whose: `${short(me)}’s trust in ${short(target)}, before and after.`,
    limit: `The lie raised it to ${money(after)}${isAll ? `, exactly what ${short(friend)} had earned, and not a rupee more` : ''}.`,
  };
}

// ---------------- the white band: the timetable of the letters, or the record drawn the same way

function bandDetails() {
  const isRecord = state.stage === 'paper', view = viewNow(), play = replayNow(), seen = folder => view === 'all' || view === folder;
  const isCrowded = folders().length > 4,
    longest = Math.max(...folders().map(folder => short(nameOf(folder)).length)),
    nameSize = Math.min(2.2, 14 / folders().length, 28 / longest).toFixed(2) + 'rem';
  const rows = folders().map(folder => ({
    name: short(nameOf(folder)),
    under: isCrowded || ownerOf(nameOf(folder)).length > 14
      ? ''
      : `${ownerOf(nameOf(folder))}, port ${newest().desks[folder].profile.address.split(':').pop()}`,
    at: rowPart(folder),
    size: nameSize,
    weight: seen(folder) ? 800 : 400,
    seen: seen(folder) ? 1 : 0.64,
  }));
  if (isRecord) return { ...recordBand(), rows, label: 'The signed record, line by line', right: '29rem' };
  const letters = (state.showsAll ? allLetters() : searchLetters()), mine = letters.filter(letter => canRead(view, letter));
  const reading = state.letter || play.letter, start = firstSent(letters);
  const drawn = drawTimes({
    view,
    letters: mine,
    start,
    end: lastRead(letters),
    clock: play.clock,
    current: reading && canRead(view, reading) ? reading : null,
    hasTags: !state.showsAll,
  });
  const cursor = drawn.x(play.clock), isPlaying = Boolean(play.letter) && !state.letter;
  const sealed = state.showsAll ? [] : letters.filter(letter => !canRead(view, letter) && letter.time < play.clock);
  return {
    ...drawn, rows, label: 'When each letter was sent and read', right: state.showsAll ? '24rem' : '4rem', isPlaying,
    now: cursor / 10 + '%',
    clock: (play.clock - start).toFixed(3) + ' s',
    labels: drawn.labels.filter(label => !isPlaying || Math.abs(label.at - cursor) > (label.at ? 55 : 100)),
    gap: sealed.length && view === home() ? sealedWords(sealed.length, nameOf(view)) : '',
    gapTop: folders().length % 2 ? 50 + 50 / folders().length + '%' : '50%',
    gapLeft: sealed.length ? Math.min(40, drawn.x(sealed[0].time) / 10) + '%' : '0',
    owners: state.showsAll ? ownersBeside() : [],
  };
}
function recordBand() {
  const { bent_line: line, bent_from: from, bent_to: to } = facts.run.check, { isBent } = state;
  return {
    ...drawRecord(facts.run.record, isBent && line, to),
    says: line ? isBent ? `Line ${line} said ${money(from)}. Now it says ${money(to)}.` : `Line ${line} says ${money(from)}.` : '',
    button: isBent ? 'Put it back' : 'Change one digit',
    press: () => { state.isBent = !isBent; },
    key: 'Line by line, each one tied to the one before. A large mark is a deal, a small one a signature.',
  };
}
function ownersBeside() {
  const deal = dealNow(), said = deal ? state.returnTo && dealOf(momentBeforeAside())?.said_yes || [] : [];
  return deal
    ? deal.shops.map(shop => ({ at: rowPart(folderOf(shop)), weight: said.includes(shop) ? 800 : 400, says: ownerOf(shop) + (said.includes(shop) ? ' said yes' : ', not yet') }))
    : [];
}
// The facts of the place in the story from which the visitor opened all the letters.
function momentBeforeAside() {
  if (facts.live) return newest();
  if (isSettled(state.returnTo)) return momentNamed('done');
  return momentNamed(state.yes ? `yes-${state.yes}` : 'asked');
}
const sealedWords = (count, shop) => `${inWords(count)} ${count === 1 ? 'letter' : 'letters'} between the others. ${agentOf(shop)} cannot read ${count === 1 ? 'it' : 'them'}.`;

// ================================================================ the story, moment by moment
// desk: whose desk it is, 'all' or nothing for the first shop. place: where the ring stands. lasts: how long something moves.
// words: the big words and the buttons. ring: the drawing. show: what stands beside it.

const MOMENTS = {
  open: {
    place: BIG, ring: drawOpen, show: () => ({ question: openDetails(), notes: notesDetails() }),
    words: () => say(['Everyone is waiting', 'for someone else', 'to pay.'], 9, [], null),
  },

  number: {
    place: BIG, lasts: 2200, ring: drawNumber, show: () => ({ notes: notesDetails() }),
    words: () => {
      const [me, friend, last] = ringFor(home()),
        others = last
          ? `If ${short(friend)} owes ${short(last)}, the debt goes round in a circle.`
          : `${short(me)} owes ${short(friend)}, and ${short(friend)} owes ${short(me)}.`;
      const canChange = facts.live && question();
      return say(
        ['Who does', short(friend), 'owe?'],
        16,
        [`${others} Then the same amount can come off ${every(last ? 3 : 2)} bills, and nobody pays.`],
        ['Ask around', askAround],
        { room: 50, ...(canChange && { second: ['Change the number', () => go('open', { isCalm: true })] }) },
      );
    },
  },

  letters: {
    place: HIGH, hasBand: true, ring: drawSearch, show: () => ({ letter: letterDetails(), band: bandDetails() }),
    words: () => {
      const view = viewNow(),
        letters = state.showsAll ? allLetters() : searchLetters(),
        mine = letters.filter(letter => canRead(view, letter)),
        hidden = letters.length - mine.length;
      const goOn = state.showsAll ? ['Back to the story', comeBack] : ['See what came back', () => go('choice')],
        took = secondsFor(letters).toFixed(2);
      if (state.letter) return say([], 9, [], goOn, { second: ['Close this letter', closeLetter] });
      if (replayNow().letter) return say([], 9, [], ['Skip to the answer', () => play(0)]);
      if (state.showsAll && view === 'all') {
        const read = claudeReadings().reduce((sum, { from, to }) => sum + to - from, 0);
        return say(
          [`${letters.length} letters.`, `${took} seconds.`],
          13,
          [`${read ? `Claude reading papers took ${read.toFixed(1)} of them. ` : ''}Dashed is a question, solid is an answer, thick is an agent at work. Press any line to open its letter.`],
          goOn,
        );
      }
      if (state.showsAll) return say(
        [`${mine.length} letters.`, `${took} seconds.`],
        13,
        [`These are the ones ${agentOf(nameOf(view))} wrote or read. The other ${hidden} it cannot see.`],
        goOn,
      );
      const says = ['all', home()].includes(view) ? 'This page shows them slower, so they can be read.' : sealedWords(hidden, nameOf(view));
      return say(
        [`${letters.length} letters.`, `${took} seconds.`],
        13,
        [says, 'Press any line to open its letter.'],
        goOn,
        view !== 'all' && hidden && { second: ['Open the sealed ones', () => openDesk('all')] },
      );
    },
  },

  choice: {
    place: PAIR[0], lasts: 900, ring: drawOffers, show: () => ({ choice: choiceDetails() }),
    words: () => {
      const count = offers().length, deal = dealNow(), head = [`${inWords(count)} ${count === 1 ? 'ring' : 'rings'} came back.`];
      if (!deal) return noDealWords(count);
      const next = findArgument() ? 'argument' : 'owners';
      const alone = count === 1
        ? [
          `${agentOf(nameOf(home()))} asked every shop it buys from. Only one way led back to ${short(nameOf(home()))}.`,
          deal.rupees < offers()[0].offered ? `${whyLess(offers()[0])}.` : `${money(deal.rupees)} can come off each of ${deal.shops.length} bills.`,
        ]
        : [];
      return say(
        head,
        8,
        alone,
        [short(deal.shops[1]).length > 10 ? 'Go with this ring' : `Go with ${short(deal.shops[1])}`, () => go(next)],
        {
          headTop: '9.6rem',
          top: '74.7rem',
          second: [state.showsMore ? 'Show the proof' : 'What they say about themselves', () => { state.showsMore = !state.showsMore; }],
        },
      );
    },
  },

  argument: {
    place: LESS, lasts: 5200, ring: drawArgument, show: () => ({ argument: argumentDetails() }),
    words: () => {
      const { seller, buyer, high, low } = findArgument();
      return say(
        ['The books are', `${money(high - low)} apart.`],
        9.4,
        [`${short(seller)}’s book says ${money(high)}. ${short(buyer)}’s says ${money(low)}. ${(seller + buyer).length > 45 ? 'A deal needs one number.' : 'A deal needs one number that both have signed.'}`],
        ['Ask the owners', () => go('owners')],
      );
    },
  },

  owners: {
    desk: 'all', place: BIG, lasts: GLIDE,
    ring: (sides, place) => drawVotes(sides, place),
    show: () => state.saidNo
      ? { torn: tornDetails() }
      : dealNow().state === 'expired'
      ? {}
      : {
        owner: ownerDetails(),
        plug: nextOwner() === lastShop() && canPlug()
          ? { says: short(lastShop()).length > 10 ? 'Pull the plug' : `Pull ${short(lastShop())}’s plug`, press: pullPlug, gap: '-2.4rem' }
          : null,
      },
    words: () => {
      const { rupees, shops, state: how } = dealNow(),
        askAgain = facts.live ? ['Ask around again', askAround] : ['Ask again', () => { state.saidNo = ''; }];
      if (state.saidNo) return say([state.saidNo, 'said no.'], 15, ['Then nothing happens. Every bill stays as it was.'], askAgain);
      if (how === 'expired') return say(
        ['Too late.'],
        15,
        [`Not everybody signed within ${signMinutes()} minutes. So nothing happened, and every bill stays as it was.`],
        askAgain,
      );
      return say(
        ['The agents agree.', 'Only the owners', 'can say yes.'],
        7.6,
        [`${money(rupees)} is marked on every side. It turns from pink to black when ${every(shops.length)} have signed, or not at all.`],
        ['Yes', sayYes],
        { no: ['No', sayNo], indent: nextOwner() === lastShop() && canPlug() ? '37rem' : '4rem' },
      );
    },
  },

  plug: {
    desk: 'all', place: BIG, lasts: 500,
    ring: (sides, place) => drawVotes(sides, place),
    show: () => ({
      wire: `M${isDead(lastShop()) ? 0 : -400} 23.5H14C24 23.5 23 12 30.4 7.4`,
      plug: isDead(lastShop()) ? { says: 'Plug it back in', press: plugIn, gap: '1.6rem' } : null,
    }),
    words: () => {
      const { shops } = dealNow(), name = short(lastShop());
      if (!isDead(lastShop())) return say(
        [`${name}’s`, 'agent is', 'back.'],
        15,
        ['It read its diary, its bills and the record. Nothing was lost, and nothing had moved.'],
        [`${ownerOf(lastShop())} says yes`, sayYes],
      );
      return say(
        [`${name}’s`, 'agent is', 'dead.'],
        15,
        [
          `${inWords(saidYes().length)} ${saidYes().length === 1 ? 'has' : 'have'} signed. Not one rupee has moved.`,
          `Half a deal is no deal. ${upper(every(shops.length))} sign, or nothing happens.`,
        ],
        null,
      );
    },
  },

  done: {
    desk: 'all', place: BIG, lasts: 5400, ring: drawDone, show: () => ({ done: doneDetails() }),
    words: () => say([], 9, [], ['See it in writing', checkRecord], { second: ['Watch it turn again', () => go('done')] }),
  },

  paper: {
    desk: 'all', place: HIGH, lasts: GLIDE, hasBand: true, ring: drawPaper, show: () => ({ paper: paperDetails(), band: bandDetails() }),
    words: () => {
      const { good, bent, bent_line: line } = facts.run.check,
        goOn = canGrow() ? ['Now try the newcomer', grow] : ['Try to break it', () => runAttack(firstAttack())],
        look = { gap: '1.8rem', wide: '60rem', room: 76 };
      if (state.isBent) return say([`Line ${line}`, 'was changed.'], 6.2, [bent[0].split('. ')[1]], goOn, look);
      return say(
        good[0].split('. ').map(text => text.replace(/\.?$/, '.')),
        6.2,
        ['Checked by a second program that uses none of the agents’ code.'],
        goOn,
        look,
      );
    },
  },

  growth: {
    desk: 'all', place: BIG, lasts: 2600, ring: drawGrowth, show: () => ({ growth: growthDetails() }),
    words: () => {
      const name = short(leastTrusted(growthStep())), isLast = state.grown >= (facts.live ? GROWTH_STEPS : facts.run.growth.length);
      return say(
        isLast ? [`${name} is`, 'earning it.'] : [`${name} starts`, 'small.'],
        11,
        ['It may only cancel as much as it has earned so far. Every finished deal lets the next one be bigger.'],
        isLast ? ['Try to break it', () => runAttack(firstAttack())] : ['Ask around again', grow],
      );
    },
  },

  impersonation: {
    isAttack: true,
    place: HIGH,
    lasts: 3200,
    hasBand: true,
    ring: drawFaker,
    show: () => ({ tries: triesDetails(), bars: { top: '35.4rem', list: attackBars(HIGH.unit) } }),
    words: () => {
      const { tried, story, debts_changed: changed } = attackReport(),
        { target } = peopleIn(attackReport()),
        refused = tried.filter(([, answer]) => answer.startsWith('Refused')).length;
      return say(
        [`${inWords(tried.length)} tries to be ${short(target)}.`, `${inWords(refused)} refusals.`],
        8,
        [tidy(story), changed ? 'A debt changed.' : 'No debt changed.'],
        afterAttack(),
        { gap: '1.6rem', room: 72 },
      );
    },
  },

  'fake-reviews': {
    isAttack: true, place: BIG, ring: drawFakeShops, show: () => ({ bars: { top: '60.4rem', list: attackBars(BIG.unit) } }),
    words: () => {
      const report = attackReport(), { target } = peopleIn(report);
      return say(
        [`${report.joined} friends`, 'who don’t', 'exist.'],
        10,
        report.tried.map(([what, answer]) => shorten(`${target} ${lower(tidy(what))}. ${tidy(answer).replace(/ through [^:]+(?=:)/, '')}`)),
        afterAttack(),
        { gap: '1.8rem', moral: 'Fake friends cannot widen the road to a real shop.' },
      );
    },
  },

  'bad-work': {
    isAttack: true, place: BIG, lasts: 3000, ring: drawLiar, show: () => ({ liar: liarDetails() }),
    words: () => {
      const report = attackReport();
      return say(
        [`${short(peopleIn(report).target)} lied.`],
        12.6,
        [tidy(report.story)],
        afterAttack(),
        { second: [state.showsMore ? 'How it was caught' : 'What happened next', () => { state.showsMore = !state.showsMore; }] },
      );
    },
  },

  'bribed-friend': {
    isAttack: true, place: BIG, lasts: 2600, ring: drawBribe, show: () => ({ bribe: bribeDetails() }),
    words: () => say(['This one', 'gets through.'], 11.4, [tidy(attackReport().story)], afterAttack()),
  },

  stopped: { desk: 'all', place: BIG, lasts: GLIDE, ring: drawStopped, show: () => isTorn() ? { torn: tornDetails() } : {}, words: stoppedWords },
};

const canPlug = () => facts.live || Boolean(momentNamed('plug-out'));
const canGrow = () => facts.live ? Boolean(newcomer()) : facts.run.growth.length > 0;
function afterAttack() {
  const next = attackNames()[attackNames().indexOf(state.stage) + 1];
  return next ? [facts.run.attack_names[next], () => runAttack(next)] : ['Start again', startAgain];
}

// The search ended without a deal: the agents' own reasons, and a way on.
function noDealWords(count) {
  const again = ['Ask around again', askAround],
    change = facts.live && question() && { second: ['Change the number', () => go('open', { isCalm: true })] };
  if (!count) return say(
    ['No ring', 'came back.'],
    11,
    [`Nobody could answer yes, so there is nothing to cancel. Every bill stays as it was.`],
    again,
    change,
  );
  return say(
    [`${inWords(count)} ${count === 1 ? 'ring' : 'rings'} came back. ${count === 1 ? 'It could not' : 'None could'} be agreed.`],
    8,
    [],
    again,
    { headTop: '9.6rem', room: 112, ...change },
  );
}

function stoppedWords() {
  const { desks } = facts.live ? newest() : momentNamed('stopped') || now(),
    folder = folders().find(one => desks[one].silenced) || state.stoppedBy,
    name = nameOf(folder),
    signed = saidYes().length;
  const deal = dealOf(now()), hadYes = signed ? `${inWords(signed)} had already said yes. It makes no difference. ` : '';
  let says = 'No deal was open yet. Every bill is as it was.';
  if (deal && deal.state === 'done') says = `What was cancelled stays cancelled. ${agentOf(name)} can start nothing new.`;
  else if (isTorn()) says = `${hadYes}The open deal is dead, ${agentOf(name)} is silent, and every bill is as it was.`;
  else if (facts.live && deal && deal.state === 'open') says = `${agentOf(name)} is silent. It has no part in the open deal, so that one goes on.`;
  return say([ownerOf(name), 'pressed Stop.'], 11.2, [says], facts.live ? ['Let it work again', () => letWork(folder)] : ['Start again', startAgain]);
}

// ================================================================ the page: everything index.html shows

// The line at the top: what are we looking at?
function whisper() {
  const view = viewNow();
  if (isAttack()) return 'A practice town. Nothing real is touched.';
  if (state.stage === 'letters' && state.showsAll) return 'The ring as it was when these letters were sent.';
  if (facts.live && state.stage === 'growth' && view === 'all') return `One press, one whole deal: the agents asked around, and ${every(growthStep().shops.length)} owners said yes.`;
  if (view === 'all') return 'For you, watching. No shop can see all this.';
  const agent = agentOf(nameOf(view)), desk = now().desks[view];
  if (state.stage === 'letters') return `${agent} can read only its own letters.`;
  if (state.stage === 'open' && !isVisiting()) return 'Every shop has its own AI agent, a separate program with its own key.';
  if (desk.asleep) return `${agent} is switched off. This is what it wrote down.`;
  if (state.stage === 'stopped' && desk.silenced) return `${agent} has been silent since Stop was pressed.`;
  return `Only what ${agent} knows.`;
}
// The line at the bottom: is this live, and who answered?
function honest() {
  const source = state.isGone ? 'Not live any more.' : facts.live ? 'Live, on this computer.' : `Replay of a run recorded ${facts.run.recorded}.`;
  if (isAttack()) return `${source} This attack took ${attackReport().seconds} seconds.`;
  const letters = allLetters(), { live, saved } = now().claude || newest().claude;
  const claude = !saved
    ? 'Claude answered live.'
    : !live
    ? 'Claude’s answers are saved ones, not live.'
    : `Claude answered ${live} times live, ${saved} from saved answers.`;
  return `${source} ${letters.length ? `${letters.length} letters in ${secondsFor(letters).toFixed(2)} seconds, shown slower. ` : ''}${claude}`;
}

const page = Vue.computed(() => {
  if (!state.isOpen) return null;
  measure();
  const moment = MOMENTS[state.stage],
    view = viewNow(),
    visits = isVisiting(),
    isHidden = Boolean(state.refused || state.asksFresh),
    words = wordsNow();
  const tab = (name, isOn, press) => ({ name, isOn, press });
  const show = isHidden ? {} : visits ? view === 'all' ? { union: unionDetails() } : { visit: visitDetails() } : moment.show();
  return {
    rings: ringsNow(), words, show, isBusy: Boolean(state.busy), hasBand: Boolean(moment.hasBand) && !visits, whisper: whisper(), honest: honest(),
    tabsAre: isAttack() ? 'Attacks' : 'Whose desk to look at',
    tabs: isAttack()
      ? attackNames().map(name => tab(facts.run.attack_names[name], name === state.stage, () => runAttack(name)))
      : [...folders(), 'all'].map(folder => tab(folder === 'all' ? `All ${lower(inWords(folders().length))}` : short(nameOf(folder)), folder === view, () => openDesk(folder))),
    links: [
      ...(['open', 'stopped', attackNames().at(-1)].includes(state.stage) ? [] : [['Start again', startAgain]]),
      ...(isAttack()
        ? [['Back to the story', comeBack]]
        : [
          ...(allLetters().length ? [['All the letters', () => aside('letters', { showsAll: true, desk: 'all' })]] : []),
          ['Try to break it', () => runAttack(firstAttack())],
        ]),
    ],
    spoken: state.busy || [
      show.owner ? `${saidYes().length} of ${dealNow().shops.length} have signed. Now ${show.owner.name} is asked.` : '',
      ...words.head,
      show.letter ? `${show.letter.who}: ${show.letter.says}` : '',
      show.done && show.done.hasLanded ? `${show.done.gone} of debt is gone. Nobody paid a rupee.` : '',
      ...words.says,
    ].filter(Boolean).join(' '),
  };
});
// One scale for the whole page, worked out from the debts and the trust of the town we look at.
// The heaviest type is for the amount of the biggest deal. Before there is a deal, it is for the smallest bill.
function measure() {
  const smallest = bills => Math.min(...bills.map(bill => bill.rupees));
  if (isAttack()) {
    const { debts, roads } = attackReport();
    return setScale([{ bills: debts, roads }], smallest(debts));
  }
  const town = moment => Object.values(moment.desks).map(desk => ({ bills: billsOn(desk), roads: desk.roads }));
  const deals = ['open', 'number'].includes(state.stage) || !lastSearch() ? [] : newest().desks[home()].deals.map(deal => deal.rupees);
  setScale(facts.run.moments.flatMap(town), deals.length ? Math.max(...deals) : smallest(town(facts.run.moments[0]).flatMap(({ bills }) => bills)));
}

Vue.createApp({ template: '#page', setup: () => ({ page, state, pressStop, openLetter, NOTEBOOK_EDGE, TORN_HALVES, PAPER, INK }) }).mount('#app');

openFacts().then(() => {
  const asked = new URLSearchParams(location.search).get('at'); // index.html?at=paper opens the recording at that moment
  const start = MOMENTS[asked] ? jumpTo(asked) : whereWeWere() || { stage: facts.where(), stoppedFrom: whereItStopped() };
  Object.assign(state, start, { cameFrom: MOMENTS[start.stage].place, isOpen: true });
  play(state.showsAll ? 0 : lastsNow());
  Vue.nextTick(() => Vue.watch(place, keepPlace));
});
// Somebody opens the page after Stop was pressed: the newest deal tells how far the story had come.
function whereItStopped() {
  const deal = dealOf(now());
  return !deal ? 'open' : deal.state === 'done' ? 'done' : 'owners';
}
function jumpTo(stage) {
  const deal = lastSearch() && dealOf(lastSearch()), all = deal ? deal.shops.length : 0, stop = momentNamed('stopped');
  const yes = {
    plug: all - 1,
    done: all,
    paper: all,
    growth: all,
    stopped: stop && deal ? stop.desks[home()].deals.at(-1).said_yes.length : 0,
  }[stage] || 0;
  return { stage, yes, grown: stage === 'growth' ? 1 : 0, stoppedFrom: 'owners' };
}
