/*
 * Particul Japanese Translation - bootstrap
 *
 * Loaded by one <script> line added to the game's index.html. Everything else
 * lives in this folder; the game's own 981KB bundle is never modified.
 *
 * WHY THE HOOKS ARE INSTALLED HERE, SYNCHRONOUSLY
 * -----------------------------------------------
 * The game bundle is a <script defer>, so it runs after this classic script
 * finishes. Prototype hooks must already be in place by then, otherwise React's
 * first render writes English straight past us. But the translation database is
 * fetched asynchronously and will not have arrived yet.
 *
 * So this file installs thin hooks immediately that delegate to PJP.engine, and
 * simply pass through while the engine is absent. The heavier modules and the
 * dictionary load afterwards; once ready, the DOM is re-scanned to catch
 * anything already painted in English.
 *
 * Design rule for the whole MOD: never break the game. Every hook body is
 * wrapped so that a fault in translation degrades to the original English
 * rather than throwing into the game's render loop.
 */
(function () {
  "use strict";

  if (window.__PARTICUL_JP__) return; // survive the resize-triggered reload

  var MOD_VERSION = "0.1.0";

  // Resolve every sibling file relative to this script, so the package works
  // from any drive, Steam library or folder name.
  var self = document.currentScript;
  var MOD_ROOT = self && self.src ? self.src.replace(/[^\/]*$/, "") : "";

  var PJP = (window.__PARTICUL_JP__ = {
    version: MOD_VERSION,
    modRoot: MOD_ROOT,
    debug: false,
    ready: false,
    initialized: false,
    translations: null,
    engine: null,
    canvas: null,
    dom: null,
    stats: {
      domExact: 0,
      domSubstring: 0,
      domFragment: 0,
      canvasExact: 0,
      canvasSubstring: 0,
      canvasWrapped: 0,
      measureForced: 0,
      measureText: 0,
      passthrough: 0,
      errors: 0,
    },
    seen: Object.create(null), // source -> times observed at runtime
    log: function () {
      if (!PJP.debug) return;
      try {
        console.log.apply(console, ["[Particul-JP]"].concat([].slice.call(arguments)));
      } catch (e) {}
    },
    warn: function () {
      try {
        console.warn.apply(console, ["[Particul-JP]"].concat([].slice.call(arguments)));
      } catch (e) {}
    },
  });

  // A fault must never propagate into React or the canvas render loop.
  function guard(fn, fallback) {
    return function () {
      try {
        return fn.apply(this, arguments);
      } catch (e) {
        PJP.stats.errors++;
        if (PJP.stats.errors < 5) PJP.warn("hook error", e && (e.stack || e.message));
        return fallback;
      }
    };
  }

  // ---------------------------------------------------------------- DOM text
  // Re-entry guard: assigning the translated value re-enters the same setter.
  var busy = false;

  function translateDom(value) {
    if (busy || typeof value !== "string" || !value) return value;
    var engine = PJP.engine;
    if (!engine || !PJP.ready) {
      PJP.stats.passthrough++;
      return value;
    }
    return engine.translateDom(value);
  }

  function hookAccessor(owner, prop, label) {
    try {
      var desc = Object.getOwnPropertyDescriptor(owner, prop);
      if (!desc || !desc.set) return false;
      var setter = desc.set;
      Object.defineProperty(owner, prop, {
        configurable: true,
        enumerable: desc.enumerable,
        get: desc.get,
        set: guard(function (value) {
          var out = translateDom(value);
          if (out === value) return setter.call(this, value);
          busy = true;
          try {
            return setter.call(this, out);
          } finally {
            busy = false;
          }
        }),
      });
      PJP.log("hooked", label);
      return true;
    } catch (e) {
      PJP.warn("failed to hook " + label, e);
      return false;
    }
  }

  // nodeValue is specified on Node, not on CharacterData - verified on the real
  // build in Step 0, where CharacterData had no such descriptor.
  var installed = {
    textContent: hookAccessor(Node.prototype, "textContent", "Node.textContent"),
    nodeValue: hookAccessor(Node.prototype, "nodeValue", "Node.nodeValue"),
  };

  try {
    var origCreateTextNode = Document.prototype.createTextNode;
    Document.prototype.createTextNode = guard(function (data) {
      return origCreateTextNode.call(this, translateDom(data));
    });
    installed.createTextNode = true;
  } catch (e) {
    PJP.warn("failed to hook createTextNode", e);
  }

  // ------------------------------------------------------------------ canvas
  try {
    var C2D = CanvasRenderingContext2D.prototype;
    var origFillText = C2D.fillText;
    var origStrokeText = C2D.strokeText;
    var origMeasureText = C2D.measureText;

    PJP.originalCanvas = {
      fillText: origFillText,
      measureText: origMeasureText,
    };

    function canvasText(ctx, text) {
      if (typeof text !== "string" || !text) return text;
      var c = PJP.canvas;
      if (!c || !PJP.ready) return text;
      return c.translate(ctx, text);
    }

    C2D.fillText = function (text, x, y, maxWidth) {
      var out = text;
      try {
        out = canvasText(this, text);
      } catch (e) {
        PJP.stats.errors++;
        out = text;
      }
      return maxWidth === undefined
        ? origFillText.call(this, out, x, y)
        : origFillText.call(this, out, x, y, maxWidth);
    };

    C2D.strokeText = function (text, x, y, maxWidth) {
      var out = text;
      try {
        out = canvasText(this, text);
      } catch (e) {
        out = text;
      }
      return maxWidth === undefined
        ? origStrokeText.call(this, out, x, y)
        : origStrokeText.call(this, out, x, y, maxWidth);
    };

    // measureText MUST receive the same substitution as fillText, otherwise the
    // game lays out using English metrics and draws Japanese glyphs.
    C2D.measureText = function (text) {
      try {
        PJP.stats.measureText++;
        // The research card's two wrap loops decide line breaks purely from the
        // width reported here. research-wrap.js returns a forced value at the
        // points where the Japanese text needs to break, which makes the game
        // itself produce the right number of lines and size the card to match.
        var w = PJP.researchWrap;
        if (w && PJP.ready) {
          var forced = w.widthFor(this, text);
          if (forced !== null && forced !== undefined) {
            PJP.stats.measureForced++;
            return { width: forced };
          }
        }
        return origMeasureText.call(this, canvasText(this, text));
      } catch (e) {
        PJP.stats.errors++;
        return origMeasureText.call(this, text);
      }
    };

    installed.fillText = true;
    installed.measureText = true;
  } catch (e) {
    PJP.warn("failed to hook canvas", e);
  }

  PJP.installed = installed;

  // ----------------------------------------------------------------- loading
  function loadScript(url) {
    return new Promise(function (resolve, reject) {
      var s = document.createElement("script");
      s.src = url;
      s.async = false; // preserve execution order between modules
      s.onload = function () {
        resolve(url);
      };
      s.onerror = function () {
        reject(new Error("failed to load " + url));
      };
      (document.head || document.documentElement).appendChild(s);
    });
  }

  function loadJson(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status + " for " + url);
      return r.text();
    }).then(function (t) {
      return JSON.parse(t);
    });
  }

  var MODULES = [
    "runtime-state.js",
    "research-wrap.js",
    "translator.js",
    "dom-translator.js",
    "canvas-translator.js",
  ];

  function boot() {
    // mod.json first: it decides whether the diagnostics module is loaded at
    // all. In a release build debug is false, diagnostics.js is never fetched,
    // and the MOD makes no network connection of any kind.
    return loadJson(MOD_ROOT + "../mod.json")
      .catch(function () {
        return null;
      })
      .then(function (info) {
        PJP.modInfo = info;
        PJP.debug = !!(info && info.debug);

        var modules = MODULES.slice();
        if (PJP.debug) modules.push("diagnostics.js");

        var chain = Promise.resolve();
        modules.forEach(function (m) {
          chain = chain.then(function () {
            return loadScript(MOD_ROOT + m);
          });
        });
        return chain;
      })
      .then(function () {
        return loadJson(MOD_ROOT + "../translations/ja.json");
      })
      .then(function (db) {
        if (!db || typeof db !== "object" || Array.isArray(db)) {
          throw new Error("translation database has an unexpected shape");
        }

        PJP.engine.load(db);
        if (PJP.researchWrap) PJP.researchWrap.load(db);
        PJP.translations = db;
        PJP.ready = true;
        PJP.initialized = true;

        PJP.log(
          "loaded " + PJP.engine.count() + " translations",
          "(exact " + PJP.engine.exactCount() +
            ", substring " + PJP.engine.substringCount() +
            ", fragment parts " + PJP.engine.fragmentPartCount() + ")"
        );

        // Anything React already painted in English is still on screen, so
        // sweep it now and keep watching for later renders.
        PJP.dom.start();

        if (PJP.diagnostics) PJP.diagnostics.start();
      })
      .catch(function (err) {
        // §10/§11: a broken or missing database disables translation, it never
        // stops the game.
        PJP.ready = false;
        PJP.warn(
          "translation disabled - the game will run in English.",
          err && (err.message || err)
        );
      });
  }

  // Kick off immediately; the hooks are already live and passing through.
  try {
    boot();
  } catch (e) {
    PJP.warn("bootstrap failed - the game will run in English.", e);
  }
})();
