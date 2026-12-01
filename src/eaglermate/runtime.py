from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Callable


CLIENT_URL = (
    "https://github.com/Eaglercraft-Archive/unminified-eaglercraft-builds/"
    "releases/download/u53/EaglercraftX_1.8_Offline_International.html"
)
CLIENT_SHA256 = "99ec400989a365f588f1d22ba4c6645619f5b296bf0d9c9005a909e1a8f0c83d"
CLIENT_SIZE = 71_572_063
INJECTOR_PACKAGE = "eaglerforgeinjector@2.7.97"


def runtime_directory() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        return root / "EaglerMate" / "runtime"
    return Path.home() / ".local" / "share" / "eaglermate" / "runtime"


class EaglerForgeRuntime:
    """Downloads an unminified client, injects ModAPI, and adds the local bridge mod."""

    def __init__(self, progress: Callable[[str], None] | None = None) -> None:
        self.progress = progress or (lambda _message: None)
        self.directory = runtime_directory()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.source_path = self.directory / "EaglercraftX_1.8_Offline_International.html"
        self.injected_path = self.directory / "EaglercraftX_EaglerForge.html"
        self.session_path = self.directory / "EaglerMate_Client.html"

    @staticmethod
    def _find_node_tools() -> tuple[str, str, bool]:
        bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        node_name = "node.exe" if os.name == "nt" else "node"
        bundled_node = bundle_root / "runtime" / "node" / node_name
        bundled_cli = (
            bundle_root / "runtime" / "eaglerforge" / "node_modules"
            / "eaglerforgeinjector" / "cli.js"
        )
        if bundled_node.is_file() and bundled_cli.is_file():
            return str(bundled_node), str(bundled_cli), True

        node = shutil.which("node") or shutil.which("node.exe")
        npx = shutil.which("npx") or shutil.which("npx.cmd")
        if not node:
            raise RuntimeError(
                "Este pacote não contém o runtime Node.js e nenhum Node foi encontrado. "
                "Reinstale o EaglerMate Preview ou instale Node.js LTS: https://nodejs.org/"
            )
        if not npx:
            raise RuntimeError(
                "O Node.js foi encontrado, mas npm/npx não está disponível no PATH."
            )
        return node, npx, False

    def _valid_source(self, path: Path) -> bool:
        if not path.is_file() or path.stat().st_size != CLIENT_SIZE:
            return False
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest().lower() == CLIENT_SHA256

    def _download_source(self) -> None:
        if self._valid_source(self.source_path):
            self.progress("Cliente Eaglercraft já está no computador.")
            return

        self.progress("Baixando o cliente EaglercraftX compatível (cerca de 72 MB)...")
        temporary = self.source_path.with_suffix(".html.download")
        digest = hashlib.sha256()
        received = 0
        request = urllib.request.Request(
            CLIENT_URL,
            headers={"User-Agent": "EaglerMate/1.0.0-preview"},
        )
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                with temporary.open("wb") as output:
                    while True:
                        block = response.read(1024 * 1024)
                        if not block:
                            break
                        received += len(block)
                        digest.update(block)
                        output.write(block)
                        self.progress(
                            f"Baixando cliente EaglercraftX: "
                            f"{min(100, int(received * 100 / CLIENT_SIZE))}%"
                        )
            if received != CLIENT_SIZE or digest.hexdigest().lower() != CLIENT_SHA256:
                raise RuntimeError(
                    "O arquivo do cliente Eaglercraft não passou pela verificação "
                    "de integridade. O download foi descartado."
                )
            temporary.replace(self.source_path)
        except Exception:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            raise

    def _inject_modapi(self, node: str, runner: str, bundled: bool) -> None:
        if self.injected_path.is_file() and self.injected_path.stat().st_size > 10_000_000:
            self.progress("Cliente com ModAPI já preparado.")
            return

        self.progress("Preparando o cliente com EaglerForge ModAPI...")
        if bundled:
            command = [
                node,
                runner,
                str(self.source_path),
                str(self.injected_path),
                "/eaglerforge",
            ]
        else:
            command = [
                runner,
                "--yes",
                "--package",
                INJECTOR_PACKAGE,
                "--package",
                "@xmldom/xmldom@0.9.8",
                "efi",
                str(self.source_path),
                str(self.injected_path),
                "/eaglerforge",
            ]
        environment = os.environ.copy()
        environment["NODE_OPTIONS"] = "--max-old-space-size=2048"

        try:
            if not bundled and os.name == "nt" and runner.lower().endswith((".cmd", ".bat")):
                rendered = subprocess.list2cmdline(command)
                completed = subprocess.run(
                    rendered,
                    shell=True,
                    cwd=self.directory,
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=900,
                    check=False,
                )
            else:
                completed = subprocess.run(
                    command,
                    shell=False,
                    cwd=self.directory,
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=900,
                    check=False,
                )
        except subprocess.TimeoutExpired:
            raise RuntimeError(
                "A preparação do cliente passou do limite de 15 minutos. "
                "Feche programas pesados e tente novamente."
            ) from None
        except OSError as exc:
            raise RuntimeError(f"Não foi possível iniciar o EaglerForge Injector: {exc}") from None

        if completed.returncode != 0 or not self.injected_path.is_file():
            detail = (completed.stderr or completed.stdout or "").strip()
            detail = detail[-1800:] if detail else "O injector não gerou o arquivo de saída."
            raise RuntimeError(
                "Não foi possível preparar o cliente Eaglercraft com ModAPI.\n" + detail
            )

    def _make_session_client(self, mod_url: str, join_code: str) -> Path:
        self.progress("Configurando a ponte do EaglerMate no cliente...")
        html = self.injected_path.read_text(encoding="utf-8", errors="strict")
        mod_options = (
            "window.eaglercraftXOpts = window.eaglercraftXOpts || {};\n"
            "window.eaglercraftXOpts.noInitialModGui = true;\\n"
            "window.__EAGLERMATE_JOIN_CODE__ = " + json.dumps(join_code) + ";\n"
            "window.eaglercraftXOpts.relays = (window.eaglercraftXOpts.relays && window.eaglercraftXOpts.relays.length) ? window.eaglercraftXOpts.relays : ["
            '{"addr":"wss://relay.deev.is/","comment":"EaglerMate relay 1","primary":true},'
            '{"addr":"wss://relay.lax1dude.net/","comment":"EaglerMate relay 2","primary":false},'
            '{"addr":"wss://relay.shhnowisnottheti.me/","comment":"EaglerMate relay 3","primary":false}'
            "];\n"
            "window.eaglercraftXOpts.Mods = (window.eaglercraftXOpts.Mods || []).concat(["
            + json.dumps(mod_url)
            + "]);\n"
        )
        injection = "<script>\n" + mod_options + "\n</script>\n"

        # EaglercraftX reads eaglercraftXOpts before the TeaVM client is started.
        options_match = re.search(r"window\s*\.\s*eaglercraftXOpts\s*=", html)
        if options_match:
            script_end = html.find("</script>", options_match.start())
            if script_end < 0:
                raise RuntimeError(
                    "O cliente Eaglercraft tem uma configuração eaglercraftXOpts "
                    "incompleta e não pôde ser preparado."
                )
            html = html[:script_end] + "\n" + mod_options + "\n" + html[script_end:]
        else:
            head_end = html.lower().find("</head>")
            if head_end < 0:
                raise RuntimeError("O HTML do cliente Eaglercraft não possui a seção <head>.")
            html = html[:head_end] + injection + html[head_end:]

        self.session_path.write_text(html, encoding="utf-8", newline="\n")
        return self.session_path

    def prepare(self, mod_url: str, join_code: str) -> Path:
        node, runner, bundled = self._find_node_tools()
        self._download_source()
        self._inject_modapi(node, runner, bundled)
        return self._make_session_client(mod_url, join_code)
