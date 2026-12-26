"""Lanzador local de Uvicorn en 127.0.0.1 (modo CLI y servidor de medios en segundo plano para MCP App)."""

from pathlib import Path
import socket
import threading
import time
import webbrowser

import uvicorn

from videdit.core.history import ProjectSession
from videdit.mcp_server.jobs import RenderJobManager
from videdit.server.app import create_web_app


def pick_free_port(host: str = "127.0.0.1", preferred: int = 8765) -> int:
    """Devuelve el puerto preferido si está libre o un puerto efímero disponible en 127.0.0.1."""
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, port))
                return int(sock.getsockname()[1])
            except OSError:
                continue
    return preferred


class LocalMediaServer:
    """Servidor FastAPI/Uvicorn ligero en hilo daemon para servir medios a la MCP App."""

    def __init__(
        self,
        session: ProjectSession,
        job_manager: RenderJobManager,
        host: str = "127.0.0.1",
        port: int | None = None,
    ) -> None:
        self.session = session
        self.job_manager = job_manager
        self.host = host
        self.port = port or pick_free_port(host=host, preferred=8765)
        self._started = False
        self._lock = threading.Lock()
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def ws_origin(self) -> str:
        return f"ws://{self.host}:{self.port}"

    def ensure_started(self) -> str:
        with self._lock:
            if self._started:
                return self.base_url
            app = create_web_app(self.session, job_manager=self.job_manager)
            config = uvicorn.Config(
                app,
                host=self.host,
                port=self.port,
                log_level="error",
                access_log=False,
            )
            self._server = uvicorn.Server(config)
            self._thread = threading.Thread(
                target=self._server.run,
                name=f"videdit-media-{self.port}",
                daemon=True,
            )
            self._thread.start()
            # Breve espera hasta que Uvicorn acepte conexiones
            for _ in range(30):
                if self._server.started:
                    break
                time.sleep(0.05)
            self._started = True
            return self.base_url


def run_ui_server(
    project_path: Path,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
) -> None:
    """Arranca el servidor local de la UI en primer plano para `videdit ui`."""
    session = ProjectSession()
    session.open(project_path)
    actual_port = pick_free_port(host=host, preferred=port)
    url = f"http://{host}:{actual_port}"
    app = create_web_app(session)

    print(f"Editor visual videdit disponible en: {url}")
    print(f"Proyecto abierto: {project_path.resolve()}")
    print("Pulsa Ctrl+C para detener el servidor.")

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    uvicorn.run(app, host=host, port=actual_port, log_level="warning")
