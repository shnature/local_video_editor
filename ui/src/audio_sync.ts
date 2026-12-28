import type { AudioClip } from "./types.ts";

export interface AudioClipPlaybackState {
  active: boolean;
  shouldPlay: boolean;
  localTime: number;
  volume: number;
  muted: boolean;
}

export interface AudioElementLike {
  src: string;
  currentTime: number;
  volume: number;
  muted: boolean;
  paused: boolean;
  preload: string;
  play(): Promise<void> | void;
  pause(): void;
}

interface PoolEntry {
  mediaId: string;
  url: string;
  el: AudioElementLike;
}

export function computeAudioClipState(
  clip: AudioClip,
  playhead: number,
  isPlaying: boolean,
  totalDuration?: number
): AudioClipPlaybackState {
  const duration = Math.max(0, clip.source_out - clip.source_in);
  const isLoop = Boolean(clip.loop);
  const clipEnd = isLoop
    ? totalDuration !== undefined
      ? Math.max(clip.start_at, totalDuration)
      : Number.POSITIVE_INFINITY
    : clip.start_at + duration;
  const active = duration > 0 && playhead >= clip.start_at && playhead < clipEnd;

  const elapsed = Math.max(0, playhead - clip.start_at);
  const remaining = Number.isFinite(clipEnd) ? Math.max(0, clipEnd - playhead) : Number.POSITIVE_INFINITY;
  const localTime = isLoop
    ? clip.source_in + (duration > 0 ? elapsed % duration : 0)
    : Math.min(clip.source_out, clip.source_in + elapsed);

  let fadeFactor = 1.0;
  if (active) {
    if (clip.fade_in > 0 && elapsed < clip.fade_in) {
      fadeFactor *= Math.max(0, Math.min(1, elapsed / clip.fade_in));
    }
    if (clip.fade_out > 0 && remaining < clip.fade_out) {
      fadeFactor *= Math.max(0, Math.min(1, remaining / clip.fade_out));
    }
  }

  const volume = Math.min(1, Math.max(0, clip.volume * fadeFactor));
  const shouldPlay = isPlaying && active && !clip.muted && volume > 0;

  return {
    active,
    shouldPlay,
    localTime,
    volume,
    muted: clip.muted,
  };
}

export class AudioTrackPool {
  private entries = new Map<string, PoolEntry>();
  private createElement: () => AudioElementLike;

  constructor(createElement?: () => AudioElementLike) {
    this.createElement =
      createElement ??
      (() => {
        const audio = new Audio();
        audio.preload = "auto";
        return audio;
      });
  }

  get size(): number {
    return this.entries.size;
  }

  reconcile(clips: AudioClip[], getMediaUrl: (mediaId: string) => string): void {
    const validIds = new Set(clips.map((c) => c.id));

    for (const [id, entry] of this.entries.entries()) {
      if (!validIds.has(id)) {
        try {
          if (!entry.el.paused) entry.el.pause();
          entry.el.src = "";
        } catch {
          // ignore cleanup errors
        }
        this.entries.delete(id);
      }
    }

    for (const clip of clips) {
      const url = getMediaUrl(clip.media_id);
      const existing = this.entries.get(clip.id);
      if (!existing) {
        const el = this.createElement();
        el.preload = "auto";
        el.src = url;
        this.entries.set(clip.id, { mediaId: clip.media_id, url, el });
      } else if (existing.mediaId !== clip.media_id || existing.url !== url) {
        if (!existing.el.paused) existing.el.pause();
        existing.el.src = url;
        existing.mediaId = clip.media_id;
        existing.url = url;
      }
    }
  }

  sync(
    clips: AudioClip[],
    playhead: number,
    isPlaying: boolean,
    getMediaUrl: (mediaId: string) => string,
    totalDuration?: number
  ): void {
    this.reconcile(clips, getMediaUrl);

    for (const clip of clips) {
      const entry = this.entries.get(clip.id);
      if (!entry) continue;

      const el = entry.el;
      const st = computeAudioClipState(clip, playhead, isPlaying, totalDuration);

      el.muted = st.muted;
      el.volume = st.volume;

      if (st.active) {
        const drift = Math.abs(el.currentTime - st.localTime);
        if (drift > 0.25 || !isPlaying) {
          try {
            el.currentTime = st.localTime;
          } catch {
            // ignore before audio metadata is loaded
          }
        }
      }

      if (st.shouldPlay) {
        if (el.paused) {
          try {
            const p = el.play();
            if (p && typeof (p as Promise<void>).catch === "function") {
              void (p as Promise<void>).catch(() => {});
            }
          } catch {
            // ignore autoplay rejections
          }
        }
      } else if (!el.paused) {
        el.pause();
      }
    }
  }

  pauseAll(): void {
    for (const entry of this.entries.values()) {
      if (!entry.el.paused) {
        entry.el.pause();
      }
    }
  }

  clear(): void {
    for (const entry of this.entries.values()) {
      try {
        if (!entry.el.paused) entry.el.pause();
        entry.el.src = "";
      } catch {
        // ignore
      }
    }
    this.entries.clear();
  }
}
