// The table of all moments: what each one says, what it shows, and what its buttons do. To change a sentence, look here.

// ---------------------------------------------------------------- the words of a moment

// head: the big words, one string for each line. size: their size in rem. says: the sentences under them.
// main, no and second are the buttons: [text, what it does]. beside: a sentence next to them, and who says it.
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
      { second: ['Go back', () => { state.asksFresh = false; resume(); }] },
    );
  }
  if (state.refused) {
    const back = ['Go back', () => { state.refused = null; resume(); }], { again } = state.refused;
    if (state.isGone) return say(
      ['The network', 'is gone.'],
      13,
      [state.refused.text, facts.live && 'What you see here is what the desks said last.'],
      isOnline ? ['Start a new one', runLive] : back,
      isOnline && { second: ['See the replay', seeReplay] },
    );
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

// Without a key, Claude cannot read notes that somebody changed. Then a desk knows no debts, and must not say that there are none.
const unread = () => folders().filter(folder => now().desks[folder].trouble);
function unreadWords() {
  const names = unread().map(folder => short(nameOf(folder)));
  return say(['Not read yet.'], 11, [
    `${inList(names)}: ${tidy(now().desks[unread()[0]].trouble)}.`,
    'So nobody knows these debts. Give start.py a key, as README.md says, or put the old notes back and start again.',
  ], unread().includes(home()) ? null : ['Ask around', askAround]);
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

// ================================================================ the story, moment by moment
// desk: whose desk it is, 'all' or nothing for the first shop. place: where the ring stands. lasts: how long something moves.
// words: the big words and the buttons. ring: the drawing. show: what stands beside it.

const MOMENTS = {
  network: {
    desk: 'all', place: BIG, ring: () => [], show: () => ({ network: networkDetails(facts.run.moments[0]) }),
    words: () => say(
      ['A social network', 'where the members', 'are AI agents.'],
      folders().length > 4 ? 7.2 : 9.6,
      // There is room for two lines, about 100 letters.
      [`${inWords(folders().length)} shops owe each other money. Their agents find the circle by themselves and cancel it.`],
      [`Start with ${short(nameOf(home()))}’s notes`, () => go(facts.where())],
      { gap: '1.6rem', wide: folders().length > 4 ? '45rem' : '51rem', beside: whoSpeaks() || ['Press a slip.', 'Its agent tells you who it is.'] },
    ),
  },

  open: {
    place: BIG, ring: drawOpen, show: () => ({ question: openDetails(), notes: notesDetails() }),
    words: () => say(['Everyone is waiting', 'for someone else', 'to pay.'], 9, [], null),
  },

  number: {
    place: BIG, lasts: 2200, ring: drawNumber, show: () => ({ notes: notesDetails() }),
    words: () => {
      if (unread().length) return unreadWords();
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
      if (replayNow().letter) return say([], 9, [], ['Skip to the answer', () => play(0)], { beside: ['No person picks a partner.', 'The agents find each other, shop by shop.'] });
      if (state.showsAll && view === 'all') {
        const read = claudeReadings().reduce((sum, { from, to }) => sum + to - from, 0);
        return say(
          [`${letters.length} letters.`, `${took} seconds.`],
          13,
          [`${read ? `Claude reading papers took about ${read < 1 ? read.toFixed(1) : Math.round(read)} of them. ` : ''}Dashed is a question, solid is an answer, thick is an agent at work. Press any line to open its letter.`],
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
        [`The search: ${letters.length} letters.`, `${took} seconds.`],
        8.6,
        [says, 'Press any line to open its letter.'],
        goOn,
        view !== 'all' && hidden && { second: ['Open the sealed ones', () => openDesk('all')] },
      );
    },
  },

  choice: {
    place: PAIR[0], lasts: 900, ring: drawOffers, show: () => ({ choice: choiceDetails() }),
    words: () => {
      const count = offers().length, deal = dealFound(), head = [`${inWords(count)} ${count === 1 ? 'ring' : 'rings'} came back.`];
      if (!deal) return noDealWords(count);
      const next = findArgument() ? 'argument' : 'owners';
      const alone = count === 1
        ? [
          `${agentOf(nameOf(home()))} asked every shop it buys from. Only one way led back to ${short(nameOf(home()))}.`,
          deal.rupees < offers()[0].offered ? `${whyLess(offers()[0])}.` : `${money(deal.rupees)} can come off each of ${deal.shops.length} bills.`,
        ]
        : [];
      // The agent has already chosen when this screen opens. The button only goes on.
      const me = agentOf(nameOf(home())), picks = count === 1 ? [head[0], `${me} takes it.`] : [`${head[0]} ${me} picks ${short(deal.shops[1])}’s.`];
      return say(
        picks,
        8,
        alone,
        ['Go on', () => go(next)],
        {
          room: count === 1 ? 62 : 126,
          headTop: '10.2rem',
          top: '74.7rem',
          second: [state.showsMore ? 'Show the proof' : 'What they say about themselves', () => { state.showsMore = !state.showsMore; }],
        },
      );
    },
  },

  argument: {
    place: LESS, ring: drawArgument, show: () => ({ argument: argumentDetails() }),
    words: () => {
      const { high, low } = findArgument();
      return say(['The books are', `${money(high - low)} apart.`], 7.6, [], ['Ask the owners', () => go('owners')]);
    },
  },

  owners: {
    desk: 'all', place: BIG, lasts: GLIDE,
    ring: drawVotes,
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
        [`Not everybody signed within ${signMinutes()}. So nothing happened, and every bill stays as it was.`],
        askAgain,
      );
      return say(
        ['The agents agree.', 'Only the owners', 'can say yes.'],
        7.6,
        [`${money(rupees)} is marked on every side. It turns from pink to black when ${every(shops.length)} have signed, or not at all.`],
        ['Yes', sayYes],
        { no: ['No', sayNo] },
      );
    },
  },

  plug: {
    desk: 'all', place: BIG, lasts: 500,
    ring: drawVotes,
    show: () => ({
      wire: `M${isDead(lastShop()) ? 0 : -400} 23.5H14C24 23.5 23 12 30.4 7.4`,
      plug: isDead(lastShop())
        ? { says: 'Plug it back in', press: () => plugIn(lastShop(), () => { state.isBack = true; remember(); }), gap: '1.6rem' }
        : null,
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
    words: () => say([], 9, [], ['See it in writing', checkRecord], { second: ['See the network now', () => go('network-after')] }),
  },

  // The same slips as at the beginning, with the roads as they are now.
  'network-after': {
    desk: 'all', place: BIG, ring: () => [], show: () => ({ network: networkDetails(now()) }),
    words: () => {
      const { rupees, shops } = dealNow(), roads = shops.map(shop => trustBetween(now(), shop, nextIn(shops, shop)) - rupees);
      const least = Math.min(...roads), before = roads.every(road => road === least) ? money(least) : least ? `At least ${money(least)}` : 'Some had no deal';
      return say(
        ['They trust', 'each other', 'more now.'],
        folders().length > 4 ? 7.2 : 9.6,
        [`${before} before. ${money(rupees)} more, because they finished this deal together.`],
        ['See it in writing', checkRecord],
        { gap: '1.6rem', wide: '45rem', beside: whoSpeaks(), second: !state.speaker && ['Watch the debt turn again', () => go('done')] },
      );
    },
  },

  paper: {
    desk: 'all', place: HIGH, lasts: GLIDE, hasBand: true, ring: drawPaper, show: () => ({ paper: paperDetails(), band: bandDetails() }),
    words: () => {
      const { good, bent, bent_line: line } = facts.run.check,
        goOn = canGrow() ? ['Now try the newcomer', grow] : tryToBreakIt(),
        look = { gap: '1.8rem', wide: '60rem', room: 76, beside: canGrow() && alsoSaysYes(offers().find(({ shops }) => shops.includes(newcomer())) || dealNow()) };
      if (state.isBent) return say([`Line ${line}`, 'was changed.'], 6.2, [bent[0].split('. ')[1]], goOn, look);
      return say(
        good[0].split('. ').map(text => text.replace(/\.?$/, '.')),
        6.2,
        ['Checked by a separate checker that uses none of the agents’ code.'],
        goOn,
        look,
      );
    },
  },

  growth: {
    desk: 'all', place: BIG, lasts: 2600, ring: drawGrowth, show: () => ({ growth: growthDetails() }),
    words: () => {
      const step = growthStep(), name = short(leastTrusted(step)),
        isLast = state.grown >= (facts.live ? GROWTH_STEPS : facts.run.growth.length),
        goOn = isLast ? tryToBreakIt() : ['Ask around again', grow];
      if (!isHeldByTrust(step, leastTrusted(step))) return say(
        ['One more', 'deal is done.'],
        11,
        [`${money(step.rupees)} more came off every bill. Every finished deal adds trust.`],
        goOn,
        { beside: !isLast && alsoSaysYes(step) },
      );
      return say(
        isLast ? [`${name} is`, 'earning it.'] : [`${name} starts`, 'small.'],
        11,
        ['It may only cancel as much as it has earned so far. Every finished deal lets the next one be bigger.'],
        goOn,
        { beside: !isLast && alsoSaysYes(step) },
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
      const report = attackReport(), { target, other } = peopleIn(report);
      return say(
        [`${short(target)} lied.`],
        12.6,
        [`The job was to get ${short(other)} to sign the next bill. ${tidy(report.story)}`],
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

// On the network the agent whose slip was pressed says who it is. A dead one cannot.
function whoSpeaks() {
  if (!state.speaker) return null;
  return [agentOf(state.speaker), isDead(state.speaker) ? 'is switched off.' : `“${introduction(newest().desks[folderOf(state.speaker)])}”`];
}

// A deal with the newcomer is one press for everything, also for the owners. The page says so beside that button.
const alsoSaysYes = ({ shops }) => ['To save time,', `this button also says yes for ${shops.length === 2 ? 'both' : `the ${lower(inWords(shops.length))}`} owners.`];

// Was trust the limit of this deal? If not, a debt or an owner's own limit was smaller.
function isHeldByTrust(step, shop) {
  const before = facts.run.growth[state.grown - 2] || momentNamed('done');
  return step.rupees === before.desks[home()].trust[shop];
}
const canPlug = () => facts.live || Boolean(momentNamed('plug-out'));
const canGrow = () => facts.live ? Boolean(newcomer()) : facts.run.growth.length > 0;
function afterAttack() {
  const next = attackNames()[attackNames().indexOf(state.stage) + 1];
  return next ? [facts.run.attack_names[next], () => runAttack(next)] : ['Start again', startAgain];
}

// The search ended without a deal: the agents' own reasons, and a way on.
function noDealWords(count) {
  const again = ['Ask around again', askAround], dead = folders().map(nameOf).find(isDead);
  const change = facts.live && question() && { second: ['Change the number', () => go('open', { isCalm: true })] };
  if (dead) return say(
    [`${short(dead)}’s agent`, 'is dead.'],
    11,
    ['It could not answer, so no ring could be agreed. Every bill stays as it was.'],
    ['Plug it back in', () => plugIn(dead, () => go('number'))],
    { second: again },
  );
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
