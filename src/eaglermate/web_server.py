from __future__ import annotations

import json
import re
import secrets
import threading
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

MODEL = "openai/gpt-oss-120b"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
WEB_DIR = Path(__file__).resolve().parent / "web"
MAX_BODY = 32_000


class RuntimeState:
    """Secrets and conversation history live only for this process."""

    def __init__(self) -> None:
        self.token = secrets.token_urlsafe(32)
        self.api_key = ""
        self.history: list[dict[str, str]] = []
        self.lock = threading.Lock()
        self.stop_event = threading.Event()


def _safe_error(value: str) -> str:
    value = re.sub(r"gsk_[A-Za-z0-9_-]+", "[redacted]", value)
    return value[:600]


def _groq_completion(api_key: str, messages: list[dict[str, str]]) -> str:
    payload = {
        "model": MODEL,
        "messages": messages,
        "max_completion_tokens": 450,
        "temperature": 0.7,
    }
    request = urllib.request.Request(
        GROQ_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "EaglerMate/0.2.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.loads(response.read().decode("utf-8"))
        answer = result["choices"][0]["message"]["content"]
        if not isinstance(answer, str):
            raise ValueError("Invalid completion content")
        return answer.strip()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Groq retornou HTTP {exc.code}: {_safe_error(detail)}"
        ) from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Não foi possível alcançar a Groq: {exc.reason}") from None
    except (KeyError, IndexError, TypeError, ValueError):
        raise RuntimeError("A Groq retornou uma resposta inesperada.") from None


def make_handler(state: RuntimeState):
    class Handler(BaseHTTPRequestHandler):
        server_version = "EaglerMateLocal/0.2"

        def log_message(self, fmt: str, *args: Any) -> None:
            # Never log request bodies, API keys, invite codes, or chat messages.
            return

        def _send(self, status: int, content_type: str, data: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _json(self, status: int, value: dict[str, Any]) -> None:
            self._send(
                status,
                "application/json; charset=utf-8",
                json.dumps(value, ensure_ascii=False).encode("utf-8"),
            )

        def _authorized(self) -> bool:
            expected_origin = f"http://127.0.0.1:{self.server.server_port}"
            origin = self.headers.get("Origin")
            if origin and origin != expected_origin:
                return False
            supplied = self.headers.get("X-EaglerMate-Token", "")
            return secrets.compare_digest(supplied, state.token)

        def do_GET(self) -> None:
            if self.path == "/":
                try:
                    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
                    html = html.replace("__SESSION_TOKEN__", state.token)
                    self._send(200, "text/html; charset=utf-8", html.encode("utf-8"))
                except OSError:
                    self._json(500, {"error": "Arquivos da interface não encontrados."})
                return

            assets = {
                "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                "/style.css": ("style.css", "text/css; charset=utf-8"),
            }
            asset = assets.get(self.path)
            if asset:
                try:
                    self._send(200, asset[1], (WEB_DIR / asset[0]).read_bytes())
                except OSError:
                    self._json(404, {"error": "Arquivo da interface não encontrado."})
                return

            if self.path == "/api/health":
                self._json(200, {"ok": True, "model": MODEL})
                return

            self._json(404, {"error": "Rota não encontrada."})

        def do_POST(self) -> None:
            if not self._authorized():
                self._json(403, {"error": "Sessão local inválida. Reabra o EaglerMate."})
                return

            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length <= 0 or length > MAX_BODY:
                self._json(413, {"error": "Tamanho de solicitação inválido."})
                return
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._json(400, {"error": "JSON inválido."})
                return
            if not isinstance(payload, dict):
                self._json(400, {"error": "Formato de solicitação inválido."})
                return

            if self.path == "/api/config":
                key = str(payload.get("api_key", "")).strip()
                if not key or len(key) > 300:
                    self._json(400, {"error": "Informe uma Groq API Key válida."})
                    return
                with state.lock:
                    state.api_key = key
                    state.history.clear()
                self._json(200, {"ok": True, "model": MODEL})
                return

            if self.path == "/api/groq/test":
                with state.lock:
                    key = state.api_key
                if not key:
                    self._json(400, {"error": "Configure a Groq API Key primeiro."})
                    return
                try:
                    answer = _groq_completion(
                        key,
                        [
                            {"role": "system", "content": "Responda em português brasileiro."},
                            {"role": "user", "content": "Responda somente: Groq conectada."},
                        ],
                    )
                    self._json(200, {"ok": True, "answer": answer})
                except RuntimeError as exc:
                    self._json(502, {"error": str(exc)})
                return

            if self.path == "/api/groq/chat":
                message = str(payload.get("message", "")).strip()
                if not message or len(message) > 2_000:
                    self._json(400, {"error": "A mensagem deve ter entre 1 e 2000 caracteres."})
                    return
                with state.lock:
                    key = state.api_key
                    history = list(state.history)
                if not key:
                    self._json(400, {"error": "Configure a Groq API Key primeiro."})
                    return
                messages = [
                    {
                        "role": "system",
                        "content": (
                            "Você é EaglerMate, companheiro de Minecraft Eaglercraft 1.8. "
                            "Converse em português brasileiro, com respostas naturais e breves. "
                            "Não afirme executar ações do jogo que ainda não estejam implementadas."
                        ),
                    },
                    *history,
                    {"role": "user", "content": message},
                ]
                try:
                    answer = _groq_completion(key, messages)
                    with state.lock:
                        state.history = (
                            history
                            + [
                                {"role": "user", "content": message},
                                {"role": "assistant", "content": answer},
                            ]
                        )[-24:]
                    self._json(200, {"ok": True, "answer": answer})
                except RuntimeError as exc:
                    self._json(502, {"error": str(exc)})
                return

            if self.path == "/api/shutdown":
                self._json(200, {"ok": True})
                state.stop_event.set()
                return

            self._json(404, {"error": "Rota não encontrada."})

    return Handler


def main() -> None:
    state = RuntimeState()
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    server.daemon_threads = True
    url = f"http://127.0.0.1:{server.server_port}/"
    thread = threading.Thread(
        target=server.serve_forever, name="EaglerMateHTTP", daemon=True
    )
    thread.start()

    if not webbrowser.open(url, new=1, autoraise=True):
        print(f"Abra o EaglerMate no navegador: {url}")

    try:
        state.stop_event.wait()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
        with state.lock:
            state.api_key = ""
            state.history.clear()


if __name__ == "__main__":
    main()
