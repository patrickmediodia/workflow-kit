/** @fileoverview Starts the page: reads the data and redraws it. */

import {listFor, placeAt} from './address.js';
import {isOld} from './age.js';
import {readProgress} from './data.js';
import {ageNotice, topBar} from './frame.js';
import {html, nothing, render} from './lit-html.js';
import {followAddresses} from './navigation.js';
import {topTask} from './order.js';
import {problemScreen} from './problem.js';
import {report} from './report.js';
import {sideColumn} from './runs.js';
import {taskList} from './tasks.js';

const app = document.querySelector('.app');
const two = matchMedia('(width >= 45rem)');
const three = matchMedia('(width >= 70rem)');
const calm = matchMedia('(prefers-reduced-motion: no-preference)');
let progress = {problem: 'loading'};
let listKey;

const opensTask = (hash) =>
  Boolean(progress.data && placeAt(hash, progress.data).task);

const navigation = followAddresses({
  app,
  update,
  two,
  calm,
  opensTask,
  listed: () => listKey,
});

function currentView() {
  const {data} = progress;
  const now = Date.now();
  const place = placeAt(location.hash, data);
  const shownList = data.runs.find((run) => run.key === listKey) ?? null;
  const list = listFor(shownList, place);
  listKey = list?.key;
  const automatic = three.matches && !history.state?.closed;
  const aside = two.matches && (!place.task || three.matches);
  return {
    data,
    now,
    old: isOld(data.saved_at, now),
    place,
    list,
    shown: place.task ? place : automatic ? topTask(data, list) : undefined,
    aside,
    two: two.matches,
    three: three.matches,
    close: navigation.close,
    reopen: navigation.reopen,
  };
}

function panes(view) {
  const {aside, place, shown, two: split} = view;
  const listed = split || !place.task;
  return html`<main class="panes ${shown ? 'open' : ''}">${
    aside ? sideColumn(view) : nothing
  }${listed ? taskList(view) : nothing}${shown ? report(view) : nothing}</main>`;
}

function screen() {
  if (!progress.data) {
    return problemScreen(progress);
  }
  const view = currentView();
  app.classList.toggle('stale', view.old);
  return html`${topBar(view)}${ageNotice(view)}${panes(view)}`;
}

function update() {
  render(screen(), app);
  const opened = opensTask(location.hash)
    ? app.querySelector('h2.title')
    : null;
  const heading = opened ?? app.querySelector('h1');
  document.title = `${heading.textContent}, Progress`;
}

for (const layout of [two, three]) {
  layout.addEventListener('change', update);
}
setInterval(update, 60000);
addEventListener('visibilitychange', () => {
  if (!document.hidden) {
    update();
  }
});
update();
progress = await readProgress();
update();
