from __future__ import annotations

import json
import secrets
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlencode, urlparse


class EaglerMateBridgeServer:
    """Loopback-only HTTP bridge between the EaglerForge mod and EaglerMate."""

    def __init__(
        self,
        on_chat: Callable[[dict[str, Any]], None] | None = None,
        on_status: Callable[[str], None] | None = None,
        server_address: str = "ws://127.0.0.1:25565/",
    ) -> None:
        self.token = secrets.token_urlsafe(32)
        self.on_chat = on_chat
        self.on_status = on_status
        self.server_address = server_address
        self.client_html: Path | None = None
        self._lock = threading.RLock()
        self._commands: deque[dict[str, Any]] = deque(maxlen=64)
        self._last_command_id = 0
        self._world_state: dict[str, Any] = {"connected": False}
        self._own_messages: deque[str] = deque(maxlen=32)
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._httpd is not None

    @property
    def origin(self) -> str:
        if self._httpd is None:
            raise RuntimeError("Bridge server is not started")
        return f"http://127.0.0.1:{self._httpd.server_port}"

    @property
    def client_url(self) -> str:
        query = urlencode({"token": self.token, "server": self.server_address})
        return f"{self.origin}/client?{query}"

    @property
    def mod_url(self) -> str:
        return f"{self.origin}/mod.js?token={self.token}"

    def start(self) -> None:
        if self._httpd is not None:
            return
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "EaglerMateBridge/1.0"

            def log_message(self, fmt: str, *args: Any) -> None:
                # Query strings contain the per-session secret. Never log URLs.
                return

            def _send(self, code: int, content_type: str, payload: bytes) -> None:
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def _json(self, code: int, value: dict[str, Any]) -> None:
                payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
                self._send(code, "application/json; charset=utf-8", payload)

            def _authorized(self) -> bool:
                parsed = urlparse(self.path)
                supplied = parse_qs(parsed.query).get("token", [""])[0]
                return secrets.compare_digest(supplied, bridge.token)

            def do_OPTIONS(self) -> None:
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("Access-Control-Max-Age", "600")
                self.end_headers()

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                if parsed.path == "/":
                    page = (
                        "<!doctype html><meta charset='utf-8'>"
                        "<title>EaglerMate Bridge</title>"
                        "<h2>EaglerMate local bridge</h2>"
                        "<p>Este serviço só conecta o cliente Eaglercraft ao aplicativo local.</p>"
                        "<p>Abra o cliente pelo próprio EaglerMate.</p>"
                    ).encode("utf-8")
                    self._send(200, "text/html; charset=utf-8", page)
                    return

                if parsed.path == "/client":
                    if not self._authorized():
                        self._json(403, {"error": "Sessão local inválida."})
                        return
                    client_path = bridge.client_html
                    if client_path is None or not client_path.is_file():
                        self._json(503, {"error": "Cliente Eaglercraft ainda não preparado."})
                        return
                    try:
                        content = client_path.read_bytes()
                    except OSError:
                        self._json(500, {"error": "Não foi possível abrir o cliente local."})
                        return
                    self._send(200, "text/html; charset=utf-8", content)
                    return

                if parsed.path == "/mod.js":
                    if not self._authorized():
                        self._send(403, "text/plain; charset=utf-8", b"Forbidden")
                        return
                    mod_path = Path(__file__).resolve().parent / "eaglermate_bridge.js"
                    try:
                        source = mod_path.read_text(encoding="utf-8")
                    except OSError:
                        self._send(500, "text/plain; charset=utf-8", b"Bridge mod missing")
                        return
                    source = source.replace("__BRIDGE_TOKEN__", bridge.token)
                    self._send(200, "text/javascript; charset=utf-8", source.encode("utf-8"))
                    return

                if parsed.path == "/bridge/poll":
                    if not self._authorized():
                        self._json(403, {"error": "Sessão local inválida."})
                        return
                    with bridge._lock:
                        commands = list(bridge._commands)
                        bridge._commands.clear()
                        state = dict(bridge._world_state)
                    self._json(200, {"ok": True, "commands": commands, "state": state})
                    return

                if parsed.path == "/bridge/health":
                    if not self._authorized():
                        self._json(403, {"error": "Sessão local inválida."})
                        return
                    self._json(200, {"ok": True, "protocol": 1})
                    return

                self._json(404, {"error": "Rota não encontrada."})

            def do_POST(self) -> None:
                parsed = urlparse(self.path)
                if parsed.path != "/bridge/event" or not self._authorized():
                    self._json(403, {"error": "Sessão local inválida."})
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    length = 0
                if length <= 0 or length > 32_768:
                    self._json(413, {"error": "Evento muito grande ou vazio."})
                    return
                try:
                    event = json.loads(self.rfile.read(length).decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self._json(400, {"error": "JSON inválido."})
                    return
                if not isinstance(event, dict):
                    self._json(400, {"error": "Formato de evento inválido."})
                    return

                kind = event.get("kind")
                if kind == "world":
                    state = event.get("state")
                    if not isinstance(state, dict):
                        self._json(400, {"error": "Estado do mundo inválido."})
                        return
                    with bridge._lock:
                        was_connected = bool(bridge._world_state.get("connected"))
                        bridge._world_state = state
                    if not was_connected and bool(state.get("connected")) and bridge.on_status:
                        try:
                            bridge.on_status("EaglerMate entrou no mundo.")
                        except Exception:
                            pass
                    self._json(200, {"ok": True})
                    return

                if kind == "chat":
                    message = event.get("message")
                    if not isinstance(message, str) or not message.strip():
                        self._json(400, {"error": "Mensagem vazia."})
                        return
                    message = message.strip()[:500]
                    if bridge._is_own_message(message):
                        self._json(200, {"ok": True, "ignored": True})
                        return
                    if bridge.on_chat:
                        try:
                            bridge.on_chat({
                                "message": message,
                                "state": bridge.get_world_state(),
                            })
                        except Exception:
                            pass
                    self._json(200, {"ok": True})
                    return

                if kind == "profile":
                    if bridge.on_status:
                        try:
                            bridge.on_status("Perfil local EaglerMate configurado automaticamente.")
                        except Exception:
                            pass
                    self._json(200, {"ok": True})
                    return

                if kind == "ready":
                    if bridge.on_status:
                        try:
                            bridge.on_status("Cliente pronto; iniciando Shared Worlds.")
                        except Exception:
                            pass
                    self._json(200, {"ok": True})
                    return

                if kind == "connecting":
                    if bridge.on_status:
                        try:
                            bridge.on_status("Conectando ao Shared World pelo relay e WebRTC...")
                        except Exception:
                            pass
                    self._json(200, {"ok": True})
                    return

                if kind == "join_failed":
                    detail = event.get("message")
                    message = str(detail or "A conexão com o Shared World falhou.")[:400]
                    if bridge.on_status:
                        try:
                            bridge.on_status("Falha ao conectar ao Shared World: " + message)
                        except Exception:
                            pass
                    self._json(200, {"ok": True})
                    return

                if kind == "error":
                    detail = event.get("message")
                    if bridge.on_status:
                        try:
                            bridge.on_status(
                                str(detail or "O cliente não conseguiu iniciar a conexão.")[:500]
                            )
                        except Exception:
                            pass
                    self._json(200, {"ok": True})
                    return

                self._json(400, {"error": "Tipo de evento desconhecido."})

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            name="EaglerMateBridge",
            daemon=True,
        )
        self._thread.start()

    def set_client_html(self, path: Path) -> None:
        self.client_html = path.resolve()

    def get_world_state(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._world_state)

    def send_chat(self, message: str) -> None:
        clean = " ".join(str(message).split()).strip()
        if not clean:
            return
        clean = clean[:220]
        with self._lock:
            self._last_command_id += 1
            self._own_messages.append(clean)
            self._commands.append({
                "id": self._last_command_id,
                "type": "chat",
                "message": clean,
            })

    def _is_own_message(self, message: str) -> bool:
        normalized = " ".join(message.split()).strip()
        with self._lock:
            for own in list(self._own_messages):
                if normalized.endswith(own) or normalized == own:
                    self._own_messages.remove(own)
                    return True
        return False

    def stop(self) -> None:
        server = self._httpd
        self._httpd = None
        if server is not None:
            server.shutdown()
            server.server_close()
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=2)
        with self._lock:
            self._commands.clear()
            self._own_messages.clear()
            self._world_state = {"connected": False}
