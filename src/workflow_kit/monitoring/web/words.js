/** @fileoverview The words for counts and for the state of a task. */

import {groupOf} from './groups.js';

const LABELS = {
  blocked: ['Needs you', 'Needed you'],
  running: ['Running', 'Was running'],
  ready: ['Ready', 'Was ready'],
  planned: ['Planned', 'Planned'],
  done: ['Done', 'Done'],
  accepted: ['Accepted', 'Accepted'],
  cancelled: ['Cancelled', 'Cancelled'],
};

// The states that the name of a group does not say.
const STATES = {
  'changes requested': ['Changes requested', 'Changes requested'],
  'review blocked': ['Review blocked', 'Review blocked'],
  'review pending': ['Review pending', 'Review pending'],
  'waiting for approval': [
    'Waiting for your approval',
    'Was waiting for your approval',
  ],
  approved: ['Approved', 'Approved'],
  'approved by the orchestrator': [
    'Approved by the orchestrator',
    'Approved by the orchestrator',
  ],
  'approved early': ['Approved early', 'Approved early'],
  declined: ['Declined', 'Declined'],
  'out of date': ['Out of date', 'Out of date'],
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

export const statusLabel = (group, old) => LABELS[group][Number(old)];

export const stateWords = (task, old) => STATES[task.state]?.[Number(old)];

export const stoppedEarly = (task) =>
  task.progress === 'blocked' && task.event === 'early-exit';

export function stateName(task, old) {
  const words = stateWords(task, old);
  if (words) {
    return words;
  }
  const group = groupOf(task);
  if (group !== 'blocked') {
    return statusLabel(group, old);
  }
  if (stoppedEarly(task)) {
    return 'Stopped early';
  }
  if (task.handoff === 'Needs decision') {
    return old ? 'Decision was needed' : 'Decision needed';
  }
  return old ? 'Was blocked' : 'Blocked';
}
