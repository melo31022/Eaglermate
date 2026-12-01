(function () {
  "use strict";

  if (window.__eaglerMateBridgeLoaded) return;
  window.__eaglerMateBridgeLoaded = true;

  var token = "__BRIDGE_TOKEN__";
  var joinCode = String(window.__EAGLERMATE_JOIN_CODE__ || "").trim();
  var bridgeBase = window.location.origin + "/bridge";
  var joinAttempts = 0;
  var joinStarted = false;
  var profileConfigured = false;
  var profileAttempts = 0;
  var readySent = false;
  var joinFailedSent = false;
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

    var player = safe(function () { return ModAPI.player.getCorrective(); }, ModAPI.player);
    var world = safe(function () { return ModAPI.world.getCorrective(); }, ModAPI.world);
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
        name: safe(function () { return ModAPI.util.unstr(player.getName()); }, "EaglerMate"),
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

  function tryNativeSharedWorldJoin() {
    if (joinStarted || !joinCode || !profileConfigured) return;
    if (!window.ModAPI || !ModAPI.minecraft || !ModAPI.reflect || !ModAPI.util) return;

    joinAttempts += 1;
    try {
      var screenClass = ModAPI.reflect.getClassById(
        "net.lax1dude.eaglercraft.v1_8.sp.gui.GuiScreenLANConnecting"
      );
      var constructor = screenClass && screenClass.getConstructorByArgs("parent", "code");
      if (typeof constructor !== "function") {
        if (joinAttempts > 80) {
          joinStarted = true;
          sendEvent("error", { message: "Não foi possível localizar a tela nativa de Shared Worlds neste cliente." });
        }
        return;
      }

      var minecraft = ModAPI.minecraft;
      var parent = safe(function () { return minecraft.currentScreen; }, null);
      if (parent && typeof parent.getRef === "function") parent = parent.getRef();

      var connectingScreen = new constructor(parent, ModAPI.util.str(joinCode));
      minecraft.displayGuiScreen(connectingScreen);
      joinStarted = true;
      sendEvent("connecting");
      console.info("[EaglerMate] Iniciando a conexão Shared Worlds nativa.");
    } catch (error) {
      if (joinAttempts > 80) {
        joinStarted = true;
        sendEvent("error", { message: "Falha ao iniciar a conexão Shared Worlds nativa: " + String(error).slice(0, 240) });
      }
    }
  }

  function initializeClient() {
    if (!profileConfigured) configureBotProfile();
    if (profileConfigured && !readySent) {
      installIncomingChatHook();
      readySent = true;
      sendEvent("ready");
    }
  }

  function inspectJoinFailure() {
    if (joinFailedSent || !joinStarted || !ModAPI.reflect) return;
    var screen = safe(function () { return ModAPI.minecraft.currentScreen; }, null);
    if (screen && typeof screen.getRef === "function") {
      screen = safe(function () { return screen.getRef(); }, screen);
    }
    if (!screen) return;

    var failures = [
      {
        id: "net.lax1dude.eaglercraft.v1_8.sp.gui.GuiScreenNoRelays",
        message: "O relay não encontrou o Shared World. Confira o código e mantenha o mundo aberto."
      },
      {
        id: "net.minecraft.client.gui.GuiDisconnected",
        message: "O Eaglercraft foi desconectado antes de entrar no Shared World."
      }
    ];

    for (var i = 0; i < failures.length; i += 1) {
      var failure = failures[i];
      var screenClass = safe(function () {
        return ModAPI.reflect.getClassById(failure.id);
      }, null);
      if (screenClass && typeof screenClass.instanceOf === "function" &&
          safe(function () { return screenClass.instanceOf(screen); }, false)) {
        joinFailedSent = true;
        sendEvent("join_failed", { message: failure.message });
        return;
      }
    }
  }

  function tick() {
    var now = Date.now();
    initializeClient();
    if (!joinStarted && !joinFailedSent && now - window.__eaglerMateLoadAt > 1500) {
      tryNativeSharedWorldJoin();
    }

    if (now - lastStateAt >= 1500) {
      lastStateAt = now;
      var state = readWorldState();
      sendEvent("world", { state: state });
      if (!state.connected) inspectJoinFailure();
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

  function installIncomingChatHook() {
    try {
      var methodName = ModAPI.util.getMethodFromPackage(
        "net.minecraft.client.network.NetHandlerPlayClient",
        "handleChat"
      );
      var original = ModAPI.hooks.methods[methodName];
      if (typeof original !== "function") {
        sendEvent("error", {
          message: "O cliente carregou, mas o hook de leitura do chat não foi encontrado."
        });
        return;
      }

      ModAPI.hooks.methods[methodName] = function () {
        var args = Array.prototype.slice.call(arguments);
        try {
          var packet = ModAPI.util.wrap(args[1]).getCorrective();
          var component = packet.getChatComponent();
          var message = ModAPI.util.unstr(component.getUnformattedText());
          if (message) sendEvent("chat", { message: String(message).slice(0, 500) });
        } catch (error) {
          console.warn("[EaglerMate] Não foi possível ler uma mensagem recebida.", error);
        }
        return original.apply(this, args);
      };
    } catch (error) {
      sendEvent("error", {
        message: "Falha ao instalar a leitura do chat: " + String(error).slice(0, 220)
      });
    }
  }

  function configureBotProfile() {
    if (profileConfigured) return true;
    profileAttempts += 1;
    try {
      var profileClass = ModAPI.reflect.getClassById(
        "net.lax1dude.eaglercraft.v1_8.profile.EaglerProfile"
      );
      if (!profileClass || !profileClass.staticMethods ||
          !profileClass.staticMethods.setName || !profileClass.staticMethods.save) {
        throw new Error("EaglerProfile ainda não está disponível.");
      }
      profileClass.staticMethods.setName.method(ModAPI.util.str("EaglerMate"));
      profileClass.staticMethods.save.method();
      profileConfigured = true;
      sendEvent("profile", { name: "EaglerMate" });
      console.info("[EaglerMate] Perfil local configurado automaticamente como EaglerMate.");
      return true;
    } catch (error) {
      if (profileAttempts === 8) {
        sendEvent("error", {
          message: "Não foi possível configurar o perfil automático: " + String(error).slice(0, 220)
        });
      }
      return false;
    }
  }

  ModAPI.addEventListener("load", function () {
    window.__eaglerMateLoadAt = Date.now();
    initializeClient();
    tick();
  });

  console.info("[EaglerMate] Ponte carregada. O cliente oculto preparará o perfil e entrará no Shared World automaticamente.");
})();
