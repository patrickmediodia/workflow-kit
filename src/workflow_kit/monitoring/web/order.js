/** @fileoverview The order in which tasks show, and which comes first. */

import {groupOf} from './groups.js';

export const tasksOf = (runs) =>
  runs.flatMap((run) => run.tasks.map((task) => ({run, task})));

const reportedAt = ({task}) => Date.parse(task.updated_at ?? 0) || 0;

export const inGroup = (items, group) =>
  items
    .filter(({task}) => groupOf(task) === group)
    .sort((one, other) => reportedAt(other) - reportedAt(one));

/** The task that a wide screen opens beside a list. */
export function topTask(data, list) {
  const items = tasksOf(list ? [list] : data.runs);
  const order = ['blocked', 'running', ...(list ? ['done'] : [])];
  return order.flatMap((group) => inGroup(items, group))[0];
}
