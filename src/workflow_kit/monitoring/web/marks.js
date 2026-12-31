/** @fileoverview The status signs and icons. */

import {html, svg} from './lit-html.js';

const SHAPES = {
  blocked: svg`<rect x="1.4" y="1.4" width="7.2" height="7.2" rx="1.4"
    transform="rotate(45 5 5)" fill="currentColor"/>`,
  running: svg`<circle cx="5" cy="5" r="4" fill="currentColor"/>`,
  done: svg`<path d="M1.2 5.4 3.9 8 8.8 2.4" fill="none"
    stroke="currentColor" stroke-width="1.6" stroke-linecap="round"
    stroke-linejoin="round"/>`,
  planned: svg`<circle cx="5" cy="5" r="3.4" fill="none"
    stroke="currentColor" stroke-width="1.2"/>`,
};

// The groups that share the sign of another one.
const SIGNS = {ready: 'planned', accepted: 'done', cancelled: 'planned'};

export function mark(group) {
  const sign = SIGNS[group] ?? group;
  return html`<svg class="mark ${sign}" viewBox="0 0 10 10"
    aria-hidden="true">${SHAPES[sign]}</svg>`;
}

const icon = (path) =>
  html`<svg width="16" height="16" viewBox="0 0 16 16" fill="none"
    stroke="currentColor" stroke-width="1.5" stroke-linecap="round"
    stroke-linejoin="round" aria-hidden="true"><path d=${path}></path></svg>`;

export const backIcon = () => icon('M10 3.5 5.5 8l4.5 4.5');

export const closeIcon = () => icon('M4 4l8 8M12 4l-8 8');
