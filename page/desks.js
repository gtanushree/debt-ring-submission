// What each shop knows. Everything here is read from facts.run, and read again after every press.
// A "desk" is all that one shop's own agent can tell its owner. A "folder" is that shop's folder name, such as "meera".
// home() is the folder of the shop where the story starts. It is in facts.js.

// ---------------------------------------------------------------- shops and people

const folders = () => Object.keys(facts.run.shops);
const nameOf = folder => facts.run.shops[folder];
const folderOf = shop => folders().find(folder => nameOf(folder) === shop);
const deskOf = shop => newest().desks[folderOf(shop)];
const ownerOf = shop => deskOf(shop).profile.owner;

// "Meera Garments" is Meera: the first word that no other shop has in its name.
function short(shop) {
  const others = Object.values(facts.run.shops).filter(other => other !== shop).flatMap(other => other.split(' '));
  return shop.split(' ').find(word => !others.includes(word)) || shop;
}
const shorten = text => Object.values(facts.run.shops).reduce((said, shop) => said.split(shop).join(short(shop)), text);

// ---------------------------------------------------------------- moments: what every desk said after each press

// The newest facts. In the recording Stop was pressed in a run of its own, so that moment is not the newest one.
const newest = () => facts.run.now || facts.run.moments.findLast(moment => moment.name !== 'stopped');
const momentNamed = name => facts.run.moments.findLast(moment => moment.name === name);
const lastSearch = () => momentNamed('asked');
function beforeSearch() {
  const { moments } = facts.run;
  return moments[moments.indexOf(lastSearch()) - 1] || newest();
}
// The deal we talk about: the newest one. If the last search failed, an older deal only counts while it is open, or when it is done.
function dealOf(moment) {
  const search = lastSearch(), deal = moment.desks[home()].deals.at(-1);
  if (!search || !deal) return undefined;
  return !search.refused || ['open', 'done'].includes(deal.state) ? deal : undefined;
}
const offers = () => lastSearch() ? lastSearch().desks[home()].offers : [];

// The lines where Claude and our own code read a different number, with the shop they belong to.
const questionsAt = moment => folders().flatMap(folder => moment.desks[folder].questions.map(question => ({ ...question, folder })));

// ---------------------------------------------------------------- debt and trust between two shops

const nextIn = (ring, shop) => ring[(ring.indexOf(shop) + 1) % ring.length];
const billIn = (desk, owes, owed) => desk.accounts.find(bill => bill.owes === owes && bill.owed === owed);
const debtIn = (desk, owes, owed) => (billIn(desk, owes, owed) || { rupees: 0 }).rupees;
const roadIn = (roads, a, b) => (roads.find(({ shops }) => shops.includes(a) && shops.includes(b)) || { rupees: 0 }).rupees;
// Trust is the sum of finished deals. It is on the public record, so every desk knows it.
const trustBetween = (moment, a, b) => roadIn(moment.desks[home()].roads, a, b);

// The least a shop has learned about a debt between two others, from the letters in its own diary.
function atLeast(diary, owes, owed) {
  const amounts = diary.filter(entry => entry.letter).map(({ letter: { body } }) => {
    const ring = body.rings && body.rings[0];
    const shops = ring ? ring.shops : body.path || [];
    if (!shops.includes(owes) || nextIn(shops, owes) !== owed) return 0;
    return ring ? ring.rupees : body.smallest;
  });
  return Math.max(0, ...amounts);
}
const dealtSince = (moment, a, b) => Object.values(moment.desks).some(desk => desk.deals.some(deal => deal.state === 'done' && deal.shops.includes(a) && deal.shops.includes(b)));

// One side of a ring, as one desk knows it. `view` is a folder, or 'all' for the people who watch.
function readSide(view, moment, diary, owes, owed) {
  const side = { owes, owed, ink: trustBetween(moment, owes, owed), pink: 0, look: 'solid' };
  const isOurs = [owes, owed].includes(nameOf(view));
  if (view !== 'all' && !isOurs) {
    if (dealtSince(moment, owes, owed)) return { ...side, unknown: true };
    const least = atLeast(diary, owes, owed);
    return least ? { ...side, pink: least, look: 'at least' } : { ...side, ink: 0, look: 'missing' };
  }
  const desk = moment.desks[isOurs ? view : folderOf(owes)];
  if (desk.trouble) return { ...side, ink: 0, look: 'missing' }; // its notes were not read, so nobody knows
  const waiting = desk.questions.find(question => [owes, owed].includes(question.shop));
  if (waiting) return { ...side, look: 'undecided', guesses: [waiting.rupees, waiting.claude_read].filter(Boolean) };
  return { ...side, pink: debtIn(desk, owes, owed) };
}
const readRing = (view, moment, diary, ring) => ring.map(shop => readSide(view, moment, diary, shop, nextIn(ring, shop)));

// All bills on a desk, also the ones where the owner still has to say how much it is.
function billsOn({ shop: me, accounts, questions }) {
  const waiting = questions.map(({ shop, change, rupees, claude_read: read }) => ({ ...(change.startsWith('they') ? { owes: shop, owed: me } : { owes: me, owed: shop }), rupees: Math.max(rupees, read) }));
  return [...accounts, ...waiting];
}
// Before anybody has asked around, a desk can only suspect a circle: somebody owes it, and it owes somebody.
function suspectRing(folder, moment) {
  const me = nameOf(folder), bills = billsOn(moment.desks[folder]);
  const others = Object.values(facts.run.shops).filter(shop => shop !== me);
  const seller = (bills.find(bill => bill.owes === me) || {}).owed;
  const buyers = bills.filter(bill => bill.owed === me).map(bill => bill.owes);
  const buyer = buyers.find(shop => shop !== seller) || buyers[0];
  const left = others.filter(shop => shop !== seller && shop !== buyer);
  const ring = [...new Set([me, seller || left.shift(), buyer || left.shift()])].filter(Boolean);
  const start = Math.max(0, ring.indexOf(nameOf(home())));
  return [...ring.slice(start), ...ring.slice(0, start)];
}

// ---------------------------------------------------------------- letters

// The letters of the last search, oldest first. Each one is in two diaries, the writer's and the reader's.
// We work them out once for each search, because a moving picture asks for them sixty times a second.
let sorted = { search: null, letters: [] };
function allLetters() {
  const search = lastSearch();
  if (sorted.search !== search) sorted = { search, letters: search ? sortLetters(search) : [] };
  return sorted.letters;
}
function sortLetters(search) {
  const inDiary = folder => facts.run.diary[folder].slice(search.since[folder], search.upto[folder]).filter(entry => entry.letter);
  const arrivedAt = letter => (inDiary(folderOf(letter.to)).find(entry => entry.letter.signature === letter.signature) || {}).time;
  const sent = new Map(folders().flatMap(inDiary).map(({ letter }) => [letter.signature, letter]));
  return [...sent.values()]
    .sort((a, b) => a.time - b.time)
    .map((letter, i) => ({ ...letter, n: i + 1, isQuestion: Boolean(letter.body.question), arrives: arrivedAt(letter) || letter.time, isLost: !arrivedAt(letter) }));
}
// Looking for a ring comes first, agreeing the bills comes after it.
const searchLetters = () => allLetters().filter(letter => letter.body.path || letter.body.rings);
const canRead = (view, letter) => view === 'all' || [letter.from, letter.to].includes(nameOf(view));
const firstSent = letters => letters[0].time;
const lastRead = letters => Math.max(...letters.map(letter => letter.arrives));
const secondsFor = letters => letters.length ? lastRead(letters) - firstSent(letters) : 0;

// Where nobody writes for a while and the next writer says what a paper settles, Claude was reading that paper.
function claudeReadings() {
  const letters = allLetters();
  return letters.slice(1).map((letter, i) => ({ from: lastRead(letters.slice(0, i + 1)), to: letter.time, by: letter.from }))
    .filter(({ from, to, by }) => to - from > 0.2 && facts.run.diary[folderOf(by)].some(({ time, text }) => time > from && time <= to && isAboutPaper(text)));
}
const isAboutPaper = text => /^“.*” (settles|does not settle) it\. /.test(text);

// What a letter says, in the words of a shopkeeper.
function sayLetter({ from, to, body }) {
  if (body.path) return `Does the money you owe come back to ${from === body.path[0] ? 'me' : short(body.path[0])}?`;
  if (body.rings && !body.rings.length) return 'No. It does not come back.';
  if (body.rings) return sayWayBack(body.rings[0], from, to);
  if (body.we_say) return `No. Our book says ${money(body.we_say)}.`;
  if (body.paper) return `Here is the note your owner signed. ${money(body.bill.rupees)} is right.`;
  if (body.question === 'sign our bill') return `We owe you ${money(body.bill.rupees)}. Will you sign that?`;
  if (body.question) return to === body.ring[0]
    ? 'Our bill is agreed too. That was the last one in the ring.'
    : `Our bill is agreed. Now agree yours with ${short(nextIn(body.ring, to))}.`;
  if (body.bill) return `Signed. ${short(body.bill.owes)} owes ${short(body.bill.owed)} ${money(body.bill.rupees)}.`;
  return body.receipts.length === 1
    ? 'Here is a receipt. Both of us signed it.'
    : `Here are ${body.receipts.length} receipts, each signed by both shops.`;
}

// The last shop of a ring owes the first one, so it closes the circle. Every other shop passes the answer on.
function sayWayBack({ shops, rupees }, from, to) {
  if (from === shops.at(-1)) return `Yes. We owe ${to === shops[0] ? 'you' : short(shops[0])}. The circle is closed.`;
  return `Yes, through ${short(nextIn(shops, from))}. ${money(rupees)} could come off every bill.`;
}

// ---------------------------------------------------------------- the argument over one bill

// Two books that say a different number: who said it, both numbers, and the papers the buyer looked at.
function findArgument() {
  const answer = allLetters().find(letter => letter.body.we_say);
  if (!answer) return null;
  const { from: seller, to: buyer } = answer;
  const asked = allLetters().find(({ from, to, body }) => from === buyer && to === seller && body.bill);
  const diary = facts.run.diary[folderOf(buyer)].slice(lastSearch().since[folderOf(buyer)]).map(entry => entry.text);
  const papers = lastSearch().desks[folderOf(buyer)].papers.filter(paper => paper.signed_by === seller).map(paper => readPaper(paper, diary)).filter(paper => paper.why);
  const checked = facts.run.diary[folderOf(seller)].map(entry => entry.text).findLast(text => text.startsWith('Checked it: '));
  return { seller, buyer, high: answer.body.we_say, low: asked.body.bill.rupees, papers, checked };
}
// The first sentence of a paper is its title. The last one only says that it was received.
function readPaper(paper, diary) {
  const sentences = paper.text.split(/\. ?/).filter(Boolean);
  const verdict = diary.findLast(text => isAboutPaper(text) && text.startsWith('“' + sentences[0]));
  const middle = sentences.length > 2 ? sentences.slice(1, -1) : sentences.slice(1);
  return {
    title: sentences[0],
    body: middle.join('. ') + '.',
    signedBy: paper.signed_by,
    settles: Boolean(verdict) && verdict.includes('” settles it'),
    why: verdict && verdict.split(/settles? it\. /)[1],
  };
}

// Why a ring was given up, in the agent's own words from its diary. Empty if it was not given up.
function gaveUpOn(ring) {
  const folder = home(), search = lastSearch(), start = `Gave up on the ring ${ring.join(' > ')}: `;
  const texts = facts.run.diary[folder].slice(search.since[folder], search.upto[folder]).map(entry => entry.text);
  const at = texts.findIndex(text => text.startsWith(start));
  if (at < 0) return '';
  // If our agent had just refused to sign a bill of its own, that is the real reason, and the two lines before say it.
  const [asked, refused] = texts.slice(Math.max(0, at - 2), at),
    isOurs = refused && refused.startsWith('Refused a letter') && asked.includes('please sign our bill');
  return shorten(isOurs ? `${asked} But ${refused.split(': ').slice(1).join(': ')}` : texts[at].slice(start.length));
}

// ---------------------------------------------------------------- the notebook

const DATE = /^(\d+(?:[/.]\d+| (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*))\s+(.*)$/i;
// The words that hold the number, so that the owner sees what is asked: "saath hazaar", "50k" or "55,000".
function numberWords(quote) {
  const found = quote.match(/\S+ +(?:hazaar|hazar|lakh|lac)\b|\d[\d,.]*k?/i);
  return (found ? found[0] : quote).replace(/[.,]+$/, '');
}
// Every line of the notes in pieces: the date for the margin, and the exact words that Claude read, marked.
// If the owner was asked about a line (its words are in `quote`), the words with the number have a ring round them.
function readNotes(desk, answer, quote) {
  const asked = desk.read.find(entry => entry.quote === quote) || desk.read.find(entry => !entry.sure);
  return desk.notes.trim().split('\n').filter(line => line.trim()).map(line => {
    const [, date, text] = line.match(DATE) || [null, '', line];
    const entry = desk.read.find(one => line.includes(one.quote));
    if (!entry) return { date, parts: [{ text }] };
    const quote = text.includes(entry.quote) ? entry.quote : text.slice(0, entry.quote.length - (line.length - text.length));
    const start = text.indexOf(quote), end = start + quote.length, number = entry === asked ? numberWords(quote) : '';
    const at = number ? quote.indexOf(number) : quote.length;
    const parts = [
      { text: text.slice(0, start) },
      { text: quote.slice(0, at), read: true },
      { text: number, read: true, ring: true },
      { text: quote.slice(at + number.length), read: true },
      { text: text.slice(end) },
    ];
    return { date, parts: parts.filter(part => part.text), answer: number && answer ? '= ' + money(answer).slice(1) : '', isLong: text.length > 66 };
  });
}
