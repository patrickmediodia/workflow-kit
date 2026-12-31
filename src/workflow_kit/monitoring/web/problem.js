/** @fileoverview The screen that shows no run, and says why. */

import {html, nothing} from './lit-html.js';

const PROBLEMS = {
  loading: () => ['Loading progress'],
  missing: () => [
    'No progress data found.',
    'Ask your session to publish it again.',
  ],
  damaged: () => [
    'This progress data is damaged.',
    'Ask your session to export and publish it again.',
  ],
  version: (version) => [
    `This page cannot read version ${version} of the progress data.`,
    'Publish the page and data again from the same Workflow Kit version.',
  ],
};

export function problemScreen({problem, version}) {
  const [heading, advice] = PROBLEMS[problem](version);
  return html`<header class="top"><div class="where"><b>Progress</b></div></header>
    <div></div>
    <main class="plain">
      <h1 tabindex="-1">${heading}</h1>
      ${advice ? html`<p>${advice}</p>` : nothing}
    </main>`;
}
