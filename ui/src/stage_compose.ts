import type { ClipSummary, TransitionType } from "./types";

export interface StageLayerState {
  slot: 0 | 1;
  clip: ClipSummary;
  localTime: number;
  opacity: number;
  transform: string;
  clipPath: string;
  zIndex: number;
  effectiveVolume: number;
  muted: boolean;
}

export interface StageComposition {
  layers: [StageLayerState | null, StageLayerState | null];
  inTransition: boolean;
  transitionType: TransitionType | null;
  transitionProgress: number;
}

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

/**
 * Calcula el factor lineal [0, 1] de fade_in y fade_out para un instante relativo
 * dentro del clip (0 <= clipElapsed <= duration).
 */
export function computeClipFadeFactor(
  clipElapsed: number,
  duration: number,
  fadeIn: number,
  fadeOut: number
): number {
  let factor = 1.0;
  if (fadeIn > 0 && clipElapsed < fadeIn) {
    factor *= clamp(clipElapsed / fadeIn, 0, 1);
  }
  if (fadeOut > 0 && duration > 0) {
    const remaining = duration - clipElapsed;
    if (remaining < fadeOut) {
      factor *= clamp(remaining / fadeOut, 0, 1);
    }
  }
  return clamp(factor, 0, 1);
}

function buildSingleLayer(clip: ClipSummary, playhead: number): StageLayerState {
  const slot: 0 | 1 = clip.index % 2 === 0 ? 0 : 1;
  const elapsed = clamp(playhead - clip.timeline_start, 0, clip.duration);
  const fade = computeClipFadeFactor(elapsed, clip.duration, clip.fade_in, clip.fade_out);
  const effectiveVolume = clip.muted ? 0 : clamp(clip.volume * fade, 0, 1);

  return {
    slot,
    clip,
    localTime: Math.max(0, clip.source_in + elapsed),
    opacity: fade,
    transform: "",
    clipPath: "",
    zIndex: 1,
    effectiveVolume,
    muted: clip.muted || effectiveVolume <= 0.0001,
  };
}

/**
 * Calcula de forma determinista el estado de las dos capas del reproductor (slot 0 y 1)
 * para un instante playhead, aplicando fade_in/fade_out y las 6 transiciones soportadas.
 */
export function computeStageComposition(
  clips: ClipSummary[],
  playhead: number
): StageComposition {
  const empty: StageComposition = {
    layers: [null, null],
    inTransition: false,
    transitionType: null,
    transitionProgress: 0,
  };
  if (!clips.length) return empty;

  const eps = 1e-4;

  // 1. Comprobar si playhead está dentro de una transición entre clips[i] y clips[i+1]
  for (let i = 0; i < clips.length - 1; i++) {
    const outgoing = clips[i];
    const incoming = clips[i + 1];
    const trans = outgoing.transition_out;
    if (!trans || trans.duration <= 0) continue;

    const overlapStart = incoming.timeline_start;
    const overlapEnd = outgoing.timeline_end;
    const overlapDur = overlapEnd - overlapStart;
    if (overlapDur <= 0) continue;

    if (playhead >= overlapStart - eps && playhead <= overlapEnd + eps) {
      const p = clamp((playhead - overlapStart) / overlapDur, 0, 1);
      const outSlot: 0 | 1 = outgoing.index % 2 === 0 ? 0 : 1;
      const inSlot: 0 | 1 = outSlot === 0 ? 1 : 0;

      const outElapsed = clamp(playhead - outgoing.timeline_start, 0, outgoing.duration);
      const inElapsed = clamp(playhead - incoming.timeline_start, 0, incoming.duration);

      const outFade = computeClipFadeFactor(
        outElapsed,
        outgoing.duration,
        outgoing.fade_in,
        outgoing.fade_out
      );
      const inFade = computeClipFadeFactor(
        inElapsed,
        incoming.duration,
        incoming.fade_in,
        incoming.fade_out
      );

      let outOpacity = outFade;
      let inOpacity = inFade;
      let outTransform = "";
      let inTransform = "";
      let outClipPath = "";
      let inClipPath = "";

      switch (trans.type) {
        case "crossfade":
          // Capa saliente debajo (zIndex 1) y entrante encima con opacidad p (zIndex 2)
          // reproduce el compuesto lineal exacto: p * B + (1 - p) * A
          outOpacity = outFade;
          inOpacity = p * inFade;
          break;
        case "fade_black":
          if (p <= 0.5) {
            outOpacity = (1 - 2 * p) * outFade;
            inOpacity = 0;
          } else {
            outOpacity = 0;
            inOpacity = (2 * p - 1) * inFade;
          }
          break;
        case "slide_left":
          outTransform = `translateX(${(-p * 100).toFixed(3)}%)`;
          inTransform = `translateX(${((1 - p) * 100).toFixed(3)}%)`;
          break;
        case "slide_right":
          outTransform = `translateX(${(p * 100).toFixed(3)}%)`;
          inTransform = `translateX(${(-(1 - p) * 100).toFixed(3)}%)`;
          break;
        case "wipe_left":
          inClipPath = `inset(0 0 0 ${((1 - p) * 100).toFixed(3)}%)`;
          break;
        case "wipe_right":
          inClipPath = `inset(0 ${((1 - p) * 100).toFixed(3)}% 0 0)`;
          break;
      }

      const outVol = outgoing.muted ? 0 : clamp(outgoing.volume * outFade * (1 - p), 0, 1);
      const inVol = incoming.muted ? 0 : clamp(incoming.volume * inFade * p, 0, 1);

      const outLayer: StageLayerState = {
        slot: outSlot,
        clip: outgoing,
        localTime: Math.max(0, outgoing.source_in + outElapsed),
        opacity: clamp(outOpacity, 0, 1),
        transform: outTransform,
        clipPath: outClipPath,
        zIndex: 1,
        effectiveVolume: outVol,
        muted: outgoing.muted || outVol <= 0.0001,
      };

      const inLayer: StageLayerState = {
        slot: inSlot,
        clip: incoming,
        localTime: Math.max(0, incoming.source_in + inElapsed),
        opacity: clamp(inOpacity, 0, 1),
        transform: inTransform,
        clipPath: inClipPath,
        zIndex: 2,
        effectiveVolume: inVol,
        muted: incoming.muted || inVol <= 0.0001,
      };

      const layers: [StageLayerState | null, StageLayerState | null] = [null, null];
      layers[outSlot] = outLayer;
      layers[inSlot] = inLayer;

      return {
        layers,
        inTransition: true,
        transitionType: trans.type,
        transitionProgress: p,
      };
    }
  }

  // 2. Fuera de transición: seleccionar único clip activo
  let active = clips[0];
  for (let i = clips.length - 1; i >= 0; i--) {
    const c = clips[i];
    if (playhead >= c.timeline_start - eps && playhead <= c.timeline_end + eps) {
      active = c;
      break;
    }
  }

  const single = buildSingleLayer(active, playhead);
  const layers: [StageLayerState | null, StageLayerState | null] = [null, null];
  layers[single.slot] = single;

  return {
    layers,
    inTransition: false,
    transitionType: null,
    transitionProgress: 0,
  };
}
