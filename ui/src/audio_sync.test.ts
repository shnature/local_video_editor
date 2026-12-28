import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { AudioTrackPool, computeAudioClipState, type AudioElementLike } from "./audio_sync.ts";
import type { AudioClip } from "./types.ts";

class FakeAudio implements AudioElementLike {
  src = "";
  currentTime = 0;
  volume = 1;
  muted = false;
  paused = true;
  preload = "auto";
  playCalls = 0;
  pauseCalls = 0;

  play(): Promise<void> {
    this.paused = false;
    this.playCalls += 1;
    return Promise.resolve();
  }

  pause(): void {
    this.paused = true;
    this.pauseCalls += 1;
  }
}

function makeClip(overrides: Partial<AudioClip> = {}): AudioClip {
  return {
    id: "a1",
    media_id: "m_audio",
    start_at: 1.0,
    source_in: 2.0,
    source_out: 6.0,
    volume: 0.8,
    muted: false,
    fade_in: 0.0,
    fade_out: 0.0,
    ...overrides,
  };
}

describe("computeAudioClipState", () => {
  it("calculates active window, localTime with source_in/start_at and pause outside range", () => {
    const clip = makeClip(); // active [1.0, 5.0)
    const before = computeAudioClipState(clip, 0.5, true);
    assert.equal(before.active, false);
    assert.equal(before.shouldPlay, false);

    const mid = computeAudioClipState(clip, 2.5, true);
    assert.equal(mid.active, true);
    assert.equal(mid.shouldPlay, true);
    assert.equal(mid.localTime, 3.5); // source_in 2.0 + (2.5 - 1.0)
    assert.equal(mid.volume, 0.8);

    const after = computeAudioClipState(clip, 5.0, true);
    assert.equal(after.active, false);
    assert.equal(after.shouldPlay, false);
  });

  it("applies fade_in, fade_out, muted and clamps volume > 1.0 to 1.0", () => {
    const clip = makeClip({ volume: 1.6, fade_in: 1.0, fade_out: 1.0 }); // [1.0, 5.0)
    const inFadeIn = computeAudioClipState(clip, 1.25, true); // elapsed=0.25 -> factor 0.25 -> 1.6*0.25 = 0.4
    assert.ok(Math.abs(inFadeIn.volume - 0.4) < 1e-6);

    const middle = computeAudioClipState(clip, 3.0, true); // 1.6 clamped to 1.0
    assert.equal(middle.volume, 1.0);

    const inFadeOut = computeAudioClipState(clip, 4.75, true); // remaining=0.25 -> 1.6*0.25 = 0.4
    assert.ok(Math.abs(inFadeOut.volume - 0.4) < 1e-6);

    const mutedClip = makeClip({ muted: true });
    const mutedState = computeAudioClipState(mutedClip, 2.0, true);
    assert.equal(mutedState.shouldPlay, false);
  });
});

describe("AudioTrackPool", () => {
  it("syncs multiple overlapping clips, pauses on exit and cleans up removed clips", () => {
    const created: FakeAudio[] = [];
    const pool = new AudioTrackPool(() => {
      const el = new FakeAudio();
      created.push(el);
      return el;
    });

    const a1 = makeClip({ id: "a1", media_id: "m1", start_at: 0.0, source_in: 0.0, source_out: 4.0, volume: 0.9 });
    const a2 = makeClip({ id: "a2", media_id: "m2", start_at: 1.0, source_in: 0.5, source_out: 3.5, volume: 0.2 });

    // t=1.5 jugando: ambos activos y sonando en paralelo
    pool.sync([a1, a2], 1.5, true, (id) => `http://127.0.0.1:8765/api/media/${id}`);
    assert.equal(pool.size, 2);
    assert.equal(created[0].paused, false);
    assert.equal(created[1].paused, false);
    assert.equal(created[1].currentTime, 1.0); // 0.5 + (1.5 - 1.0)
    assert.equal(created[1].volume, 0.2);

    // Pausa global detiene ambos
    pool.pauseAll();
    assert.equal(created[0].paused, true);
    assert.equal(created[1].paused, true);

    // Eliminar a2 lo pausa y libera del pool
    pool.sync([a1], 2.0, true, (id) => `http://127.0.0.1:8765/api/media/${id}`);
    assert.equal(pool.size, 1);
    assert.equal(created[1].src, "");

    // clear() limpia todo
    pool.clear();
    assert.equal(pool.size, 0);
    assert.equal(created[0].paused, true);
  });
});

it("computeAudioClipState supports loop=true wrapping localTime until totalDuration", () => {
  const music: AudioClip = {
    id: "a_music",
    media_id: "m_music",
    track: "music",
    start_at: 2.0,
    source_in: 1.0,
    source_out: 4.0, // 3s loop
    volume: 0.2,
    muted: false,
    loop: true,
    fade_in: 1.0,
    fade_out: 1.0,
  };

  // En t=6.5 -> elapsed=4.5s -> 4.5 % 3 = 1.5 -> localTime = 1.0 + 1.5 = 2.5
  const mid = computeAudioClipState(music, 6.5, true, 12.0);
  assert.equal(mid.active, true);
  assert.equal(mid.shouldPlay, true);
  assert.ok(Math.abs(mid.localTime - 2.5) < 1e-6);
  assert.ok(Math.abs(mid.volume - 0.2) < 1e-6);

  // Fade out al final del timeline (t=11.5 -> remaining=0.5s -> 50% de 0.2 = 0.1)
  const out = computeAudioClipState(music, 11.5, true, 12.0);
  assert.equal(out.active, true);
  assert.ok(Math.abs(out.volume - 0.1) < 1e-6);

  // Al terminar el timeline (t=12.0) se detiene
  const ended = computeAudioClipState(music, 12.0, true, 12.0);
  assert.equal(ended.active, false);
  assert.equal(ended.shouldPlay, false);
});
