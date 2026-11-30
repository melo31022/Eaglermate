# EaglerMate

Companion bot for EaglercraftX 1.8 Shared Worlds.

**Current status: foundation prototype.** The desktop shell and Groq connectivity test are being built first. Joining a Shared World as an independent player is not implemented yet and will not be presented as working until it is verified against a real EaglercraftX 1.8 world.

## Target experience

1. Open `EaglerMate.exe`.
2. Enter the Eaglercraft Shared World join code.
3. Enter a Groq API key.
4. Connect the bot and chat with it.

Target model: `openai/gpt-oss-120b` through Groq.

## Important technical note

EaglercraftX 1.8 Shared Worlds use a relay-assisted peer connection. A join code is not a normal Minecraft server address. The relay/signalling and peer transport must be compatible with Eaglercraft's implementation. The project will validate this connection path before implementing gameplay automation.

The intended approach is to reuse a compatible Eaglercraft client/runtime for the WebRTC and Eaglercraft-specific networking layer, then expose game actions to the local bot engine. A plain Mineflayer connection or a raw WebSocket connection is not sufficient.

## Development

- Python 3.11+
- Tkinter desktop interface
- Groq API via its OpenAI-compatible HTTP endpoint
- PyInstaller Windows executable build

Run from source:

```powershell
py -3.11 -m pip install -r requirements.txt
py -3.11 -m eaglermate
```

## Build

GitHub Actions builds a Windows x64 executable. Windows on ARM devices can run x64 apps through Windows emulation. Native ARM64 packaging will be added after validating the available build toolchain.

## Security

- Never commit API keys or Shared World join codes.
- The prototype keeps credentials in memory and does not write them to the repository.
- Only use worlds you own or have permission to join.

## Roadmap

- [x] Initial desktop application shell
- [x] Groq API connectivity test
- [ ] EaglercraftX Shared Worlds protocol/relay compatibility spike
- [ ] Independent player session
- [ ] World state and inventory
- [ ] Movement, item dropping, pickup and block interaction
- [ ] Pathfinding, crafting and building
- [ ] GPT-OSS tool-calling and companion personality
- [ ] Windows release
