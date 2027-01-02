/** @fileoverview Draws the report of one task. */

import {addressOf, OVERVIEW} from './address.js';
import {ago, clockTime} from './age.js';
import {doneNote} from './frame.js';
import {groupOf, isFinished} from './groups.js';
import {html, nothing} from './lit-html.js';
import {closeIcon, mark} from './marks.js';
import {NO_REASON, stateName} from './words.js';

const label = (view, text) =>
  view.two
    ? html`<h3 class="label">${text}</h3>`
    : html`<h2 class="label">${text}</h2>`;

const closeLink = (view) =>
  view.two
    ? html`<a class="close" href=${view.list ? addressOf(view.list) : OVERVIEW}
        @click=${view.close} aria-label="Close report">${closeIcon()}</a>`
    : nothing;

const hint = (asks) =>
  html`<p class="hint">${asks ? 'Reply' : 'Continue'} in your coding session, not here.</p>`;

const isWaiting = (task) => task.state === 'waiting for approval';

const unexplained = (task) =>
  groupOf(task) === 'blocked' && !isWaiting(task) && !task.blockers.length;

function question(view, task) {
  if (isWaiting(task)) {
    return html`${label(view, 'Your approval is asked for')}<p class="ask">${task.covers}</p>${hint(true)}`;
  }
  if (groupOf(task) !== 'blocked' || !task.blockers.length) {
    return nothing;
  }
  return html`${label(view, view.old ? 'Was waiting for' : 'Waiting for')}${task.blockers.map(
    (blocker) => html`<p class="ask">${blocker}</p>`,
  )}${hint(true)}`;
}

function missingSummary(task) {
  if (task.progress === 'planned') {
    return 'None yet. This task had not started when this copy was saved.';
  }
  return unexplained(task) ? NO_REASON : 'No summary was recorded.';
}

function otherBlockers(view, task) {
  if (groupOf(task) === 'blocked' || !task.blockers.length) {
    return nothing;
  }
  return html`${label(view, 'Blockers')}${task.blockers.map(
    (blocker) => html`<p class="blocker">${blocker}</p>`,
  )}`;
}

function coverage(view, task) {
  if (isWaiting(task) || !task.covers) {
    return nothing;
  }
  return html`${label(view, 'Covers')}<p class="body">${task.covers}</p>`;
}

function latest(view, task) {
  if (task.approval) {
    return coverage(view, task);
  }
  return html`${label(view, task.progress === 'done' ? 'Result' : 'Latest report')}
    <p class="body">${task.summary || missingSummary(task)}</p>
    ${unexplained(task) ? hint(false) : nothing}`;
}

const facts = (view, {run, task}) =>
  html`<dl class="facts">
    <div><dt>Run</dt><dd><a href=${addressOf(run)}>${run.title}</a></dd></div>
    ${
      task.updated_at
        ? html`<div><dt>${task.approval ? 'Recorded' : 'Reported'}</dt><dd>${clockTime(task.updated_at)}, ${ago(task.updated_at, view.now)}</dd></div>`
        : nothing
    }
  </dl>`;

export function report(view) {
  const {task} = view.shown;
  const noted = !view.three && isFinished(task);
  return html`<article class="pane report" aria-label="Report">
    <p class="state">${mark(groupOf(task))}${stateName(task, view.old)}${closeLink(view)}</p>
    ${
      view.two
        ? html`<h2 class="title" tabindex="-1">${task.title}</h2>`
        : html`<h1 tabindex="-1">${task.title}</h1>`
    }
    ${question(view, task)}
    ${latest(view, task)}
    ${otherBlockers(view, task)}
    ${facts(view, view.shown)}
    ${noted ? doneNote(view.data) : nothing}
  </article>`;
}
