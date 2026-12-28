export type ProjectPreset = "youtube_1080p" | "instagram_reels";
export type FitMode = "cover" | "fit" | "blur_bg";
export type TransitionType =
  | "crossfade"
  | "fade_black"
  | "slide_left"
  | "slide_right"
  | "wipe_left"
  | "wipe_right";
export type TextPosition = "top_safe" | "center" | "bottom_safe" | "lower_third" | "custom";
export type SubtitleStylePreset = "youtube_classic" | "reels_bold";
export type AudioTrackKind = "audio" | "music";
export type ImagePosition =
  | "top_safe"
  | "center"
  | "bottom_safe"
  | "top_left"
  | "top_right"
  | "bottom_left"
  | "bottom_right"
  | "custom";

export interface ProjectSettings {
  preset: ProjectPreset;
  width: number;
  height: number;
  fps: number;
  background_color: string;
}

export interface MediaAsset {
  path: string;
  type: "video" | "image" | "audio";
  duration: number | null;
  width: number | null;
  height: number | null;
  fps: number | null;
  has_audio: boolean;
  rotation: number;
}

export interface Transition {
  type: TransitionType;
  duration: number;
}

export interface VideoClip {
  id: string;
  media_id: string;
  source_in: number;
  source_out: number;
  fit_mode: FitMode;
  volume: number;
  muted: boolean;
  fade_in: number;
  fade_out: number;
  transition_out: Transition | null;
}

export interface AudioClip {
  id: string;
  media_id: string;
  track?: AudioTrackKind;
  start_at: number;
  source_in: number;
  source_out: number;
  volume: number;
  muted: boolean;
  loop?: boolean;
  fade_in: number;
  fade_out: number;
}

export interface ImageOverlay {
  id: string;
  media_id: string;
  start: number;
  end: number;
  position: ImagePosition;
  x: number | null;
  y: number | null;
  scale: number;
  opacity: number;
}

export interface TextStyle {
  font: string;
  size: number | null;
  color: string;
  outline_color: string;
  outline_width: number;
  bg_color: string | null;
  bold: boolean;
}

export interface TextOverlay {
  id: string;
  text: string;
  start: number;
  end: number;
  position: TextPosition;
  x: number | null;
  y: number | null;
  style: TextStyle;
}

export interface SubtitleItem {
  id: string;
  start: number;
  end: number;
  text: string;
}

export interface SubtitlesConfig {
  style_preset: SubtitleStylePreset;
  burn_in: boolean;
  font: string | null;
  position?: TextPosition;
  x?: number | null;
  y?: number | null;
  items: SubtitleItem[];
}

export interface Project {
  version: string;
  name: string;
  settings: ProjectSettings;
  media: Record<string, MediaAsset>;
  video_track: VideoClip[];
  audio_track: AudioClip[];
  image_track?: ImageOverlay[];
  text_track: TextOverlay[];
  subtitles: SubtitlesConfig;
}

export interface ClipSummary {
  index: number;
  id: string;
  media_id: string;
  source_in: number;
  source_out: number;
  duration: number;
  timeline_start: number;
  timeline_end: number;
  fit_mode: FitMode;
  volume: number;
  muted: boolean;
  fade_in: number;
  fade_out: number;
  transition_out: Transition | null;
}

export interface ProjectSummary {
  name: string;
  version: string;
  preset: ProjectPreset;
  width: number;
  height: number;
  fps: number;
  media_count: number;
  clip_count: number;
  audio_clip_count: number;
  music_clip_count?: number;
  image_overlay_count?: number;
  text_count: number;
  subtitle_count: number;
  subtitle_style: SubtitleStylePreset;
  subtitle_burn_in: boolean;
  total_duration: number;
  clips: ClipSummary[];
}

export interface EditorStatePayload {
  has_project: boolean;
  project_path: string | null;
  default_projects_dir?: string;
  project: Project | null;
  summary: ProjectSummary | null;
  can_undo: boolean;
  can_redo: boolean;
  fonts: {
    default: string[];
    system: string[];
    custom: string[];
    custom_dir: string[];
  };
  warnings?: string[];
  media_server_url?: string;
}

export interface RenderJob {
  job_id: string;
  status: "running" | "completed" | "failed";
  output_path: string;
  duration?: number | null;
  width?: number | null;
  height?: number | null;
  fps?: number | null;
  error?: string | null;
}

export type Selection =
  | { kind: "none" }
  | { kind: "clip"; id: string }
  | { kind: "audio"; id: string }
  | { kind: "image"; id: string }
  | { kind: "text"; id: string }
  | { kind: "subtitle"; id: string };
