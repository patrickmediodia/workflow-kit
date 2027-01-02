/** @fileoverview Draws the runs with their progress, and the side column. */

import {addressOf, OVERVIEW} from './address.js';
import {doneNote} from './frame.js';
import {countOf, finishedCount, notStarted} from './groups.js';
import {html, nothing} from './lit-html.js';
import {mark} from './marks.js';
import {needYou, runningCount} from './words.js';

function summaryOf({tasks}, old) {
  if (notStarted(tasks)) {
    return old ? 'Had not started' : 'Not started';
  }
  const blocked = countOf(tasks, 'blocked');
  const running = countOf(tasks, 'running');
  const done = `${finishedCount(tasks)} of ${tasks.length} done`;
  if (blocked) {
    const need = `${blocked} ${needYou(blocked, old)},`;
    return html`${mark('blocked')}<i>${need}</i> ${done}`;
  }
  return running ? `${done}, ${runningCount(running, old)}` : done;
}

const runItem = (run, current, old) =>
  html`<li><a href=${addressOf(run)} aria-current=${current ? 'page' : nothing}>
    <span class="name">${run.title}</span>
    <span class="sub">${summaryOf(run, old)}</span>
    <svg class="track" height="2" aria-hidden="true">
      <rect height="2" width="${(100 * finishedCount(run.tasks)) / run.tasks.length}%"></rect>
    </svg>
  </a></li>`;

export const runList = ({data, list, old}) =>
  html`<ul class="runs">${data.runs.map((run) =>
    runItem(run, run.key === list?.key, old),
  )}</ul>`;

export const sideColumn = (view) =>
  html`<div class="pane side">
    <nav aria-label="Runs">
      <a class="home" href=${OVERVIEW} @click=${view.reopen}
        aria-current=${view.list ? nothing : 'page'}>Overview</a>
      <h2>Runs</h2>
      ${runList(view)}
    </nav>
    ${doneNote(view.data)}
  </div>`;
