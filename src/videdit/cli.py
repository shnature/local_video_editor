"""Interfaz de línea de comandos (CLI) en español para videdit."""

import argparse
from pathlib import Path
import sys

from videdit.core.editor import (
    add_clip,
    create_project,
    get_project_summary,
    import_media,
    move_clip,
    remove_clip,
    set_project_preset,
    split_clip,
    trim_clip,
    update_clip,
)
from videdit.core.storage import load_project, save_project
from videdit.exceptions import VidEditError
from videdit.media.probe import probe_media
from videdit.media.renderer import render_project
from videdit.models.presets import FitMode, ProjectPreset, RenderQuality


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="videdit",
        description="Editor de video local ligero para YouTube (16:9) e Instagram Reels (9:16).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Crea un nuevo archivo de proyecto (project.json).")
    p_init.add_argument("project", type=Path, help="Ruta del archivo project.json a crear.")
    p_init.add_argument(
        "--preset",
        choices=[p.value for p in ProjectPreset],
        default=ProjectPreset.YOUTUBE_1080P.value,
        help="Preset de resolución (por defecto: youtube_1080p).",
    )
    p_init.add_argument("--fps", type=int, choices=[30, 60], default=30, help="Fotogramas por segundo.")
    p_init.add_argument("--name", type=str, default=None, help="Nombre del proyecto.")

    # preset
    p_preset = sub.add_parser("preset", help="Cambia el preset de un proyecto existente.")
    p_preset.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_preset.add_argument(
        "--preset",
        required=True,
        choices=[p.value for p in ProjectPreset],
        help="Nuevo preset de resolución.",
    )
    p_preset.add_argument("--fps", type=int, choices=[30, 60], default=None, help="Nuevos FPS (opcional).")

    # inspect
    p_inspect = sub.add_parser("inspect", help="Inspecciona los metadatos de un archivo multimedia.")
    p_inspect.add_argument("file", type=Path, help="Ruta del archivo de video, imagen o audio.")

    # media
    p_media = sub.add_parser("media", help="Gestiona la biblioteca de media del proyecto.")
    sub_media = p_media.add_subparsers(dest="media_command", required=True)

    p_media_add = sub_media.add_parser("add", help="Importa un archivo multimedia al proyecto.")
    p_media_add.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_media_add.add_argument("file", type=Path, help="Ruta del archivo multimedia a importar.")

    p_media_list = sub_media.add_parser("list", help="Lista los archivos multimedia importados.")
    p_media_list.add_argument("project", type=Path, help="Ruta del archivo project.json.")

    # clip
    p_clip = sub.add_parser("clip", help="Edita los clips en la línea de tiempo (video_track).")
    sub_clip = p_clip.add_subparsers(dest="clip_command", required=True)

    p_clip_add = sub_clip.add_parser("add", help="Añade un clip al timeline.")
    p_clip_add.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_add.add_argument("media_id", type=str, help="ID del recurso multimedia (p. ej. m1).")
    p_clip_add.add_argument("--in", dest="source_in", type=float, default=0.0, help="Inicio en segundos.")
    p_clip_add.add_argument("--out", dest="source_out", type=float, default=None, help="Fin en segundos.")
    p_clip_add.add_argument("--duration", type=float, default=None, help="Duración en segundos (útil para imágenes).")
    p_clip_add.add_argument(
        "--fit",
        choices=[f.value for f in FitMode],
        default=FitMode.COVER.value,
        help="Modo de encuadre (por defecto: cover).",
    )
    p_clip_add.add_argument("--volume", type=float, default=1.0, help="Volumen del clip (0.0 a 2.0).")
    p_clip_add.add_argument("--muted", action="store_true", help="Silenciar el audio del clip.")
    p_clip_add.add_argument("--index", type=int, default=None, help="Posición donde insertar el clip.")

    p_clip_trim = sub_clip.add_parser("trim", help="Recorta inicio y/o fin de un clip.")
    p_clip_trim.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_trim.add_argument("clip_id", type=str, help="ID del clip (p. ej. c1).")
    p_clip_trim.add_argument("--in", dest="source_in", type=float, default=None, help="Nuevo inicio en segundos.")
    p_clip_trim.add_argument("--out", dest="source_out", type=float, default=None, help="Nuevo fin en segundos.")

    p_clip_split = sub_clip.add_parser("split", help="Divide un clip en dos en el segundo indicado.")
    p_clip_split.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_split.add_argument("clip_id", type=str, help="ID del clip a dividir.")
    p_clip_split.add_argument("--at", dest="at_seconds", type=float, required=True, help="Segundo relativo al clip.")

    p_clip_move = sub_clip.add_parser("move", help="Mueve un clip a otra posición en el timeline.")
    p_clip_move.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_move.add_argument("clip_id", type=str, help="ID del clip a mover.")
    p_clip_move.add_argument("--to", dest="to_index", type=int, required=True, help="Índice destino (0..N-1).")

    p_clip_update = sub_clip.add_parser("update", help="Actualiza encuadre o audio de un clip.")
    p_clip_update.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_update.add_argument("clip_id", type=str, help="ID del clip.")
    p_clip_update.add_argument("--fit", choices=[f.value for f in FitMode], default=None, help="Nuevo modo de encuadre.")
    p_clip_update.add_argument("--volume", type=float, default=None, help="Nuevo volumen (0.0 a 2.0).")
    mute_group = p_clip_update.add_mutually_exclusive_group()
    mute_group.add_argument("--muted", action="store_true", help="Silenciar el clip.")
    mute_group.add_argument("--unmuted", action="store_true", help="Activar el audio del clip.")

    p_clip_remove = sub_clip.add_parser("remove", help="Elimina un clip del timeline.")
    p_clip_remove.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_clip_remove.add_argument("clip_id", type=str, help="ID del clip a eliminar.")

    # summary
    p_summary = sub.add_parser("summary", help="Muestra el resumen del proyecto y su línea de tiempo.")
    p_summary.add_argument("project", type=Path, help="Ruta del archivo project.json.")

    # render
    p_render = sub.add_parser("render", help="Renderiza el proyecto a un archivo MP4.")
    p_render.add_argument("project", type=Path, help="Ruta del archivo project.json.")
    p_render.add_argument("--out", dest="output", type=Path, required=True, help="Ruta del archivo MP4 de salida.")
    p_render.add_argument(
        "--quality",
        choices=[q.value for q in RenderQuality],
        default=RenderQuality.STANDARD.value,
        help="Perfil de calidad (por defecto: standard).",
    )

    return parser


def _dispatch(args: argparse.Namespace) -> None:
    if args.command == "init":
        project = create_project(
            project_path=args.project,
            preset=ProjectPreset(args.preset),
            name=args.name,
            fps=args.fps,
        )
        print(
            f"Proyecto '{project.name}' creado en {args.project} "
            f"({project.settings.preset.value}: {project.settings.width}x{project.settings.height} @ {project.settings.fps}fps)."
        )
        return

    if args.command == "preset":
        project = load_project(args.project)
        set_project_preset(project, ProjectPreset(args.preset), fps=args.fps)
        save_project(project, args.project)
        print(
            f"Preset actualizado a {project.settings.preset.value} "
            f"({project.settings.width}x{project.settings.height} @ {project.settings.fps}fps)."
        )
        return

    if args.command == "inspect":
        asset = probe_media(args.file)
        dims = f"{asset.width}x{asset.height}" if asset.width and asset.height else "N/A"
        dur = f"{asset.duration:.2f}s" if asset.duration is not None else "N/A (imagen)"
        fps = f"{asset.fps:.2f}" if asset.fps is not None else "N/A"
        audio = "sí" if asset.has_audio else "no"
        print(
            f"Archivo: {args.file}\n"
            f"  Tipo: {asset.type.value}\n"
            f"  Duración: {dur}\n"
            f"  Resolución: {dims}\n"
            f"  FPS: {fps}\n"
            f"  Audio: {audio}\n"
            f"  Rotación: {asset.rotation}°"
        )
        return

    if args.command == "media":
        project = load_project(args.project)
        if args.media_command == "add":
            media_id, asset, created = import_media(project, args.project, args.file)
            if created:
                save_project(project, args.project)
                print(f"Importado como '{media_id}': {asset.path} ({asset.type.value})")
            else:
                print(f"Ya estaba importado como '{media_id}': {asset.path}")
            return
        if args.media_command == "list":
            if not project.media:
                print("El proyecto no tiene archivos multimedia importados.")
                return
            for media_id, asset in project.media.items():
                dur = f"{asset.duration:.2f}s" if asset.duration is not None else "imagen"
                dims = f"{asset.width}x{asset.height}" if asset.width and asset.height else "-"
                print(f"  {media_id}: [{asset.type.value}] {asset.path} ({dims}, {dur})")
            return

    if args.command == "clip":
        project = load_project(args.project)
        if args.clip_command == "add":
            clip = add_clip(
                project=project,
                media_id=args.media_id,
                source_in=args.source_in,
                source_out=args.source_out,
                duration=args.duration,
                fit_mode=FitMode(args.fit),
                volume=args.volume,
                muted=args.muted,
                index=args.index,
            )
            save_project(project, args.project)
            print(
                f"Clip '{clip.id}' añadido ({clip.media_id}: {clip.source_in:.2f}s–{clip.source_out:.2f}s, "
                f"encuadre={clip.fit_mode.value})."
            )
            return
        if args.clip_command == "trim":
            clip = trim_clip(project, args.clip_id, source_in=args.source_in, source_out=args.source_out)
            save_project(project, args.project)
            print(f"Clip '{clip.id}' recortado a {clip.source_in:.2f}s–{clip.source_out:.2f}s.")
            return
        if args.clip_command == "split":
            first, second = split_clip(project, args.clip_id, at_seconds=args.at_seconds)
            save_project(project, args.project)
            print(
                f"Clip dividido en '{first.id}' ({first.source_in:.2f}s–{first.source_out:.2f}s) "
                f"y '{second.id}' ({second.source_in:.2f}s–{second.source_out:.2f}s)."
            )
            return
        if args.clip_command == "move":
            move_clip(project, args.clip_id, to_index=args.to_index)
            save_project(project, args.project)
            print(f"Clip '{args.clip_id}' movido a la posición {args.to_index}.")
            return
        if args.clip_command == "update":
            muted_val: bool | None = None
            if args.muted:
                muted_val = True
            elif args.unmuted:
                muted_val = False
            clip = update_clip(
                project,
                args.clip_id,
                fit_mode=FitMode(args.fit) if args.fit else None,
                volume=args.volume,
                muted=muted_val,
            )
            save_project(project, args.project)
            print(
                f"Clip '{clip.id}' actualizado (encuadre={clip.fit_mode.value}, "
                f"volumen={clip.volume}, silenciado={clip.muted})."
            )
            return
        if args.clip_command == "remove":
            removed = remove_clip(project, args.clip_id)
            save_project(project, args.project)
            print(f"Clip '{removed.id}' eliminado de video_track.")
            return

    if args.command == "summary":
        project = load_project(args.project)
        summary = get_project_summary(project)
        print(
            f"Proyecto: {summary['name']} (v{summary['version']})\n"
            f"Preset: {summary['preset']} ({summary['width']}x{summary['height']} @ {summary['fps']}fps)\n"
            f"Media importada: {summary['media_count']} | Clips: {summary['clip_count']} | "
            f"Duración total: {summary['total_duration']:.2f}s"
        )
        for c in summary["clips"]:
            mute_tag = " [silenciado]" if c["muted"] else ""
            print(
                f"  [{c['index']}] {c['id']} ({c['media_id']}) "
                f"timeline {c['timeline_start']:.2f}s–{c['timeline_end']:.2f}s "
                f"(origen {c['source_in']:.2f}s–{c['source_out']:.2f}s, "
                f"encuadre={c['fit_mode']}, vol={c['volume']}{mute_tag})"
            )
        return

    if args.command == "render":
        project = load_project(args.project)
        result = render_project(
            project=project,
            project_path=args.project,
            output_path=args.output,
            quality=RenderQuality(args.quality),
        )
        print(
            f"Render completado: {result.output_path} "
            f"({result.width}x{result.height} @ {result.fps}fps, {result.duration:.2f}s)."
        )
        return


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        _dispatch(args)
        return 0
    except VidEditError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
