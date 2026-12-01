from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse
import tkinter as tk
from tkinter import messagebox, ttk

from eaglermate.bridge import EaglerMateBridgeServer
from eaglermate.browser_host import HiddenClientProcess, launch_hidden_client
from eaglermate.runtime import EaglerForgeRuntime


GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"


class EaglerMateApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("EaglerMate — servidor local")
        self.root.geometry("650x560")
        self.root.minsize(590, 510)
        self.root.configure(bg="#101522")

        self.bridge: EaglerMateBridgeServer | None = None
        self.client_process: HiddenClientProcess | None = None
        self.api_key_memory = ""
        self.game_history: list[dict[str, str]] = []
        self.game_chat_lock = threading.Lock()
        self.last_game_reply_at = 0.0
        self.welcome_sent = False
        self.connecting = False
        self.join_started_event = threading.Event()
        self.join_failed_event = threading.Event()
        self.join_failure_message = ""
        self.join_event_lock = threading.Lock()

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#101522")
        style.configure("TLabel", background="#101522", foreground="#e7ecf5", font=("Segoe UI", 10))
        style.configure("Muted.TLabel", foreground="#9aa8bd", font=("Segoe UI", 9))
        style.configure("Title.TLabel", foreground="#f4f7ff", font=("Segoe UI", 21, "bold"))
        style.configure("TEntry", fieldbackground="#1b2435", foreground="#f4f7ff")
        style.configure("TButton", padding=9, font=("Segoe UI", 9, "bold"))
        style.configure("Accent.TButton", background="#2563eb", foreground="white")
        style.map("Accent.TButton", background=[("active", "#1d4ed8")])

        outer = ttk.Frame(root, padding=24)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="EaglerMate", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="Seu companheiro de Eaglercraft 1.8",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(2, 20))

        ttk.Label(outer, text="Endereço do servidor Eaglercraft").pack(anchor="w")
        self.server_address = tk.StringVar(value="ws://127.0.0.1:25565/")
        self.server_entry = ttk.Entry(outer, textvariable=self.server_address)
        self.server_entry.pack(fill="x", pady=(6, 14))

        ttk.Label(outer, text="Groq API Key").pack(anchor="w")
        self.api_key = tk.StringVar()
        self.key_entry = ttk.Entry(outer, textvariable=self.api_key, show="•")
        self.key_entry.pack(fill="x", pady=(6, 8))

        ttk.Label(outer, text=f"Modelo: {MODEL}", style="Muted.TLabel").pack(
            anchor="w", pady=(0, 16)
        )

        actions = ttk.Frame(outer)
        actions.pack(fill="x")
        self.test_button = ttk.Button(
            actions,
            text="TESTAR GROQ",
            style="Accent.TButton",
            command=self.test_groq,
        )
        self.test_button.pack(side="left")

        self.connect_button = ttk.Button(
            actions,
            text="CONECTAR AO SERVIDOR",
            command=self.connect_to_world,
        )
        self.connect_button.pack(side="left", padx=(10, 0))

        self.disconnect_button = ttk.Button(
            actions,
            text="DESCONECTAR",
            command=self.disconnect,
            state="disabled",
        )
        self.disconnect_button.pack(side="left", padx=(10, 0))

        ttk.Separator(outer).pack(fill="x", pady=20)
        ttk.Label(outer, text="Status", style="Muted.TLabel").pack(anchor="w")
        self.status = tk.StringVar(value="Inicie o servidor local e informe o endereço.")
        ttk.Label(
            outer,
            textvariable=self.status,
            wraplength=580,
            justify="left",
        ).pack(anchor="w", pady=(5, 0))

        ttk.Label(
            outer,
            text=(
                "O EaglerMate entra no seu servidor Eaglercraft local como segundo "
                "jogador, em um navegador oculto. Não usa Shared Worlds, relays ou "
                "servidor externo. Endereço padrão: ws://127.0.0.1:25565/."
            ),
            style="Muted.TLabel",
            wraplength=580,
            justify="left",
        ).pack(anchor="w", side="bottom", pady=(18, 0))

        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def connect_to_world(self) -> None:
        server_address = self.server_address.get().strip()
        key = self.api_key.get().strip()

        parsed = urlparse(server_address)
        if parsed.scheme not in ("ws", "wss") or not parsed.hostname:
            messagebox.showwarning(
                "EaglerMate",
                "Informe um endereço WebSocket válido, por exemplo ws://127.0.0.1:25565/.",
            )
            return
        try:
            if parsed.port is not None and not 1 <= parsed.port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showwarning("EaglerMate", "A porta do servidor é inválida.")
            return
        if not key:
            messagebox.showwarning("EaglerMate", "Insira sua Groq API Key.")
            return
        if self.connecting:
            return
        if self.bridge and self.bridge.running:
            messagebox.showinfo("EaglerMate", "Já existe uma sessão local ativa.")
            return

        self.api_key_memory = key
        self.game_history.clear()
        self.welcome_sent = False
        self.connecting = True
        self.join_started_event.clear()
        self.join_failed_event.clear()
        with self.join_event_lock:
            self.join_failure_message = ""
        self.connect_button.configure(state="disabled")
        self.test_button.configure(state="disabled")
        self.status.set("Preparando a sessão oculta do jogador EaglerMate...")
        threading.Thread(
            target=self._prepare_and_launch,
            args=(server_address,),
            name="EaglerMateConnect",
            daemon=True,
        ).start()

    def _prepare_and_launch(self, server_address: str) -> None:
        bridge: EaglerMateBridgeServer | None = None
        try:
            bridge = EaglerMateBridgeServer(
                server_address=server_address,
                on_chat=self._on_game_chat,
                on_status=self._on_bridge_status,
            )
            bridge.start()
            self.bridge = bridge

            runtime = EaglerForgeRuntime(progress=self._set_status_threadsafe)
            client_path = runtime.prepare(bridge.mod_url)
            bridge.set_client_html(client_path)

            self._set_status_threadsafe("Iniciando o jogador em segundo plano, sem abrir outra janela...")
            client_process = launch_hidden_client(bridge.client_url)
            self.client_process = client_process
            deadline = time.monotonic() + 180
            while not self.join_started_event.wait(timeout=0.25):
                if self.join_failed_event.is_set():
                    with self.join_event_lock:
                        detail = self.join_failure_message
                    raise RuntimeError(detail or "O cliente não conseguiu iniciar o Shared Worlds.")
                if client_process.process.poll() is not None:
                    details = client_process.error_text()
                    raise RuntimeError(
                        "O navegador oculto encerrou antes de iniciar a conexão. " +
                        (details or "Verifique se Edge, Brave ou Chrome está atualizado.")
                    )
                if time.monotonic() >= deadline:
                    details = client_process.error_text()
                    raise RuntimeError(
                        "O EaglerMate não entrou no servidor em até 3 minutos. "
                        "Confirme se o servidor está ligado e se o endereço está correto. " +
                        (details or "Consulte o log local do EaglerMate.")
                    )

            if client_process.process.poll() is not None:
                raise RuntimeError("O navegador oculto encerrou durante a inicialização.")

            self.root.after(0, self._connection_started)
        except Exception as exc:
            process = self.client_process
            self.client_process = None
            if process is not None:
                process.stop()
            if bridge is not None:
                bridge.stop()
            self.bridge = None
            self.root.after(0, lambda message=str(exc): self._connection_failed(message))

    def _connection_started(self) -> None:
        self.connecting = False
        self.connect_button.configure(state="disabled")
        self.disconnect_button.configure(state="normal")
        self.test_button.configure(state="normal")
        self.status.set(
            "EaglerMate entrou no servidor local."
        )

    def _connection_failed(self, message: str) -> None:
        self.connecting = False
        self.join_started_event.clear()
        self.join_failed_event.clear()
        self.connect_button.configure(state="normal")
        self.disconnect_button.configure(state="disabled")
        self.test_button.configure(state="normal")
        self.status.set("Falha ao iniciar: " + message[:700])
        messagebox.showerror("EaglerMate — falha ao conectar", message[:1800])

    def _set_status_threadsafe(self, value: str) -> None:
        try:
            self.root.after(0, lambda: self.status.set(value))
        except tk.TclError:
            pass

    def _on_bridge_status(self, value: str) -> None:
        if value == "EaglerMate entrou no mundo.":
            self.join_started_event.set()
        elif value.startswith((
            "Falha ao conectar ao Shared World:",
            "Não foi possível",
            "Falha ao iniciar",
            "O cliente não conseguiu",
        )):
            with self.join_event_lock:
                self.join_failure_message = value
            self.join_failed_event.set()

        self._set_status_threadsafe(value)
        if value == "EaglerMate entrou no mundo." and not self.welcome_sent:
            self.welcome_sent = True
            bridge = self.bridge
            if bridge is not None:
                bridge.send_chat("EaglerMate online! Use @EaglerMate para conversar comigo.")

    def _on_game_chat(self, event: dict[str, object]) -> None:
        raw_message = str(event.get("message", "")).strip()
        visible_message = re.sub(r"\u00a7.", "", raw_message)
        if "@eaglermate" not in visible_message.casefold():
            return

        current = time.monotonic()
        if current - self.last_game_reply_at < 4:
            return
        if not self.game_chat_lock.acquire(blocking=False):
            return
        self.last_game_reply_at = current

        state = event.get("state")
        if not isinstance(state, dict):
            state = {}
        threading.Thread(
            target=self._answer_game_chat,
            args=(visible_message, state),
            name="EaglerMateGroqChat",
            daemon=True,
        ).start()

    def _answer_game_chat(self, message: str, state: dict[str, object]) -> None:
        try:
            key = self.api_key_memory
            if not key:
                return

            clean_message = re.sub(r"@eaglermate", "", message, flags=re.IGNORECASE).strip()
            if not clean_message:
                clean_message = "Você está aí?"
            world_context = json.dumps(state, ensure_ascii=False)[:4000]

            system_prompt = (
                "Você é EaglerMate, um companheiro que está dentro de um mundo "
                "Minecraft EaglercraftX 1.8. Responda em português brasileiro, de "
                "forma natural e curta, como uma mensagem de chat. Limite a resposta "
                "a 180 caracteres. Use o estado do jogador como contexto, mas nunca "
                "invente ações realizadas no jogo nem diga que se moveu, construiu "
                "ou pegou itens se isso não ocorreu. O jogador precisa mencionar "
                "@EaglerMate para receber uma resposta."
            )
            user_prompt = (
                f"Estado atual recebido do cliente: {world_context}\n"
                f"Mensagem recebida no chat: {clean_message}"
            )
            previous = self.game_history[-8:]
            payload = {
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    *previous,
                    {"role": "user", "content": user_prompt},
                ],
                "max_completion_tokens": 180,
                "temperature": 0.7,
            }
            request = urllib.request.Request(
                GROQ_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                    "User-Agent": "EaglerMate/1.0.0-preview",
                },
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=40) as response:
                result = json.loads(response.read().decode("utf-8"))

            answer = result["choices"][0]["message"]["content"]
            if not isinstance(answer, str) or not answer.strip():
                raise RuntimeError("A Groq retornou uma resposta vazia.")
            answer = " ".join(answer.split()).strip()[:220]

            self.game_history.extend([
                {"role": "user", "content": clean_message[:500]},
                {"role": "assistant", "content": answer},
            ])
            self.game_history = self.game_history[-12:]

            bridge = self.bridge
            if bridge is not None and bridge.running:
                bridge.send_chat(answer)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:400]
            self._set_status_threadsafe(f"Groq retornou HTTP {exc.code}: {detail}")
        except Exception as exc:
            self._set_status_threadsafe(f"Erro ao responder no chat: {exc}")
        finally:
            self.game_chat_lock.release()

    def disconnect(self) -> None:
        process = self.client_process
        self.client_process = None
        if process is not None:
            process.stop()
        bridge = self.bridge
        self.bridge = None
        if bridge is not None:
            bridge.stop()
        self.api_key_memory = ""
        self.game_history.clear()
        self.welcome_sent = False
        self.connecting = False
        self.connect_button.configure(state="normal")
        self.disconnect_button.configure(state="disabled")
        self.test_button.configure(state="normal")
        self.status.set("Sessão encerrada.")

    def test_groq(self) -> None:
        key = self.api_key.get().strip()
        if not key:
            messagebox.showwarning("EaglerMate", "Insira sua Groq API Key.")
            return

        self.test_button.configure(state="disabled")
        self.status.set("Testando conexão com a Groq...")
        threading.Thread(target=self._groq_request, args=(key,), daemon=True).start()

    def _groq_request(self, key: str) -> None:
        payload = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": "Responda em português brasileiro, de forma breve."},
                {"role": "user", "content": "Responda somente: Groq conectada."},
            ],
            "max_completion_tokens": 80,
        }
        request = urllib.request.Request(
            GROQ_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "User-Agent": "EaglerMate/1.0.0-preview",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))
            answer = result["choices"][0]["message"]["content"]
            self._set_status_threadsafe(f"Groq conectada. Resposta: {answer}")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            self._set_status_threadsafe(f"Erro HTTP {exc.code}: {detail}")
        except Exception as exc:
            self._set_status_threadsafe(f"Falha ao conectar à Groq: {exc}")
        finally:
            try:
                self.root.after(0, lambda: self.test_button.configure(state="normal"))
            except tk.TclError:
                pass

    def close(self) -> None:
        self.disconnect()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    EaglerMateApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
