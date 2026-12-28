import assert from "node:assert/strict";
import test from "node:test";
import {
  computeDraggedSubtitleCoords,
  computeSubtitleCssPosition,
  defaultCustomCoords,
} from "./subtitle_position.ts";

test("computeSubtitleCssPosition handles all 5 subtitle positions", () => {
  const bottomYt = computeSubtitleCssPosition(
    { position: "bottom_safe", x: null, y: null, style_preset: "youtube_classic" },
    false
  );
  assert.ok(bottomYt.includes("bottom:6%"));

  const bottomReels = computeSubtitleCssPosition(
    { position: "bottom_safe", x: null, y: null, style_preset: "reels_bold" },
    true
  );
  assert.ok(bottomReels.includes("bottom:24%"));

  const topSafe = computeSubtitleCssPosition(
    { position: "top_safe", x: null, y: null, style_preset: "reels_bold" },
    true
  );
  assert.ok(topSafe.includes("top:14%"));

  const center = computeSubtitleCssPosition(
    { position: "center", x: null, y: null, style_preset: "youtube_classic" },
    false
  );
  assert.ok(center.includes("top:50%"));

  const lower = computeSubtitleCssPosition(
    { position: "lower_third", x: null, y: null, style_preset: "youtube_classic" },
    false
  );
  assert.ok(lower.includes("bottom:18%"));

  const custom = computeSubtitleCssPosition(
    { position: "custom", x: 0.35, y: 0.72, style_preset: "reels_bold" },
    true
  );
  assert.ok(custom.includes("left:35.00%"));
  assert.ok(custom.includes("top:72.00%"));
  assert.ok(custom.includes("translate(-50%,-50%)"));
});

test("computeDraggedSubtitleCoords normalizes and clamps to [0.05, 0.95]", () => {
  const rect = { left: 100, top: 50, width: 200, height: 400 };
  const mid = computeDraggedSubtitleCoords(200, 250, rect);
  assert.deepEqual(mid, { x: 0.5, y: 0.5 });

  const outOfBounds = computeDraggedSubtitleCoords(0, 999, rect);
  assert.deepEqual(outOfBounds, { x: 0.05, y: 0.95 });
});

test("defaultCustomCoords provides smooth fallback per preset", () => {
  assert.deepEqual(defaultCustomCoords("center", true), { x: 0.5, y: 0.5 });
  assert.equal(defaultCustomCoords("top_safe", true).y, 0.16);
});
