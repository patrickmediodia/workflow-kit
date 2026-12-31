/** @fileoverview Which run, task and list an address stands for. */

import {groupOf} from './groups.js';

const ADDRESS = /^#run-([0-9a-f]{12})(?:-task-([0-9a-f]{12}))?$/;

export const OVERVIEW = '#all';

export const addressOf = (run, task) =>
  task ? `#run-${run.key}-task-${task.key}` : `#run-${run.key}`;

/**
 * Finds what an address names. An unknown address names nothing, which is the
 * overview.
 */
export function placeAt(hash, data) {
  const [, runKey, taskKey] = hash.match(ADDRESS) ?? [];
  const run = data.runs.find((item) => item.key === runKey);
  if (!run) {
    return {};
  }
  if (!taskKey) {
    return {run};
  }
  const task = run.tasks.find((item) => item.key === taskKey);
  return task ? {run, task} : {};
}

/**
 * Picks the list to show beside a place. A task that the overview lists keeps
 * the overview that it was opened from.
 * @return {?Object} A run, or null for the overview.
 */
export function listFor(shown, {run, task}) {
  if (!task) {
    return run ?? null;
  }
  const inOverview = ['blocked', 'running'].includes(groupOf(task));
  return shown?.key === run.key || (!shown && inOverview) ? shown : run;
}
