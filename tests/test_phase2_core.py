"""Pruebas unitarias de Fase 2: transiciones, saneamiento, audio_track, text_track, SRT y retrocompatibilidad."""

from pathlib import Path

import pytest

from videdit.core.editor import (
    add_audio_clip,
    add_clip,
    add_subtitle,
    add_text,
    create_project,
    export_srt,
    import_srt,
    move_clip,
    remove_audio_clip,
    remove_clip,
    remove_subtitle,
    remove_text,
    remove_transition,
    set_subtitle_style,
    set_subtitles,
    set_transition,
    trim_clip,
    update_audio_clip,
    update_clip,
    update_subtitle,
    update_text,
)
from videdit.core.srt import format_srt, parse_srt
from videdit.core.storage import load_project
from videdit.core.timeline import compute_timeline
from videdit.exceptions import TimelineError
from videdit.models.presets import (
    MediaType,
    ProjectPreset,
    SubtitleStylePreset,
    TextPosition,
    TransitionType,
)
from videdit.models.project import MediaAsset


def _setup_project(tmp_path: Path):
    proj_path = tmp_path / "project.json"
    proj = create_project(proj_path, preset=ProjectPreset.INSTAGRAM_REELS)
    proj.media["m1"] = MediaAsset(
        path="v1.mp4", type=MediaType.VIDEO, duration=5.0, width=1080, height=1920, fps=30.0, has_audio=True
    )
    proj.media["m2"] = MediaAsset(
        path="v2.mp4", type=MediaType.VIDEO, duration=4.0, width=1080, height=1920, fps=30.0, has_audio=False
    )
    proj.media["m3"] = MediaAsset(
        path="bgm.mp3", type=MediaType.AUDIO, duration=20.0, has_audio=True
    )
    return proj, proj_path


def test_transitions_timeline_overlap_and_validation(tmp_path: Path) -> None:
    proj, _ = _setup_project(tmp_path)
    c1 = add_clip(proj, "m1", source_in=0.0, source_out=3.0)  # 3.0s
    c2 = add_clip(proj, "m2", source_in=0.0, source_out=2.0)  # 2.0s
    c3 = add_clip(proj, "m1", source_in=0.0, source_out=2.0)  # 2.0s

    set_transition(proj, c1.id, TransitionType.CROSSFADE, duration=0.5)
    set_transition(proj, c2.id, TransitionType.SLIDE_LEFT, duration=0.4)

    # No se permite transición en el último clip
    with pytest.raises(TimelineError):
        set_transition(proj, c3.id, TransitionType.FADE_BLACK, duration=0.4)

    # Solapamiento combinado en c2 (0.5 + 1.6 = 2.1 >= 2.0) debe fallar
    with pytest.raises(TimelineError):
        set_transition(proj, c2.id, TransitionType.WIPE_LEFT, duration=1.6)

    slots, total = compute_timeline(proj)
    # 3.0 + 2.0 + 2.0 - 0.5 - 0.4 = 6.1s
    assert total == pytest.approx(6.1)
    assert (slots[0].timeline_start, slots[0].timeline_end) == (0.0, 3.0)
    assert (slots[1].timeline_start, slots[1].timeline_end) == (2.5, 4.5)
    assert (slots[2].timeline_start, slots[2].timeline_end) == (4.1, 6.1)

    remove_transition(proj, c1.id)
    _, total2 = compute_timeline(proj)
    assert total2 == pytest.approx(6.6)


def test_auto_sanitize_transitions_on_trim_move_remove(tmp_path: Path) -> None:
    proj, _ = _setup_project(tmp_path)
    c1 = add_clip(proj, "m1", source_in=0.0, source_out=2.0)
    c2 = add_clip(proj, "m2", source_in=0.0, source_out=2.0)
    set_transition(proj, c1.id, TransitionType.CROSSFADE, duration=0.8)

    # Recortar c1 a 0.5s invalida la transición de 0.8s y la limpia con aviso
    warnings: list[str] = []
    trim_clip(proj, c1.id, source_in=0.0, source_out=0.5, warnings_out=warnings)
    assert c1.transition_out is None
    assert len(warnings) == 1

    # Mover el clip con transición al final también la limpia con aviso
    trim_clip(proj, c1.id, source_in=0.0, source_out=2.0)
    set_transition(proj, c1.id, TransitionType.FADE_BLACK, duration=0.5)
    warnings2: list[str] = []
    move_clip(proj, c1.id, 1, warnings_out=warnings2)
    assert c1.transition_out is None
    assert len(warnings2) == 1

    # Eliminar el último clip limpia la transición del clip que queda último
    set_transition(proj, c2.id, TransitionType.CROSSFADE, duration=0.4)
    warnings3: list[str] = []
    remove_clip(proj, c1.id, warnings_out=warnings3)
    assert c2.transition_out is None
    assert len(warnings3) == 1


def test_clip_fades_and_audio_track_crud(tmp_path: Path) -> None:
    proj, _ = _setup_project(tmp_path)
    c1 = add_clip(proj, "m1", source_in=0.0, source_out=3.0, fade_in=0.5, fade_out=0.5)
    update_clip(proj, c1.id, fade_in=1.0, fade_out=1.0)
    assert (c1.fade_in, c1.fade_out) == (1.0, 1.0)
    with pytest.raises(TimelineError):
        update_clip(proj, c1.id, fade_in=2.0, fade_out=2.0)

    # Audio track solo permite audio o video con audio
    with pytest.raises(TimelineError):
        add_audio_clip(proj, "m2")  # video mudo

    a1 = add_audio_clip(proj, "m3", start_at=0.5, source_in=1.0, source_out=8.0, volume=0.15, fade_in=0.5, fade_out=1.0)
    assert a1.id == "a1"
    a1_upd = update_audio_clip(proj, a1.id, volume=0.25, muted=True)
    assert a1_upd.volume == 0.25 and a1_upd.muted is True
    remove_audio_clip(proj, a1.id)
    assert proj.audio_track == []
    assert "m3" in proj.media


def test_text_track_and_subtitles_srt_roundtrip(tmp_path: Path) -> None:
    proj, _ = _setup_project(tmp_path)
    t1 = add_text(proj, "¡Hola mundo!", start=0.5, end=3.0, position=TextPosition.TOP_SAFE, bg_color="#000000AA")
    assert t1.style.font == "Segoe UI"
    t1_upd = update_text(proj, t1.id, text="Nuevo título", x=0.5, y=0.3, clear_bg_color=True)
    assert t1_upd.position == TextPosition.CUSTOM
    assert t1_upd.style.bg_color is None
    remove_text(proj, t1.id)
    assert proj.text_track == []

    # SRT con BOM y CRLF (escritura binaria para preservar CRLF exacto en Windows)
    srt_in = tmp_path / "subs.srt"
    srt_in.write_bytes(
        (
            "\ufeff1\r\n00:00:00,200 --> 00:00:01,800\r\n¿Cómo estás?\r\nSegunda línea\r\n\r\n"
            "2\r\n00:00:02,000 --> 00:00:03,500\r\nTodo listo en español.\r\n"
        ).encode("utf-8")
    )
    imported = import_srt(proj, srt_in)
    assert len(imported) == 2
    assert imported[0].text == "¿Cómo estás?\nSegunda línea"

    s3 = add_subtitle(proj, start=3.6, end=4.5, text="Tercero")
    update_subtitle(proj, s3.id, text="Tercero editado")
    remove_subtitle(proj, "s2")
    set_subtitle_style(proj, style_preset=SubtitleStylePreset.REELS_BOLD, burn_in=True, font="Segoe UI")

    srt_out = tmp_path / "out.srt"
    export_srt(proj, srt_out)
    reparsed = parse_srt(srt_out.read_text(encoding="utf-8"))
    assert len(reparsed) == 2
    assert reparsed[1].text == "Tercero editado"

    set_subtitles(proj, [{"start": 0.0, "end": 1.0, "text": "Reemplazado"}])
    assert len(proj.subtitles.items) == 1

    # Error en SRT malformado
    with pytest.raises(TimelineError, match="Bloque SRT #1"):
        parse_srt("1\nesto no es un timestamp\nHola\n")
    assert format_srt([]) == ""


def test_phase1_project_json_backward_compatibility(tmp_path: Path) -> None:
    phase1_json = tmp_path / "phase1.json"
    phase1_json.write_text(
        """{
  "version": "1.0",
  "name": "proyecto_fase1",
  "settings": {
    "preset": "youtube_1080p",
    "width": 1920,
    "height": 1080,
    "fps": 30,
    "background_color": "#000000"
  },
  "media": {
    "m1": {
      "path": "clip.mp4",
      "type": "video",
      "duration": 5.0,
      "width": 1920,
      "height": 1080,
      "fps": 30.0,
      "has_audio": true,
      "rotation": 0
    }
  },
  "video_track": [
    {
      "id": "c1",
      "media_id": "m1",
      "source_in": 0.0,
      "source_out": 5.0,
      "fit_mode": "cover",
      "volume": 1.0,
      "muted": false,
      "transition_out": null
    }
  ],
  "audio_track": [],
  "text_track": [],
  "subtitles": {
    "style_preset": "youtube_classic",
    "burn_in": true,
    "items": []
  }
}
""",
        encoding="utf-8",
    )
    loaded = load_project(phase1_json)
    assert loaded.name == "proyecto_fase1"
    assert loaded.video_track[0].fade_in == 0.0
    assert loaded.video_track[0].transition_out is None
    assert loaded.subtitles.style_preset == SubtitleStylePreset.YOUTUBE_CLASSIC
