// The page itself: puts the words and the pictures of this moment together, hands them to index.html, and starts everything.

// ================================================================ the page: everything index.html shows

// The line at the top: what are we looking at?
const ATTACKS = { impersonation: 'Attack 1, impersonation', 'fake-reviews': 'Attack 2, fake reviews', 'bad-work': 'Attack 3, bad work' };
function whisper() {
  const view = viewNow();
  if (facts.isOldLink) return 'This link is old. Open the newest one that start.py printed.';
  if (isAttack()) return `${ATTACKS[state.stage] || 'Our own attack'}. A practice town, nothing real is touched.`;
  if (state.stage === 'letters' && state.showsAll) return 'The ring as it was when these letters were sent.';
  if (facts.live && state.stage === 'growth' && view === 'all') return `One press, one whole deal: the agents asked around, and ${every(growthStep().shops.length)} owners said yes.`;
  if (['network', 'network-after'].includes(state.stage) && !isVisiting()) return 'Every slip and every finished deal is on the public record.';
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
  const place = isOnline ? 'on our server. This network is only yours.' : 'on this computer.';
  const source = !facts.live ? `Replay of a run recorded ${facts.run.recorded}.` : state.isGone ? 'Not live any more.' : `Live, ${place}`;
  if (isAttack()) return `${source} This attack took ${attackReport().seconds.toFixed(1)} seconds.`;
  const letters = allLetters(), { live, saved } = now().claude || newest().claude;
  const claude = !live && !saved
    ? 'Claude has not answered anything yet.'
    : !saved
    ? 'Claude answered live.'
    : !live
    ? 'Claude’s answers are saved ones, not live.'
    : `Claude answered ${live} times live, ${saved} from saved answers.`;
  return `${source} ${letters.length ? `${letters.length} letters in ${secondsFor(letters).toFixed(2)} seconds, shown slower. ` : ''}${claude} The voices were made once and saved.`;
}

const allTogether = () => folders().length === 2 ? 'Both' : `All ${lower(inWords(folders().length))}`;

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
      : [...folders(), 'all'].map(folder => tab(folder === 'all' ? allTogether() : short(nameOf(folder)), folder === view, () => openDesk(folder))),
    links: [
      ...(['network', 'open', 'stopped', attackNames().at(-1)].includes(state.stage) ? [] : [['Start again', startAgain]]),
      ...(isAttack()
        ? [['Back to the story', comeBack]]
        : [
          ...(allLetters().length ? [['All the letters', () => aside('letters', { showsAll: true, desk: 'all' })]] : []),
          tryToBreakIt(),
        ]),
    ],
    runLive: state.hasDoor && runLive,
    spoken: state.busy || [
      show.owner ? `${saidYes().length} of ${dealNow().shops.length} have signed. Now ${show.owner.name} is asked.` : '',
      ...words.head,
      show.letter ? `${show.letter.who}: ${show.letter.says}` : '',
      show.argument ? Object.values(show.argument.lines.findLast(line => line.isSaid) || {}).slice(0, 2).join(': ') : '',
      show.done && show.done.hasLanded ? `${show.done.gone} of debt is gone. Nobody paid a rupee.` : '',
      ...words.says,
      words.beside ? words.beside.join(' ') : '',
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
  const deals = isBeginning(state.stage) || !lastSearch() ? [] : newest().desks[home()].deals.map(deal => deal.rupees);
  setScale(facts.run.moments.flatMap(town), deals.length ? Math.max(...deals) : smallest(town(facts.run.moments[0]).flatMap(({ bills }) => bills)));
}

// The next button stands where the last one was. So the second half of a double click, or a key that is held down, must not press it.
addEventListener('click', event => { if (event.detail > 1) event.stopPropagation(); }, true);
addEventListener('keydown', event => { if (event.repeat && event.key === 'Enter') event.preventDefault(); });

Vue.createApp({ template: '#page', setup: () => ({ page, state, sound, pressStop, openLetter, turnSound, NOTEBOOK_EDGE, TORN_HALVES, PAPER, INK }) }).mount('#app');

openFacts().then(() => {
  const asked = new URLSearchParams(location.search).get('at'); // index.html?at=paper opens the recording at that moment
  const start = MOMENTS[asked] ? jumpTo(asked) : whereWeWere() || { stage: firstMoment(), stoppedFrom: whereItStopped() };
  Object.assign(state, start, { cameFrom: MOMENTS[start.stage].place, isOpen: true });
  Vue.watch([letterToSpeak, () => state.plays], ([letter]) => speakLetter(letter));
  play(state.showsAll || asked === 'argument' ? 0 : lastsNow()); // whoever opens the argument by its address sees all of it at once
  Vue.nextTick(() => { showChosenName(); Vue.watch(whatIsShown, keepPlace); });
  if (facts.lost) Object.assign(state, { refused: { text: tidy(facts.lost.message) }, isGone: facts.lost.gone });
  hasDoor().then(answer => { state.hasDoor = answer; });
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
    'network-after': all,
    paper: all,
    growth: all,
    stopped: stop && deal ? stop.desks[home()].deals.at(-1).said_yes.length : 0,
  }[stage] || 0;
  return { stage, yes, grown: stage === 'growth' ? 1 : 0, stoppedFrom: 'owners' };
}
