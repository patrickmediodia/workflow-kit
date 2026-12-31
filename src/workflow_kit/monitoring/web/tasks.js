/** @fileoverview Draws the list of tasks, for the overview or one run. */

import {addressOf} from './address.js';
import {ago} from './age.js';
import {doneNote} from './frame.js';
import {countOf, finishedCount, groupOf, isFinished} from './groups.js';
import {html, nothing} from './lit-html.js';
import {mark} from './marks.js';
import {inGroup, tasksOf} from './order.js';
import {runList} from './runs.js';
import {
  NO_REASON,
  needYou,
  plural,
  runningCount,
  stateWords,
  statusLabel,
  stoppedEarly,
} from './words.js';

const reasonOf = (task) =>
  task.state === 'waiting for approval'
    ? html`<b>Your approval:</b> ${task.covers}`
    : task.blockers[0] || task.summary || NO_REASON;

function needNote(task) {
  const more = task.blockers.length - 1;
  return html`<span class="note">${
    stoppedEarly(task) ? html`<b>Stopped early.</b> ` : nothing
  }${reasonOf(task)}</span>${
    more > 0
      ? html`<span class="more">and ${plural(more, 'more blocker')}</span>`
      : nothing
  }`;
}

function noteOf(view, task) {
  if (groupOf(task) === 'blocked') {
    return needNote(task);
  }
  const words = stateWords(task, view.old);
  if (words) {
    return html`<span class="note">${words}</span>`;
  }
  const summarized =
    groupOf(task) === 'running' && !view.shown && view.list && task.summary;
  return summarized ? html`<span class="note">${task.summary}</span>` : nothing;
}

function taskRow(view, {run, task}) {
  const need = groupOf(task) === 'blocked';
  const named = need && !view.list;
  const current = view.shown?.task === task;
  return html`<li><a class="row ${need ? 'need' : 'line'}"
    href=${addressOf(run, task)} aria-current=${current ? 'true' : nothing}>
    <span class="name">${named ? mark('blocked') : nothing}${task.title}</span>
    ${noteOf(view, task)}
    ${named ? html`<span class="run">${run.title}</span>` : nothing}
    ${
      task.updated_at
        ? html`<time datetime=${new Date(task.updated_at).toISOString()}>${ago(task.updated_at, view.now)}</time>`
        : nothing
    }
  </a></li>`;
}

const rows = (view, items) =>
  html`<ul>${items.map((item) => taskRow(view, item))}</ul>`;

const rowsByRun = (view, items) =>
  [...new Set(items.map(({run}) => run))].map(
    (run) => html`<div class="by">
      <h3 class="cut">${run.title}</h3>
      ${rows(
        view,
        items.filter((item) => item.run === run),
      )}
    </div>`,
  );

function group(view, name) {
  const items = inGroup(
    tasksOf(view.list ? [view.list] : view.data.runs),
    name,
  );
  if (!items.length) {
    return nothing;
  }
  const bare = !view.list && name === 'blocked';
  const byRun = !view.list && name === 'running';
  return html`<section class="group ${bare ? 'first' : ''}">
    <h2 class=${bare ? 'hidden-label' : nothing}>${mark(name)}${statusLabel(name, view.old)}<span class="n">${items.length}</span></h2>
    ${byRun ? rowsByRun(view, items) : rows(view, items)}
  </section>`;
}

function overviewTitle(need, old) {
  if (!need) {
    return old ? 'Nothing needed you' : 'Nothing needs you';
  }
  return `${plural(need, 'task')} ${needYou(need, old)}`;
}

const lastReport = (tasks) =>
  tasks
    .map((task) => task.updated_at)
    .filter(Boolean)
    .sort((one, other) => Date.parse(other) - Date.parse(one))[0];

function overviewHeading({data, old, now}) {
  const tasks = tasksOf(data.runs).map(({task}) => task);
  const running = countOf(tasks, 'running');
  const moving = running
    ? runningCount(running, old)
    : `Nothing ${old ? 'was ' : ''}running`;
  const last = lastReport(tasks);
  return [
    overviewTitle(countOf(tasks, 'blocked'), old),
    last ? `${moving}, last report ${ago(last, now)}` : moving,
  ];
}

function runHeading({list, old, now}) {
  const {tasks, title} = list;
  const last = lastReport(tasks);
  return [
    title,
    last
      ? `${finishedCount(tasks)} of ${tasks.length} done, last report ${ago(last, now)}`
      : `${old ? 'Had not' : 'Not'} started, ${plural(tasks.length, 'task')}`,
  ];
}

function overviewGroups(view) {
  const rest = view.two
    ? group(view, 'running')
    : html`<section class="group"><h2>Runs</h2>${runList(view)}</section>`;
  return [group(view, 'blocked'), rest];
}

const RUN_GROUPS = [
  'blocked',
  'running',
  'ready',
  'planned',
  'done',
  'accepted',
  'cancelled',
];

const runGroups = (view) => RUN_GROUPS.map((name) => group(view, name));

export function taskList(view) {
  const [title, sub] = view.list ? runHeading(view) : overviewHeading(view);
  const task = view.shown?.task;
  const noted = !view.aside && !(task && isFinished(task));
  return html`<div class="pane list">
    <header class="head"><h1 tabindex="-1">${title}</h1><p>${sub}</p></header>
    ${view.list ? runGroups(view) : overviewGroups(view)}
    ${noted ? doneNote(view.data) : nothing}
  </div>`;
}
