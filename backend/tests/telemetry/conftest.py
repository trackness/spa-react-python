import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import APIRouter, FastAPI

from app.logging import configure_logging
from app.main import create_app
from app.telemetry.logging import add_trace_context


@pytest.fixture
def telemetry_apps(settings, monkeypatch):
    stream = io.StringIO()
    built: list[FastAPI] = []

    def build(*routers: APIRouter, **env: str) -> FastAPI:
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        app = create_app(settings)
        built.append(app)
        for router in routers:
            app.include_router(router)
        # create_app points the handler back at stdout.
        configure_logging(settings.log_level, stream, processors=[add_trace_context])
        return app

    def lines() -> list[dict[str, Any]]:
        return [json.loads(line) for line in stream.getvalue().splitlines()]

    yield SimpleNamespace(build=build, lines=lines)
    for app in built:
        app.state.engine.dispose()
        app.state.read_engine.dispose()


@pytest.fixture
def upstream():
    headers: list[dict[str, str]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            headers.append(
                {name.lower(): value for name, value in self.headers.items()}
            )
            body = b"{}"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield SimpleNamespace(url=f"http://127.0.0.1:{server.server_port}", headers=headers)
    server.shutdown()
    server.server_close()
