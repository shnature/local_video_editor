import assert from "node:assert/strict";
import test from "node:test";
import { computeDragResult } from "./timeline_drag.ts";

test("video clip trim-right respects maxSourceDuration and minDuration", () => {
  const target = {
    kind: "clip" as const,
    id: "c1",
    timelineStart: 0,
    duration: 4,
    sourceIn: 1,
    sourceOut: 5,
    maxSourceDuration: 6,
  };

  // Alargar más allá de maxSourceDuration queda acotado a 6.0
  const extended = computeDragResult(target, "trim-right", 5.0);
  assert.equal(extended.patch.source_out, 6);
  assert.equal(extended.visualDuration, 5);
  assert.equal(extended.changed, true);

  // Acortar por debajo del mínimo queda acotado a sourceIn + 0.1
  const shrunk = computeDragResult(target, "trim-right", -10);
  assert.equal(shrunk.patch.source_out, 1.1);
  assert.equal(shrunk.visualDuration, 0.1);
});

test("video image clip trim-right allows extending freely when maxSourceDuration is null", () => {
  const target = {
    kind: "clip" as const,
    id: "c2",
    timelineStart: 4,
    duration: 3,
    sourceIn: 0,
    sourceOut: 3,
    maxSourceDuration: null,
  };

  const extended = computeDragResult(target, "trim-right", 7.5);
  assert.equal(extended.patch.source_out, 10.5);
  assert.equal(extended.visualDuration, 10.5);
});

test("video clip trim-left adjusts source_in and clamps at 0", () => {
  const target = {
    kind: "clip" as const,
    id: "c1",
    timelineStart: 2,
    duration: 4,
    sourceIn: 1,
    sourceOut: 5,
    maxSourceDuration: 8,
  };

  const trimmed = computeDragResult(target, "trim-left", 1.5);
  assert.equal(trimmed.patch.source_in, 2.5);
  assert.equal(trimmed.visualStart, 3.5);
  assert.equal(trimmed.visualDuration, 2.5);

  const clamped = computeDragResult(target, "trim-left", -5);
  assert.equal(clamped.patch.source_in, 0);
  assert.equal(clamped.visualDuration, 5);
});

test("audio clip supports trim-left, trim-right and move", () => {
  const target = {
    kind: "audio" as const,
    id: "a1",
    timelineStart: 2,
    duration: 6,
    sourceIn: 1,
    sourceOut: 7,
    maxSourceDuration: 10,
    loop: false,
  };

  const moved = computeDragResult(target, "move", -5);
  assert.equal(moved.patch.start_at, 0);

  const leftTrim = computeDragResult(target, "trim-left", 1);
  assert.equal(leftTrim.patch.start_at, 3);
  assert.equal(leftTrim.patch.source_in, 2);
  assert.equal(leftTrim.visualDuration, 5);

  const rightTrim = computeDragResult(target, "trim-right", 10);
  assert.equal(rightTrim.patch.source_out, 10);
  assert.equal(rightTrim.visualDuration, 9);
});

test("music clip with loop=true allows move but ignores trim-right", () => {
  const target = {
    kind: "audio" as const,
    id: "a2",
    timelineStart: 1,
    duration: 12,
    sourceIn: 0,
    sourceOut: 4,
    maxSourceDuration: 4,
    loop: true,
  };

  const right = computeDragResult(target, "trim-right", 2);
  assert.equal(right.changed, false);
  assert.deepEqual(right.patch, {});

  const moved = computeDragResult(target, "move", 1.5);
  assert.equal(moved.changed, true);
  assert.equal(moved.patch.start_at, 2.5);
});

test("subtitle overlay supports trim-left, trim-right and move", () => {
  const target = {
    kind: "subtitle" as const,
    id: "s1",
    timelineStart: 1,
    duration: 2,
  };

  const moved = computeDragResult(target, "move", 0.5);
  assert.equal(moved.patch.start, 1.5);
  assert.equal(moved.patch.end, 3.5);

  const left = computeDragResult(target, "trim-left", 0.5);
  assert.equal(left.patch.start, 1.5);
  assert.equal(left.visualDuration, 1.5);

  const right = computeDragResult(target, "trim-right", 1.25);
  assert.equal(right.patch.end, 4.25);
  assert.equal(right.visualDuration, 3.25);
});
