/** @fileoverview Reads data.json and checks it against the contract. */

const FORMAT = 'workflow-kit-progress';
const VERSION = 1;
const TIME = /^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)$/;
const KEY = /^[0-9a-f]{12}$/;
const STATES = [
  'planned',
  'ready',
  'running',
  'blocked',
  'done',
  'accepted',
  'changes requested',
  'review blocked',
  'review pending',
  'waiting for approval',
  'approved',
  'approved by the orchestrator',
  'approved early',
  'declined',
  'out of date',
  'cancelled',
];

const isText = (value) => typeof value === 'string';
const isTime = (value) =>
  isText(value) && TIME.test(value) && !Number.isNaN(Date.parse(value));
const isKey = (value) => isText(value) && KEY.test(value);
const oneOf =
  (...allowed) =>
  (value) =>
    allowed.includes(value);
const orNull = (check) => (value) => value === null || check(value);
const listOf = (check) => (value) => Array.isArray(value) && value.every(check);
const filledListOf = (check) => (value) =>
  listOf(check)(value) && value.length > 0;
const shape = (fields) => (value) =>
  typeof value === 'object' &&
  value !== null &&
  Object.entries(fields).every(([name, check]) => check(value[name]));

const isTask = shape({
  key: isKey,
  title: isText,
  progress: oneOf('planned', 'running', 'blocked', 'done'),
  event: orNull(
    oneOf('start', 'progress', 'block', 'resume', 'handoff', 'early-exit'),
  ),
  handoff: orNull(oneOf('Completed', 'Blocked', 'Needs decision')),
  updated_at: orNull(isTime),
  summary: isText,
  blockers: listOf(isText),
  state: orNull(oneOf(...STATES)),
  approval: oneOf(true, false),
  covers: isText,
});
const isDocument = shape({
  saved_at: isTime,
  runs: filledListOf(
    shape({key: isKey, title: isText, tasks: filledListOf(isTask)}),
  ),
});

function parse(text) {
  let value;
  try {
    value = JSON.parse(text);
  } catch {
    return {problem: 'damaged'};
  }
  if (value?.format !== FORMAT || !Number.isInteger(value.version)) {
    return {problem: 'damaged'};
  }
  if (value.version !== VERSION) {
    return {problem: 'version', version: value.version};
  }
  return isDocument(value) ? {data: value} : {problem: 'damaged'};
}

/**
 * Fetches and checks the progress data beside the page.
 * @return {!Promise<!Object>} The data, or the problem that stops it showing.
 */
export async function readProgress() {
  let text;
  try {
    const response = await fetch('data.json', {cache: 'no-cache'});
    if (!response.ok) {
      return {problem: 'missing'};
    }
    text = await response.text();
  } catch {
    return {problem: 'missing'};
  }
  return parse(text);
}
