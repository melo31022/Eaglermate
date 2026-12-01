from __future__ import annotations

import os
import signal
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import IO


@dataclass
class HiddenClientProcess:
    process: subprocess.Popen[bytes]
    log_path: Path
    log_stream: IO[bytes]

    def stop(self) -> None:
        process = self.process
        if process.poll() is not None:
            self.log_stream.close()
            return

        if os.name == "nt":
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=8,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                process.kill()
        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=5)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self.log_stream.close()

    def error_text(self) -> str:
        try:
            self.log_stream.flush()
            return self.log_path.read_text(encoding="utf-8", errors="replace")[-2400:]
        except OSError:
            return ""


def _windows_candidates() -> list[Path]:
    roots = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")),
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")),
        Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")),
    ]
    relative = [
        Path("Microsoft/Edge/Application/msedge.exe"),
        Path("BraveSoftware/Brave-Browser/Application/brave.exe"),
        Path("Google/Chrome/Application/chrome.exe"),
    ]
    candidates: list[Path] = []
    for root in roots:
        for rel in relative:
            candidates.append(root / rel)
    return candidates


def find_browser() -> str:
    override = os.environ.get("EAGLERMATE_BROWSER", "").strip().strip('"')
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file():
            return str(candidate)
        found = shutil.which(override)
        if found:
            return found
        raise RuntimeError("EAGLERMATE_BROWSER aponta para um navegador inexistente.")

    if os.name == "nt":
        for candidate in _windows_candidates():
            if candidate.is_file():
                return str(candidate)

    for name in (
        "msedge",
        "msedge.exe",
        "brave",
        "brave-browser",
        "chrome",
        "google-chrome",
        "chromium",
        "chromium-browser",
    ):
        found = shutil.which(name)
        if found:
            return found

    raise RuntimeError(
        "Não encontrei Microsoft Edge, Brave ou Google Chrome instalado. "
        "O EaglerMate usa o navegador em modo oculto para manter um segundo jogador "
        "conectado sem abrir outra janela do Minecraft."
    )


def browser_profile_directory() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        return root / "EaglerMate" / "BotBrowserProfile"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "EaglerMate" / "BotBrowserProfile"
    return Path.home() / ".local" / "share" / "eaglermate" / "BotBrowserProfile"


def launch_hidden_client(url: str) -> HiddenClientProcess:
    browser = find_browser()
    profile = browser_profile_directory()
    profile.mkdir(parents=True, exist_ok=True)

    log_path = profile.parent / "headless-client.log"
    log_stream = log_path.open("ab", buffering=0)

    command = [
        browser,
        "--headless=new",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-default-apps",
        "--disable-extensions",
        "--disable-sync",
        "--disable-background-timer-throttling",
        "--disable-renderer-backgrounding",
        "--disable-backgrounding-occluded-windows",
        "--enable-webgl",
        "--enable-unsafe-swiftshader",
        "--use-gl=angle",
        "--use-angle=swiftshader",
        "--autoplay-policy=no-user-gesture-required",
        "--mute-audio",
        "--hide-scrollbars",
        "--window-size=960,540",
        f"--user-data-dir={profile}",
        f"--app={url}",
    ]

    creationflags = 0
    popen_options: dict[str, object] = {}
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        popen_options["creationflags"] = creationflags
    else:
        popen_options["start_new_session"] = True

    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=log_stream,
            stderr=subprocess.STDOUT,
            close_fds=(os.name != "nt"),
            **popen_options,
        )
    except OSError as exc:
        log_stream.close()
        raise RuntimeError(f"Não foi possível iniciar o navegador oculto: {exc}") from None

    return HiddenClientProcess(process=process, log_path=log_path, log_stream=log_stream)
