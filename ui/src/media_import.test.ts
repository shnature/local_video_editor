import assert from "node:assert/strict";
import test from "node:test";
import {
  defaultImportOptions,
  getAcceptFilter,
  getAllowedTargetsForMediaType,
  getBackendTarget,
  validateExtensionForTarget,
} from "./media_import.ts";

test("getAcceptFilter returns expected extensions per target", () => {
  assert.ok(getAcceptFilter("subtitle").includes(".srt"));
  assert.ok(getAcceptFilter("music").includes(".flac"));
  assert.ok(getAcceptFilter("image").includes(".webp"));
  assert.ok(getAcceptFilter("video").includes(".mp4"));
});

test("validateExtensionForTarget accepts valid and rejects incompatible extensions", () => {
  assert.equal(validateExtensionForTarget("tema.mp3", "music"), null);
  assert.equal(validateExtensionForTarget("tema.flac", "audio"), null);
  assert.ok(validateExtensionForTarget("clip.mp4", "music") !== null);
  assert.equal(validateExtensionForTarget("logo.webp", "image"), null);
  assert.equal(validateExtensionForTarget("logo.png", "image_video"), null);
  assert.ok(validateExtensionForTarget("audio.wav", "image") !== null);
  assert.equal(validateExtensionForTarget("subs.srt", "subtitle"), null);
  assert.ok(validateExtensionForTarget("subs.txt", "subtitle") !== null);
});

test("getAllowedTargetsForMediaType maps each asset type to valid timeline tracks", () => {
  assert.deepEqual(
    getAllowedTargetsForMediaType("video").map((x) => x.target),
    ["video"]
  );
  assert.deepEqual(
    getAllowedTargetsForMediaType("image").map((x) => x.target),
    ["image", "video"]
  );
  assert.deepEqual(
    getAllowedTargetsForMediaType("audio").map((x) => x.target),
    ["audio", "music"]
  );
});

test("defaultImportOptions and getBackendTarget return sensible defaults", () => {
  const music = defaultImportOptions("music");
  assert.equal(music.volume, 0.2);
  assert.equal(music.loop, true);
  assert.equal(getBackendTarget("image_video"), "video");
});
