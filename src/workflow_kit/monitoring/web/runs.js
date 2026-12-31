/** @fileoverview Draws the runs with their progress, and the side column. */

import {addressOf, OVERVIEW} from './address.js';
import {doneNote} from './frame.js';
import {html, nothing} from './lit-html.js';
import {mark} from './marks.js';
import {countOf} from './words.js';

function needsYou(count, old) {
  const verb = count === 1 ? 'needs' : 'need';
  return `${count} ${old ? 'needed' : verb} you,`;
}

function summaryOf({tasks}, old) {
  if (countOf(tasks, 'planned') === tasks.length) {
    return old ? 'Had not started' : 'Not started';
  }
  const blocked = countOf(tasks, 'blocked');
  const running = countOf(tasks, 'running');
  const done = `${countOf(tasks, 'done')} of ${tasks.length} done`;
  if (blocked) {
    return html`${mark('blocked')}<i>${needsYou(blocked, old)}</i> ${done}`;
  }
  return running
    ? `${done}, ${running} ${old ? 'were running' : 'running'}`
    : done;
}

const runItem = (run, current, old) =>
  html`<li><a href=${addressOf(run)} aria-current=${current ? 'page' : nothing}>
    <span class="name">${run.title}</span>
    <span class="sub">${summaryOf(run, old)}</span>
    <svg class="track" height="2" aria-hidden="true">
      <rect height="2" width="${(100 * countOf(run.tasks, 'done')) / run.tasks.length}%"></rect>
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
    ${doneNote()}
  </div>`;
