import assert from "node:assert/strict";
import test from "node:test";
import { computeClipFadeFactor, computeStageComposition } from "./stage_compose.ts";
import type { ClipSummary, TransitionType } from "./types.ts";

function makeClip(overrides: Partial<ClipSummary> = {}): ClipSummary {
  return {
    index: 0,
    id: "c1",
    media_id: "m1",
    source_in: 0,
    source_out: 4,
    duration: 4,
    timeline_start: 0,
    timeline_end: 4,
    fit_mode: "cover",
    volume: 1.0,
    muted: false,
    fade_in: 0,
    fade_out: 0,
    transition_out: null,
    ...overrides,
  };
}

test("computeClipFadeFactor computes fade_in and fade_out linearly", () => {
  assert.equal(computeClipFadeFactor(0, 4, 1, 1), 0);
  assert.equal(computeClipFadeFactor(0.5, 4, 1, 1), 0.5);
  assert.equal(computeClipFadeFactor(2, 4, 1, 1), 1);
  assert.equal(computeClipFadeFactor(3.5, 4, 1, 1), 0.5);
  assert.equal(computeClipFadeFactor(4, 4, 1, 1), 0);
});

test("single clip applies fade_in/fade_out to opacity and effectiveVolume", () => {
  const c1 = makeClip({ fade_in: 1.0, fade_out: 1.0, volume: 0.8 });
  const atStart = computeStageComposition([c1], 0.5);
  assert.equal(atStart.inTransition, false);
  assert.ok(atStart.layers[0]);
  assert.equal(atStart.layers[1], null);
  assert.equal(atStart.layers[0]!.opacity, 0.5);
  assert.ok(Math.abs(atStart.layers[0]!.effectiveVolume - 0.4) < 1e-6);

  const atEnd = computeStageComposition([c1], 3.5);
  assert.equal(atEnd.layers[0]!.opacity, 0.5);
  assert.ok(Math.abs(atEnd.layers[0]!.effectiveVolume - 0.4) < 1e-6);
});

test("muted clip keeps effectiveVolume 0 and muted true during fades and transitions", () => {
  const c1 = makeClip({
    index: 0,
    id: "c1",
    muted: true,
    transition_out: { type: "crossfade", duration: 1.0 },
  });
  const c2 = makeClip({
    index: 1,
    id: "c2",
    timeline_start: 3,
    timeline_end: 7,
    muted: false,
    volume: 0.8,
  });

  const mid = computeStageComposition([c1, c2], 3.5);
  assert.equal(mid.inTransition, true);
  assert.equal(mid.layers[0]!.muted, true);
  assert.equal(mid.layers[0]!.effectiveVolume, 0);
  assert.equal(mid.layers[1]!.muted, false);
  assert.ok(Math.abs(mid.layers[1]!.effectiveVolume - 0.4) < 1e-6);
});

test("all 6 transitions compute expected visual styles and audio crossfade", () => {
  const types: TransitionType[] = [
    "crossfade",
    "fade_black",
    "slide_left",
    "slide_right",
    "wipe_left",
    "wipe_right",
  ];

  for (const type of types) {
    const c1 = makeClip({
      index: 0,
      id: "c1",
      media_id: "m1",
      timeline_start: 0,
      timeline_end: 4,
      transition_out: { type, duration: 1.0 },
    });
    const c2 = makeClip({
      index: 1,
      id: "c2",
      media_id: "m1", // mismo media_id (caso split_clip)
      source_in: 4,
      source_out: 8,
      timeline_start: 3,
      timeline_end: 7,
    });

    const q1 = computeStageComposition([c1, c2], 3.25); // p = 0.25
    const q3 = computeStageComposition([c1, c2], 3.75); // p = 0.75

    assert.equal(q1.inTransition, true);
    assert.equal(q1.transitionType, type);
    assert.equal(q1.layers[0]!.clip.id, "c1");
    assert.equal(q1.layers[1]!.clip.id, "c2");
    assert.ok(Math.abs(q1.layers[0]!.effectiveVolume - 0.75) < 1e-6);
    assert.ok(Math.abs(q1.layers[1]!.effectiveVolume - 0.25) < 1e-6);

    if (type === "crossfade") {
      assert.equal(q1.layers[0]!.opacity, 1);
      assert.equal(q1.layers[1]!.opacity, 0.25);
    } else if (type === "fade_black") {
      assert.equal(q1.layers[0]!.opacity, 0.5);
      assert.equal(q1.layers[1]!.opacity, 0);
      assert.equal(q3.layers[0]!.opacity, 0);
      assert.equal(q3.layers[1]!.opacity, 0.5);
    } else if (type === "slide_left") {
      assert.equal(q1.layers[0]!.transform, "translateX(-25.000%)");
      assert.equal(q1.layers[1]!.transform, "translateX(75.000%)");
    } else if (type === "slide_right") {
      assert.equal(q1.layers[0]!.transform, "translateX(25.000%)");
      assert.equal(q1.layers[1]!.transform, "translateX(-75.000%)");
    } else if (type === "wipe_left") {
      assert.equal(q1.layers[1]!.clipPath, "inset(0 0 0 75.000%)");
    } else if (type === "wipe_right") {
      assert.equal(q1.layers[1]!.clipPath, "inset(0 75.000% 0 0)");
    }
  }
});

test("after transition ends, incoming clip stays on its parity slot and outgoing slot is cleared", () => {
  const c1 = makeClip({
    index: 0,
    id: "c1",
    timeline_start: 0,
    timeline_end: 4,
    transition_out: { type: "crossfade", duration: 1.0 },
  });
  const c2 = makeClip({
    index: 1,
    id: "c2",
    timeline_start: 3,
    timeline_end: 7,
  });

  const after = computeStageComposition([c1, c2], 5.0);
  assert.equal(after.inTransition, false);
  assert.equal(after.layers[0], null);
  assert.ok(after.layers[1]);
  assert.equal(after.layers[1]!.clip.id, "c2");
  assert.equal(after.layers[1]!.opacity, 1);
  assert.equal(after.layers[1]!.transform, "");
  assert.equal(after.layers[1]!.clipPath, "");
});
