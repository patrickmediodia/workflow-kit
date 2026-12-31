/**
 * @fileoverview Moving between addresses: closing a report, and where focus and
 * scroll go.
 */

const ARROWS = new Map([
  ['ArrowUp', -1],
  ['ArrowDown', 1],
]);
const FADE = [
  {opacity: 0, transform: 'translateY(4px)'},
  {opacity: 1, transform: 'none'},
];

const rowTo = (app, hash) =>
  [...app.querySelectorAll('.list .row')].find(
    (row) => row.getAttribute('href') === hash,
  );

function moveBetweenRows(app, event) {
  const row = event.target.closest?.('.list .row');
  const step = ARROWS.get(event.key);
  if (!row || !step) {
    return;
  }
  const rows = [...app.querySelectorAll('.list .row')];
  const next = rows[rows.indexOf(row) + step];
  if (next) {
    event.preventDefault();
    next.focus();
  }
}

/** Moves focus to what was opened, or back to the row that opened it. */
function moveFocus(page, {left, opened, offsets}) {
  const {app, two} = page;
  const closed = !opened && page.opensTask(left);
  const row = closed ? rowTo(app, left) : undefined;
  if (!two.matches) {
    scrollTo(0, (row && offsets[location.hash]) || 0);
  }
  const pane = (opened && app.querySelector('.report')) || app;
  const target = row ?? pane.querySelector('[tabindex="-1"]');
  target?.focus({preventScroll: !row});
}

function resetReport({app, calm}, opened) {
  const report = app.querySelector('.report');
  if (!report) {
    return;
  }
  report.scrollTop = 0;
  if (opened && calm.matches) {
    report.animate(FADE, {duration: 160, easing: 'ease-out'});
  }
}

/** Redraws, and keeps the list's scroll position if it shows the same list. */
function redraw(page, opened) {
  const {app} = page;
  const scrolled = app.querySelector('.list')?.scrollTop ?? 0;
  const listed = page.listed();
  page.update();
  const list = app.querySelector('.list');
  if (list) {
    list.scrollTop = listed === page.listed() ? scrolled : 0;
  }
  resetReport(page, opened);
}

function closer(page, state) {
  return (event) => {
    event?.preventDefault();
    const row = page.app.querySelector('.list .row[aria-current]');
    if (page.opensTask(location.hash)) {
      state.closing = true;
      location.hash = page.app.querySelector('.close').getAttribute('href');
      return;
    }
    history.replaceState({closed: true}, '');
    page.update();
    row?.focus();
  };
}

function reopener(page) {
  return () => {
    if (history.state?.closed && !page.opensTask(location.hash)) {
      history.replaceState(null, '');
      page.update();
    }
  };
}

function follower(page, state) {
  return () => {
    const left = state.here;
    const opened = page.opensTask(location.hash);
    state.here = location.hash;
    if (state.closing) {
      history.replaceState({closed: true}, '');
    }
    state.closing = false;
    redraw(page, opened);
    moveFocus(page, {left, opened, offsets: state.offsets});
  };
}

function keepOffsets(state) {
  history.scrollRestoration = 'manual';
  addEventListener(
    'scroll',
    () => {
      if (state.here === location.hash) {
        state.offsets[state.here] = scrollY;
      }
    },
    {passive: true},
  );
}

/**
 * Follows address changes and the keys that move around the page.
 * @param {!Object} page The page's element, redraw function, layout and the
 *     lookups of what an address and the list pane show.
 * @return {!Object} The handlers that close and reopen a report.
 */
export function followAddresses(page) {
  const state = {here: location.hash, closing: false, offsets: {}};
  const close = closer(page, state);
  keepOffsets(state);
  addEventListener('hashchange', follower(page, state));
  addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && page.app.querySelector('.close')) {
      close();
    }
    moveBetweenRows(page.app, event);
  });
  return {close, reopen: reopener(page)};
}
