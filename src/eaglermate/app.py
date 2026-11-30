from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
import tkinter as tk
from tkinter import messagebox, ttk


GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"


class EaglerMateApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("EaglerMate")
        self.root.geometry("620x470")
        self.root.minsize(560, 430)
        self.root.configure(bg="#101522")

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

        ttk.Label(outer, text="Código do Shared World").pack(anchor="w")
        self.world_code = tk.StringVar()
        self.code_entry = ttk.Entry(outer, textvariable=self.world_code)
        self.code_entry.pack(fill="x", pady=(6, 14))

        ttk.Label(outer, text="Groq API Key").pack(anchor="w")
        self.api_key = tk.StringVar()
        self.key_entry = ttk.Entry(outer, textvariable=self.api_key, show="•")
        self.key_entry.pack(fill="x", pady=(6, 8))

        ttk.Label(
            outer,
            text=f"Modelo: {MODEL}",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(0, 18))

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
            text="CONECTAR AO MUNDO",
            command=self.connection_notice,
        )
        self.connect_button.pack(side="left", padx=(10, 0))

        ttk.Separator(outer).pack(fill="x", pady=20)
        ttk.Label(outer, text="Status", style="Muted.TLabel").pack(anchor="w")
        self.status = tk.StringVar(value="Aguardando configuração.")
        ttk.Label(outer, textvariable=self.status, wraplength=550).pack(anchor="w", pady=(5, 0))

        ttk.Label(
            outer,
            text="Protótipo inicial: o teste da Groq funciona; a conexão Shared Worlds ainda está em desenvolvimento.",
            style="Muted.TLabel",
            wraplength=550,
        ).pack(anchor="w", side="bottom", pady=(18, 0))

    def connection_notice(self) -> None:
        code = self.world_code.get().strip()
        if not code:
            messagebox.showwarning("EaglerMate", "Insira o código do Shared World.")
            return
        messagebox.showinfo(
            "Conexão em desenvolvimento",
            "O código foi recebido. O cliente independente para Shared Worlds ainda está sendo desenvolvido; esta versão não entra no mundo.",
        )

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
                "User-Agent": "EaglerMate/0.1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))
            answer = result["choices"][0]["message"]["content"]
            self.root.after(0, lambda: self._set_status(f"Groq conectada. Resposta: {answer}"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            status = f"Erro HTTP {exc.code}: {detail}"
            self.root.after(0, lambda status=status: self._set_status(status))
        except Exception as exc:
            message = str(exc)
            status = f"Falha ao conectar à Groq: {message}"
            self.root.after(0, lambda status=status: self._set_status(status))
        finally:
            self.root.after(0, lambda: self.test_button.configure(state="normal"))

    def _set_status(self, value: str) -> None:
        self.status.set(value)


def main() -> None:
    root = tk.Tk()
    EaglerMateApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
