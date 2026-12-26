import assert from "node:assert/strict";
import test from "node:test";
import {
  applyPendingVideoSeek,
  formatVideoError,
  syncVideoElement,
  type VideoElementLike,
} from "./video_sync.ts";

class FakeVideoElement implements VideoElementLike {
  src = "";
  preload = "";
  currentTime = 0;
  volume = 1;
  muted = false;
  paused = true;
  readyState = 0;
  dataset: Record<string, string | undefined> = {};
  style = { display: "none", objectFit: "" };
  playCalls = 0;
  pauseCalls = 0;

  play(): Promise<void> {
    this.playCalls += 1;
    this.paused = false;
    return Promise.resolve();
  }

  pause(): void {
    this.pauseCalls += 1;
    this.paused = true;
  }
}

test("syncVideoElement defers seek until loadedmetadata when readyState < 1", () => {
  const v = new FakeVideoElement();
  const r1 = syncVideoElement(v, {
    mediaId: "m1",
    url: "http://127.0.0.1:8765/api/media/m1",
    localTime: 5.5,
    isPlaying: false,
    muted: false,
    volume: 1.5,
    objectFit: "cover",
  });

  assert.equal(r1.sourceChanged, true);
  assert.equal(r1.seeked, false);
  assert.equal(r1.deferredSeek, true);
  assert.equal(v.preload, "auto");
  assert.equal(v.volume, 1);
  assert.equal(v.currentTime, 0);
  assert.equal(v.dataset.pendingSeek, "5.5");

  // Al dispararse loadedmetadata, se aplica el seek diferido
  v.readyState = 1;
  assert.equal(applyPendingVideoSeek(v), true);
  assert.equal(v.currentTime, 5.5);
  assert.equal(v.dataset.pendingSeek, undefined);
});

test("syncVideoElement plays without resetting source and corrects drift > 0.25s", () => {
  const v = new FakeVideoElement();
  v.readyState = 4;

  const r1 = syncVideoElement(v, {
    mediaId: "m1",
    url: "http://127.0.0.1:8765/api/media/m1",
    localTime: 2.0,
    isPlaying: true,
    muted: false,
    volume: 0.8,
    objectFit: "contain",
  });
  assert.equal(r1.sourceChanged, true);
  assert.equal(r1.seeked, true);
  assert.equal(v.paused, false);
  assert.equal(v.playCalls, 1);

  // Pequeña deriva (0.1s) no debe re-buscar ni reiniciar src
  v.currentTime = 2.1;
  const r2 = syncVideoElement(v, {
    mediaId: "m1",
    url: "http://127.0.0.1:8765/api/media/m1",
    localTime: 2.2,
    isPlaying: true,
    muted: false,
    volume: 0.8,
    objectFit: "contain",
  });
  assert.equal(r2.sourceChanged, false);
  assert.equal(r2.seeked, false);
  assert.equal(v.currentTime, 2.1);

  // Deriva grande (> 0.25s) sí corrige currentTime
  const r3 = syncVideoElement(v, {
    mediaId: "m1",
    url: "http://127.0.0.1:8765/api/media/m1",
    localTime: 3.0,
    isPlaying: true,
    muted: false,
    volume: 0.8,
    objectFit: "contain",
  });
  assert.equal(r3.seeked, true);
  assert.equal(v.currentTime, 3.0);

  // Pausar detiene la reproducción sin cambiar src
  syncVideoElement(v, {
    mediaId: "m1",
    url: "http://127.0.0.1:8765/api/media/m1",
    localTime: 3.0,
    isPlaying: false,
    muted: false,
    volume: 0.8,
    objectFit: "contain",
  });
  assert.equal(v.paused, true);
  assert.equal(v.pauseCalls, 1);
});

test("formatVideoError returns informative Spanish messages", () => {
  assert.match(formatVideoError(4), /HEVC|códec/i);
  assert.match(formatVideoError(3), /decodificar/i);
  assert.match(formatVideoError(2), /red/i);
  assert.match(formatVideoError(undefined), /FFmpeg/i);
});
