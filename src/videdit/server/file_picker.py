"""Selector nativo de archivos locales en subproceso aislado (sin bloquear FastAPI/Tk)."""

import json
import platform
import subprocess
import sys

from videdit.exceptions import VidEditError

_TK_FILTERS: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "video": (
        "Seleccionar video",
        [
            ("Videos", "*.mp4 *.mov *.mkv *.webm"),
            ("Todos los archivos", "*.*"),
        ],
    ),
    "audio": (
        "Seleccionar audio",
        [
            ("Audio", "*.mp3 *.wav *.m4a *.aac *.ogg *.flac"),
            ("Todos los archivos", "*.*"),
        ],
    ),
    "music": (
        "Seleccionar música",
        [
            ("Música y audio", "*.mp3 *.wav *.m4a *.aac *.ogg *.flac"),
            ("Todos los archivos", "*.*"),
        ],
    ),
    "image": (
        "Seleccionar imagen",
        [
            ("Imágenes", "*.png *.jpg *.jpeg *.webp"),
            ("Todos los archivos", "*.*"),
        ],
    ),
    "subtitle": (
        "Seleccionar subtítulos (.srt)",
        [
            ("Subtítulos SRT", "*.srt"),
            ("Todos los archivos", "*.*"),
        ],
    ),
    "project": (
        "Abrir proyecto videdit (.json)",
        [
            ("Proyectos videdit", "*.json"),
            ("Todos los archivos", "*.*"),
        ],
    ),
    "project_save": (
        "Guardar nuevo proyecto videdit (.json)",
        [
            ("Proyectos videdit", "*.json"),
            ("Todos los archivos", "*.*"),
        ],
    ),
    "any": (
        "Seleccionar archivo multimedia o subtítulos",
        [
            (
                "Medios soportados",
                "*.mp4 *.mov *.mkv *.webm *.mp3 *.wav *.m4a *.aac *.ogg *.flac *.png *.jpg *.jpeg *.webp *.srt",
            ),
            ("Todos los archivos", "*.*"),
        ],
    ),
}

_PS_FILTERS: dict[str, tuple[str, str]] = {
    "video": ("Seleccionar video", "Videos|*.mp4;*.mov;*.mkv;*.webm|Todos|*.*"),
    "audio": ("Seleccionar audio", "Audio|*.mp3;*.wav;*.m4a;*.aac;*.ogg;*.flac|Todos|*.*"),
    "music": ("Seleccionar musica", "Musica y audio|*.mp3;*.wav;*.m4a;*.aac;*.ogg;*.flac|Todos|*.*"),
    "image": ("Seleccionar imagen", "Imagenes|*.png;*.jpg;*.jpeg;*.webp|Todos|*.*"),
    "subtitle": ("Seleccionar subtitulos", "Subtitulos SRT|*.srt|Todos|*.*"),
    "project": ("Abrir proyecto videdit", "Proyectos videdit|*.json|Todos|*.*"),
    "project_save": ("Guardar nuevo proyecto videdit", "Proyectos videdit|*.json|Todos|*.*"),
    "any": (
        "Seleccionar archivo",
        "Medios soportados|*.mp4;*.mov;*.mkv;*.webm;*.mp3;*.wav;*.m4a;*.aac;*.ogg;*.flac;*.png;*.jpg;*.jpeg;*.webp;*.srt|Todos|*.*",
    ),
}


def _pick_with_tkinter(kind: str) -> str | None:
    title, filetypes = _TK_FILTERS.get(kind, _TK_FILTERS["any"])
    is_save = kind == "project_save"
    script = (
        "import json, sys, tkinter as tk\n"
        "from tkinter import filedialog\n"
        "cfg = json.loads(sys.argv[1])\n"
        "root = tk.Tk()\n"
        "root.withdraw()\n"
        "try:\n"
        "    root.attributes('-topmost', True)\n"
        "except Exception:\n"
        "    pass\n"
        "if cfg.get('save'):\n"
        "    path = filedialog.asksaveasfilename(title=cfg['title'], defaultextension='.json', initialfile='project.json', filetypes=[tuple(x) for x in cfg['filetypes']])\n"
        "else:\n"
        "    path = filedialog.askopenfilename(title=cfg['title'], filetypes=[tuple(x) for x in cfg['filetypes']])\n"
        "root.destroy()\n"
        "print(path or '')\n"
    )
    payload = json.dumps({"title": title, "filetypes": filetypes, "save": is_save})
    res = subprocess.run(
        [sys.executable, "-c", script, payload],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or "tkinter no disponible")
    chosen = res.stdout.strip()
    return chosen or None


def _pick_with_powershell(kind: str) -> str | None:
    title, ps_filter = _PS_FILTERS.get(kind, _PS_FILTERS["any"])
    if kind == "project_save":
        ps_script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$d = New-Object System.Windows.Forms.SaveFileDialog; "
            f"$d.Title = '{title}'; "
            f"$d.Filter = '{ps_filter}'; "
            "$d.DefaultExt = 'json'; "
            "$d.FileName = 'project.json'; "
            "$r = $d.ShowDialog(); "
            "if ($r -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $d.FileName }"
        )
    else:
        ps_script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$d = New-Object System.Windows.Forms.OpenFileDialog; "
            f"$d.Title = '{title}'; "
            f"$d.Filter = '{ps_filter}'; "
            "$r = $d.ShowDialog(); "
            "if ($r -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $d.FileName }"
        )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or "PowerShell OpenFileDialog falló")
    chosen = res.stdout.strip()
    return chosen or None


def pick_local_file(kind: str = "any") -> str | None:
    """Abre el selector nativo del sistema y devuelve la ruta elegida o None si se cancela."""
    normalized = kind if kind in _TK_FILTERS else "any"
    try:
        return _pick_with_tkinter(normalized)
    except Exception as tk_exc:
        if platform.system() == "Windows":
            try:
                return _pick_with_powershell(normalized)
            except Exception as ps_exc:
                raise VidEditError(
                    f"No se pudo abrir el selector nativo de archivos ({ps_exc}). "
                    "Usa el botón «Subir archivo» o pega la ruta local directamente."
                ) from ps_exc
        raise VidEditError(
            f"No se pudo abrir el selector nativo de archivos en este entorno ({tk_exc}). "
            "Usa el botón «Subir archivo» o pega la ruta local directamente."
        ) from tk_exc
