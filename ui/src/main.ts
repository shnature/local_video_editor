import "./styles.css";
import { AudioTrackPool } from "./audio_sync";
import { EditorBridge } from "./bridge";
import {
  defaultImportOptions,
  getAcceptFilter,
  getAllowedTargetsForMediaType,
  getBackendTarget,
  getPickerKind,
  validateExtensionForTarget,
  type ImportTarget,
} from "./media_import";
import { buildDefaultProjectPath, validateProjectPathInput } from "./project_startup";
import { computeStageComposition, type StageLayerState } from "./stage_compose";
import {
  computeDraggedSubtitleCoords,
  computeSubtitleCssPosition,
  defaultCustomCoords,
} from "./subtitle_position";
import { computeDragResult, type DragMode, type DragResult, type DragTarget } from "./timeline_drag";
import { applyPendingVideoSeek, formatVideoError, syncVideoElement } from "./video_sync";
import type {
  ClipSummary,
  EditorStatePayload,
  ImageOverlay,
  RenderJob,
  Selection,
  TextOverlay,
} from "./types";

const root = document.getElementById("app")!;
const audioPool = new AudioTrackPool();

let state: EditorStatePayload | null = null;
let selection: Selection = { kind: "none" };
let playhead = 0;
let isPlaying = false;
let showSafeZones = true;
let inspectorOpen = false;
let inspectorTab: "props" | "media" | "subtitles" = "props";
let mediaErrorMsg: string | null = null;
let pxPerSecond = 90;
let rafId: number | null = null;
let lastFrameTs = 0;
let renderModalOpen = false;
let exportSrtAlso = false;
let activeJob: RenderJob | null = null;
let importModalOpen = false;
let importTarget: ImportTarget = "video";
let importFilePath = "";
let importVolume = 1.0;
let importLoop = false;
let importDuration = 3.0;
let importStartAt = 0.0;
let importAppendSrt = false;
let importBusy = false;
let projectModalOpen = false;
let launcherName = "mi_video";
let launcherPreset: "youtube_1080p" | "instagram_reels" = "youtube_1080p";
let launcherFps = 30;
let launcherCreatePath = "";
let launcherPathCustomized = false;
let launcherOpenPath = "";
let launcherBusy = false;

function resetEditorPlaybackAndSelection(): void {
  if (isPlaying) {
    isPlaying = false;
    lastFrameTs = 0;
    if (rafId) cancelAnimationFrame(rafId);
  }
  audioPool.clear();
  playhead = 0;
  selection = { kind: "none" };
  inspectorTab = "props";
  activeJob = null;
}

function syncDefaultLauncherPath(): void {
  if (!launcherPathCustomized) {
    launcherCreatePath = buildDefaultProjectPath(state?.default_projects_dir, launcherName);
  }
}

function openProjectModal(): void {
  launcherPathCustomized = false;
  launcherName = "mi_video";
  launcherPreset = state?.project?.settings.preset ?? "youtube_1080p";
  launcherFps = state?.project?.settings.fps ?? 30;
  launcherCreatePath = buildDefaultProjectPath(state?.default_projects_dir, launcherName);
  launcherOpenPath = state?.project_path || "";
  launcherBusy = false;
  projectModalOpen = true;
  render();
}

function renderProjectLauncherBody(mode: "startup" | "modal"): string {
  syncDefaultLauncherPath();
  return `
    <div class="startup-section">
      <h3>Crear nuevo proyecto</h3>
      <div class="field">
        <label>Nombre del proyecto</label>
        <input id="inp-proj-name" type="text" value="${escapeHtml(launcherName)}" placeholder="mi_video" ${launcherBusy ? "disabled" : ""} />
      </div>
      <div class="field-row">
        <div class="field">
          <label>Formato</label>
          <select id="inp-proj-preset" ${launcherBusy ? "disabled" : ""}>
            <option value="youtube_1080p" ${launcherPreset === "youtube_1080p" ? "selected" : ""}>YouTube 16:9 (1080p)</option>
            <option value="instagram_reels" ${launcherPreset === "instagram_reels" ? "selected" : ""}>Instagram Reels 9:16</option>
          </select>
        </div>
        <div class="field">
          <label>FPS</label>
          <select id="inp-proj-fps" ${launcherBusy ? "disabled" : ""}>
            <option value="30" ${launcherFps === 30 ? "selected" : ""}>30 fps</option>
            <option value="60" ${launcherFps === 60 ? "selected" : ""}>60 fps</option>
          </select>
        </div>
      </div>
      <div class="field">
        <label>Archivo de proyecto (.json)</label>
        <div style="display:flex;gap:6px;">
          <input id="inp-proj-create-path" type="text" value="${escapeHtml(launcherCreatePath)}" style="flex:1;" ${launcherBusy ? "disabled" : ""} />
          <button id="btn-pick-proj-save" ${launcherBusy ? "disabled" : ""}>📁 Ubicación…</button>
        </div>
      </div>
      <div class="inspector-actions" style="justify-content:flex-end;">
        <button id="btn-create-project" class="primary" ${launcherBusy ? "disabled" : ""}>
          ${launcherBusy ? "Creando…" : "Crear proyecto"}
        </button>
      </div>
    </div>

    <div class="startup-section">
      <h3>Abrir proyecto existente</h3>
      <div class="field">
        <label>Ruta de project.json</label>
        <div style="display:flex;gap:6px;">
          <input id="inp-proj-open-path" type="text" value="${escapeHtml(launcherOpenPath)}" placeholder="Ruta local a project.json" style="flex:1;" ${launcherBusy ? "disabled" : ""} />
          <button id="btn-pick-proj-open" ${launcherBusy ? "disabled" : ""}>📁 Examinar…</button>
        </div>
      </div>
      <div class="inspector-actions" style="justify-content:flex-end;">
        ${mode === "modal" ? `<button id="btn-close-project-modal" ${launcherBusy ? "disabled" : ""}>Cerrar</button>` : ""}
        <button id="btn-open-project" ${launcherBusy ? "disabled" : ""}>
          ${launcherBusy ? "Abriendo…" : "Abrir proyecto"}
        </button>
      </div>
    </div>
  `;
}

function bindProjectLauncherEvents(): void {
  document.getElementById("inp-proj-name")?.addEventListener("input", (ev) => {
    launcherName = (ev.target as HTMLInputElement).value;
    if (!launcherPathCustomized) {
      launcherCreatePath = buildDefaultProjectPath(state?.default_projects_dir, launcherName);
      const pathInp = document.getElementById("inp-proj-create-path") as HTMLInputElement | null;
      if (pathInp) pathInp.value = launcherCreatePath;
    }
  });
  document.getElementById("inp-proj-preset")?.addEventListener("change", (ev) => {
    launcherPreset = (ev.target as HTMLSelectElement).value as "youtube_1080p" | "instagram_reels";
  });
  document.getElementById("inp-proj-fps")?.addEventListener("change", (ev) => {
    launcherFps = Number((ev.target as HTMLSelectElement).value) || 30;
  });
  document.getElementById("inp-proj-create-path")?.addEventListener("input", (ev) => {
    launcherCreatePath = (ev.target as HTMLInputElement).value;
    launcherPathCustomized = true;
  });
  document.getElementById("inp-proj-open-path")?.addEventListener("input", (ev) => {
    launcherOpenPath = (ev.target as HTMLInputElement).value;
  });

  document.getElementById("btn-pick-proj-save")?.addEventListener("click", async () => {
    try {
      const res = await bridge.pickLocalFile("project_save");
      if (!res.cancelled && res.path) {
        launcherCreatePath = res.path;
        launcherPathCustomized = true;
        render();
      }
    } catch {
      // toast already shown
    }
  });

  document.getElementById("btn-pick-proj-open")?.addEventListener("click", async () => {
    try {
      const res = await bridge.pickLocalFile("project");
      if (!res.cancelled && res.path) {
        launcherOpenPath = res.path;
        render();
      }
    } catch {
      // toast already shown
    }
  });

  document.getElementById("btn-create-project")?.addEventListener("click", async () => {
    const err = validateProjectPathInput(launcherCreatePath);
    if (err) {
      showToast(err, true);
      return;
    }
    launcherBusy = true;
    render();
    try {
      resetEditorPlaybackAndSelection();
      await bridge.createProject({
        project_path: launcherCreatePath.trim(),
        preset: launcherPreset,
        name: launcherName.trim() || undefined,
        fps: launcherFps,
      });
      projectModalOpen = false;
      launcherBusy = false;
      showToast("Proyecto creado correctamente.");
    } catch {
      launcherBusy = false;
      render();
    }
  });

  document.getElementById("btn-open-project")?.addEventListener("click", async () => {
    const err = validateProjectPathInput(launcherOpenPath);
    if (err) {
      showToast(err, true);
      return;
    }
    launcherBusy = true;
    render();
    try {
      resetEditorPlaybackAndSelection();
      await bridge.openProject(launcherOpenPath.trim());
      projectModalOpen = false;
      launcherBusy = false;
      showToast("Proyecto abierto correctamente.");
    } catch {
      launcherBusy = false;
      render();
    }
  });

  document.getElementById("btn-close-project-modal")?.addEventListener("click", () => {
    projectModalOpen = false;
    render();
  });
}

function openImportModal(target: ImportTarget): void {
  const defaults = defaultImportOptions(target);
  importTarget = target;
  importFilePath = "";
  importVolume = defaults.volume;
  importLoop = defaults.loop;
  importDuration = defaults.duration;
  importStartAt = Number(playhead.toFixed(2));
  importAppendSrt = defaults.append;
  importBusy = false;
  importModalOpen = true;
  render();
}
let toastTimer: number | null = null;
let toastMsg: { text: string; isError: boolean } | null = null;

function updateMediaErrorBanner(msg: string | null): void {
  mediaErrorMsg = msg;
  const banner = document.getElementById("media-error-banner");
  if (!banner) return;
  if (msg) {
    banner.textContent = msg;
    banner.style.display = "block";
  } else {
    banner.textContent = "";
    banner.style.display = "none";
  }
}

function updatePlayButtonUi(): void {
  const btn = document.getElementById("btn-play");
  if (btn) btn.textContent = isPlaying ? "⏸ Pausa" : "▶ Reproducir";
}

function showToast(text: string, isError = false): void {
  toastMsg = { text, isError };
  render();
  if (toastTimer) window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => {
    toastMsg = null;
    render();
  }, 4000);
}

const bridge = new EditorBridge(
  (nextState) => {
    state = nextState;
    const total = state.summary?.total_duration ?? 0;
    if (playhead > total) playhead = total;
    render();
  },
  (msg, isError) => showToast(msg, Boolean(isError))
);

function fmtTime(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = (sec % 60).toFixed(2).padStart(5, "0");
  return `${String(m).padStart(2, "0")}:${s}`;
}

function getActiveClip(time: number): ClipSummary | null {
  const clips = state?.summary?.clips ?? [];
  for (let i = clips.length - 1; i >= 0; i--) {
    const c = clips[i];
    if (time >= c.timeline_start && time <= c.timeline_end + 0.001) {
      return c;
    }
  }
  return clips[0] ?? null;
}

function syncStageLayer(slot: 0 | 1, layerState: StageLayerState | null): void {
  const layerEl = document.getElementById(`stage-layer-${slot}`) as HTMLDivElement | null;
  const videoEl = document.getElementById(`stage-video-${slot}`) as HTMLVideoElement | null;
  const imgEl = document.getElementById(`stage-image-${slot}`) as HTMLImageElement | null;
  const blurVid = document.getElementById(`stage-blur-video-${slot}`) as HTMLVideoElement | null;
  const blurImg = document.getElementById(`stage-blur-image-${slot}`) as HTMLImageElement | null;
  if (!layerEl) return;

  if (!layerState || !state?.project) {
    layerEl.style.display = "none";
    layerEl.style.opacity = "1";
    layerEl.style.transform = "";
    layerEl.style.clipPath = "";
    layerEl.style.zIndex = "1";
    if (videoEl && !videoEl.paused) videoEl.pause();
    if (blurVid && !blurVid.paused) blurVid.pause();
    return;
  }

  const active = layerState.clip;
  const asset = state.project.media[active.media_id];
  if (!asset) {
    layerEl.style.display = "none";
    if (videoEl && !videoEl.paused) videoEl.pause();
    if (blurVid && !blurVid.paused) blurVid.pause();
    return;
  }

  layerEl.style.display = "block";
  layerEl.style.opacity = String(layerState.opacity);
  layerEl.style.transform = layerState.transform;
  layerEl.style.clipPath = layerState.clipPath;
  layerEl.style.zIndex = String(layerState.zIndex);

  const url = bridge.mediaUrl(active.media_id);
  const localTime = layerState.localTime;
  const objectFit = active.fit_mode === "cover" ? "cover" : "contain";

  if (asset.type === "video" && videoEl) {
    const syncRes = syncVideoElement(videoEl, {
      mediaId: active.media_id,
      url,
      localTime,
      isPlaying,
      muted: layerState.muted,
      volume: layerState.effectiveVolume,
      objectFit,
    });
    if (syncRes.sourceChanged) {
      updateMediaErrorBanner(null);
    }
    if (imgEl) imgEl.style.display = "none";

    if (blurVid) {
      if (active.fit_mode === "blur_bg") {
        syncVideoElement(blurVid, {
          mediaId: active.media_id,
          url,
          localTime,
          isPlaying,
          muted: true,
          volume: 0,
          objectFit: "cover",
          driftThreshold: 0.35,
        });
      } else {
        blurVid.style.display = "none";
        if (!blurVid.paused) blurVid.pause();
      }
    }
    if (blurImg) blurImg.style.display = "none";
  } else if (asset.type === "image" && imgEl) {
    if (imgEl.dataset.mediaId !== active.media_id) {
      imgEl.src = url;
      imgEl.dataset.mediaId = active.media_id;
      updateMediaErrorBanner(null);
    }
    imgEl.style.display = "block";
    imgEl.style.objectFit = objectFit;
    if (videoEl) {
      videoEl.style.display = "none";
      if (!videoEl.paused) videoEl.pause();
    }
    if (blurImg) {
      if (active.fit_mode === "blur_bg") {
        blurImg.src = url;
        blurImg.style.display = "block";
      } else {
        blurImg.style.display = "none";
      }
    }
    if (blurVid) {
      blurVid.style.display = "none";
      if (!blurVid.paused) blurVid.pause();
    }
  }
}

function syncStageMedia(): void {
  if (!state?.project || !state.summary) {
    audioPool.clear();
    syncStageLayer(0, null);
    syncStageLayer(1, null);
    return;
  }

  audioPool.sync(
    state.project.audio_track,
    playhead,
    isPlaying,
    (id) => bridge.mediaUrl(id),
    state.summary.total_duration
  );

  const comp = computeStageComposition(state.summary.clips, playhead);
  syncStageLayer(0, comp.layers[0]);
  syncStageLayer(1, comp.layers[1]);
}

function tickPlayback(ts: number): void {
  if (!isPlaying || !state?.summary) return;
  if (lastFrameTs === 0) lastFrameTs = ts;
  const dt = (ts - lastFrameTs) / 1000;
  lastFrameTs = ts;
  playhead += dt;
  const total = state.summary.total_duration;
  if (playhead >= total) {
    playhead = total;
    isPlaying = false;
    lastFrameTs = 0;
    audioPool.pauseAll();
    updatePlayButtonUi();
    updatePlayheadVisuals();
    return;
  }
  updatePlayheadVisuals();
  rafId = requestAnimationFrame(tickPlayback);
}

function togglePlay(): void {
  if (!state?.summary || state.summary.total_duration <= 0) return;
  if (isPlaying) {
    isPlaying = false;
    lastFrameTs = 0;
    if (rafId) cancelAnimationFrame(rafId);
    audioPool.pauseAll();
    updatePlayButtonUi();
    syncStageMedia();
  } else {
    if (playhead >= state.summary.total_duration) playhead = 0;
    isPlaying = true;
    lastFrameTs = 0;
    updatePlayButtonUi();
    updatePlayheadVisuals();
    rafId = requestAnimationFrame(tickPlayback);
  }
}

function updatePlayheadVisuals(): void {
  const ph = document.getElementById("playhead-line");
  if (ph) ph.style.left = `${84 + playhead * pxPerSecond}px`;
  const readout = document.getElementById("time-readout");
  if (readout && state?.summary) {
    readout.textContent = `${fmtTime(playhead)} / ${fmtTime(state.summary.total_duration)}`;
  }
  syncStageMedia();
  renderOverlaysOnly();
}

function textPositionStyle(ov: TextOverlay, isVertical: boolean): string {
  const leftMargin = isVertical ? "7.5%" : "5.2%";
  const rightMargin = isVertical ? "14.8%" : "5.2%";
  if (ov.position === "custom" && ov.x !== null && ov.y !== null) {
    return `left:${ov.x * 100}%;top:${ov.y * 100}%;transform:translate(-50%,-50%);`;
  }
  if (ov.position === "top_safe") {
    return `left:${leftMargin};right:${rightMargin};top:${isVertical ? "14%" : "7%"};`;
  }
  if (ov.position === "center") {
    return `left:${leftMargin};right:${rightMargin};top:50%;transform:translateY(-50%);`;
  }
  if (ov.position === "lower_third") {
    return `left:${leftMargin};right:${rightMargin};bottom:${isVertical ? "28%" : "18%"};`;
  }
  return `left:${leftMargin};right:${rightMargin};bottom:${isVertical ? "23.5%" : "8%"};`;
}

function imagePositionStyle(ov: ImageOverlay, isVertical: boolean): string {
  const leftM = isVertical ? "7.5%" : "5%";
  const rightM = isVertical ? "14.8%" : "5%";
  const topM = isVertical ? "14%" : "6%";
  const bottomM = isVertical ? "24%" : "8%";
  if (ov.position === "custom" && ov.x !== null && ov.y !== null) {
    return `left:${ov.x * 100}%;top:${ov.y * 100}%;transform:translate(-50%,-50%);`;
  }
  if (ov.position === "top_safe") return `left:50%;top:${topM};transform:translateX(-50%);`;
  if (ov.position === "bottom_safe") return `left:50%;bottom:${bottomM};transform:translateX(-50%);`;
  if (ov.position === "top_left") return `left:${leftM};top:${topM};`;
  if (ov.position === "top_right") return `right:${rightM};top:${topM};`;
  if (ov.position === "bottom_left") return `left:${leftM};bottom:${bottomM};`;
  if (ov.position === "bottom_right") return `right:${rightM};bottom:${bottomM};`;
  return "left:50%;top:50%;transform:translate(-50%,-50%);";
}

function renderOverlaysOnly(): void {
  const layer = document.getElementById("overlay-layer");
  if (!layer || !state?.project) return;
  const proj = state.project;
  const isVertical = proj.settings.height > proj.settings.width;

  const activeImages = (proj.image_track ?? []).filter((img) => playhead >= img.start && playhead <= img.end);
  const activeTexts = proj.text_track.filter((t) => playhead >= t.start && playhead <= t.end);
  const activeSubs = proj.subtitles.burn_in
    ? proj.subtitles.items.filter((s) => playhead >= s.start && playhead <= s.end)
    : [];

  let html = "";
  for (const img of activeImages) {
    const pos = imagePositionStyle(img, isVertical);
    const widthPct = Math.round(img.scale * 1000) / 10;
    const url = bridge.mediaUrl(img.media_id);
    html += `<img class="image-overlay-item" src="${url}" alt="" style="${pos}width:${widthPct}%;opacity:${img.opacity};" />`;
  }
  const textFontSize = isVertical ? "clamp(11px, 5.2cqw, 17px)" : "clamp(12px, 3.2cqw, 19px)";
  const subFontSize = isVertical ? "clamp(11px, 4.6cqw, 16px)" : "clamp(11px, 2.7cqw, 16px)";
  for (const ov of activeTexts) {
    const pos = textPositionStyle(ov, isVertical);
    const bg = ov.style.bg_color ? `background:${ov.style.bg_color};` : "";
    const shadow = ov.style.bg_color ? "" : "text-shadow: 0 2px 6px rgba(0,0,0,0.9);";
    const weight = ov.style.bold ? "700" : "400";
    html += `<div class="text-overlay-item" style="${pos}${bg}${shadow}font-family:'${ov.style.font}',sans-serif;color:${ov.style.color};font-weight:${weight};font-size:${textFontSize};">${escapeHtml(ov.text)}</div>`;
  }

  for (const sub of activeSubs) {
    const cls =
      proj.subtitles.style_preset === "reels_bold" ? "subtitle-reels" : "subtitle-youtube";
    const posCss = computeSubtitleCssPosition(proj.subtitles, isVertical);
    const font = proj.subtitles.font || "Segoe UI";
    html += `<div class="subtitle-overlay" title="Arrastra para mover la posición de los subtítulos" style="${posCss}font-family:'${font}',sans-serif;font-size:${subFontSize};"><span class="${cls}">${escapeHtml(sub.text)}</span></div>`;
  }

  layer.innerHTML = html;

  // Arrastre directo de subtítulos sobre la vista previa del video
  layer.querySelectorAll<HTMLElement>(".subtitle-overlay").forEach((subEl) => {
    subEl.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      ev.stopPropagation();
      const stageEl = document.querySelector<HTMLElement>(".stage");
      if (!stageEl) return;

      const startX = ev.clientX;
      const startY = ev.clientY;
      let moved = false;
      let lastCoords: { x: number; y: number } | null = null;
      let badge: HTMLDivElement | null = null;

      const onMove = (moveEv: PointerEvent) => {
        if (!moved && Math.hypot(moveEv.clientX - startX, moveEv.clientY - startY) < 3) return;
        moved = true;
        subEl.classList.add("dragging");

        const rect = stageEl.getBoundingClientRect();
        lastCoords = computeDraggedSubtitleCoords(moveEv.clientX, moveEv.clientY, rect);
        subEl.style.left = `${(lastCoords.x * 100).toFixed(2)}%`;
        subEl.style.top = `${(lastCoords.y * 100).toFixed(2)}%`;
        subEl.style.right = "";
        subEl.style.bottom = "";
        subEl.style.transform = "translate(-50%, -50%)";
        subEl.style.maxWidth = "86%";

        if (!badge) {
          badge = document.createElement("div");
          badge.className = "drag-badge";
          document.body.appendChild(badge);
        }
        badge.textContent = `Subtítulos X: ${Math.round(lastCoords.x * 100)}% · Y: ${Math.round(lastCoords.y * 100)}%`;
        badge.style.left = `${Math.min(window.innerWidth - 180, moveEv.clientX + 12)}px`;
        badge.style.top = `${Math.max(8, moveEv.clientY - 28)}px`;
      };

      const onUp = () => {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        window.removeEventListener("pointercancel", onUp);
        subEl.classList.remove("dragging");
        badge?.remove();
        if (moved && lastCoords) {
          void bridge.setSubtitleStyle({
            position: "custom",
            x: lastCoords.x,
            y: lastCoords.y,
          });
        }
      };

      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
      window.addEventListener("pointercancel", onUp);
    });
  });
}

function escapeHtml(str: string): string {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderInspector(): string {
  if (!state?.project || !state.summary) return "";
  const proj = state.project;
  const allFonts = (state.fonts?.system ?? ["Segoe UI"]).concat(state.fonts?.custom ?? []);
  const fontOptions = allFonts
    .map((f) => `<option value="${escapeHtml(f)}">${escapeHtml(f)}</option>`)
    .join("");
  const subFontOptions =
    `<option value="" ${!proj.subtitles.font ? "selected" : ""}>Por defecto del preset</option>` +
    allFonts
      .map(
        (f) =>
          `<option value="${escapeHtml(f)}" ${proj.subtitles.font === f ? "selected" : ""}>${escapeHtml(f)}</option>`
      )
      .join("");

  const closeBtn = `<button id="btn-close-inspector" class="narrow-only" title="Cerrar inspector">✕</button>`;
  const mediaCount = Object.keys(proj.media).length;
  const tabsHtml = `
    <div class="inspector-tabs">
      <button id="tab-props" class="inspector-tab ${inspectorTab === "props" ? "active" : ""}">Props</button>
      <button id="tab-media" class="inspector-tab ${inspectorTab === "media" ? "active" : ""}">Medios (${mediaCount})</button>
      <button id="tab-subtitles" class="inspector-tab ${inspectorTab === "subtitles" ? "active" : ""}">Subs (${proj.subtitles.items.length})</button>
      ${closeBtn}
    </div>
  `;

  if (inspectorTab === "media") {
    const entries = Object.entries(proj.media);
    const listHtml =
      entries.length === 0
        ? `<p class="hint-text">No hay medios importados todavía. Pulsa «+ Importar archivo» para añadir videos, audio, música o imágenes.</p>`
        : `<div class="media-list">
            ${entries
              .map(([mediaId, asset]) => {
                const fileName = asset.path.split(/[\\/]/).pop() || asset.path;
                const durTxt = asset.duration != null ? `${asset.duration.toFixed(1)}s` : "Imagen";
                const typeLabel =
                  asset.type === "video" ? "Video" : asset.type === "image" ? "Imagen" : "Audio";
                const thumbHtml =
                  asset.type === "audio"
                    ? `<div class="media-thumb">♪</div>`
                    : `<img class="media-thumb" src="${bridge.thumbnailUrl(mediaId)}" alt="" onerror="this.style.display='none'" />`;
                const actions = getAllowedTargetsForMediaType(asset.type)
                  .map(
                    (act) =>
                      `<button class="mini-btn" data-media-add="${mediaId}" data-media-target="${act.target}">${act.label}</button>`
                  )
                  .join("");
                return `
                  <div class="media-card">
                    <div class="media-card-head">
                      ${thumbHtml}
                      <div class="media-meta">
                        <div class="media-title" title="${escapeHtml(asset.path)}">${escapeHtml(fileName)}</div>
                        <div class="media-sub">${mediaId} · ${typeLabel} · ${durTxt}</div>
                      </div>
                    </div>
                    <div class="inspector-actions">${actions}</div>
                  </div>
                `;
              })
              .join("")}
          </div>`;

    return `
      <aside class="inspector">
        ${tabsHtml}
        <div class="inspector-header"><h3>Biblioteca de medios</h3></div>
        <div class="inspector-actions">
          <button id="btn-media-open-import" class="primary">+ Importar archivo</button>
        </div>
        <p class="hint-text">Inserta cualquier recurso en la posición actual del cabezal (${fmtTime(playhead)}).</p>
        ${listHtml}
      </aside>
    `;
  }

  const isVerticalProj = proj.settings.height > proj.settings.width;
  const subPos = proj.subtitles.position ?? "bottom_safe";
  const fallbackCustom = defaultCustomCoords(subPos, isVerticalProj);
  const subX = proj.subtitles.x ?? fallbackCustom.x;
  const subY = proj.subtitles.y ?? fallbackCustom.y;
  const subPosFieldsHtml = `
    <div class="field">
      <label>Posición de subtítulos</label>
      <select id="inp-sub-pos">
        <option value="bottom_safe" ${subPos === "bottom_safe" ? "selected" : ""}>Inferior segura</option>
        <option value="lower_third" ${subPos === "lower_third" ? "selected" : ""}>Tercio inferior</option>
        <option value="center" ${subPos === "center" ? "selected" : ""}>Centro</option>
        <option value="top_safe" ${subPos === "top_safe" ? "selected" : ""}>Superior segura</option>
        <option value="custom" ${subPos === "custom" ? "selected" : ""}>Personalizada (X/Y o arrastrar)</option>
      </select>
    </div>
    <div id="sub-custom-coords" class="field-row" style="display:${subPos === "custom" ? "grid" : "none"};">
      <div class="field">
        <label>Horizontal X (<span id="lbl-sub-x">${Math.round(subX * 100)}</span>%)</label>
        <input id="inp-sub-x" type="range" min="5" max="95" step="1" value="${Math.round(subX * 100)}" style="padding:0;" />
      </div>
      <div class="field">
        <label>Vertical Y (<span id="lbl-sub-y">${Math.round(subY * 100)}</span>%)</label>
        <input id="inp-sub-y" type="range" min="5" max="95" step="1" value="${Math.round(subY * 100)}" style="padding:0;" />
      </div>
    </div>
  `;

  if (inspectorTab === "subtitles") {
    const orderedSubs = [...proj.subtitles.items].sort((a, b) => a.start - b.start || a.end - b.end);
    const listHtml =
      orderedSubs.length === 0
        ? `<p class="hint-text">No hay subtítulos todavía. Usa «+ Nuevo en cabezal» para añadir el primero.</p>`
        : `<div class="subtitle-list">
            ${orderedSubs
              .map((sub, idx) => {
                const isActive = selection.kind === "subtitle" && selection.id === sub.id;
                return `
                  <div class="subtitle-row ${isActive ? "active-sub" : ""}" data-sub-row="${sub.id}">
                    <div class="subtitle-row-head">
                      <span>#${idx + 1} · ${sub.id}</span>
                      <div class="mini-actions">
                        <button class="mini-btn" data-sub-jump="${sub.start}" title="Ir a este subtítulo">▶</button>
                        <button class="mini-btn primary" data-sub-save="${sub.id}" title="Guardar cambios">Guardar</button>
                        <button class="mini-btn danger" data-sub-del="${sub.id}" title="Eliminar subtítulo">✕</button>
                      </div>
                    </div>
                    <div class="field-row">
                      <div class="field"><label>Inicio (s)</label><input type="number" step="0.05" min="0" data-sub-start="${sub.id}" value="${sub.start}" /></div>
                      <div class="field"><label>Fin (s)</label><input type="number" step="0.05" min="0.1" data-sub-end="${sub.id}" value="${sub.end}" /></div>
                    </div>
                    <textarea rows="2" data-sub-text="${sub.id}">${escapeHtml(sub.text)}</textarea>
                  </div>
                `;
              })
              .join("")}
          </div>`;

    return `
      <aside class="inspector">
        ${tabsHtml}
        <div class="inspector-header"><h3>Estilo global de subtítulos</h3></div>
        <div class="field-row">
          <div class="field">
            <label>Estilo</label>
            <select id="inp-sub-preset">
              <option value="youtube_classic" ${proj.subtitles.style_preset === "youtube_classic" ? "selected" : ""}>Clásico YouTube</option>
              <option value="reels_bold" ${proj.subtitles.style_preset === "reels_bold" ? "selected" : ""}>Estilo Reels</option>
            </select>
          </div>
          <div class="field">
            <label>Quemar en MP4</label>
            <select id="inp-sub-burn">
              <option value="true" ${proj.subtitles.burn_in ? "selected" : ""}>Sí (hardsub)</option>
              <option value="false" ${!proj.subtitles.burn_in ? "selected" : ""}>No</option>
            </select>
          </div>
        </div>
        <div class="field">
          <label>Fuente global</label>
          <select id="inp-sub-font">${subFontOptions}</select>
        </div>
        ${subPosFieldsHtml}
        <p class="hint-text">También puedes arrastrar el subtítulo directamente sobre la vista previa del video.</p>
        <div class="inspector-actions">
          <button id="btn-save-sub-style">Actualizar estilo</button>
          <button id="btn-quick-sub" class="primary">+ Nuevo en cabezal</button>
        </div>
        <hr style="border-color:var(--border-color);width:100%;margin:4px 0;" />
        ${listHtml}
      </aside>
    `;
  }

  if (selection.kind === "clip") {
    const selId = selection.id;
    const clip = proj.video_track.find((c) => c.id === selId);
    if (!clip) return `<aside class="inspector">${tabsHtml}<p>Selecciona un elemento en la línea de tiempo.</p></aside>`;
    const asset = proj.media[clip.media_id];
    const maxDurHint =
      asset?.type === "video" && asset.duration != null
        ? `Duración clip: ${(clip.source_out - clip.source_in).toFixed(2)}s · Archivo: ${asset.duration.toFixed(2)}s`
        : `Duración clip: ${(clip.source_out - clip.source_in).toFixed(2)}s · Imagen (libre)`;
    const idx = proj.video_track.findIndex((c) => c.id === clip.id);
    const isLast = idx === proj.video_track.length - 1;
    const transType = clip.transition_out?.type ?? "";
    const transDur = clip.transition_out?.duration ?? 0.4;

    return `
      <aside class="inspector">
        ${tabsHtml}
        <div class="inspector-header"><h3>Clip ${clip.id} (${clip.media_id})</h3></div>
        <p class="hint-text">${maxDurHint}</p>
        <div class="field-row">
          <div class="field"><label>Inicio origen (s)</label><input id="inp-in" type="number" step="0.05" min="0" value="${clip.source_in}" /></div>
          <div class="field"><label>Fin origen (s)</label><input id="inp-out" type="number" step="0.05" min="0.1" value="${clip.source_out}" /></div>
        </div>
        <div class="field">
          <label>Modo de encuadre</label>
          <select id="inp-fit">
            <option value="cover" ${clip.fit_mode === "cover" ? "selected" : ""}>Cover (recorte centrado)</option>
            <option value="fit" ${clip.fit_mode === "fit" ? "selected" : ""}>Fit (barras)</option>
            <option value="blur_bg" ${clip.fit_mode === "blur_bg" ? "selected" : ""}>Blur BG (fondo desenfocado)</option>
          </select>
        </div>
        <div class="field-row">
          <div class="field"><label>Volumen (${Math.round(clip.volume * 100)}%)</label><input id="inp-vol" type="number" step="0.05" min="0" max="2" value="${clip.volume}" /></div>
          <div class="field"><label>Silenciado</label><select id="inp-muted"><option value="false" ${!clip.muted ? "selected" : ""}>No</option><option value="true" ${clip.muted ? "selected" : ""}>Sí</option></select></div>
        </div>
        <div class="field-row">
          <div class="field"><label>Fade in (s)</label><input id="inp-fi" type="number" step="0.1" min="0" value="${clip.fade_in}" /></div>
          <div class="field"><label>Fade out (s)</label><input id="inp-fo" type="number" step="0.1" min="0" value="${clip.fade_out}" /></div>
        </div>
        <div class="inspector-actions">
          <button id="btn-save-clip" class="primary">Aplicar</button>
          <button id="btn-move-left" ${idx === 0 ? "disabled" : ""}>◀ Mover</button>
          <button id="btn-move-right" ${isLast ? "disabled" : ""}>Mover ▶</button>
          <button id="btn-del-clip" class="danger">Eliminar</button>
        </div>
        ${
          !isLast
            ? `
          <hr style="border-color:var(--border-color);width:100%;margin:4px 0;" />
          <h3>Transición saliente</h3>
          <div class="field-row">
            <div class="field">
              <label>Tipo</label>
              <select id="inp-tr-type">
                <option value="">Ninguna</option>
                <option value="crossfade" ${transType === "crossfade" ? "selected" : ""}>Crossfade</option>
                <option value="fade_black" ${transType === "fade_black" ? "selected" : ""}>Fade a negro</option>
                <option value="slide_left" ${transType === "slide_left" ? "selected" : ""}>Slide izq.</option>
                <option value="slide_right" ${transType === "slide_right" ? "selected" : ""}>Slide der.</option>
                <option value="wipe_left" ${transType === "wipe_left" ? "selected" : ""}>Wipe izq.</option>
                <option value="wipe_right" ${transType === "wipe_right" ? "selected" : ""}>Wipe der.</option>
              </select>
            </div>
            <div class="field"><label>Duración (s)</label><input id="inp-tr-dur" type="number" step="0.1" min="0.1" max="2" value="${transDur}" /></div>
          </div>
          <button id="btn-save-trans">Guardar transición</button>
        `
            : ""
        }
      </aside>
    `;
  }

  if (selection.kind === "audio") {
    const selId = selection.id;
    const ac = proj.audio_track.find((a) => a.id === selId);
    if (!ac) return `<aside class="inspector">${tabsHtml}<p>Selecciona un elemento.</p></aside>`;
    const trackVal = ac.track ?? "audio";
    const loopVal = Boolean(ac.loop);
    const asset = proj.media[ac.media_id];
    const audioDurHint =
      asset?.duration != null
        ? `Duración clip: ${(ac.source_out - ac.source_in).toFixed(2)}s · Archivo: ${asset.duration.toFixed(2)}s`
        : `Duración clip: ${(ac.source_out - ac.source_in).toFixed(2)}s`;
    return `
      <aside class="inspector">
        ${tabsHtml}
        <div class="inspector-header"><h3>${trackVal === "music" ? "Música" : "Audio"} ${ac.id} (${ac.media_id})</h3></div>
        <p class="hint-text">${audioDurHint}</p>
        <div class="field-row">
          <div class="field">
            <label>Carril</label>
            <select id="inp-a-track">
              <option value="audio" ${trackVal === "audio" ? "selected" : ""}>Audio (voz/efectos)</option>
              <option value="music" ${trackVal === "music" ? "selected" : ""}>Música</option>
            </select>
          </div>
          <div class="field">
            <label>Repetir en bucle</label>
            <select id="inp-a-loop">
              <option value="false" ${!loopVal ? "selected" : ""}>No</option>
              <option value="true" ${loopVal ? "selected" : ""}>Sí (loop)</option>
            </select>
          </div>
        </div>
        <div class="field-row">
          <div class="field"><label>Inicio origen (s)</label><input id="inp-a-in" type="number" step="0.05" min="0" value="${ac.source_in}" /></div>
          <div class="field"><label>Fin origen (s)</label><input id="inp-a-out" type="number" step="0.05" min="0.1" value="${ac.source_out}" /></div>
        </div>
        <div class="field-row">
          <div class="field"><label>Inicio timeline (s)</label><input id="inp-a-start" type="number" step="0.05" min="0" value="${ac.start_at}" /></div>
          <div class="field"><label>Volumen</label><input id="inp-a-vol" type="number" step="0.05" min="0" max="2" value="${ac.volume}" /></div>
        </div>
        <div class="field">
          <label>Silenciado</label>
          <select id="inp-a-muted">
            <option value="false" ${!ac.muted ? "selected" : ""}>No</option>
            <option value="true" ${ac.muted ? "selected" : ""}>Sí</option>
          </select>
        </div>
        <div class="field-row">
          <div class="field"><label>Fade in (s)</label><input id="inp-a-fi" type="number" step="0.1" min="0" value="${ac.fade_in}" /></div>
          <div class="field"><label>Fade out (s)</label><input id="inp-a-fo" type="number" step="0.1" min="0" value="${ac.fade_out}" /></div>
        </div>
        <div class="inspector-actions">
          <button id="btn-save-audio" class="primary">Aplicar</button>
          <button id="btn-del-audio" class="danger">Eliminar</button>
        </div>
      </aside>
    `;
  }

  if (selection.kind === "image") {
    const selId = selection.id;
    const img = (proj.image_track ?? []).find((i) => i.id === selId);
    if (!img) return `<aside class="inspector">${tabsHtml}<p>Selecciona un elemento.</p></aside>`;
    return `
      <aside class="inspector">
        ${tabsHtml}
        <div class="inspector-header"><h3>Imagen ${img.id} (${img.media_id})</h3></div>
        <div class="field-row">
          <div class="field"><label>Inicio (s)</label><input id="inp-i-start" type="number" step="0.1" min="0" value="${img.start}" /></div>
          <div class="field"><label>Fin (s)</label><input id="inp-i-end" type="number" step="0.1" min="0.1" value="${img.end}" /></div>
        </div>
        <div class="field">
          <label>Posición (zona segura)</label>
          <select id="inp-i-pos">
            <option value="center" ${img.position === "center" ? "selected" : ""}>Centro</option>
            <option value="top_safe" ${img.position === "top_safe" ? "selected" : ""}>Superior segura</option>
            <option value="bottom_safe" ${img.position === "bottom_safe" ? "selected" : ""}>Inferior segura</option>
            <option value="top_left" ${img.position === "top_left" ? "selected" : ""}>Superior izq.</option>
            <option value="top_right" ${img.position === "top_right" ? "selected" : ""}>Superior der.</option>
            <option value="bottom_left" ${img.position === "bottom_left" ? "selected" : ""}>Inferior izq.</option>
            <option value="bottom_right" ${img.position === "bottom_right" ? "selected" : ""}>Inferior der.</option>
          </select>
        </div>
        <div class="field-row">
          <div class="field"><label>Escala (${Math.round(img.scale * 100)}%)</label><input id="inp-i-scale" type="number" step="0.05" min="0.06" max="1" value="${img.scale}" /></div>
          <div class="field"><label>Opacidad</label><input id="inp-i-opacity" type="number" step="0.05" min="0" max="1" value="${img.opacity}" /></div>
        </div>
        <div class="inspector-actions">
          <button id="btn-save-image" class="primary">Aplicar</button>
          <button id="btn-del-image" class="danger">Eliminar</button>
        </div>
      </aside>
    `;
  }

  if (selection.kind === "text") {
    const selId = selection.id;
    const ov = proj.text_track.find((t) => t.id === selId);
    if (!ov) return `<aside class="inspector">${tabsHtml}<p>Selecciona un elemento.</p></aside>`;
    return `
      <aside class="inspector">
        ${tabsHtml}
        <div class="inspector-header"><h3>Texto ${ov.id}</h3></div>
        <div class="field"><label>Contenido</label><textarea id="inp-t-text" rows="2">${escapeHtml(ov.text)}</textarea></div>
        <div class="field-row">
          <div class="field"><label>Inicio (s)</label><input id="inp-t-start" type="number" step="0.1" min="0" value="${ov.start}" /></div>
          <div class="field"><label>Fin (s)</label><input id="inp-t-end" type="number" step="0.1" min="0.1" value="${ov.end}" /></div>
        </div>
        <div class="field">
          <label>Posición (zona segura)</label>
          <select id="inp-t-pos">
            <option value="top_safe" ${ov.position === "top_safe" ? "selected" : ""}>Superior segura</option>
            <option value="center" ${ov.position === "center" ? "selected" : ""}>Centro</option>
            <option value="lower_third" ${ov.position === "lower_third" ? "selected" : ""}>Tercio inferior</option>
            <option value="bottom_safe" ${ov.position === "bottom_safe" ? "selected" : ""}>Inferior segura</option>
          </select>
        </div>
        <div class="field-row">
          <div class="field"><label>Fuente</label><select id="inp-t-font">${fontOptions}</select></div>
          <div class="field"><label>Color</label><input id="inp-t-color" type="color" value="${ov.style.color.slice(0, 7)}" /></div>
        </div>
        <div class="inspector-actions">
          <button id="btn-save-text" class="primary">Aplicar</button>
          <button id="btn-del-text" class="danger">Eliminar</button>
        </div>
      </aside>
    `;
  }

  if (selection.kind === "subtitle") {
    const selId = selection.id;
    const sub = proj.subtitles.items.find((s) => s.id === selId);
    if (!sub) return `<aside class="inspector">${tabsHtml}<p>Selecciona un elemento.</p></aside>`;
    return `
      <aside class="inspector">
        ${tabsHtml}
        <div class="inspector-header"><h3>Subtítulo ${sub.id}</h3></div>
        <div class="field"><label>Texto</label><textarea id="inp-s-text" rows="2">${escapeHtml(sub.text)}</textarea></div>
        <div class="field-row">
          <div class="field"><label>Inicio (s)</label><input id="inp-s-start" type="number" step="0.05" min="0" value="${sub.start}" /></div>
          <div class="field"><label>Fin (s)</label><input id="inp-s-end" type="number" step="0.05" min="0.1" value="${sub.end}" /></div>
        </div>
        <div class="inspector-actions">
          <button id="btn-save-sub" class="primary">Aplicar</button>
          <button id="btn-del-sub" class="danger">Eliminar</button>
        </div>
      </aside>
    `;
  }

  // Sin selección: propiedades globales de subtítulos y acciones rápidas
  return `
    <aside class="inspector">
      ${tabsHtml}
      <div class="inspector-header"><h3>Propiedades del proyecto</h3></div>
      <div class="field">
        <label>Estilo global de subtítulos</label>
        <select id="inp-sub-preset">
          <option value="youtube_classic" ${proj.subtitles.style_preset === "youtube_classic" ? "selected" : ""}>Clásico YouTube</option>
          <option value="reels_bold" ${proj.subtitles.style_preset === "reels_bold" ? "selected" : ""}>Estilo Reels (negrita)</option>
        </select>
      </div>
      <div class="field">
        <label>Fuente global de subtítulos</label>
        <select id="inp-sub-font">${subFontOptions}</select>
      </div>
      <div class="field">
        <label>Quemar subtítulos en MP4</label>
        <select id="inp-sub-burn">
          <option value="true" ${proj.subtitles.burn_in ? "selected" : ""}>Sí (hardsub)</option>
          <option value="false" ${!proj.subtitles.burn_in ? "selected" : ""}>No</option>
        </select>
      </div>
      ${subPosFieldsHtml}
      <button id="btn-save-sub-style">Actualizar estilo</button>
      <hr style="border-color:var(--border-color);width:100%;margin:4px 0;" />
      <h3>Acciones rápidas</h3>
      <div class="inspector-actions">
        <button id="btn-quick-text">+ Añadir texto</button>
        <button id="btn-quick-sub">+ Añadir subtítulo</button>
      </div>
      <p class="hint-text">
        Arrastra los bordes de cualquier bloque en la línea de tiempo para alargar o acortar, o haz clic para editarlo.
      </p>
    </aside>
  `;
}

function render(): void {
  if (!state) {
    root.innerHTML = `<div class="empty-state"><h2>Cargando editor videdit…</h2></div>`;
    return;
  }

  if (!state.has_project || !state.project || !state.summary) {
    audioPool.clear();
    root.innerHTML = `
      <div class="startup-screen">
        <div class="startup-card">
          <div class="startup-header">
            <h2><span class="brand-dot"></span>videdit — Editor de Video Local</h2>
            <p>Crea un proyecto nuevo en un clic o abre un <code>project.json</code> existente para comenzar a editar.</p>
          </div>
          ${renderProjectLauncherBody("startup")}
        </div>
      </div>
      ${toastMsg ? `<div class="toast ${toastMsg.isError ? "error" : ""}">${escapeHtml(toastMsg.text)}</div>` : ""}
    `;
    bindProjectLauncherEvents();
    return;
  }

  const proj = state.project;
  const summary = state.summary;
  const isVertical = proj.settings.height > proj.settings.width;
  const totalDur = Math.max(summary.total_duration, 1);
  const trackWidth = Math.max(600, Math.ceil(totalDur * pxPerSecond) + 120);

  // Regla temporal
  const stepSec = pxPerSecond >= 80 ? 1 : 2;
  let rulerHtml = "";
  for (let s = 0; s <= Math.ceil(totalDur) + 1; s += stepSec) {
    rulerHtml += `<div class="ruler-tick" style="left:${s * pxPerSecond}px">${s}s</div>`;
  }

  // Carril Video
  const videoItems = summary.clips
    .map((c) => {
      const left = c.timeline_start * pxPerSecond;
      const width = Math.max(28, c.duration * pxPerSecond);
      const sel = selection.kind === "clip" && selection.id === c.id ? "selected" : "";
      const thumb = bridge.thumbnailUrl(c.media_id);
      const transBadge = c.transition_out
        ? `<span class="trans-badge" title="${c.transition_out.type}">✦ ${c.transition_out.duration}s</span>`
        : "";
      return `<div class="track-item clip ${sel}" data-kind="clip" data-id="${c.id}" style="left:${left}px;width:${width}px;">
        <div class="resize-handle left" data-drag-mode="trim-left" title="Arrastrar para recortar inicio"></div>
        <img src="${thumb}" alt="" onerror="this.style.display='none'" />
        <span>${c.id} (${c.duration.toFixed(1)}s)</span>
        ${transBadge}
        <div class="resize-handle right" data-drag-mode="trim-right" title="Arrastrar para alargar o acortar"></div>
      </div>`;
    })
    .join("");

  // Carril Audio (voz/efectos) y Carril Música
  const renderAudioItem = (a: (typeof proj.audio_track)[number], cls: string, icon: string) => {
    const dur = a.loop ? Math.max(0.5, totalDur - a.start_at) : a.source_out - a.source_in;
    const left = a.start_at * pxPerSecond;
    const width = Math.max(24, dur * pxPerSecond);
    const sel = selection.kind === "audio" && selection.id === a.id ? "selected" : "";
    const loopTag = a.loop ? " ↻" : "";
    const rightHandle = a.loop
      ? ""
      : `<div class="resize-handle right" data-drag-mode="trim-right" title="Arrastrar para alargar o acortar"></div>`;
    return `<div class="track-item draggable ${cls} ${sel}" data-kind="audio" data-id="${a.id}" style="left:${left}px;width:${width}px;">
      <div class="resize-handle left" data-drag-mode="trim-left" title="Arrastrar para recortar inicio"></div>
      <span>${icon} ${a.id} (${Math.round(a.volume * 100)}%)${loopTag}</span>
      ${rightHandle}
    </div>`;
  };
  const audioItems = proj.audio_track
    .filter((a) => (a.track ?? "audio") !== "music")
    .map((a) => renderAudioItem(a, "audio", "♪"))
    .join("");
  const musicItems = proj.audio_track
    .filter((a) => a.track === "music")
    .map((a) => renderAudioItem(a, "music", "♫"))
    .join("");

  // Carril Imágenes superpuestas
  const imageItems = (proj.image_track ?? [])
    .map((img) => {
      const left = img.start * pxPerSecond;
      const width = Math.max(28, (img.end - img.start) * pxPerSecond);
      const sel = selection.kind === "image" && selection.id === img.id ? "selected" : "";
      const thumb = bridge.thumbnailUrl(img.media_id);
      return `<div class="track-item draggable image ${sel}" data-kind="image" data-id="${img.id}" style="left:${left}px;width:${width}px;">
        <div class="resize-handle left" data-drag-mode="trim-left" title="Arrastrar para ajustar inicio"></div>
        <img src="${thumb}" alt="" onerror="this.style.display='none'" />
        <span>IMG ${img.id}</span>
        <div class="resize-handle right" data-drag-mode="trim-right" title="Arrastrar para ajustar fin"></div>
      </div>`;
    })
    .join("");

  // Carril Textos
  const textItems = proj.text_track
    .map((t) => {
      const left = t.start * pxPerSecond;
      const width = Math.max(24, (t.end - t.start) * pxPerSecond);
      const sel = selection.kind === "text" && selection.id === t.id ? "selected" : "";
      return `<div class="track-item draggable text ${sel}" data-kind="text" data-id="${t.id}" style="left:${left}px;width:${width}px;">
        <div class="resize-handle left" data-drag-mode="trim-left" title="Arrastrar para ajustar inicio"></div>
        <span>T ${escapeHtml(t.text)}</span>
        <div class="resize-handle right" data-drag-mode="trim-right" title="Arrastrar para ajustar fin"></div>
      </div>`;
    })
    .join("");

  // Carril Subtítulos
  const subItems = proj.subtitles.items
    .map((s) => {
      const left = s.start * pxPerSecond;
      const width = Math.max(24, (s.end - s.start) * pxPerSecond);
      const sel = selection.kind === "subtitle" && selection.id === s.id ? "selected" : "";
      return `<div class="track-item draggable subtitle ${sel}" data-kind="subtitle" data-id="${s.id}" style="left:${left}px;width:${width}px;">
        <div class="resize-handle left" data-drag-mode="trim-left" title="Arrastrar para ajustar inicio"></div>
        <span>CC ${escapeHtml(s.text)}</span>
        <div class="resize-handle right" data-drag-mode="trim-right" title="Arrastrar para ajustar fin"></div>
      </div>`;
    })
    .join("");

  const safeZonesHtml =
    showSafeZones && isVertical
      ? `<div class="safe-zones">
          <div class="safe-zone-box" style="top:0;left:0;right:0;height:12%;">Zona superior UI (12%)</div>
          <div class="safe-zone-box" style="bottom:0;left:0;right:0;height:22%;">Zona inferior Reels (22%)</div>
          <div class="safe-zone-box" style="top:12%;bottom:22%;right:0;width:14%;">UI</div>
        </div>`
      : "";

  const stageClass = isVertical ? "vertical" : "landscape";

  const hasSubs = proj.subtitles.items.length > 0;
  const formatLabel = isVertical ? "Instagram Reels (9:16)" : "YouTube (16:9)";
  const subsLabel = hasSubs
    ? proj.subtitles.burn_in
      ? `${proj.subtitles.items.length} (quemados en video)`
      : `${proj.subtitles.items.length} (sin quemar)`
    : "Sin subtítulos";

  const renderModalHtml = renderModalOpen
    ? `<div class="render-modal">
        <div class="render-card">
          <h3 style="margin:0;">Exportar trabajo terminado</h3>
          <div class="export-summary">
            <div><span>Formato:</span> <strong>${formatLabel}</strong></div>
            <div><span>Resolución:</span> <strong>${proj.settings.width}×${proj.settings.height} @ ${proj.settings.fps} fps</strong></div>
            <div><span>Duración:</span> <strong>${fmtTime(summary.total_duration)}</strong></div>
            <div><span>Clips:</span> <strong>${summary.clip_count} video · ${summary.audio_clip_count} audio/música</strong></div>
            <div style="grid-column: 1 / -1;"><span>Subtítulos:</span> <strong>${subsLabel}</strong></div>
          </div>
          <div class="field">
            <label>Archivo de salida (.mp4)</label>
            <input id="inp-render-out" type="text" value="${escapeHtml(
              (state.project_path || "salida").replace(/\.json$/i, "") + "_export.mp4"
            )}" />
          </div>
          <div class="field">
            <label>Calidad de exportación</label>
            <select id="inp-render-quality">
              <option value="draft">Borrador rápido (draft)</option>
              <option value="standard" selected>Estándar (recomendado)</option>
              <option value="high">Alta calidad (high)</option>
            </select>
          </div>
          ${
            hasSubs
              ? `<label class="checkbox-row">
                  <input id="inp-export-srt" type="checkbox" ${exportSrtAlso ? "checked" : ""} />
                  Exportar también archivo .srt junto al video
                </label>`
              : ""
          }
          ${
            activeJob?.status === "running"
              ? `<div class="export-progress"><div class="export-progress-bar"></div></div>`
              : ""
          }
          ${
            activeJob
              ? `<div style="font-size:12px;color:${
                  activeJob.status === "failed" ? "var(--danger)" : "var(--accent-green)"
                };">
                  Estado: <strong>${
                    activeJob.status === "running"
                      ? "Renderizando…"
                      : activeJob.status === "completed"
                        ? "Completado"
                        : "Error"
                  }</strong>
                  ${activeJob.error ? `<br/>${escapeHtml(activeJob.error)}` : ""}
                  ${
                    activeJob.status === "completed"
                      ? `<br/>Guardado en: <code>${escapeHtml(activeJob.output_path)}</code>${
                          activeJob.duration != null
                            ? ` (${activeJob.width}×${activeJob.height}, ${activeJob.duration.toFixed(2)}s)`
                            : ""
                        }`
                      : ""
                  }
                </div>`
              : ""
          }
          <div class="inspector-actions" style="justify-content:space-between;align-items:center;">
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              ${
                activeJob?.status === "completed"
                  ? `<a class="btn-link primary" href="${bridge.renderDownloadUrl(activeJob.job_id)}" download>⬇ Descargar MP4</a>`
                  : ""
              }
              ${
                hasSubs
                  ? `<a class="btn-link" href="${bridge.srtDownloadUrl()}" download>⬇ Descargar .srt</a>`
                  : ""
              }
            </div>
            <div style="display:flex;gap:6px;">
              <button id="btn-close-render">Cerrar</button>
              <button id="btn-start-render" class="primary" ${activeJob?.status === "running" ? "disabled" : ""}>
                ${activeJob?.status === "running" ? "Renderizando…" : "Exportar MP4"}
              </button>
            </div>
          </div>
        </div>
      </div>`
    : "";

  const isAudioTarget = importTarget === "audio" || importTarget === "music";
  const isImageTarget = importTarget === "image" || importTarget === "image_video";
  const isSubtitleTarget = importTarget === "subtitle";

  const importModalHtml = importModalOpen
    ? `<div class="render-modal">
        <div class="render-card">
          <h3 style="margin:0;">Importar archivo manual</h3>
          <div class="field">
            <label>Tipo / Pista destino</label>
            <select id="inp-import-target" ${importBusy ? "disabled" : ""}>
              <option value="video" ${importTarget === "video" ? "selected" : ""}>Video (pista Video)</option>
              <option value="audio" ${importTarget === "audio" ? "selected" : ""}>Audio voz/efectos (pista Audio)</option>
              <option value="music" ${importTarget === "music" ? "selected" : ""}>Música de fondo (pista Música)</option>
              <option value="image" ${importTarget === "image" ? "selected" : ""}>Imagen superpuesta (pista Imágenes)</option>
              <option value="image_video" ${importTarget === "image_video" ? "selected" : ""}>Imagen como clip de Video</option>
              <option value="subtitle" ${importTarget === "subtitle" ? "selected" : ""}>Subtítulos (.srt)</option>
              <option value="library" ${importTarget === "library" ? "selected" : ""}>Solo biblioteca de medios</option>
            </select>
          </div>
          ${
            isAudioTarget
              ? `<div class="field-row">
                  <div class="field"><label>Inicio timeline (s)</label><input id="inp-import-start" type="number" step="0.1" min="0" value="${importStartAt}" /></div>
                  <div class="field"><label>Volumen (${Math.round(importVolume * 100)}%)</label><input id="inp-import-vol" type="number" step="0.05" min="0" max="2" value="${importVolume}" /></div>
                </div>
                <label class="checkbox-row">
                  <input id="inp-import-loop" type="checkbox" ${importLoop ? "checked" : ""} />
                  Repetir en bucle (loop) hasta el final del video
                </label>`
              : ""
          }
          ${
            isImageTarget
              ? `<div class="field-row">
                  ${
                    importTarget === "image"
                      ? `<div class="field"><label>Inicio timeline (s)</label><input id="inp-import-start" type="number" step="0.1" min="0" value="${importStartAt}" /></div>`
                      : ""
                  }
                  <div class="field"><label>Duración (s)</label><input id="inp-import-dur" type="number" step="0.5" min="0.2" value="${importDuration}" /></div>
                </div>`
              : ""
          }
          ${
            isSubtitleTarget
              ? `<div class="field">
                  <label>Modo de importación .srt</label>
                  <select id="inp-import-srt-mode">
                    <option value="replace" ${!importAppendSrt ? "selected" : ""}>Reemplazar subtítulos actuales</option>
                    <option value="append" ${importAppendSrt ? "selected" : ""}>Añadir a los subtítulos existentes</option>
                  </select>
                </div>`
              : ""
          }
          <div class="field">
            <label>Desde tu equipo (sin duplicar archivos grandes)</label>
            <div style="display:flex;gap:6px;">
              <input id="inp-import-path" type="text" placeholder="Ruta local (ej. C:\\Videos\\clip.mp4)" value="${escapeHtml(importFilePath)}" style="flex:1;" ${importBusy ? "disabled" : ""} />
              <button id="btn-pick-local" ${importBusy ? "disabled" : ""}>📁 Examinar…</button>
            </div>
          </div>
          <div class="import-divider">o subir desde el navegador</div>
          <div class="field">
            <input id="inp-import-file" type="file" accept="${getAcceptFilter(importTarget)}" ${importBusy ? "disabled" : ""} />
          </div>
          <div class="inspector-actions" style="justify-content:flex-end;">
            <button id="btn-close-import" ${importBusy ? "disabled" : ""}>Cerrar</button>
            <button id="btn-confirm-import" class="primary" ${importBusy ? "disabled" : ""}>
              ${importBusy ? "Importando…" : "Importar"}
            </button>
          </div>
        </div>
      </div>`
    : "";

  const projectModalHtml = projectModalOpen
    ? `<div class="render-modal">
        <div class="render-card">
          <h3 style="margin:0;">Cambiar o crear proyecto</h3>
          ${renderProjectLauncherBody("modal")}
        </div>
      </div>`
    : "";

  root.innerHTML = `
    <div class="layout">
      <header class="topbar">
        <div class="topbar-left">
          <span class="brand"><span class="brand-dot"></span>videdit</span>
          <span class="project-name" title="${escapeHtml(state.project_path || "")}">${escapeHtml(proj.name)}</span>
          <button id="btn-open-project-modal" title="Crear o abrir otro proyecto">Proyecto</button>
          <select id="sel-preset" title="Preset de formato">
            <option value="youtube_1080p" ${proj.settings.preset === "youtube_1080p" ? "selected" : ""}>YouTube 16:9 (1080p)</option>
            <option value="instagram_reels" ${proj.settings.preset === "instagram_reels" ? "selected" : ""}>Instagram Reels 9:16</option>
          </select>
        </div>
        <div class="topbar-right">
          <button id="btn-open-import">+ Importar</button>
          <button id="btn-undo" ${!state.can_undo ? "disabled" : ""}>↶ Deshacer</button>
          <button id="btn-redo" ${!state.can_redo ? "disabled" : ""}>↷ Rehacer</button>
          <button id="btn-safe" class="${showSafeZones ? "active-toggle" : ""}">Zonas seguras</button>
          <button id="btn-toggle-inspector" class="narrow-only ${inspectorOpen ? "active-toggle" : ""}">Inspector</button>
          <button id="btn-open-render" class="primary">Exportar MP4</button>
        </div>
      </header>

      <main class="workspace ${inspectorOpen ? "inspector-open" : ""}" id="workspace">
        <section class="stage-wrap">
          <div class="stage-bounds">
            <div class="stage ${stageClass}">
              <div id="stage-layer-0" class="stage-layer" style="display:none;">
                <video id="stage-blur-video-0" class="blur-backdrop" playsinline muted style="display:none;"></video>
                <img id="stage-blur-image-0" class="blur-backdrop" alt="" style="display:none;" />
                <video id="stage-video-0" class="stage-media" playsinline preload="auto" style="display:none;"></video>
                <img id="stage-image-0" class="stage-media" alt="" style="display:none;" />
              </div>
              <div id="stage-layer-1" class="stage-layer" style="display:none;">
                <video id="stage-blur-video-1" class="blur-backdrop" playsinline muted style="display:none;"></video>
                <img id="stage-blur-image-1" class="blur-backdrop" alt="" style="display:none;" />
                <video id="stage-video-1" class="stage-media" playsinline preload="auto" style="display:none;"></video>
                <img id="stage-image-1" class="stage-media" alt="" style="display:none;" />
              </div>
              <div id="media-error-banner" class="media-error-banner" style="display:${mediaErrorMsg ? "block" : "none"};">${mediaErrorMsg ? escapeHtml(mediaErrorMsg) : ""}</div>
              <div id="overlay-layer" class="overlay-layer"></div>
              ${safeZonesHtml}
            </div>
          </div>
        </section>
        ${renderInspector()}
      </main>

      <section class="timeline-panel">
        <div class="timeline-toolbar">
          <div class="topbar-left">
            <button id="btn-play">${isPlaying ? "⏸ Pausa" : "▶ Reproducir"}</button>
            <button id="btn-split-at">✂ Dividir en cabezal</button>
            <span id="time-readout" class="time-readout">${fmtTime(playhead)} / ${fmtTime(summary.total_duration)}</span>
          </div>
          <div class="topbar-right">
            <label style="font-size:11px;color:var(--text-secondary);">Zoom</label>
            <input id="inp-zoom" type="range" min="40" max="180" value="${pxPerSecond}" style="width:90px;padding:0;" />
          </div>
        </div>
        <div class="timeline-scroll" id="timeline-scroll">
          <div class="playhead" id="playhead-line" style="left:${84 + playhead * pxPerSecond}px;"></div>
          <div class="ruler" id="timeline-ruler" style="width:${trackWidth}px;">${rulerHtml}</div>
          <div class="track-row" style="width:${trackWidth}px;"><div class="track-label"><span>Video</span><button class="track-add-btn" data-open-import="video" title="Importar video">+</button></div>${videoItems}</div>
          <div class="track-row" style="width:${trackWidth}px;"><div class="track-label"><span>Audio</span><button class="track-add-btn" data-open-import="audio" title="Importar audio">+</button></div>${audioItems}</div>
          <div class="track-row" style="width:${trackWidth}px;"><div class="track-label"><span>Música</span><button class="track-add-btn" data-open-import="music" title="Importar música">+</button></div>${musicItems}</div>
          <div class="track-row" style="width:${trackWidth}px;"><div class="track-label"><span>Imág.</span><button class="track-add-btn" data-open-import="image" title="Importar imagen">+</button></div>${imageItems}</div>
          <div class="track-row" style="width:${trackWidth}px;"><div class="track-label"><span>Textos</span></div>${textItems}</div>
          <div class="track-row" style="width:${trackWidth}px;"><div class="track-label"><span>Subs</span><button class="track-add-btn" data-open-import="subtitle" title="Importar subtítulos .srt">+</button></div>${subItems}</div>
        </div>
      </section>
    </div>
    ${renderModalHtml}
    ${importModalHtml}
    ${projectModalHtml}
    ${toastMsg ? `<div class="toast ${toastMsg.isError ? "error" : ""}">${escapeHtml(toastMsg.text)}</div>` : ""}
  `;

  bindEvents();
  syncStageMedia();
  renderOverlaysOnly();
}

function bindEvents(): void {
  document.getElementById("sel-preset")?.addEventListener("change", (ev) => {
    const val = (ev.target as HTMLSelectElement).value;
    void bridge.setPreset(val);
  });
  document.getElementById("btn-undo")?.addEventListener("click", () => void bridge.undo());
  document.getElementById("btn-redo")?.addEventListener("click", () => void bridge.redo());
  document.getElementById("btn-safe")?.addEventListener("click", () => {
    showSafeZones = !showSafeZones;
    render();
  });
  const toggleInspector = (next?: boolean): void => {
    inspectorOpen = next ?? !inspectorOpen;
    document.getElementById("workspace")?.classList.toggle("inspector-open", inspectorOpen);
    document.getElementById("btn-toggle-inspector")?.classList.toggle("active-toggle", inspectorOpen);
  };
  document.getElementById("btn-toggle-inspector")?.addEventListener("click", () => toggleInspector());
  document.getElementById("btn-close-inspector")?.addEventListener("click", () => toggleInspector(false));

  for (const slot of [0, 1] as const) {
    const stageVideo = document.getElementById(`stage-video-${slot}`) as HTMLVideoElement | null;
    const stageBlurVideo = document.getElementById(`stage-blur-video-${slot}`) as HTMLVideoElement | null;
    const stageImage = document.getElementById(`stage-image-${slot}`) as HTMLImageElement | null;
    stageVideo?.addEventListener("loadedmetadata", () => {
      applyPendingVideoSeek(stageVideo);
    });
    stageVideo?.addEventListener("loadeddata", () => {
      updateMediaErrorBanner(null);
    });
    stageVideo?.addEventListener("error", () => {
      if (stageVideo.src) {
        updateMediaErrorBanner(formatVideoError(stageVideo.error?.code));
      }
    });
    stageBlurVideo?.addEventListener("loadedmetadata", () => {
      applyPendingVideoSeek(stageBlurVideo);
    });
    stageImage?.addEventListener("load", () => {
      updateMediaErrorBanner(null);
    });
    stageImage?.addEventListener("error", () => {
      if (stageImage.src) {
        updateMediaErrorBanner("No se pudo cargar la imagen en la vista previa.");
      }
    });
  }
  document.getElementById("btn-play")?.addEventListener("click", togglePlay);
  document.getElementById("btn-open-render")?.addEventListener("click", () => {
    renderModalOpen = true;
    render();
  });
  document.getElementById("btn-close-render")?.addEventListener("click", () => {
    renderModalOpen = false;
    render();
  });

  document.getElementById("inp-export-srt")?.addEventListener("change", (ev) => {
    exportSrtAlso = (ev.target as HTMLInputElement).checked;
  });

  document.getElementById("btn-start-render")?.addEventListener("click", async () => {
    const out = (document.getElementById("inp-render-out") as HTMLInputElement).value.trim();
    const q = (document.getElementById("inp-render-quality") as HTMLSelectElement).value;
    if (!out) return;
    try {
      activeJob = await bridge.startRender(out, q);
      if (exportSrtAlso && (state?.project?.subtitles.items.length ?? 0) > 0) {
        const srtOut = out.replace(/\.mp4$/i, "") + ".srt";
        try {
          const srtRes = await bridge.exportSrtFile(srtOut);
          showToast(`Subtítulos guardados en ${srtRes.output_path}`);
        } catch {
          // toast already shown
        }
      }
      render();
      const poll = window.setInterval(async () => {
        if (!activeJob) return window.clearInterval(poll);
        try {
          activeJob = await bridge.getRenderStatus(activeJob.job_id);
          render();
          if (activeJob.status !== "running") {
            window.clearInterval(poll);
          }
        } catch {
          window.clearInterval(poll);
        }
      }, 600);
    } catch {
      // toast already shown
    }
  });

  document.getElementById("inp-zoom")?.addEventListener("input", (ev) => {
    pxPerSecond = Number((ev.target as HTMLInputElement).value);
    render();
  });

  document.getElementById("timeline-ruler")?.addEventListener("click", (ev) => {
    const rect = (ev.currentTarget as HTMLElement).getBoundingClientRect();
    const x = Math.max(0, ev.clientX - rect.left);
    const total = state?.summary?.total_duration ?? 0;
    playhead = Math.min(total, Number((x / pxPerSecond).toFixed(2)));
    updatePlayheadVisuals();
  });

  document.getElementById("btn-split-at")?.addEventListener("click", () => {
    const active = getActiveClip(playhead);
    if (!active) return;
    const rel = Number((playhead - active.timeline_start).toFixed(3));
    if (rel <= 0.05 || rel >= active.duration - 0.05) {
      showToast("Coloca el cabezal dentro del clip para dividirlo.", true);
      return;
    }
    void bridge.splitClip(active.id, rel);
  });

  document.getElementById("btn-open-project-modal")?.addEventListener("click", () => openProjectModal());
  if (projectModalOpen) {
    bindProjectLauncherEvents();
  }
  document.getElementById("btn-open-import")?.addEventListener("click", () => openImportModal("video"));
  document.getElementById("btn-media-open-import")?.addEventListener("click", () => openImportModal("library"));
  document.querySelectorAll<HTMLButtonElement>("[data-open-import]").forEach((btn) => {
    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      openImportModal(btn.dataset.openImport as ImportTarget);
    });
  });

  document.getElementById("btn-close-import")?.addEventListener("click", () => {
    importModalOpen = false;
    render();
  });

  document.getElementById("inp-import-target")?.addEventListener("change", (ev) => {
    const next = (ev.target as HTMLSelectElement).value as ImportTarget;
    const defaults = defaultImportOptions(next);
    importTarget = next;
    importVolume = defaults.volume;
    importLoop = defaults.loop;
    importDuration = defaults.duration;
    importAppendSrt = defaults.append;
    render();
  });

  document.getElementById("inp-import-path")?.addEventListener("input", (ev) => {
    importFilePath = (ev.target as HTMLInputElement).value;
  });
  document.getElementById("inp-import-start")?.addEventListener("input", (ev) => {
    importStartAt = Number((ev.target as HTMLInputElement).value) || 0;
  });
  document.getElementById("inp-import-vol")?.addEventListener("input", (ev) => {
    importVolume = Number((ev.target as HTMLInputElement).value);
  });
  document.getElementById("inp-import-loop")?.addEventListener("change", (ev) => {
    importLoop = (ev.target as HTMLInputElement).checked;
  });
  document.getElementById("inp-import-dur")?.addEventListener("input", (ev) => {
    importDuration = Number((ev.target as HTMLInputElement).value) || 3.0;
  });
  document.getElementById("inp-import-srt-mode")?.addEventListener("change", (ev) => {
    importAppendSrt = (ev.target as HTMLSelectElement).value === "append";
  });

  document.getElementById("btn-pick-local")?.addEventListener("click", async () => {
    try {
      const picked = await bridge.pickLocalFile(getPickerKind(importTarget));
      if (!picked.cancelled && picked.path) {
        importFilePath = picked.path;
        render();
      }
    } catch {
      // toast already shown
    }
  });

  document.getElementById("btn-confirm-import")?.addEventListener("click", async () => {
    const fileInput = document.getElementById("inp-import-file") as HTMLInputElement | null;
    const chosenFile = fileInput?.files?.[0] ?? null;
    const trimmedPath = importFilePath.trim();

    if (!chosenFile && !trimmedPath) {
      showToast("Selecciona un archivo o indica una ruta local.", true);
      return;
    }

    const nameToCheck = chosenFile ? chosenFile.name : trimmedPath;
    const extErr = validateExtensionForTarget(nameToCheck, importTarget);
    if (extErr) {
      showToast(extErr, true);
      return;
    }

    importBusy = true;
    render();
    try {
      if (importTarget === "subtitle") {
        if (chosenFile) {
          const content = await chosenFile.text();
          const res = await bridge.importSrt({ content, append: importAppendSrt });
          showToast(`Subtítulos importados (${res.imported_count ?? 0} bloques).`);
        } else {
          const res = await bridge.importSrt({ file_path: trimmedPath, append: importAppendSrt });
          showToast(`Subtítulos importados (${res.imported_count ?? 0} bloques).`);
        }
      } else {
        const backendTarget = getBackendTarget(importTarget);
        const opts = {
          target: backendTarget,
          start_at: Math.max(0, importStartAt),
          duration: Math.max(0.2, importDuration),
          volume: importTarget === "audio" || importTarget === "music" ? importVolume : undefined,
          loop: importTarget === "music" || importTarget === "audio" ? importLoop : false,
        };
        if (chosenFile) {
          await bridge.uploadMediaFile(chosenFile, opts);
        } else {
          await bridge.importMediaByPath({ file_path: trimmedPath, ...opts });
        }
        showToast("Archivo importado correctamente.");
      }
      importModalOpen = false;
      importBusy = false;
      render();
    } catch {
      importBusy = false;
      render();
    }
  });

  document.getElementById("tab-props")?.addEventListener("click", () => {
    inspectorTab = "props";
    render();
  });
  document.getElementById("tab-media")?.addEventListener("click", () => {
    inspectorTab = "media";
    render();
  });
  document.getElementById("tab-subtitles")?.addEventListener("click", () => {
    inspectorTab = "subtitles";
    render();
  });

  document.querySelectorAll<HTMLButtonElement>("[data-media-add]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const mediaId = btn.dataset.mediaAdd!;
      const target = btn.dataset.mediaTarget as "video" | "audio" | "music" | "image";
      const start = Number(playhead.toFixed(2));
      try {
        if (target === "video") {
          await bridge.addClipFromMedia(mediaId);
        } else if (target === "audio") {
          await bridge.addAudioFromMedia(mediaId, {
            track: "audio",
            start_at: start,
            volume: 1.0,
            loop: false,
          });
        } else if (target === "music") {
          await bridge.addAudioFromMedia(mediaId, {
            track: "music",
            start_at: start,
            volume: 0.2,
            loop: true,
          });
        } else if (target === "image") {
          await bridge.addImageFromMedia(mediaId, {
            start,
            end: Number((start + 3.0).toFixed(2)),
          });
        }
        showToast(`Recurso ${mediaId} añadido a la línea de tiempo.`);
      } catch {
        // toast already shown
      }
    });
  });

  // Arrastrar bordes (trim) y mover bloques directamente en el timeline
  function buildDragTarget(kind: DragTarget["kind"], id: string): DragTarget | null {
    if (!state?.project || !state.summary) return null;
    const proj = state.project;
    const totalDur = Math.max(state.summary.total_duration, 1);

    if (kind === "clip") {
      const c = state.summary.clips.find((item) => item.id === id);
      if (!c) return null;
      const asset = proj.media[c.media_id];
      const maxDur = asset?.type === "video" ? asset.duration : null;
      return {
        kind: "clip",
        id,
        timelineStart: c.timeline_start,
        duration: c.duration,
        sourceIn: c.source_in,
        sourceOut: c.source_out,
        maxSourceDuration: maxDur,
        minDuration: Math.max(0.1, c.fade_in + c.fade_out + 0.05),
      };
    }

    if (kind === "audio") {
      const a = proj.audio_track.find((item) => item.id === id);
      if (!a) return null;
      const asset = proj.media[a.media_id];
      const dur = a.loop ? Math.max(0.5, totalDur - a.start_at) : a.source_out - a.source_in;
      return {
        kind: "audio",
        id,
        timelineStart: a.start_at,
        duration: dur,
        sourceIn: a.source_in,
        sourceOut: a.source_out,
        maxSourceDuration: asset?.duration ?? null,
        loop: Boolean(a.loop),
      };
    }

    if (kind === "image") {
      const img = (proj.image_track ?? []).find((item) => item.id === id);
      if (!img) return null;
      return { kind: "image", id, timelineStart: img.start, duration: img.end - img.start };
    }

    if (kind === "text") {
      const t = proj.text_track.find((item) => item.id === id);
      if (!t) return null;
      return { kind: "text", id, timelineStart: t.start, duration: t.end - t.start };
    }

    if (kind === "subtitle") {
      const s = proj.subtitles.items.find((item) => item.id === id);
      if (!s) return null;
      return { kind: "subtitle", id, timelineStart: s.start, duration: s.end - s.start };
    }

    return null;
  }

  async function commitDragPatch(kind: DragTarget["kind"], id: string, patch: Record<string, number>): Promise<void> {
    try {
      if (kind === "clip") await bridge.updateClip(id, patch);
      else if (kind === "audio") await bridge.updateAudio(id, patch);
      else if (kind === "image") await bridge.updateImage(id, patch);
      else if (kind === "text") await bridge.updateText(id, patch);
      else if (kind === "subtitle") await bridge.updateSubtitle(id, patch);
    } catch {
      // Restaurar el DOM al estado real del proyecto si el backend rechazó la operación
      render();
    }
  }

  document.querySelectorAll<HTMLElement>(".track-item").forEach((el) => {
    el.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      const kind = el.dataset.kind as DragTarget["kind"];
      const id = el.dataset.id!;
      const handleEl = (ev.target as HTMLElement).closest<HTMLElement>(".resize-handle");
      let mode: DragMode | null = null;
      if (handleEl) {
        mode = handleEl.dataset.dragMode as DragMode;
      } else if (kind !== "clip") {
        mode = "move";
      }

      const target = buildDragTarget(kind, id);
      const startX = ev.clientX;
      let moved = false;
      let lastRes: DragResult | null = null;
      let badge: HTMLDivElement | null = null;

      const onMove = (moveEv: PointerEvent) => {
        if (!mode || !target) return;
        const dx = moveEv.clientX - startX;
        if (!moved && Math.abs(dx) < 3) return;
        moved = true;
        el.classList.add("dragging");

        const deltaSec = dx / pxPerSecond;
        lastRes = computeDragResult(target, mode, deltaSec);
        el.style.left = `${lastRes.visualStart * pxPerSecond}px`;
        el.style.width = `${Math.max(24, lastRes.visualDuration * pxPerSecond)}px`;

        if (!badge) {
          badge = document.createElement("div");
          badge.className = "drag-badge";
          document.body.appendChild(badge);
        }
        badge.textContent = lastRes.label;
        badge.style.left = `${Math.min(window.innerWidth - 160, moveEv.clientX + 12)}px`;
        badge.style.top = `${Math.max(8, moveEv.clientY - 28)}px`;
      };

      const onUp = () => {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        window.removeEventListener("pointercancel", onUp);
        el.classList.remove("dragging");
        badge?.remove();

        if (!moved) {
          selection = { kind, id } as Selection;
          inspectorTab = "props";
          if (window.innerWidth <= 760) inspectorOpen = true;
          render();
          return;
        }

        if (lastRes?.changed) {
          selection = { kind, id } as Selection;
          void commitDragPatch(kind, id, lastRes.patch);
        } else {
          render();
        }
      };

      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
      window.addEventListener("pointercancel", onUp);
    });
  });

  // Lista completa de subtítulos (pestaña Subtítulos)
  document.querySelectorAll<HTMLButtonElement>("[data-sub-jump]").forEach((btn) => {
    btn.addEventListener("click", () => {
      playhead = Number(btn.dataset.subJump ?? 0);
      updatePlayheadVisuals();
    });
  });
  document.querySelectorAll<HTMLButtonElement>("[data-sub-save]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const subId = btn.dataset.subSave!;
      const startEl = document.querySelector<HTMLInputElement>(`[data-sub-start="${subId}"]`);
      const endEl = document.querySelector<HTMLInputElement>(`[data-sub-end="${subId}"]`);
      const textEl = document.querySelector<HTMLTextAreaElement>(`[data-sub-text="${subId}"]`);
      if (!startEl || !endEl || !textEl) return;
      void bridge.updateSubtitle(subId, {
        start: Number(startEl.value),
        end: Number(endEl.value),
        text: textEl.value,
      });
    });
  });
  document.querySelectorAll<HTMLButtonElement>("[data-sub-del]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const subId = btn.dataset.subDel!;
      if (selection.kind === "subtitle" && selection.id === subId) {
        selection = { kind: "none" };
      }
      void bridge.removeSubtitle(subId);
    });
  });

  // Inspector bindings
  if (selection.kind === "clip" && state?.project) {
    const clipId = selection.id;
    const idx = state.project.video_track.findIndex((c) => c.id === clipId);
    document.getElementById("btn-save-clip")?.addEventListener("click", () => {
      void bridge.updateClip(clipId, {
        source_in: Number((document.getElementById("inp-in") as HTMLInputElement).value),
        source_out: Number((document.getElementById("inp-out") as HTMLInputElement).value),
        fit_mode: (document.getElementById("inp-fit") as HTMLSelectElement).value,
        volume: Number((document.getElementById("inp-vol") as HTMLInputElement).value),
        muted: (document.getElementById("inp-muted") as HTMLSelectElement).value === "true",
        fade_in: Number((document.getElementById("inp-fi") as HTMLInputElement).value),
        fade_out: Number((document.getElementById("inp-fo") as HTMLInputElement).value),
      });
    });
    document.getElementById("btn-move-left")?.addEventListener("click", () => void bridge.moveClip(clipId, idx - 1));
    document.getElementById("btn-move-right")?.addEventListener("click", () => void bridge.moveClip(clipId, idx + 1));
    document.getElementById("btn-del-clip")?.addEventListener("click", () => {
      selection = { kind: "none" };
      void bridge.removeClip(clipId);
    });
    document.getElementById("btn-save-trans")?.addEventListener("click", () => {
      const tType = (document.getElementById("inp-tr-type") as HTMLSelectElement).value;
      const tDur = Number((document.getElementById("inp-tr-dur") as HTMLInputElement).value);
      if (!tType) void bridge.removeTransition(clipId);
      else void bridge.setTransition(clipId, tType, tDur);
    });
  }

  if (selection.kind === "audio") {
    const audioId = selection.id;
    document.getElementById("btn-save-audio")?.addEventListener("click", () => {
      void bridge.updateAudio(audioId, {
        track: (document.getElementById("inp-a-track") as HTMLSelectElement).value,
        loop: (document.getElementById("inp-a-loop") as HTMLSelectElement).value === "true",
        source_in: Number((document.getElementById("inp-a-in") as HTMLInputElement).value),
        source_out: Number((document.getElementById("inp-a-out") as HTMLInputElement).value),
        start_at: Number((document.getElementById("inp-a-start") as HTMLInputElement).value),
        volume: Number((document.getElementById("inp-a-vol") as HTMLInputElement).value),
        muted: (document.getElementById("inp-a-muted") as HTMLSelectElement).value === "true",
        fade_in: Number((document.getElementById("inp-a-fi") as HTMLInputElement).value),
        fade_out: Number((document.getElementById("inp-a-fo") as HTMLInputElement).value),
      });
    });
    document.getElementById("btn-del-audio")?.addEventListener("click", () => {
      selection = { kind: "none" };
      void bridge.removeAudio(audioId);
    });
  }

  if (selection.kind === "image") {
    const imageId = selection.id;
    document.getElementById("btn-save-image")?.addEventListener("click", () => {
      void bridge.updateImage(imageId, {
        start: Number((document.getElementById("inp-i-start") as HTMLInputElement).value),
        end: Number((document.getElementById("inp-i-end") as HTMLInputElement).value),
        position: (document.getElementById("inp-i-pos") as HTMLSelectElement).value,
        scale: Number((document.getElementById("inp-i-scale") as HTMLInputElement).value),
        opacity: Number((document.getElementById("inp-i-opacity") as HTMLInputElement).value),
      });
    });
    document.getElementById("btn-del-image")?.addEventListener("click", () => {
      selection = { kind: "none" };
      void bridge.removeImage(imageId);
    });
  }

  if (selection.kind === "text" && state?.project) {
    const textId = selection.id;
    const ov = state.project.text_track.find((t) => t.id === textId);
    const fontSel = document.getElementById("inp-t-font") as HTMLSelectElement | null;
    if (fontSel && ov) fontSel.value = ov.style.font;

    document.getElementById("btn-save-text")?.addEventListener("click", () => {
      void bridge.updateText(textId, {
        text: (document.getElementById("inp-t-text") as HTMLTextAreaElement).value,
        start: Number((document.getElementById("inp-t-start") as HTMLInputElement).value),
        end: Number((document.getElementById("inp-t-end") as HTMLInputElement).value),
        position: (document.getElementById("inp-t-pos") as HTMLSelectElement).value,
        font: (document.getElementById("inp-t-font") as HTMLSelectElement).value,
        color: (document.getElementById("inp-t-color") as HTMLInputElement).value,
      });
    });
    document.getElementById("btn-del-text")?.addEventListener("click", () => {
      selection = { kind: "none" };
      void bridge.removeText(textId);
    });
  }

  if (selection.kind === "subtitle") {
    const subId = selection.id;
    document.getElementById("btn-save-sub")?.addEventListener("click", () => {
      void bridge.updateSubtitle(subId, {
        text: (document.getElementById("inp-s-text") as HTMLTextAreaElement).value,
        start: Number((document.getElementById("inp-s-start") as HTMLInputElement).value),
        end: Number((document.getElementById("inp-s-end") as HTMLInputElement).value),
      });
    });
    document.getElementById("btn-del-sub")?.addEventListener("click", () => {
      selection = { kind: "none" };
      void bridge.removeSubtitle(subId);
    });
  }

  const subPosSel = document.getElementById("inp-sub-pos") as HTMLSelectElement | null;
  const subCoordsBox = document.getElementById("sub-custom-coords") as HTMLDivElement | null;
  const subXInp = document.getElementById("inp-sub-x") as HTMLInputElement | null;
  const subYInp = document.getElementById("inp-sub-y") as HTMLInputElement | null;

  subPosSel?.addEventListener("change", () => {
    const val = subPosSel.value;
    if (subCoordsBox) {
      subCoordsBox.style.display = val === "custom" ? "grid" : "none";
    }
    if (val === "custom" && subXInp && subYInp) {
      void bridge.setSubtitleStyle({
        position: "custom",
        x: Number(subXInp.value) / 100,
        y: Number(subYInp.value) / 100,
      });
    } else {
      void bridge.setSubtitleStyle({ position: val });
    }
  });

  const previewCustomSubtitleSliders = () => {
    if (!subXInp || !subYInp) return;
    const xPct = Number(subXInp.value);
    const yPct = Number(subYInp.value);
    const lblX = document.getElementById("lbl-sub-x");
    const lblY = document.getElementById("lbl-sub-y");
    if (lblX) lblX.textContent = String(xPct);
    if (lblY) lblY.textContent = String(yPct);
    document.querySelectorAll<HTMLElement>(".subtitle-overlay").forEach((el) => {
      el.style.left = `${xPct}%`;
      el.style.top = `${yPct}%`;
      el.style.right = "";
      el.style.bottom = "";
      el.style.transform = "translate(-50%, -50%)";
      el.style.maxWidth = "86%";
    });
  };

  subXInp?.addEventListener("input", previewCustomSubtitleSliders);
  subYInp?.addEventListener("input", previewCustomSubtitleSliders);
  subXInp?.addEventListener("change", () => {
    if (!subXInp || !subYInp) return;
    void bridge.setSubtitleStyle({
      position: "custom",
      x: Number(subXInp.value) / 100,
      y: Number(subYInp.value) / 100,
    });
  });
  subYInp?.addEventListener("change", () => {
    if (!subXInp || !subYInp) return;
    void bridge.setSubtitleStyle({
      position: "custom",
      x: Number(subXInp.value) / 100,
      y: Number(subYInp.value) / 100,
    });
  });

  document.getElementById("btn-save-sub-style")?.addEventListener("click", () => {
    const fontVal = (document.getElementById("inp-sub-font") as HTMLSelectElement | null)?.value ?? "";
    const posVal = subPosSel?.value ?? "bottom_safe";
    const payload: Record<string, unknown> = {
      style_preset: (document.getElementById("inp-sub-preset") as HTMLSelectElement).value,
      burn_in: (document.getElementById("inp-sub-burn") as HTMLSelectElement).value === "true",
      position: posVal,
    };
    if (posVal === "custom" && subXInp && subYInp) {
      payload.x = Number(subXInp.value) / 100;
      payload.y = Number(subYInp.value) / 100;
    }
    if (fontVal.trim()) {
      payload.font = fontVal.trim();
    }
    void bridge.setSubtitleStyle(payload);
  });

  document.getElementById("btn-quick-text")?.addEventListener("click", () => {
    const start = Number(playhead.toFixed(2));
    const end = Number((start + 2.0).toFixed(2));
    void bridge.addText({ text: "Nuevo título", start, end, position: "top_safe", bg_color: "#000000AA" });
  });

  document.getElementById("btn-quick-sub")?.addEventListener("click", () => {
    const start = Number(playhead.toFixed(2));
    const end = Number((start + 2.0).toFixed(2));
    void bridge.addSubtitle({ start, end, text: "Nuevo subtítulo" });
  });
}

void bridge.init();
