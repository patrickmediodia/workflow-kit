/** @fileoverview Which group a task belongs to, and counts by group. */

const GROUPS = {
  ready: 'ready',
  accepted: 'accepted',
  approved: 'accepted',
  'approved by the orchestrator': 'accepted',
  cancelled: 'cancelled',
  'waiting for approval': 'blocked',
  'changes requested': 'done',
  'review blocked': 'done',
  'review pending': 'done',
  'approved early': 'done',
  declined: 'done',
};

export const groupOf = (task) => GROUPS[task.state] ?? task.progress;

export const countOf = (tasks, group) =>
  tasks.filter((task) => groupOf(task) === group).length;

export const isFinished = (task) =>
  ['done', 'accepted'].includes(groupOf(task));

export const finishedCount = (tasks) => tasks.filter(isFinished).length;

export const notStarted = (tasks) =>
  tasks.every(
    (task) =>
      ['planned', 'ready'].includes(groupOf(task)) &&
      task.state !== 'out of date',
  );
