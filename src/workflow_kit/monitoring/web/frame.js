/**
 * @fileoverview What surrounds the panes: the top bar, the age notice and the
 * note on what "Done" means.
 */

import {addressOf, OVERVIEW} from './address.js';
import {ageSentence, ago, clockTime} from './age.js';
import {html, nothing} from './lit-html.js';
import {backIcon} from './marks.js';

// A task in any other state has a saved step.
const UNSAVED = [null, 'planned', 'ready', 'running', 'blocked', 'done'];

const hasSavedSteps = ({runs}) =>
  runs.some((run) => run.tasks.some((task) => !UNSAVED.includes(task.state)));

export const doneNote = (data) =>
  html`<p class="done-note">${
    hasSavedSteps(data)
      ? 'Done means that the worker finished. Accepted means that the session says it checked the result. Approvals show what the session recorded, not proof of who answered.'
      : 'Done means that the worker finished. It does not mean that the work was reviewed or approved.'
  }</p>`;

function backTarget({place, list, two, three}) {
  const {run, task} = place;
  if (two ? !task || three || !list : !run) {
    return null;
  }
  return task && !two && list
    ? {href: addressOf(list), name: list.title}
    : {href: OVERVIEW, name: 'Overview'};
}

export function topBar(view) {
  const back = backTarget(view);
  const {data, old, now} = view;
  return html`<header class="top">
    <div class="where">${
      back
        ? html`<a href=${back.href}>${backIcon()}<span class="cut">${back.name}</span></a>`
        : html`<b>Progress</b>`
    }</div>
    <p class="saved">Saved ${old ? clockTime(data.saved_at) : ago(data.saved_at, now)}</p>
  </header>`;
}

// A screen reader announces each change in the status, so the age, which
// changes each minute, stays outside it.
export const ageNotice = ({data, old, now}) =>
  html`<div class=${old ? 'age notice' : 'age'}>${
    old ? html`<b>${ageSentence(data.saved_at, now)}</b> ` : nothing
  }<span class="mute" role="status">${
    old ? 'Work may have moved on since.' : nothing
  }</span></div>`;
