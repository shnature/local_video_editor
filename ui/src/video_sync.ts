export interface VideoElementLike {
  src: string;
  preload: string;
  currentTime: number;
  volume: number;
  muted: boolean;
  paused: boolean;
  readyState: number;
  dataset: Record<string, string | undefined>;
  style: {
    display: string;
    objectFit: string;
  };
  play(): Promise<void> | void;
  pause(): void;
}

export interface VideoSyncParams {
  mediaId: string;
  url: string;
  localTime: number;
  isPlaying: boolean;
  muted: boolean;
  volume: number;
  objectFit: "cover" | "contain";
  driftThreshold?: number;
}

export interface VideoSyncResult {
  sourceChanged: boolean;
  seeked: boolean;
  deferredSeek: boolean;
}

export function syncVideoElement(
  videoEl: VideoElementLike,
  params: VideoSyncParams
): VideoSyncResult {
  const driftThreshold = params.driftThreshold ?? 0.25;
  const targetTime = Math.max(0, params.localTime);
  let sourceChanged = false;
  let seeked = false;
  let deferredSeek = false;

  if (videoEl.dataset.mediaId !== params.mediaId || !videoEl.src) {
    videoEl.preload = "auto";
    videoEl.src = params.url;
    videoEl.dataset.mediaId = params.mediaId;
    videoEl.dataset.pendingSeek = String(targetTime);
    sourceChanged = true;
  }

  videoEl.style.display = "block";
  videoEl.style.objectFit = params.objectFit;
  videoEl.muted = params.muted;
  videoEl.volume = Math.min(1, Math.max(0, params.volume));

  if (videoEl.readyState >= 1) {
    const needsSeek =
      sourceChanged ||
      !params.isPlaying ||
      Math.abs(videoEl.currentTime - targetTime) > driftThreshold;
    if (needsSeek) {
      try {
        videoEl.currentTime = targetTime;
        seeked = true;
      } catch {
        // ignore seek errors on transitional states
      }
    }
    delete videoEl.dataset.pendingSeek;
  } else {
    videoEl.dataset.pendingSeek = String(targetTime);
    deferredSeek = true;
  }

  if (params.isPlaying && videoEl.paused) {
    try {
      const res = videoEl.play();
      if (res && typeof (res as Promise<void>).catch === "function") {
        void (res as Promise<void>).catch(() => {});
      }
    } catch {
      // ignore autoplay rejections
    }
  } else if (!params.isPlaying && !videoEl.paused) {
    videoEl.pause();
  }

  return { sourceChanged, seeked, deferredSeek };
}

export function applyPendingVideoSeek(videoEl: VideoElementLike): boolean {
  const raw = videoEl.dataset.pendingSeek;
  if (raw === undefined || raw === "") return false;
  const target = Number(raw);
  delete videoEl.dataset.pendingSeek;
  if (!Number.isFinite(target) || target < 0) return false;
  try {
    videoEl.currentTime = target;
    return true;
  } catch {
    return false;
  }
}

export function formatVideoError(code?: number | null): string {
  switch (code) {
    case 2:
      return "Error de red al cargar el video en la vista previa. Comprueba el servidor local de medios.";
    case 3:
      return "El navegador no pudo decodificar este video (posible códec incompatible). El audio, los subtítulos y el render con FFmpeg siguen funcionando.";
    case 4:
      return "Formato o códec de video no soportado por el visor web (p. ej. HEVC/H.265). El audio, los subtítulos y el render con FFmpeg siguen funcionando.";
    default:
      return "No se pudo mostrar el video en la vista previa. El audio, los subtítulos y el render con FFmpeg siguen funcionando.";
  }
}
