export type DragMode = "trim-left" | "trim-right" | "move";
export type DragKind = "clip" | "audio" | "image" | "text" | "subtitle";

export interface DragTarget {
  kind: DragKind;
  id: string;
  /** Posición inicial en el timeline (segundos). */
  timelineStart: number;
  /** Duración visual actual en el timeline (segundos). */
  duration: number;
  /** Para video y audio: puntos de entrada/salida sobre el archivo original. */
  sourceIn?: number;
  sourceOut?: number;
  /** Duración máxima del archivo original (null si es imagen en video_track). */
  maxSourceDuration?: number | null;
  /** Para audio/música: si repite en bucle. */
  loop?: boolean;
  /** Para video: suma mínima requerida por fades si se conoce. */
  minDuration?: number;
}

export interface DragResult {
  visualStart: number;
  visualDuration: number;
  label: string;
  changed: boolean;
  patch: Record<string, number>;
}

export const MIN_BLOCK_DURATION = 0.1;

function snapTime(value: number, step = 0.05): number {
  return Number((Math.round(value / step) * step).toFixed(3));
}

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

/**
 * Calcula de forma pura y determinista el nuevo estado visual y el patch de backend
 * al arrastrar el borde izquierdo, borde derecho o cuerpo de un bloque del timeline.
 */
export function computeDragResult(
  target: DragTarget,
  mode: DragMode,
  deltaSec: number
): DragResult {
  const minDur = Math.max(MIN_BLOCK_DURATION, target.minDuration ?? MIN_BLOCK_DURATION);
  const delta = snapTime(deltaSec);

  if (target.kind === "clip") {
    const srcIn = target.sourceIn ?? 0;
    const srcOut = target.sourceOut ?? srcIn + target.duration;
    const maxDur = target.maxSourceDuration ?? null;

    if (mode === "trim-left") {
      // Para imágenes en video_track source_in suele ser 0; aun así permitimos recorte acotado.
      const nextIn = clamp(snapTime(srcIn + delta), 0, Math.max(0, srcOut - minDur));
      const appliedDelta = nextIn - srcIn;
      const nextDur = Math.max(minDur, Number((srcOut - nextIn).toFixed(3)));
      return {
        visualStart: Math.max(0, Number((target.timelineStart + appliedDelta).toFixed(3))),
        visualDuration: nextDur,
        label: `In ${nextIn.toFixed(2)}s · Dur ${nextDur.toFixed(2)}s`,
        changed: Math.abs(nextIn - srcIn) >= 0.01,
        patch: { source_in: nextIn },
      };
    }

    if (mode === "trim-right") {
      const upperBound = maxDur !== null ? maxDur : Number.POSITIVE_INFINITY;
      const nextOut = clamp(
        snapTime(srcOut + delta),
        srcIn + minDur,
        Math.max(srcIn + minDur, upperBound)
      );
      const nextDur = Math.max(minDur, Number((nextOut - srcIn).toFixed(3)));
      return {
        visualStart: target.timelineStart,
        visualDuration: nextDur,
        label: `Out ${nextOut.toFixed(2)}s · Dur ${nextDur.toFixed(2)}s`,
        changed: Math.abs(nextOut - srcOut) >= 0.01,
        patch: { source_out: nextOut },
      };
    }

    return {
      visualStart: target.timelineStart,
      visualDuration: target.duration,
      label: `${target.duration.toFixed(2)}s`,
      changed: false,
      patch: {},
    };
  }

  if (target.kind === "audio") {
    const startAt = target.timelineStart;
    const srcIn = target.sourceIn ?? 0;
    const srcOut = target.sourceOut ?? srcIn + target.duration;
    const maxDur = target.maxSourceDuration ?? null;
    const isLoop = Boolean(target.loop);

    if (mode === "move") {
      const nextStart = Math.max(0, snapTime(startAt + delta));
      return {
        visualStart: nextStart,
        visualDuration: target.duration,
        label: `Inicio ${nextStart.toFixed(2)}s`,
        changed: Math.abs(nextStart - startAt) >= 0.01,
        patch: { start_at: nextStart },
      };
    }

    if (mode === "trim-left") {
      if (isLoop) {
        const nextStart = Math.max(0, snapTime(startAt + delta));
        const nextDur = Math.max(minDur, Number((target.duration - (nextStart - startAt)).toFixed(3)));
        return {
          visualStart: nextStart,
          visualDuration: nextDur,
          label: `Inicio ${nextStart.toFixed(2)}s (loop)`,
          changed: Math.abs(nextStart - startAt) >= 0.01,
          patch: { start_at: nextStart },
        };
      }
      // Al arrastrar el borde izquierdo de audio, desplazamos start_at y source_in juntos
      // para que el final del audio permanezca anclado en el timeline.
      const minDelta = Math.max(-srcIn, -startAt);
      const maxDelta = srcOut - srcIn - minDur;
      const applied = clamp(delta, minDelta, Math.max(minDelta, maxDelta));
      const nextIn = Number((srcIn + applied).toFixed(3));
      const nextStart = Number((startAt + applied).toFixed(3));
      const nextDur = Math.max(minDur, Number((srcOut - nextIn).toFixed(3)));
      return {
        visualStart: nextStart,
        visualDuration: nextDur,
        label: `Inicio ${nextStart.toFixed(2)}s · In ${nextIn.toFixed(2)}s`,
        changed: Math.abs(applied) >= 0.01,
        patch: { start_at: nextStart, source_in: nextIn },
      };
    }

    if (mode === "trim-right") {
      if (isLoop) {
        return {
          visualStart: startAt,
          visualDuration: target.duration,
          label: `Loop activo`,
          changed: false,
          patch: {},
        };
      }
      const upperBound = maxDur !== null ? maxDur : Number.POSITIVE_INFINITY;
      const nextOut = clamp(
        snapTime(srcOut + delta),
        srcIn + minDur,
        Math.max(srcIn + minDur, upperBound)
      );
      const nextDur = Math.max(minDur, Number((nextOut - srcIn).toFixed(3)));
      return {
        visualStart: startAt,
        visualDuration: nextDur,
        label: `Out ${nextOut.toFixed(2)}s · Dur ${nextDur.toFixed(2)}s`,
        changed: Math.abs(nextOut - srcOut) >= 0.01,
        patch: { source_out: nextOut },
      };
    }
  }

  // Overlays temporales: image, text, subtitle
  const origStart = target.timelineStart;
  const origEnd = Number((origStart + target.duration).toFixed(3));

  if (mode === "move") {
    const nextStart = Math.max(0, snapTime(origStart + delta));
    const nextEnd = Number((nextStart + target.duration).toFixed(3));
    return {
      visualStart: nextStart,
      visualDuration: target.duration,
      label: `${nextStart.toFixed(2)}s – ${nextEnd.toFixed(2)}s`,
      changed: Math.abs(nextStart - origStart) >= 0.01,
      patch: { start: nextStart, end: nextEnd },
    };
  }

  if (mode === "trim-left") {
    const nextStart = clamp(snapTime(origStart + delta), 0, Math.max(0, origEnd - minDur));
    const nextDur = Math.max(minDur, Number((origEnd - nextStart).toFixed(3)));
    return {
      visualStart: nextStart,
      visualDuration: nextDur,
      label: `${nextStart.toFixed(2)}s – ${origEnd.toFixed(2)}s`,
      changed: Math.abs(nextStart - origStart) >= 0.01,
      patch: { start: nextStart },
    };
  }

  // trim-right
  const nextEnd = Math.max(origStart + minDur, snapTime(origEnd + delta));
  const nextDur = Math.max(minDur, Number((nextEnd - origStart).toFixed(3)));
  return {
    visualStart: origStart,
    visualDuration: nextDur,
    label: `${origStart.toFixed(2)}s – ${nextEnd.toFixed(2)}s`,
    changed: Math.abs(nextEnd - origEnd) >= 0.01,
    patch: { end: nextEnd },
  };
}
