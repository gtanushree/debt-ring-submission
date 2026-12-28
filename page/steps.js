// Where we are in the story, how we go from one moment to the next, and how the real buttons are pressed.
// What the page says is in moments.js, what it draws is in pictures.js and beside.js.

// ---------------------------------------------------------------- where we are in the story

const state = Vue.reactive({
  isOpen: false,       // the facts are there
  stage: 'network',    // the moment we are in: a name in MOMENTS
  ms: 0,               // milliseconds since this moment began. Everything that moves follows from it
  plays: 0,            // how often something began to move, so that a letter that begins again is spoken again
  cameFrom: null,      // where the ring stood in the moment before
  desk: null,          // the desk the visitor opened, if it is not the one of this moment
  letter: null,        // the letter the visitor opened
  showsAll: false,     // all the letters, and not only the search
  showsMore: false,    // the second half of a full screen
  speaker: '',         // the shop whose slip was pressed, so its agent says who it is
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
  hasDoor: false,      // online: our server can start a network for this visitor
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
const isBeginning = stage => ['network', 'open', 'number'].includes(stage); // nobody has asked around yet
const isSearching = stage => ['letters', 'choice'].includes(stage);
const isSettled = stage => ['done', 'network-after', 'paper', 'growth'].includes(stage);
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
  if (state.stage === 'stopped') return recordedStop();
  if (state.stage === 'open' && state.answered) return facts.run.moments.filter(moment => moment.answered)[state.answered - 1];
  // The page's moment on the left, the press in the recording that shows it on the right.
  const pressFor = {
    open: 'open',
    number: 'number',
    argument: 'asked',
    owners: votesNow(),
    plug: state.isBack ? 'plug-in' : 'plug-out',
    done: 'done',
    'network-after': 'done',
    paper: 'done',
  };
  return momentNamed(pressFor[state.stage] || 'open');
}
// The recording knows one Stop, after some owners had said yes. Pressed at another time, it leaves everything as it was then.
function recordedStop() {
  const from = state.stoppedFrom;
  if (state.grown) return growthStep();
  if (isSettled(from)) return momentNamed('done');
  if (['network', 'open'].includes(from)) return momentNamed('open');
  if (['number', 'letters', 'choice'].includes(from)) return momentNamed('number');
  return { ...momentNamed('stopped'), upto: momentNamed(votesNow()).upto };
}

// Before anybody asked around we can only suspect a ring. Afterwards we know the rings that came back.
function ringFor(view) {
  const knowsRings = !isBeginning(storyStage()) && lastSearch();
  const deal = knowsRings && dealOf(newest()), found = knowsRings ? [...(deal ? [deal.shops] : []), ...offers().map(offer => offer.shops)] : [];
  const ring = view === 'all' ? found[0] : found.find(shops => shops.includes(nameOf(view)));
  return ring || suspectRing(view === 'all' ? home() : view, now());
}
const storyStage = () => state.stage === 'stopped' ? state.stoppedFrom : state.stage;
// The deal the last search ended with. Nothing, if that search failed.
const dealFound = () => lastSearch().refused ? undefined : dealNow();
const dealNow = () => dealOf(facts.live ? newest() : lastSearch() || newest());
const saidYes = () => { const deal = dealOf(facts.live ? newest() : momentNamed(votesNow())); return deal ? deal.said_yes : []; };
const nextOwner = () => dealNow().shops.find(shop => !saidYes().includes(shop));
// Which town is this? After "Start again" the record begins anew, so its first line is another one.
const townNow = () => facts.run.record[0]?.hash;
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

// A letter that is spoken stays as long as its voice. Of the others, one that this desk can read stays for a while, a sealed one passes quicker.
// The whole search has a longest time, and the silent letters share what the voices leave of it.
const LONGEST = { silent: 18000, spoken: 12000 };
function slowTurns() {
  const letters = searchLetters(), voices = letters.map(letter => voiceLasts(letter, letters)), spoken = total(voices);
  const stay = letters.map((letter, i) => voices[i] ? 0 : canRead(home(), letter) ? 2600 : 1700);
  const hurry = Math.min(1, Math.max(500, (spoken ? LONGEST.spoken : LONGEST.silent) - spoken) / total(stay));
  return inTurn(letters, voices, stay.map(ms => ms * hurry))
    .map(turn => ({ ...turn, travel: turn.voice ? Math.min(TRAVEL, turn.voice * 0.7) : TRAVEL * hurry }));
}
// One letter after the other: each takes as long as its voice, or its silent time, and the next one begins when it ends.
function inTurn(letters, voices, silent, starts = 0) {
  let ends = starts;
  return letters.map((letter, i) => ({ letter, voice: voices[i], from: ends, until: ends += voices[i] || silent[i] }));
}
const total = numbers => numbers.reduce((sum, one) => sum + one, 0);
// How many milliseconds the voice for this letter needs, with a breath after it. 0 if it stays silent.
// An agent that writes the same words to two shops says them once: to the one that asked aloud, or else to the first.
// Where nothing moves, no letter is spoken.
function voiceLasts(letter, letters) {
  const words = sayLetter(letter), same = letters.filter(other => other.from === letter.from && sayLetter(other) === words);
  const askedAloud = ({ from, to }) => letters.some(asks => asks.body.path && asks.from === to && asks.to === from && secondsOf(to, sayLetter(asks)));
  const spoken = same.find(askedAloud) || same[0];
  const seconds = spoken === letter && !isStill() ? secondsOf(letter.from, words) : 0;
  return seconds && seconds * 1000 + 150;
}
// Somebody asked their computer for less movement.
const isStill = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const replayLasts = () => slowTurns().length ? slowTurns().at(-1).until : 0;
// Which letter is on its way, how far it has come (0 to 1), and what the real clock said then.
// `open` is the letter on the paper: a silent one that hurries past could not be read, so the spoken one before it stays.
function replayAt(ms) {
  const turns = slowTurns(), i = turns.findIndex(turn => ms < turn.until);
  if (i < 0) return { letter: null, way: 1, clock: searchEnds() };
  const { letter, from, until, travel } = turns[i], isQuick = until - from < 800;
  const open = isQuick && turns.slice(0, i).findLast(turn => turn.voice)?.letter || letter;

  // First the letter travels. The real clock never runs back, also when two letters were on their way at once.
  const way = progress(ms, from, travel);
  if (way < 1) {
    const earlier = turns.slice(0, i).map(turn => turn.letter.arrives);
    const starts = Math.min(letter.arrives, Math.max(letter.time, ...earlier));
    return { letter, open, way, clock: between(starts, letter.arrives, way) };
  }
  // Then it lies open to be read, and the real clock runs on to the next letter.
  const next = i + 1 < turns.length ? turns[i + 1].letter : letter;
  const read = progress(ms, from + travel, until - from - travel);
  return { letter, open, way, clock: between(letter.arrives, Math.max(letter.arrives, next.time), read) };
}
// With reduced motion the search stands still while the first answer comes home.
function stillPicture() {
  const answer = slowTurns().find(({ letter }) => letter.body.rings && canRead(home(), letter)) || slowTurns()[0];
  return answer ? answer.from + answer.travel * 0.55 : Infinity;
}

// ---------------------------------------------------------------- the voices. sound.js plays them, and here we say who speaks when

// The letters of the argument, one after the other. A silent one has a second and a half.
// The page has just changed, so everybody first takes a breath.
function argumentTurns() {
  const { seller, buyer } = findArgument(), isTheirs = ({ from, to }) => [seller, buyer].includes(from) && [seller, buyer].includes(to);
  // The two may also have a bill the other way round. Nobody argues about that one.
  const isAboutIt = ({ from, body }) => body.bill ? body.bill.owes === buyer : body.we_say && from === seller;
  const letters = allLetters().filter(letter => isTheirs(letter) && isAboutIt(letter));
  return inTurn(letters, letters.map(letter => voiceLasts(letter, letters)), letters.map(() => 1500), 700);
}
const turnsNow = () => state.stage === 'argument' ? argumentTurns() : state.stage === 'letters' && !state.showsAll ? slowTurns() : [];
const turnNow = () => state.ms < Infinity ? turnsNow().find(({ from, until }) => state.ms >= from && state.ms < until) : undefined;
// The page watches this letter. As soon as it is another one, that one is spoken. When the page shows something else, nobody speaks.
const showsOther = () => state.letter || state.busy || state.refused || state.asksFresh || isVisiting();
const letterToSpeak = () => showsOther() || !turnNow()?.voice ? null : turnNow().letter;
const speakLetter = letter => letter && speak(letter.from, sayLetter(letter));

// A slip was pressed: its agent says who it is, and only what stands on the slip.
const introduction = ({ shop, profile }) => `I am the agent of ${shop}. I work for ${profile.owner}. I may cancel up to ${money(profile.may_cancel_up_to)}, and only if ${profile.owner} says yes.`;
function introduce(desk) {
  state.speaker = desk.shop;
  if (isDead(desk.shop)) hush(); // the page says so
  else speak(desk.shop, introduction(desk));
}
// The switch at the top. With sound the letters have another pace, so the one that is being read begins again.
function turnSound() {
  const isReading = ['letters', 'argument'].includes(state.stage) && state.ms < Infinity && !state.letter, letter = turnNow()?.letter;
  sound.isOn = !sound.isOn;
  hush();
  if (isReading) play(lastsNow(), turnsNow().find(turn => turn.letter === letter)?.from);
}
// After a pause the replay goes on where it was. Only a spoken letter begins again, so nobody hears half a sentence.
const resume = () => state.ms < Infinity && play(lastsNow(), turnNow()?.voice ? turnNow().from : state.ms);
// While another browser tab is in front, nothing moves here. Coming back is the end of such a pause.
document.addEventListener('visibilitychange', () => { if (!document.hidden && !state.letter) resume(); });

// ---------------------------------------------------------------- going from moment to moment

let frame = 0;
// Count the milliseconds of this moment. With reduced motion we jump to the end.
function play(lasts = 0, from = 0) {
  hush();
  cancelAnimationFrame(frame);
  state.plays++;
  if (!lasts || isStill()) {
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
const lastsNow = () => state.stage === 'letters' ? replayLasts() : Math.max(MOMENTS[state.stage].lasts || 0, turnsNow().at(-1)?.until || 0);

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
      speaker: '',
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
  hush();
  cancelAnimationFrame(frame);
  state.letter = letter;
  if (canRead(viewNow(), letter)) speakLetter(letter);
}
// An open letter holds the replay. Closing it lets the replay go on from there.
function closeLetter() {
  if (!state.letter) return;
  hush();
  state.letter = null;
  resume();
}
function openDesk(folder) {
  hush();
  closeLetter();
  Object.assign(state, { desk: folder, speaker: '', refused: null, asksFresh: false });
  resume();
}

// After every move: the new words are at the top of a phone, the chosen name is in sight,
// and somebody who uses the keyboard does not lose their place when the button they pressed is gone.
const whatIsShown = () => [state.stage, state.desk, state.grown, state.showsAll, state.refused, state.asksFresh];
const showChosenName = () => document.querySelector('nav .chosen')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
async function keepPlace() {
  await Vue.nextTick();
  scrollTo(0, 0);
  showChosenName();
  const next = document.querySelector('.press .main, .answer-arrow, .plug');
  if (next && (document.activeElement === document.body || document.activeElement.disabled)) next.focus({ preventScroll: true });
}

// After a refresh the page comes back to the same moment, if the facts still allow it.
// A browser can forbid us to keep anything. Then a refresh begins where the story stands.
const KEPT = ['stage', 'yes', 'answered', 'grown', 'isBack', 'returnTo', 'stoppedFrom', 'stoppedBy', 'showsAll'];
function remember() {
  try { sessionStorage.setItem('debt-ring', JSON.stringify([facts.live, Object.fromEntries(KEPT.map(name => [name, state[name]]))])); } catch { /* forbidden */ }
}
function remembered() {
  try { return JSON.parse(sessionStorage.getItem('debt-ring') || '[]'); } catch { return []; }
}
function whereWeWere() {
  const [wasLive, kept] = remembered();
  if (!kept || wasLive !== facts.live) return null;
  if (!facts.live) return kept;
  const allows = {
    owners: ['letters', 'choice', 'argument', 'owners', 'plug'],
    done: ['done', 'network-after', 'paper', 'growth'],
    stopped: ['stopped'],
    open: ['network', 'open'],
    number: ['network', 'number', 'letters', 'choice'],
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
  const mine = ++presses, town = townNow();
  hush();
  state.busy = saying;
  let refusal = null;
  try { await (name === 'live' ? moveIn(() => mine === presses) : facts.press(name, ...what)); } catch (error) { refusal = error; }
  if (mine !== presses) return; // Stop was pressed while we waited, so this answer comes too late
  state.busy = '';
  state.isGone = Boolean(facts.live && refusal && (refusal.gone || name === 'live')); // without a new network, the old one is still gone
  if (name !== 'fresh' && townNow() !== town) return beginAnew(); // somebody pressed "Start again" in another window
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
  }, { again: ['Ask around again', askAround], goesOn: () => facts.live && dealNow()?.state === 'expired' }); // too late: the page says so
}
function sayNo() {
  const shop = nextOwner();
  press('no', [folderOf(shop)], `${ownerOf(shop)} says no`, () => { state.saidNo = ownerOf(shop); });
}
const pullPlug = () => press('plug-out', [folderOf(lastShop())], `${agentOf(lastShop())} is being killed`, () => go('plug'));
const plugIn = (shop, then) => press('plug-in', [folderOf(shop)], `${agentOf(shop)} is starting`, then);
const checkRecord = () => press('check', [], 'A separate checker reads every line', () => go('paper'));
const grow = () => press(
  'grow',
  [],
  'The agents ask around, the owners sign',
  () => go('growth', { grown: facts.live ? facts.run.growth.length : state.grown + 1 }),
  { again: tryToBreakIt() },
);
const attackNames = () => Object.keys(facts.run.attack_names);
const tryToBreakIt = () => ['Try to break it', () => runAttack(attackNames()[0])];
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
  const back = ['network', 'open', 'letters', 'choice', 'argument', 'owners', 'plug'].includes(state.stoppedFrom) && !(dealNow() && dealNow().state === 'open')
    ? 'number'
    : state.stoppedFrom;
  press(
    'start',
    [folder],
    `${ownerOf(nameOf(folder))} signs a new slip for the agent`,
    () => go(questionsAt(newest()).length ? 'open' : back, { isCalm: back !== 'number' }),
  );
}
// The page begins with the network itself. Only if the story has already gone on, it opens there.
const firstMoment = () => isBeginning(facts.where()) ? 'network' : facts.where();
const beginAnew = () => go(firstMoment(), { yes: 0, grown: 0, answered: 0 });
function startAgain() {
  if (!facts.live) return beginAnew();
  hush();
  cancelAnimationFrame(frame); // the letters wait too. "Go back" lets them go on
  state.asksFresh = true;
}
const forgetAll = () => press('fresh', [], `${inWords(folders().length)} shops open again`, beginAnew);

// Online: a network only for this visitor, or the recording again.
const runLive = () => press('live', [], `${inWords(folders().length)} shops open, only for you`, () => {}, { again: ['Try again', runLive] });
const seeReplay = () => { location.href = location.pathname; };
