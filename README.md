# EaglerMate — Local Server Edition

EaglerMate is a local AI companion for EaglercraftX 1.8. It joins a dedicated Eaglercraft-compatible Minecraft server as a second player and replies to chat mentions using Groq.

**This branch is designed for one computer and two players: you and EaglerMate.** It does not require Oracle Cloud, a VPS, a public IP, a domain, or router port forwarding.

## Windows setup

1. Install [Microsoft OpenJDK 17 for Windows ARM64](https://learn.microsoft.com/pt-br/java/openjdk/download) and make sure `java -version` works in CMD.
2. Run the PowerShell setup script:

   ```powershell
   powershell -ExecutionPolicy Bypass -File server\setup-server.ps1
   ```

3. Read and accept the Minecraft EULA when the script asks.
4. Start the server with `server\start-server.bat`. Keep its console open.
5. Open your Eaglercraft player client with `server\open-client.bat`.
6. In Multiplayer / Direct Connect, use `ws://127.0.0.1:25565/`.
7. Open EaglerMate, enter the same WebSocket address and your Groq API key, then select **CONECTAR AO SERVIDOR**.
8. In Minecraft chat, mention `@EaglerMate`.

The server and world data are stored in `%LOCALAPPDATA%\EaglerMate\server`.

## Run EaglerMate from source

Install Python 3.11+ and Node.js 22+ for Windows ARM64, then run from the repository root:

```powershell
python -m pip install -e .
python launcher.py
```

Microsoft Edge, Brave, or Chrome must be installed because the bot uses a hidden browser client. The first connection downloads and prepares the Eaglercraft client and may take several minutes.

## Hardware notes

The server package is Paper 1.12.2 with EaglerXServer compatibility. The bootstrap is pinned to upstream commit `aa9feab237068076786f8b6268d537c83491ca3c`. The Java heap is capped at 640 MB because the target notebook has 4 GB RAM. Close heavy programs before starting both the visible game client and the hidden bot client.

## Current validation status

The repository changes prepare the local-server workflow, but the complete connection still requires a runtime test on the target Windows ARM64 notebook. In particular, confirm that the downloaded Paper/EaglerXServer package starts on the installed Java build and that the hidden client quick-joins the local server. Do not treat a successful build as proof of a successful game connection.

See [server/README.md](server/README.md) for detailed setup, data locations, and troubleshooting.
