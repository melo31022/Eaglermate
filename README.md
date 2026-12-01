# EaglerMate 1.0.0 Preview

EaglerMate is a desktop companion for **EaglercraftX 1.8 Shared Worlds**. It prepares a compatible client locally, joins the existing world using Eaglercraft's own Shared Worlds connection flow, reads basic player state, and replies to chat mentions using Groq.

> **Preview:** the native Shared Worlds join path and the local ModAPI bridge have been implemented, but this release still needs end-to-end testing against a real world hosted by the user. A successful build is not proof that every relay/client combination works.

## First run

1. Start EaglerMate.
2. Enter the Shared World invite code and your Groq API key.
3. Click **CONECTAR**.
4. On first run, EaglerMate downloads the compatible EaglercraftX client archive (about 72 MB), verifies its SHA-256, and prepares it with EaglerForge ModAPI. This can take a few minutes and requires internet access.
5. EaglerMate starts its second game session in a hidden Chromium process (Microsoft Edge, Brave or Chrome). No second Minecraft window is opened.
6. The bot profile is set automatically to `EaglerMate`; there is no manual local-profile setup.
7. The hidden client uses Eaglercraft's native Shared Worlds flow, relays and WebRTC. Keep EaglerMate open while playing. The local bridge runs only on `127.0.0.1`; it is not a Minecraft server and does not host your world.

The host should see **EaglerMate** as another player after the join succeeds. The separate client session is required for a real second player, but it runs headlessly in the background. If it does not appear, inspect the EaglerMate status and `%LOCALAPPDATA%\\EaglerMate\\headless-client.log` on Windows.

## Chat

Mention the bot in the Minecraft chat to trigger a response:

```text
@EaglerMate oi, onde você está?
```

The bot receives the message and the player-state snapshot exposed by the client, sends the prompt to Groq (`openai/gpt-oss-120b`), and posts the answer back into Minecraft chat. Responses are rate-limited and kept short.

This preview does not yet provide autonomous pathfinding, building, combat, inventory management, or independent movement. It is a chat companion with basic world awareness.

## Downloads

Get the Windows ARM64 build for ARM64 Windows devices such as the Samsung Galaxy Book Go. Other supported downloads are available on the Releases page.

- [Windows ARM64 EXE](https://github.com/melo31022/Eaglermate/releases/download/v1.0.0-preview/EaglerMate-Windows-ARM64.exe)
- [Windows ARM64 ZIP](https://github.com/melo31022/Eaglermate/releases/download/v1.0.0-preview/EaglerMate-Windows-ARM64.zip)
- [Windows x64 EXE](https://github.com/melo31022/Eaglermate/releases/download/v1.0.0-preview/EaglerMate-Windows-x64.exe)
- [All Preview assets](https://github.com/melo31022/Eaglermate/releases/tag/v1.0.0-preview)

The preview builds include a Node.js runtime and EaglerForge Injector so the packaged application does not require a separate Node.js installation. The EaglercraftX client is downloaded on first use instead of being redistributed in the executable.

## Run from source

Requirements: Python 3.11+, Node.js 22+, npm, and Microsoft Edge, Brave or Chrome installed.

```powershell
python -m pip install -e .
python launcher.py
```

On first connection, the source version uses `npx` to fetch the pinned EaglerForge Injector package and prepares the client in the user data directory.

## Architecture

- **EaglercraftX Shared Worlds:** performs relay discovery/signalling, WebRTC negotiation, game protocol, login and packet processing.
- **EaglerForge ModAPI:** gives the companion controlled access to player state and chat events.
- **Hidden client host:** launches Microsoft Edge, Brave or Chrome in headless mode with an isolated bot profile. It does not open a visible game window.
- **Automatic bot profile:** sets the Eaglercraft local username to `EaglerMate` during client startup; no account creation screen is required.
- **Local bridge:** an ephemeral loopback-only HTTP service passes game state and chat commands between the hidden game client and desktop process.
- **Groq:** generates brief chat replies. The API key remains in memory for the current application session.

Default Shared Worlds relays are configured inside the client:
- `wss://relay.deev.is/`
- `wss://relay.lax1dude.net/`
- `wss://relay.shhnowisnottheti.me/`

No external Minecraft server is created or required. Only join worlds when the owner has invited you.

## Security and privacy

- The local bridge binds to `127.0.0.1` on a random port and uses a random session token.
- The Groq API key and invite code are not written to the repository or headless browser log.
- Chat messages and player-state context are sent to Groq when the bot is mentioned.
- Disconnecting closes the hidden browser process and local bridge, and clears the in-memory key and chat history.
- Do not publish your invite code or Groq API key.

## Third-party software

EaglerMate uses the EaglerForge Injector package at runtime. Its license and required attribution are included in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The packaged app also bundles the Node.js runtime. The EaglercraftX client archive is obtained directly from its upstream release on first use and is not embedded in the EaglerMate executable.

EaglerMate is an independent community project and is not affiliated with or endorsed by EaglerForge or Eaglercraft.

## Testing checklist

- Confirm that the host sees EaglerMate as a second player in the existing Shared World.
- Confirm that player position updates in the EaglerMate bridge.
- Send `@EaglerMate oi` in the game chat and confirm the response appears in the same world.
- Test with the default relay set and report any relay/client version mismatch.
- Test disconnect and reconnect.
