# EaglerMate

Companion desktop app prototype for **EaglercraftX 1.8 Shared Worlds**, with Groq chat integration.

> **Preview status:** this build is for testing the desktop interface and Groq API connection. Joining a Shared World as a second player is **not implemented yet**. The Connect button does not establish a game session.

## Downloads

The GitHub Releases page is intended to contain these files:

| File | Platform |
|---|---|
| `EaglerMate-Windows-ARM64.exe` | Windows ARM64 (Galaxy Book Go and similar devices) |
| `EaglerMate-Windows-x64.exe` | Windows x64 |
| `EaglerMate-Linux-ARM64` | Linux ARM64 |
| `EaglerMate-Linux-x64` | Linux x64 |
| `EaglerMate-Windows-ARM64.zip` | Windows ARM64 portable package |
| `EaglerMate-Windows-x64.zip` | Windows x64 portable package |
| `EaglerMate-Linux-ARM64.zip` | Linux ARM64 portable package |
| `EaglerMate-Linux-x64.zip` | Linux x64 portable package |
| `EaglerMate-Source.zip` | Complete source code |

Open **Releases** on this repository to get the latest preview. Linux binaries may need executable permission before first launch.

## Current functionality

- Desktop interface built with Python and Tkinter.
- Groq API connectivity test.
- Target model: `openai/gpt-oss-120b`.
- API key is held in memory for the current app session.
- Automated builds for Windows x64, Windows ARM64, Linux x64 and Linux ARM64.

## Not implemented yet

- Shared World code discovery through Eaglercraft relays.
- WebRTC peer connection to the host's existing world.
- EaglercraftX game-protocol handshake and player login.
- Reading world/player state or sending in-game chat and movement.

A Shared World invite code is not a normal Minecraft server address. EaglercraftX uses relay-assisted signalling followed by a peer-to-peer WebRTC connection. A raw WebSocket, ordinary Minecraft Java socket, or Mineflayer connection cannot join this session.

The real connection milestone must be tested against an unmodified EaglercraftX 1.8 client: the host must see EaglerMate as a second player in the already-running world. Until that test passes, this repository must not describe the bot as connected.

## Run from source

Requirements: Python 3.11 or newer.

```powershell
python -m pip install -r requirements.txt
python -m eaglermate
```

## Build locally

```powershell
python -m pip install pyinstaller .
pyinstaller --noconfirm --clean --onefile --windowed --name EaglerMate --paths src src/eaglermate/app.py
```

The executable is created in `dist/`.

## Security

- Do not commit Groq API keys or Shared World invite codes.
- Do not share a private invite code publicly.
- Only join worlds when the owner has invited you.

## Project structure

```
src/eaglermate/       Desktop application
docs/                 Networking and implementation notes
.github/workflows/    Cross-platform build and preview release
```
