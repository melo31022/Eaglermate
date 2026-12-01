"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

test("configures EaglerMate profile and opens the native Shared Worlds screen", async () => {
  const source = fs.readFileSync(
    path.join(__dirname, "..", "src", "eaglermate", "eaglermate_bridge.js"),
    "utf8"
  );

  const listeners = Object.create(null);
  const sentEvents = [];
  const profileNames = [];
  let saveCalls = 0;
  let requestedConstructorArgs = null;
  let displayedScreen = null;
  let now = 1_000;

  const parentScreen = { getRef: () => "parent-screen-ref" };
  const screenClass = {
    getConstructorByArgs(...names) {
      requestedConstructorArgs = names;
      return function GuiScreenLANConnecting(parent, code) {
        this.parent = parent;
        this.code = code;
      };
    },
    instanceOf: () => false
  };

  const profileClass = {
    staticMethods: {
      setName: {
        method(name) {
          profileNames.push(name);
        }
      },
      save: {
        method() {
          saveCalls += 1;
        }
      }
    }
  };

  const player = {
    posX: 4,
    posY: 70,
    posZ: -2,
    rotationYaw: 0,
    rotationPitch: 0,
    getCorrective() { return this; },
    getHealth() { return 20; },
    getFoodStats() { return { getFoodLevel: () => 20 }; },
    getName() { return "EaglerMate"; }
  };
  const world = {
    getCorrective() { return this; },
    provider: { dimensionId: 0 }
  };

  const minecraft = {
    currentScreen: parentScreen,
    displayGuiScreen(screen) {
      displayedScreen = screen;
      this.currentScreen = screen;
    }
  };

  const ModAPI = {
    addEventListener(name, callback) {
      listeners[name] = callback;
    },
    require() {},
    reflect: {
      getClassById(id) {
        if (id === "net.lax1dude.eaglercraft.v1_8.sp.gui.GuiScreenLANConnecting") {
          return screenClass;
        }
        if (id === "net.lax1dude.eaglercraft.v1_8.profile.EaglerProfile") {
          return profileClass;
        }
        return null;
      }
    },
    minecraft,
    player,
    world,
    getFPS: () => 60,
    util: {
      str: value => value,
      unstr: value => value,
      getMethodFromPackage: () => "handleChat",
      wrap: value => value
    },
    hooks: {
      methods: {
        handleChat() {}
      }
    }
  };

  const window = {
    location: { origin: "http://127.0.0.1:43210" },
    __EAGLERMATE_JOIN_CODE__: "qkn72",
    ModAPI
  };

  const fetchMock = async (url, options = {}) => {
    if (url.includes("/event?")) {
      sentEvents.push(JSON.parse(options.body));
      return { ok: true };
    }
    return {
      ok: true,
      json: async () => ({ commands: [] })
    };
  };

  const sandbox = {
    window,
    ModAPI,
    fetch: fetchMock,
    Date: { now: () => now },
    console: { info() {}, warn() {}, error() {} }
  };

  vm.runInNewContext(source, sandbox, { filename: "eaglermate_bridge.js" });

  assert.equal(typeof listeners.load, "function");
  assert.equal(typeof listeners.update, "function");

  listeners.load();
  assert.deepEqual(profileNames, ["EaglerMate"]);
  assert.equal(saveCalls, 1);
  assert.ok(sentEvents.some(event => event.kind === "profile"));
  assert.ok(sentEvents.some(event => event.kind === "ready"));

  now = 3_000;
  listeners.update();

  assert.deepEqual(requestedConstructorArgs, ["parent", "code"]);
  assert.equal(displayedScreen.code, "qkn72");
  assert.equal(displayedScreen.parent, "parent-screen-ref");
  assert.ok(sentEvents.some(event => event.kind === "connecting"));
  assert.equal(sentEvents.filter(event => event.kind === "ready").length, 1);

  await Promise.resolve();
});
