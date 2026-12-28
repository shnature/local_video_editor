import type { MediaAsset } from "./types";

export type ImportTarget = "video" | "audio" | "music" | "image" | "image_video" | "subtitle" | "library";

const VIDEO_EXTS = [".mp4", ".mov", ".mkv", ".webm"];
const AUDIO_EXTS = [".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"];
const IMAGE_EXTS = [".png", ".jpg", ".jpeg", ".webp"];
const SRT_EXTS = [".srt"];

export function getAcceptFilter(target: ImportTarget): string {
  switch (target) {
    case "video":
      return [...VIDEO_EXTS, ...IMAGE_EXTS].join(",");
    case "audio":
    case "music":
      return AUDIO_EXTS.join(",");
    case "image":
    case "image_video":
      return IMAGE_EXTS.join(",");
    case "subtitle":
      return SRT_EXTS.join(",");
    default:
      return [...VIDEO_EXTS, ...AUDIO_EXTS, ...IMAGE_EXTS].join(",");
  }
}

export function getPickerKind(target: ImportTarget): string {
  if (target === "image_video") return "image";
  if (target === "library") return "any";
  return target;
}

export function getBackendTarget(target: ImportTarget): string {
  if (target === "image_video") return "video";
  return target;
}

export function getAllowedTargetsForMediaType(
  type: MediaAsset["type"]
): Array<{ target: "video" | "audio" | "music" | "image"; label: string }> {
  if (type === "video") {
    return [{ target: "video", label: "+ Video" }];
  }
  if (type === "image") {
    return [
      { target: "image", label: "+ Imagen" },
      { target: "video", label: "+ Clip Video" },
    ];
  }
  return [
    { target: "audio", label: "+ Audio" },
    { target: "music", label: "+ Música" },
  ];
}

export function validateExtensionForTarget(filename: string, target: ImportTarget): string | null {
  const lower = filename.trim().toLowerCase();
  const dot = lower.lastIndexOf(".");
  const ext = dot >= 0 ? lower.slice(dot) : "";
  if (!ext) {
    return "El archivo seleccionado no tiene extensión reconocida.";
  }

  if (target === "subtitle") {
    return SRT_EXTS.includes(ext) ? null : "Solo se admiten archivos de subtítulos .srt.";
  }
  if (target === "audio" || target === "music") {
    return AUDIO_EXTS.includes(ext)
      ? null
      : "Solo se admiten archivos de audio (.mp3, .wav, .m4a, .aac, .ogg, .flac).";
  }
  if (target === "image" || target === "image_video") {
    return IMAGE_EXTS.includes(ext)
      ? null
      : "Solo se admiten imágenes (.png, .jpg, .jpeg, .webp).";
  }
  if (target === "video") {
    return [...VIDEO_EXTS, ...IMAGE_EXTS].includes(ext)
      ? null
      : "Solo se admiten videos (.mp4, .mov, .mkv, .webm) o imágenes (.png, .jpg, .webp).";
  }
  return [...VIDEO_EXTS, ...AUDIO_EXTS, ...IMAGE_EXTS].includes(ext)
    ? null
    : `Extensión no soportada (${ext}).`;
}

export function defaultImportOptions(target: ImportTarget): {
  volume: number;
  loop: boolean;
  duration: number;
  append: boolean;
} {
  if (target === "music") {
    return { volume: 0.2, loop: true, duration: 3.0, append: false };
  }
  if (target === "audio") {
    return { volume: 1.0, loop: false, duration: 3.0, append: false };
  }
  return { volume: 1.0, loop: false, duration: 3.0, append: false };
}
