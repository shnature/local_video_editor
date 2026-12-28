import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";
import type { EditorStatePayload, RenderJob } from "./types";

type StateListener = (state: EditorStatePayload) => void;
type ToastListener = (msg: string, isError?: boolean) => void;

export class EditorBridge {
  public isMcpApp = false;
  public mediaBaseUrl = "";
  private mcpApp: App | null = null;
  private ws: WebSocket | null = null;
  private onState: StateListener;
  private onToast: ToastListener;

  constructor(onState: StateListener, onToast: ToastListener) {
    this.onState = onState;
    this.onToast = onToast;
  }

  async init(): Promise<void> {
    const inIframe = window.parent !== window;
    if (inIframe) {
      try {
        const app = new App({ name: "videdit", version: "0.12.281226" }, {});
        app.ontoolresult = (result: unknown) => {
          const r = result as { structuredContent?: EditorStatePayload };
          if (r?.structuredContent) {
            if (r.structuredContent.media_server_url) {
              this.mediaBaseUrl = r.structuredContent.media_server_url;
              this.connectWebSocket(this.mediaBaseUrl);
            }
            this.onState(r.structuredContent);
          }
        };
        app.onhostcontextchanged = (ctx) => {
          if (ctx.theme) applyDocumentTheme(ctx.theme);
          if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
          document.documentElement.style.colorScheme = "dark";
        };
        await app.connect();
        this.mcpApp = app;
        this.isMcpApp = true;
        const ctx = app.getHostContext();
        if (ctx?.theme) applyDocumentTheme(ctx.theme);
        if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
        document.documentElement.style.colorScheme = "dark";
        await this.refreshState();
        return;
      } catch {
        // Fallback a modo navegador local
        this.isMcpApp = false;
      }
    }

    this.mediaBaseUrl = window.location.origin;
    await this.refreshState();
    this.connectWebSocket(this.mediaBaseUrl);
  }

  private connectWebSocket(baseUrl: string): void {
    if (!baseUrl || this.ws) return;
    try {
      const wsUrl = baseUrl.replace(/^http/, "ws") + "/ws";
      const ws = new WebSocket(wsUrl);
      this.ws = ws;
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "project_updated") {
            void this.refreshState();
          }
        } catch {
          // ignore
        }
      };
      ws.onclose = () => {
        this.ws = null;
        window.setTimeout(() => this.connectWebSocket(baseUrl), 2000);
      };
    } catch {
      // ignore
    }
  }

  mediaUrl(mediaId: string): string {
    return `${this.mediaBaseUrl}/api/media/${encodeURIComponent(mediaId)}`;
  }

  thumbnailUrl(mediaId: string): string {
    return `${this.mediaBaseUrl}/api/thumbnails/${encodeURIComponent(mediaId)}`;
  }

  renderDownloadUrl(jobId: string): string {
    return `${this.mediaBaseUrl}/api/render/${encodeURIComponent(jobId)}/download`;
  }

  srtDownloadUrl(): string {
    return `${this.mediaBaseUrl}/api/subtitles/export.srt`;
  }

  async refreshState(): Promise<EditorStatePayload | null> {
    if (this.isMcpApp && this.mcpApp) {
      const res = (await this.mcpApp.callServerTool({
        name: "get_editor_state",
        arguments: {},
      })) as { structuredContent?: EditorStatePayload };
      if (res?.structuredContent) {
        if (res.structuredContent.media_server_url) {
          this.mediaBaseUrl = res.structuredContent.media_server_url;
          this.connectWebSocket(this.mediaBaseUrl);
        }
        this.onState(res.structuredContent);
        return res.structuredContent;
      }
      return null;
    }

    const resp = await fetch("/api/project");
    const data = (await resp.json()) as EditorStatePayload;
    this.onState(data);
    return data;
  }

  private async restCall<T>(method: string, path: string, body?: unknown): Promise<T> {
    const url = path.startsWith("http") ? path : `${this.mediaBaseUrl}${path}`;
    const resp = await fetch(url, {
      method,
      headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    const data = await resp.json();
    if (!resp.ok) {
      const detail = data?.detail || data?.error || `Error HTTP ${resp.status}`;
      this.onToast(detail, true);
      throw new Error(detail);
    }
    if (Array.isArray(data?.warnings)) {
      for (const w of data.warnings) this.onToast(`Aviso: ${w}`, false);
    }
    return data as T;
  }

  private async mcpCall(name: string, args: Record<string, unknown>): Promise<void> {
    if (!this.mcpApp) return;
    const res = (await this.mcpApp.callServerTool({ name, arguments: args })) as {
      structuredContent?: { ok?: boolean; error?: string; warnings?: string[] };
    };
    const sc = res?.structuredContent;
    if (sc && sc.ok === false) {
      this.onToast(sc.error || "Error al ejecutar la operación.", true);
      throw new Error(sc.error || "Error MCP");
    }
    if (Array.isArray(sc?.warnings)) {
      for (const w of sc.warnings) this.onToast(`Aviso: ${w}`, false);
    }
    await this.refreshState();
  }

  async createProject(payload: {
    project_path: string;
    preset: string;
    name?: string;
    fps: number;
  }): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("create_project", payload);
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/project/create", payload);
      this.onState(state);
    }
  }

  async openProject(projectPath: string): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("open_project", { project_path: projectPath });
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/project/open", {
        project_path: projectPath,
      });
      this.onState(state);
    }
  }

  async setPreset(preset: string, fps?: number): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("set_project_preset", { preset, ...(fps ? { fps } : {}) });
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/project/preset", { preset, fps });
      this.onState(state);
    }
  }

  async undo(): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("undo", {});
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/undo");
      this.onState(state);
    }
  }

  async redo(): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("redo", {});
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/redo");
      this.onState(state);
    }
  }

  async updateClip(clipId: string, patch: Record<string, unknown>): Promise<void> {
    if (this.isMcpApp) {
      if (patch.source_in !== undefined || patch.source_out !== undefined) {
        await this.mcpCall("trim_clip", {
          clip_id: clipId,
          source_in: patch.source_in,
          source_out: patch.source_out,
        });
      }
      const { source_in: _si, source_out: _so, ...rest } = patch;
      if (Object.keys(rest).length > 0) {
        await this.mcpCall("update_clip", { clip_id: clipId, ...rest });
      }
    } else {
      const state = await this.restCall<EditorStatePayload>("PATCH", `/api/clips/${clipId}`, patch);
      this.onState(state);
    }
  }

  async splitClip(clipId: string, atSeconds: number): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("split_clip", { clip_id: clipId, at_seconds: atSeconds });
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", `/api/clips/${clipId}/split`, {
        at_seconds: atSeconds,
      });
      this.onState(state);
    }
  }

  async moveClip(clipId: string, toIndex: number): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("move_clip", { clip_id: clipId, to_index: toIndex });
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", `/api/clips/${clipId}/move`, {
        to_index: toIndex,
      });
      this.onState(state);
    }
  }

  async removeClip(clipId: string): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("remove_clip", { clip_id: clipId });
    } else {
      const state = await this.restCall<EditorStatePayload>("DELETE", `/api/clips/${clipId}`);
      this.onState(state);
    }
  }

  async setTransition(clipId: string, type: string, duration: number): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("set_transition", { clip_id: clipId, transition_type: type, duration });
    } else {
      const state = await this.restCall<EditorStatePayload>("PUT", `/api/clips/${clipId}/transition`, {
        type,
        duration,
      });
      this.onState(state);
    }
  }

  async removeTransition(clipId: string): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("remove_transition", { clip_id: clipId });
    } else {
      const state = await this.restCall<EditorStatePayload>("DELETE", `/api/clips/${clipId}/transition`);
      this.onState(state);
    }
  }

  async updateAudio(audioId: string, patch: Record<string, unknown>): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("update_audio_clip", { audio_id: audioId, ...patch });
    } else {
      const state = await this.restCall<EditorStatePayload>("PATCH", `/api/audio/${audioId}`, patch);
      this.onState(state);
    }
  }

  async removeAudio(audioId: string): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("remove_audio_clip", { audio_id: audioId });
    } else {
      const state = await this.restCall<EditorStatePayload>("DELETE", `/api/audio/${audioId}`);
      this.onState(state);
    }
  }

  async updateImage(imageId: string, patch: Record<string, unknown>): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("update_image_overlay", { image_id: imageId, ...patch });
    } else {
      const state = await this.restCall<EditorStatePayload>("PATCH", `/api/images/${imageId}`, patch);
      this.onState(state);
    }
  }

  async removeImage(imageId: string): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("remove_image_overlay", { image_id: imageId });
    } else {
      const state = await this.restCall<EditorStatePayload>("DELETE", `/api/images/${imageId}`);
      this.onState(state);
    }
  }

  async addText(payload: Record<string, unknown>): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("add_text", payload);
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/texts", payload);
      this.onState(state);
    }
  }

  async updateText(textId: string, patch: Record<string, unknown>): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("update_text", { text_id: textId, ...patch });
    } else {
      const state = await this.restCall<EditorStatePayload>("PATCH", `/api/texts/${textId}`, patch);
      this.onState(state);
    }
  }

  async removeText(textId: string): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("remove_text", { text_id: textId });
    } else {
      const state = await this.restCall<EditorStatePayload>("DELETE", `/api/texts/${textId}`);
      this.onState(state);
    }
  }

  async addSubtitle(payload: { start: number; end: number; text: string }): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("add_subtitle", payload);
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/subtitles", payload);
      this.onState(state);
    }
  }

  async updateSubtitle(subId: string, patch: Record<string, unknown>): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("update_subtitle", { subtitle_id: subId, ...patch });
    } else {
      const state = await this.restCall<EditorStatePayload>("PATCH", `/api/subtitles/${subId}`, patch);
      this.onState(state);
    }
  }

  async removeSubtitle(subId: string): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("remove_subtitle", { subtitle_id: subId });
    } else {
      const state = await this.restCall<EditorStatePayload>("DELETE", `/api/subtitles/${subId}`);
      this.onState(state);
    }
  }

  async setSubtitleStyle(patch: Record<string, unknown>): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("set_subtitle_style", patch);
    } else {
      const state = await this.restCall<EditorStatePayload>("PATCH", "/api/subtitles/style", patch);
      this.onState(state);
    }
  }

  async startRender(outputPath: string, quality: string): Promise<RenderJob> {
    if (this.isMcpApp && this.mcpApp) {
      const res = (await this.mcpApp.callServerTool({
        name: "render_video",
        arguments: { output_path: outputPath, quality, background: true },
      })) as { structuredContent?: { ok: boolean; job?: RenderJob; error?: string } };
      if (!res?.structuredContent?.ok || !res.structuredContent.job) {
        throw new Error(res?.structuredContent?.error || "Error al iniciar el render.");
      }
      return res.structuredContent.job;
    }
    const res = await this.restCall<{ ok: boolean; job: RenderJob }>("POST", "/api/render", {
      output_path: outputPath,
      quality,
    });
    return res.job;
  }

  async getRenderStatus(jobId: string): Promise<RenderJob> {
    if (this.isMcpApp && this.mcpApp) {
      const res = (await this.mcpApp.callServerTool({
        name: "get_render_status",
        arguments: { job_id: jobId },
      })) as { structuredContent?: { ok: boolean; job?: RenderJob; error?: string } };
      if (!res?.structuredContent?.ok || !res.structuredContent.job) {
        throw new Error(res?.structuredContent?.error || "Error al consultar estado.");
      }
      return res.structuredContent.job;
    }
    const res = await this.restCall<{ ok: boolean; job: RenderJob }>("GET", `/api/render/${jobId}`);
    return res.job;
  }

  async addClipFromMedia(mediaId: string, opts?: { duration?: number }): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("add_clip", { media_id: mediaId, ...(opts?.duration ? { duration: opts.duration } : {}) });
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/clips", {
        media_id: mediaId,
        ...(opts?.duration ? { duration: opts.duration } : {}),
      });
      this.onState(state);
    }
  }

  async addAudioFromMedia(
    mediaId: string,
    opts: { track: "audio" | "music"; start_at: number; volume: number; loop: boolean }
  ): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("add_audio_clip", { media_id: mediaId, ...opts });
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/audio", {
        media_id: mediaId,
        ...opts,
      });
      this.onState(state);
    }
  }

  async addImageFromMedia(
    mediaId: string,
    opts: { start: number; end: number }
  ): Promise<void> {
    if (this.isMcpApp) {
      await this.mcpCall("add_image_overlay", { media_id: mediaId, ...opts });
    } else {
      const state = await this.restCall<EditorStatePayload>("POST", "/api/images", {
        media_id: mediaId,
        ...opts,
      });
      this.onState(state);
    }
  }

  async pickLocalFile(kind: string): Promise<{ cancelled: boolean; path: string | null }> {
    const res = await this.restCall<{ ok: boolean; cancelled: boolean; path: string | null }>(
      "POST",
      "/api/system/pick-file",
      { kind }
    );
    return { cancelled: res.cancelled, path: res.path };
  }

  async importMediaByPath(payload: {
    file_path: string;
    target: string;
    start_at: number;
    duration: number;
    volume?: number;
    loop: boolean;
  }): Promise<EditorStatePayload> {
    const state = await this.restCall<EditorStatePayload>("POST", "/api/media/import", payload);
    this.onState(state);
    return state;
  }

  async uploadMediaFile(
    file: File,
    opts: {
      target: string;
      start_at: number;
      duration: number;
      volume?: number;
      loop: boolean;
    }
  ): Promise<EditorStatePayload> {
    const params = new URLSearchParams({
      filename: file.name,
      target: opts.target,
      start_at: String(opts.start_at),
      duration: String(opts.duration),
      loop: String(opts.loop),
    });
    if (opts.volume !== undefined) {
      params.set("volume", String(opts.volume));
    }
    const resp = await fetch(`${this.mediaBaseUrl}/api/media/upload?${params.toString()}`, {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream" },
      body: file,
    });
    const data = await resp.json();
    if (!resp.ok) {
      const detail = data?.detail || data?.error || `Error HTTP ${resp.status}`;
      this.onToast(detail, true);
      throw new Error(detail);
    }
    this.onState(data as EditorStatePayload);
    return data as EditorStatePayload;
  }

  async importSrt(payload: {
    file_path?: string;
    content?: string;
    append: boolean;
  }): Promise<EditorStatePayload & { imported_count?: number }> {
    const state = await this.restCall<EditorStatePayload & { imported_count?: number }>(
      "POST",
      "/api/subtitles/import",
      payload
    );
    this.onState(state);
    return state;
  }

  async exportSrtFile(outputPath: string): Promise<{ output_path: string; count: number }> {
    if (this.isMcpApp && this.mcpApp) {
      const res = (await this.mcpApp.callServerTool({
        name: "export_srt",
        arguments: { output_path: outputPath },
      })) as { structuredContent?: { ok: boolean; output_path?: string; count?: number; error?: string } };
      if (!res?.structuredContent?.ok) {
        const msg = res?.structuredContent?.error || "Error al exportar .srt.";
        this.onToast(msg, true);
        throw new Error(msg);
      }
      return {
        output_path: res.structuredContent.output_path || outputPath,
        count: res.structuredContent.count ?? 0,
      };
    }
    const res = await this.restCall<{ ok: boolean; output_path: string; count: number }>(
      "POST",
      "/api/subtitles/export",
      { output_path: outputPath }
    );
    return { output_path: res.output_path, count: res.count };
  }
}
