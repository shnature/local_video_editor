import type { SubtitlesConfig, TextPosition } from "./types";

export interface RectLike {
  left: number;
  top: number;
  width: number;
  height: number;
}

export function clampCoord(value: number, min = 0.05, max = 0.95): number {
  const clamped = Math.max(min, Math.min(max, value));
  return Number((Math.round(clamped * 200) / 200).toFixed(3));
}

/**
 * Devuelve coordenadas (x, y) iniciales equivalentes al preset actual al pasar a 'custom',
 * evitando saltos bruscos en pantalla.
 */
export function defaultCustomCoords(
  position: TextPosition | undefined,
  isVertical: boolean
): { x: number; y: number } {
  switch (position) {
    case "top_safe":
      return { x: 0.5, y: isVertical ? 0.16 : 0.1 };
    case "center":
      return { x: 0.5, y: 0.5 };
    case "lower_third":
      return { x: 0.5, y: isVertical ? 0.7 : 0.8 };
    default:
      return { x: 0.5, y: isVertical ? 0.74 : 0.9 };
  }
}

/**
 * Genera el estilo CSS en línea para .subtitle-overlay replicando la geometría de ass_generator.py.
 */
export function computeSubtitleCssPosition(
  subtitles: Pick<SubtitlesConfig, "position" | "x" | "y" | "style_preset">,
  isVertical: boolean
): string {
  const pos = subtitles.position ?? "bottom_safe";
  const left = isVertical ? "7.5%" : "5.2%";
  const right = isVertical ? "14.8%" : "5.2%";

  if (pos === "custom" && subtitles.x != null && subtitles.y != null) {
    const xPct = (subtitles.x * 100).toFixed(2);
    const yPct = (subtitles.y * 100).toFixed(2);
    return `left:${xPct}%;top:${yPct}%;transform:translate(-50%,-50%);max-width:86%;`;
  }

  if (pos === "top_safe") {
    return `left:${left};right:${right};top:${isVertical ? "14%" : "7%"};`;
  }

  if (pos === "center") {
    return `left:${left};right:${right};top:50%;transform:translateY(-50%);`;
  }

  if (pos === "lower_third") {
    return `left:${left};right:${right};bottom:${isVertical ? "28%" : "18%"};`;
  }

  // bottom_safe (por defecto)
  const bottom =
    subtitles.style_preset === "reels_bold"
      ? isVertical
        ? "24%"
        : "8%"
      : isVertical
        ? "23%"
        : "6%";
  return `left:${left};right:${right};bottom:${bottom};`;
}

/**
 * Convierte coordenadas de puntero (clientX, clientY) sobre el rectángulo del escenario
 * a coordenadas relativas normalizadas [0.05, 0.95].
 */
export function computeDraggedSubtitleCoords(
  clientX: number,
  clientY: number,
  stageRect: RectLike
): { x: number; y: number } {
  if (stageRect.width <= 0 || stageRect.height <= 0) {
    return { x: 0.5, y: 0.5 };
  }
  const rawX = (clientX - stageRect.left) / stageRect.width;
  const rawY = (clientY - stageRect.top) / stageRect.height;
  return {
    x: clampCoord(rawX, 0.05, 0.95),
    y: clampCoord(rawY, 0.05, 0.95),
  };
}
