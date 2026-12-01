(function () {
  "use strict";

  if (window.__eaglerMateBridgeLoaded) return;
  window.__eaglerMateBridgeLoaded = true;

  var token = "__BRIDGE_TOKEN__";
  var bridgeBase = window.location.origin + "/bridge";
  var lastStateAt = 0;
  var lastPollAt = 0;
  var busy = false;

  function safe(read, fallback) {
    try {
      var value = read();
      return value === undefined || value === null ? fallback : value;
    } catch (error) {
      return fallback;
    }
  }

  function sendEvent(kind, payload) {
    var event = Object.assign({ kind: kind }, payload || {});
    return fetch(bridgeBase + "/event?token=" + encodeURIComponent(token), {
      method: "POST",
      headers: { "Content-Type": "text/plain;charset=UTF-8" },
      body: JSON.stringify(event),
      cache: "no-store"
    }).catch(function () {});
  }

  function readWorldState() {
    if (!window.ModAPI) return { connected: false, runtime: "ModAPI ausente" };

    ModAPI.require("player");
    ModAPI.require("world");

    var player = ModAPI.player;
    var world = ModAPI.world;
    if (!player || !world) {
      return { connected: false, runtime: "Aguardando jogador entrar no mundo" };
    }

    var position = {
      x: Number(safe(function () { return player.posX; }, NaN)),
      y: Number(safe(function () { return player.posY; }, NaN)),
      z: Number(safe(function () { return player.posZ; }, NaN))
    };

    var health = safe(function () { return Number(player.getHealth()); }, null);
    var food = safe(function () {
      var stats = player.getFoodStats();
      return stats ? Number(stats.getFoodLevel()) : null;
    }, null);

    return {
      connected: true,
      player: {
        name: String(safe(function () { return player.getName(); }, "EaglerMate")),
        x: position.x,
        y: position.y,
        z: position.z,
        yaw: Number(safe(function () { return player.rotationYaw; }, NaN)),
        pitch: Number(safe(function () { return player.rotationPitch; }, NaN)),
        health: health,
        food: food
      },
      dimension: safe(function () {
        return Number(world.provider.dimensionId);
      }, null),
      fps: Number(safe(function () { return ModAPI.getFPS(); }, 0))
    };
  }

  function sendQueuedChat(message) {
    if (!window.ModAPI || !ModAPI.player || !ModAPI.util || typeof ModAPI.util.str !== "function") {
      return false;
    }
    try {
      ModAPI.player.sendChatMessage(ModAPI.util.str(String(message).slice(0, 220)));
      return true;
    } catch (error) {
      console.error("[EaglerMate] Não foi possível enviar mensagem:", error);
      return false;
    }
  }

  function pollCommands() {
    if (busy) return;
    busy = true;
    fetch(bridgeBase + "/poll?token=" + encodeURIComponent(token), {
      method: "GET",
      cache: "no-store"
    })
      .then(function (response) {
        if (!response.ok) throw new Error("bridge HTTP " + response.status);
        return response.json();
      })
      .then(function (data) {
        (data.commands || []).forEach(function (command) {
          if (command && command.type === "chat") {
            sendQueuedChat(command.message);
          }
        });
      })
      .catch(function () {})
      .finally(function () { busy = false; });
  }

  function tick() {
    var now = Date.now();

    if (now - lastStateAt >= 1500) {
      lastStateAt = now;
      sendEvent("world", { state: readWorldState() });
    }

    if (now - lastPollAt >= 500) {
      lastPollAt = now;
      pollCommands();
    }
  }

  if (!window.ModAPI || typeof ModAPI.addEventListener !== "function") {
    console.error("[EaglerMate] Este cliente não possui EaglerForge ModAPI.");
    return;
  }

  ModAPI.addEventListener("update", tick);

  ModAPI.addEventListener("packetchat", function (event) {
    var message = safe(function () { return event.chat; }, "");
    if (typeof message === "string" && message.trim()) {
      sendEvent("chat", { message: message.slice(0, 500) });
    }
  });

  ModAPI.addEventListener("load", function () {
    sendEvent("ready");
    tick();
  });

  console.info("[EaglerMate] Ponte carregada. Entre no Shared World pelo menu Multiplayer.");
})();
