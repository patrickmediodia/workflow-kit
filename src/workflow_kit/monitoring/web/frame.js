/**
 * @fileoverview What surrounds the panes: the top bar, the age notice and the
 * note on what "Done" means.
 */

import {addressOf, OVERVIEW} from './address.js';
import {ageSentence, ago, clockTime} from './age.js';
import {html, nothing} from './lit-html.js';
import {backIcon} from './marks.js';

export const doneNote = () =>
  html`<p class="done-note">Done means that the worker finished. It does not mean that the work was reviewed or approved.</p>`;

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

export const ageNotice = ({data, old, now}) =>
  html`<div class="age" role="status">${
    old
      ? html`<p class="notice"><b>${ageSentence(data.saved_at, now)}</b> <span class="mute">Work may have moved on since.</span></p>`
      : nothing
  }</div>`;
