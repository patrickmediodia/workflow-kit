/** @fileoverview The order in which tasks show, and which comes first. */

export const tasksOf = (runs) =>
  runs.flatMap((run) => run.tasks.map((task) => ({run, task})));

const reportedAt = ({task}) => Date.parse(task.updated_at ?? 0) || 0;

export const withProgress = (items, progress) =>
  items
    .filter(({task}) => task.progress === progress)
    .sort((one, other) => reportedAt(other) - reportedAt(one));

/** The task that a wide screen opens beside a list. */
export function topTask(data, list) {
  const items = tasksOf(list ? [list] : data.runs);
  const order = ['blocked', 'running', ...(list ? ['done'] : [])];
  return order.flatMap((progress) => withProgress(items, progress))[0];
}
