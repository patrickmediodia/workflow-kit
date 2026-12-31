/**
 * @fileoverview How old a time is, and whether the data is too old to read as
 * current.
 */

import {plural} from './words.js';

const MINUTE = 60000;
const HOUR = 60;
const DAY = 24 * HOUR;
const STALE_MINUTES = 30;

const minutesSince = (time, now) =>
  Math.max(0, Math.floor((now - Date.parse(time)) / MINUTE));

/** Whether a copy saved at this time may no longer show current work. */
export function isOld(savedAt, now) {
  const passed = now - Date.parse(savedAt);
  return passed < 0 || passed >= STALE_MINUTES * MINUTE;
}

export function ago(time, now) {
  const minutes = minutesSince(time, now);
  if (minutes < 1) {
    return 'just now';
  }
  if (minutes < HOUR) {
    return `${minutes} min ago`;
  }
  if (minutes < DAY) {
    return `${Math.floor(minutes / HOUR)} h ago`;
  }
  return `${plural(Math.floor(minutes / DAY), 'day')} ago`;
}

export function ageSentence(savedAt, now) {
  if (Date.parse(savedAt) > now) {
    return 'This copy’s save time is in the future.';
  }
  const minutes = minutesSince(savedAt, now);
  if (minutes < HOUR) {
    return `This copy is ${plural(minutes, 'minute')} old.`;
  }
  if (minutes < DAY) {
    return `This copy is ${plural(Math.floor(minutes / HOUR), 'hour')} old.`;
  }
  return `This copy is ${plural(Math.floor(minutes / DAY), 'day')} old.`;
}

export const clockTime = (time) =>
  new Date(time).toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'});
