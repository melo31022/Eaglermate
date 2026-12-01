# Shared Worlds connection architecture

## Goal

Join the user's existing EaglercraftX 1.8 Shared World using its normal invite code. EaglerMate must not create or host a Minecraft server, and must not require Spigot, Paper, BungeeCord, or a private relay.

## What the EaglercraftX 1.8 documentation establishes

- The world owner starts **Invite / Start Shared World** from the in-game pause menu.
- EaglercraftX generates a short join code (commonly five letters).
- A joining client enters that code through **Multiplayer → Direct Connect → Join Shared World**.
- Both clients need a compatible Shared World relay configuration.
- EaglercraftX 1.8 uses the Shared World relay mechanism inherited from Eaglercraft 1.5.2, with fixes.
- The relay is used for discovery/signalling. Gameplay traffic is peer-to-peer after connection establishment; the relay is not a Minecraft game server.
- The peer connection uses WebRTC, with STUN/TURN configuration supplied through the relay/client networking setup.

## Consequences for EaglerMate

A normal Minecraft Java protocol socket, Mineflayer connection, or raw WebSocket connection to the relay is not enough. The implementation must reproduce the relevant Eaglercraft Shared World client flow:

1. Load the configured relay list and locate the world represented by the invite code.
2. Perform the relay's discovery/signalling exchange.
3. Establish the WebRTC peer connection using the ICE/STUN/TURN details.
4. Run the EaglercraftX 1.8 game protocol over the established peer data channel.
5. Handle the Eaglercraft-specific handshake, login/profile information, packet framing, keep-alives, and disconnects.

The relay URL is configuration, not a replacement for the join code. The user should not need to create or operate a relay.

## Preferred implementation investigation

Before choosing libraries or writing a custom protocol implementation, compare these options against the actual EaglercraftX 1.8 client source:

### Option A — Reuse the Eaglercraft client networking runtime

Run a compatible EaglercraftX client runtime inside the desktop application and expose a controlled automation/API bridge to the Python bot engine. This may preserve the exact relay, WebRTC, and game-protocol behavior and is the first approach to evaluate.

### Option B — Native independent client

Implement the relay discovery/signalling and WebRTC data-channel client natively, then implement the EaglercraftX 1.8 packet protocol. This offers a more independent bot but has a larger compatibility burden. Do not assume a generic Minecraft 1.8 client is compatible.

No approach is considered working until it joins a real Shared World hosted by an unmodified EaglercraftX 1.8 client.

## Product constraints

- The normal setup screen should require only:
  - Shared World join code
  - Groq API key
- Relay defaults should be bundled/configurable internally, with an advanced option only if needed for troubleshooting.
- The target model is `openai/gpt-oss-120b` through Groq.
- The game engine must execute movement and other frequent actions locally. Groq should be used for planning, conversation, and selecting high-level skills, not for every game tick.
- Never write the API key or invite code into logs, crash reports, source files, or GitHub Actions artifacts.
- Do not claim successful connection until tested against a real EaglercraftX 1.8 Shared World.

## Connection milestone acceptance tests

1. The desktop app accepts a valid join code and discovers the corresponding world through a configured relay.
2. It establishes a peer connection without requiring the user to open a separate browser.
3. The host sees EaglerMate as a second player in the existing world.
4. The bot receives world/player state and can send chat.
5. Disconnect/reconnect works without corrupting the host's world.
6. The same test works with the default relay set used by the user's Eaglercraft client.

## Reference

Primary project documentation: https://github.com/3kh0/eaglercraft-1.8

The repository README describes Shared Worlds, join codes, relay configuration, and the fact that EaglercraftX 1.8 reuses the Shared World relay mechanism from Eaglercraft 1.5.2. Treat source code and runtime behavior as the final authority when details need implementation-level verification.
