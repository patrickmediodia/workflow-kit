/** @fileoverview The words for counts and for the state of a task. */

const LABELS = {
  blocked: ['Needs you', 'Needed you'],
  running: ['Running', 'Was running'],
  planned: ['Planned', 'Planned'],
  done: ['Done', 'Done'],
};

export const NO_REASON = 'No reason was recorded.';

export const plural = (count, one, many = `${one}s`) =>
  `${count} ${count === 1 ? one : many}`;

export function runningCount(count, old) {
  const verb = count === 1 ? 'was ' : 'were ';
  return `${count} ${old ? verb : ''}running`;
}

export function needYou(count, old) {
  const verb = count === 1 ? 'needs' : 'need';
  return `${old ? 'needed' : verb} you`;
}

export const statusLabel = (progress, old) => LABELS[progress][Number(old)];

export const stoppedEarly = (task) =>
  task.progress === 'blocked' && task.event === 'early-exit';

export function stateName(task, old) {
  if (task.progress !== 'blocked') {
    return statusLabel(task.progress, old);
  }
  if (stoppedEarly(task)) {
    return 'Stopped early';
  }
  if (task.handoff === 'Needs decision') {
    return old ? 'Decision was needed' : 'Decision needed';
  }
  return old ? 'Was blocked' : 'Blocked';
}

export const countOf = (tasks, progress) =>
  tasks.filter((task) => task.progress === progress).length;
