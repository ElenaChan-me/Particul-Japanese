/*
 * Particul Japanese MOD - Step 0 verification probe (NOT a translation MOD)
 *
 * Generated from this template by tools/step0_generate_probe.py.
 * Placeholders __PORT__, __DICT__, __CANVAS_DICT__, __WRAP_EN__, __WRAP_JA__
 * are substituted at generation time.
 *
 * Purpose: answer two questions on real hardware, with evidence rather than
 * inference.
 *
 *   1. Do Japanese glyphs actually rasterise in <canvas>, given the shipped
 *      font has zero CJK coverage and ctx.font names no fallback family?
 *   2. Do DOM text hooks survive React's re-renders?
 *
 * This probe deliberately does NOT ship a translation dictionary. It replaces
 * a handful of known-present strings purely to observe hook behaviour.
 *
 * It must be loaded BEFORE the game bundle so the prototype hooks are in place
 * before React ever touches the DOM.
 */
(function () {
  "use strict";

  if (window.__PARTICUL_JP_STEP0__) return; // survive the resize-triggered reload
  window.__PARTICUL_JP_STEP0__ = true;

  var PORT = __PORT__;
  var BASE = "http://127.0.0.1:" + PORT;
  var DICT = __DICT__;
  var CANVAS_DICT = __CANVAS_DICT__;
  var WRAP_EN = __WRAP_EN__;
  var WRAP_JA = __WRAP_JA__;
  var TAG = "[Particul-JP][STEP0]";

  var WRAP_LIMIT = 296; // matches the game's hard-coded research-card width
  var started = Date.now();

  // ---------------------------------------------------------------- reporting
  // Two independent channels. fetch is preferred; the <img> beacon is the
  // fallback that keeps working even if fetch is restricted for file:// origins.
  function post(path, body, type) {
    try {
      fetch(BASE + path, {
        method: "POST",
        body: body,
        headers: { "Content-Type": type || "text/plain" },
      })["catch"](function () {});
    } catch (e) {
      /* ignore */
    }
  }

  function beacon(obj) {
    try {
      var img = new Image();
      img.src = BASE + "/log?d=" + encodeURIComponent(JSON.stringify(obj));
    } catch (e) {
      /* ignore */
    }
  }

  function report(obj) {
    try {
      obj.uptime = Math.round((Date.now() - started) / 1000);
      var json = JSON.stringify(obj);
      // fetch is the primary channel; the <img> beacon is only a fallback for
      // when fetch is unavailable, otherwise every report arrives twice.
      if (typeof fetch === "function") post("/log", json, "text/plain");
      else beacon(obj);
      if (window.console && console.log) console.log(TAG, json);
    } catch (e) {
      /* ignore */
    }
  }

  function note(text) {
    report({ kind: "note", text: text });
  }

  function fail(where, err) {
    report({
      kind: "error",
      where: where,
      message: (err && (err.stack || err.message)) || String(err),
    });
  }

  // -------------------------------------------------------------- translation
  var SPLIT_RE = /^(\s*)([\s\S]*?)(\s*)$/;

  // Exact match on the trimmed core, preserving the original surrounding
  // whitespace. Whitespace matters here: the game concatenates sentence
  // fragments, so eating a leading space would visibly jam words together.
  function translate(dict, s) {
    if (typeof s !== "string" || s.length === 0) return s;
    if (dict[s] !== undefined) return dict[s];
    var m = SPLIT_RE.exec(s);
    if (m && m[2] && dict[m[2]] !== undefined) return m[1] + dict[m[2]] + m[3];
    return s;
  }

  // ------------------------------------------------------------------- hooks
  var hooks = {
    textContent: 0,
    nodeValue: 0,
    data: 0,
    createTextNode: 0,
    fillText: 0,
    measureText: 0,
  };
  var swaps = {
    textContent: 0,
    nodeValue: 0,
    data: 0,
    createTextNode: 0,
    fillText: 0,
  };
  var installed = {};

  try {
    var tcDesc = Object.getOwnPropertyDescriptor(Node.prototype, "textContent");
    if (tcDesc && tcDesc.set) {
      var tcSet = tcDesc.set;
      Object.defineProperty(Node.prototype, "textContent", {
        configurable: true,
        enumerable: tcDesc.enumerable,
        get: tcDesc.get,
        set: function (value) {
          hooks.textContent++;
          var out = translate(DICT, value);
          if (out !== value) swaps.textContent++;
          return tcSet.call(this, out);
        },
      });
      installed.textContent = true;
    }
  } catch (e) {
    fail("hook:textContent", e);
  }

  // `nodeValue` is specified on Node, not on CharacterData - CharacterData only
  // adds `data`. Probe all three so the report states which hook points really
  // exist in this Chromium rather than assuming.
  try {
    var nvOwner = null;
    var nvDesc = null;
    [
      ["CharacterData.nodeValue", CharacterData.prototype, "nodeValue"],
      ["Node.nodeValue", Node.prototype, "nodeValue"],
      ["CharacterData.data", CharacterData.prototype, "data"],
    ].forEach(function (entry) {
      var d = Object.getOwnPropertyDescriptor(entry[1], entry[2]);
      installed["desc:" + entry[0]] = !!(d && d.set);
      if (!nvDesc && d && d.set) {
        nvDesc = d;
        nvOwner = entry;
      }
    });

    if (nvDesc) {
      var nvSet = nvDesc.set;
      Object.defineProperty(nvOwner[1], nvOwner[2], {
        configurable: true,
        enumerable: nvDesc.enumerable,
        get: nvDesc.get,
        set: function (value) {
          hooks.nodeValue++;
          var out = translate(DICT, value);
          if (out !== value) swaps.nodeValue++;
          return nvSet.call(this, out);
        },
      });
      installed.nodeValue = true;
      installed.nodeValueHookedOn = nvOwner[0];
    }

    // CharacterData.data is the property React actually assigns when it updates
    // an existing text node, so hook it too when it is a distinct descriptor.
    var dataDesc = Object.getOwnPropertyDescriptor(
      CharacterData.prototype,
      "data"
    );
    if (dataDesc && dataDesc.set && nvOwner && nvOwner[2] !== "data") {
      var dataSet = dataDesc.set;
      Object.defineProperty(CharacterData.prototype, "data", {
        configurable: true,
        enumerable: dataDesc.enumerable,
        get: dataDesc.get,
        set: function (value) {
          hooks.data++;
          var out = translate(DICT, value);
          if (out !== value) swaps.data++;
          return dataSet.call(this, out);
        },
      });
      installed.data = true;
    }
  } catch (e) {
    fail("hook:nodeValue", e);
  }

  try {
    var origCreateTextNode = Document.prototype.createTextNode;
    Document.prototype.createTextNode = function (data) {
      hooks.createTextNode++;
      var out = translate(DICT, data);
      if (out !== data) swaps.createTextNode++;
      return origCreateTextNode.call(this, out);
    };
    installed.createTextNode = true;
  } catch (e) {
    fail("hook:createTextNode", e);
  }

  // Canvas: record what the game really draws (font strings and sample texts),
  // and translate a few research names so the research lab can be inspected.
  var canvasFonts = Object.create(null);
  var canvasSamples = Object.create(null);
  var researchCanvasCaptured = false;

  try {
    var C2D = CanvasRenderingContext2D.prototype;

    var origFillText = C2D.fillText;
    C2D.fillText = function (text, x, y, maxWidth) {
      hooks.fillText++;
      var out = text;
      try {
        if (typeof text === "string") {
          var f = this.font;
          canvasFonts[f] = (canvasFonts[f] || 0) + 1;
          var cvEl = this.canvas;
          if (cvEl) {
            canvasSeen.set(cvEl, (canvasSeen.get(cvEl) || 0) + 1);
            var cid = cvEl.id || "(none)";
            canvasSeenIds[cid] = (canvasSeenIds[cid] || 0) + 1;
          }
          if (text.trim() && Object.keys(canvasSamples).length < 400) {
            canvasSamples[text] = (canvasSamples[text] || 0) + 1;
          }
          out = translate(CANVAS_DICT, text);
          if (out !== text) swaps.fillText++;
          maybeCaptureResearchCanvas(this);
        }
      } catch (e) {
        /* never break the game's render loop */
      }
      return maxWidth === undefined
        ? origFillText.call(this, out, x, y)
        : origFillText.call(this, out, x, y, maxWidth);
    };
    installed.fillText = true;

    var origMeasureText = C2D.measureText;
    C2D.measureText = function (text) {
      hooks.measureText++;
      return origMeasureText.call(this, text);
    };
    installed.measureText = true;
  } catch (e) {
    fail("hook:canvas", e);
  }

  // Grab a real screenshot of the research lab canvas the moment the game draws
  // Japanese into it. Far better evidence than an OS-level screenshot, because
  // it captures exactly the pixels the game produced.
  function maybeCaptureResearchCanvas(ctx) {
    if (researchCanvasCaptured) return;
    var cv = ctx.canvas;
    if (!cv || cv.id !== "researchCanvas") return;
    researchCanvasCaptured = true;
    setTimeout(function () {
      try {
        post(
          "/png?name=step0-canvas-research",
          cv.toDataURL("image/png"),
          "text/plain"
        );
        note("captured researchCanvas " + cv.width + "x" + cv.height);
      } catch (e) {
        fail("capture:researchCanvas", e);
      }
    }, 1500);
  }

  report({ kind: "note", text: "probe loaded", installed: installed });

  // --------------------------------------------------------- glyph experiment
  // The decisive test. Rendering Japanese and eyeballing it is not enough - we
  // need to know WHY it looks the way it does. So we rasterise the same text
  // under several font stacks plus a guaranteed-missing-glyph control, and
  // compare pixel signatures.
  function signature(data) {
    var h = 2166136261;
    for (var i = 3; i < data.length; i += 4) {
      h ^= data[i];
      h = Math.imul(h, 16777619);
    }
    return (h >>> 0).toString(16);
  }

  function inkCount(data) {
    var n = 0;
    for (var i = 3; i < data.length; i += 4) if (data[i] > 16) n++;
    return n;
  }

  function runGlyphTests() {
    try {
      var W = 320,
        H = 28;
      var cv = document.createElement("canvas");
      cv.width = W;
      cv.height = H;
      var ctx = cv.getContext("2d", { willReadFrequently: true });

      var JA = "研究速度";
      var KANA = "パーティクル";
      // Private Use Area: no real font maps these, so this is our tofu control.
      var TOFU = "";

      var cases = [
        ["latin / Pixelify", "Research", 'normal 12px Pixelify'],
        ["latin / sans-serif", "Research", "normal 12px sans-serif"],
        ["kanji / Pixelify", JA, 'normal 12px Pixelify'],
        ["kanji / Pixelify,sans", JA, 'normal 12px Pixelify, sans-serif'],
        ["kanji / sans-serif", JA, "normal 12px sans-serif"],
        ["kanji / Yu Gothic UI", JA, 'normal 12px "Yu Gothic UI"'],
        ["kanji / MS Gothic", JA, 'normal 12px "MS Gothic"'],
        ["kanji / Meiryo", JA, 'normal 12px Meiryo'],
        ["katakana / Pixelify", KANA, 'normal 12px Pixelify'],
        ["TOFU control / Pixelify", TOFU, 'normal 12px Pixelify'],
        ["TOFU control / sans-serif", TOFU, "normal 12px sans-serif"],
      ];

      var results = [];
      var by = {};
      for (var i = 0; i < cases.length; i++) {
        var label = cases[i][0],
          text = cases[i][1],
          font = cases[i][2];
        ctx.clearRect(0, 0, W, H);
        ctx.font = font;
        var applied = ctx.font; // what the engine actually parsed it to
        ctx.textBaseline = "top";
        ctx.fillStyle = "#000";
        ctx.fillText(text, 2, 4);
        var px = ctx.getImageData(0, 0, W, H).data;
        var row = {
          label: label,
          text: text,
          font: font,
          appliedFont: applied,
          width: ctx.measureText(text).width,
          ink: inkCount(px),
          sig: signature(px),
        };
        results.push(row);
        by[label] = row;
      }

      // ---- interpret -----------------------------------------------------
      var verdicts = [];
      var pixelifyActive =
        by["latin / Pixelify"].sig !== by["latin / sans-serif"].sig;
      verdicts.push(
        "Pixelify font is actually applied in canvas: " +
          (pixelifyActive ? "YES" : "NO (canvas is already falling back)")
      );

      var jaRow = by["kanji / Pixelify"];
      var tofuRow = by["TOFU control / Pixelify"];
      var isTofu = jaRow.sig === tofuRow.sig;
      var hasInk = jaRow.ink > 0;
      verdicts.push(
        "Japanese in canvas renders real glyphs: " +
          (!isTofu && hasInk ? "YES" : "NO") +
          " (ink=" + jaRow.ink + ", tofuControlInk=" + tofuRow.ink + ")"
      );

      var matched = [];
      ["kanji / sans-serif", "kanji / Yu Gothic UI", "kanji / MS Gothic", "kanji / Meiryo"].forEach(
        function (k) {
          if (by[k] && by[k].sig === jaRow.sig) matched.push(k);
        }
      );
      verdicts.push(
        "Fallback target for Japanese: " +
          (matched.length ? matched.join(", ") : "no exact match among tested stacks")
      );

      var classification =
        !hasInk || isTofu
          ? "C: canvas does NOT fall back - Japanese is tofu/blank"
          : pixelifyActive
          ? "B: Pixelify handles Latin, OS font handles Japanese (per-glyph fallback)"
          : "B/D: canvas fell back wholesale - check Latin rendering too";
      verdicts.push("Classification: " + classification);

      report({ kind: "glyph", tests: results, verdicts: verdicts });

      // Visual evidence, rendered large enough to judge by eye.
      var vis = document.createElement("canvas");
      vis.width = 760;
      vis.height = 36 * cases.length + 20;
      var vctx = vis.getContext("2d");
      vctx.fillStyle = "#ffffff";
      vctx.fillRect(0, 0, vis.width, vis.height);
      for (var j = 0; j < cases.length; j++) {
        var y = 12 + j * 36;
        vctx.fillStyle = "#666";
        vctx.font = "12px monospace";
        vctx.textBaseline = "top";
        vctx.fillText(cases[j][0] + "  [" + cases[j][2] + "]", 8, y);
        vctx.fillStyle = "#000";
        vctx.font = cases[j][2].replace(/(\d+)px/, "24px");
        vctx.fillText(cases[j][1], 8, y + 14);
      }
      post("/png?name=step0-canvas-japanese", vis.toDataURL("image/png"), "text/plain");
    } catch (e) {
      fail("glyphTests", e);
    }
  }

  // ---------------------------------------------------- word-wrap experiment
  // Reimplementation of the game's own wrapping routine (renderer bundle,
  // "text.split(' ')" + measureText > 296). Run it on English and Japanese to
  // measure the overflow rather than assume it.
  function wrapLikeGame(ctx, text, maxWidth) {
    var words = text.split(" ");
    var line = "";
    var lines = [];
    for (var i = 0; i < words.length; i++) {
      var test = line + words[i] + " ";
      if (ctx.measureText(test).width > maxWidth && i > 0) {
        lines.push(line);
        line = words[i] + " ";
      } else {
        line = test;
      }
    }
    lines.push(line);
    return lines;
  }

  function runWrapTests() {
    try {
      var cv = document.createElement("canvas");
      cv.width = 400;
      cv.height = 40;
      var ctx = cv.getContext("2d");
      ctx.font = "normal 12px Pixelify";

      var cases = [];
      [
        ["English", WRAP_EN],
        ["Japanese", WRAP_JA],
      ].forEach(function (pair) {
        var lines = wrapLikeGame(ctx, pair[1], WRAP_LIMIT);
        var widths = lines.map(function (l) {
          return ctx.measureText(l).width;
        });
        var max = Math.max.apply(null, widths);
        cases.push({
          label: pair[0],
          lines: lines.length,
          maxWidth: max,
          limit: WRAP_LIMIT,
          overflow: max > WRAP_LIMIT + 1,
          text: lines,
        });
      });

      report({ kind: "wrap", cases: cases });

      // Draw both wraps inside a 296px guide so the overflow is visible.
      var vis = document.createElement("canvas");
      vis.width = 420;
      vis.height = 260;
      var v = vis.getContext("2d");
      v.fillStyle = "#2b2b2b";
      v.fillRect(0, 0, vis.width, vis.height);
      var yy = 16;
      cases.forEach(function (c) {
        v.strokeStyle = c.overflow ? "#ff5555" : "#55ff88";
        v.setLineDash([4, 3]);
        v.strokeRect(8, yy - 4, WRAP_LIMIT, 16 * c.lines + 8);
        v.setLineDash([]);
        v.fillStyle = "#ffffff";
        v.font = "normal 12px Pixelify";
        c.text.forEach(function (ln, k) {
          v.fillText(ln, 10, yy + 12 + k * 16);
        });
        v.fillStyle = c.overflow ? "#ff5555" : "#55ff88";
        v.font = "11px monospace";
        v.fillText(
          c.label + ": " + c.lines + " line(s), max " + Math.round(c.maxWidth) + "px / " + WRAP_LIMIT + "px",
          10,
          yy + 16 * c.lines + 18
        );
        yy += 16 * c.lines + 46;
      });
      post("/png?name=step0-canvas-wrapping", vis.toDataURL("image/png"), "text/plain");
    } catch (e) {
      fail("wrapTests", e);
    }
  }

  // ------------------------------------------------------- DOM persistence
  // Walk every text node and count how many of our probe strings are still
  // Japanese. If React re-rendering defeated the hooks, English reappears here.
  function scanDom() {
    var enFound = 0,
      jaFound = 0,
      sample = [],
      hits = {};
    try {
      var walker = document.createTreeWalker(
        document.body || document.documentElement,
        NodeFilter.SHOW_TEXT,
        null
      );
      var node;
      while ((node = walker.nextNode())) {
        var v = node.nodeValue;
        if (!v) continue;
        var t = v.trim();
        if (!t) continue;
        if (sample.length < 70) sample.push(t.slice(0, 60));
        for (var en in DICT) {
          if (t === en) {
            enFound++;
            hits["EN:" + en] = (hits["EN:" + en] || 0) + 1;
          } else if (t === DICT[en]) {
            jaFound++;
            hits["JA:" + DICT[en]] = (hits["JA:" + DICT[en]] || 0) + 1;
          }
        }
      }
    } catch (e) {
      fail("scanDom", e);
    }
    return { enFound: enFound, jaFound: jaFound, hits: hits, sample: sample };
  }

  // Which <canvas> elements exist, how big they are, and which ones our
  // fillText hook has actually seen. Without this it is impossible to tell
  // "the research tree never drew" from "we captured the wrong canvas".
  var canvasSeen = new WeakMap();
  var canvasSeenIds = Object.create(null);

  function canvasInventory() {
    var out = [];
    try {
      var list = document.querySelectorAll("canvas");
      for (var i = 0; i < list.length; i++) {
        var cv = list[i];
        var r = cv.getBoundingClientRect();
        out.push({
          id: cv.id || "(none)",
          w: cv.width,
          h: cv.height,
          cssW: Math.round(r.width),
          cssH: Math.round(r.height),
          visible: r.width > 0 && r.height > 0,
          fillTextCalls: canvasSeen.get(cv) || 0,
        });
      }
    } catch (e) {
      fail("canvasInventory", e);
    }
    return out;
  }

  var ticks = 0;
  function tick() {
    ticks++;
    var dom = scanDom();
    report({
      kind: "status",
      tick: ticks,
      installed: installed,
      hooks: {
        textContent: hooks.textContent,
        nodeValue: hooks.nodeValue,
        data: hooks.data,
        createTextNode: hooks.createTextNode,
        fillText: hooks.fillText,
        measureText: hooks.measureText,
      },
      swaps: swaps,
      dom: dom,
      canvases: canvasInventory(),
      canvasSeenIds: canvasSeenIds,
    });

    if (ticks % 5 === 0) {
      var top = {};
      Object.keys(canvasFonts)
        .sort(function (a, b) {
          return canvasFonts[b] - canvasFonts[a];
        })
        .slice(0, 12)
        .forEach(function (k) {
          top[k] = canvasFonts[k];
        });
      report({
        kind: "fonts",
        fonts: top,
        samples: Object.keys(canvasSamples).slice(0, 40),
      });
    }
  }

  // ------------------------------------------------------------- UI driver
  // Test C (re-render resilience) needs components to actually unmount and
  // remount, which idle re-rendering alone does not cause. Rather than rely on
  // a human clicking in the right order, drive the tour programmatically:
  // element.click() dispatches a real DOM click that React's delegated
  // listeners handle exactly like a user's.
  //
  // Strictly allow-listed. Anything that could start a new game, ascend, reset
  // progress or quit is refused even if a label happens to match, because this
  // runs against the player's real save.
  var FORBIDDEN = [
    "New Game", "新規ゲーム", "Ascend!", "Exit", "終了", "Yes", "はい",
    "reset ascensions", "reset roll/spin price", "test Win", "research all",
    "get money", "speed up", "start GW research", "get maxxed extractor",
    "upgrade chances", "Cheats", "wins game", "Continue", "つづきから",
  ];

  function isForbidden(label) {
    for (var i = 0; i < FORBIDDEN.length; i++) {
      if (label === FORBIDDEN[i]) return true;
    }
    return false;
  }

  // Locate by text NODE rather than by element tag. The label may sit inside
  // any element, so guessing a tag list drops valid targets. React delegates
  // events at the root container, so a click dispatched on the deepest element
  // holding the text still bubbles up to whichever ancestor owns onClick.
  function findByLabel(label) {
    try {
      var walker = document.createTreeWalker(
        document.body || document.documentElement,
        NodeFilter.SHOW_TEXT,
        null
      );
      var node;
      while ((node = walker.nextNode())) {
        if (node.nodeValue && node.nodeValue.trim() === label) {
          return node.parentElement;
        }
      }
    } catch (e) {
      fail("findByLabel", e);
    }
    return null;
  }

  function describe(el) {
    if (!el) return "null";
    var d = el.tagName.toLowerCase();
    if (el.id) d += "#" + el.id;
    if (el.className && typeof el.className === "string" && el.className) {
      d += "." + el.className.split(/\s+/).join(".");
    }
    return d;
  }

  function clickLabel(label) {
    if (isForbidden(label)) {
      note("driver REFUSED forbidden label: " + label);
      return false;
    }
    var el = findByLabel(label);
    if (!el) return false;
    try {
      note("driver: clicking " + label + " on <" + describe(el) + ">");
      el.click();
      return true;
    } catch (e) {
      fail("driver:click:" + label, e);
      return false;
    }
  }

  function snapshot(step) {
    var dom = scanDom();
    report({
      kind: "nav",
      step: step,
      swaps: {
        textContent: swaps.textContent,
        nodeValue: swaps.nodeValue,
        data: swaps.data,
        createTextNode: swaps.createTextNode,
        fillText: swaps.fillText,
      },
      hooks: {
        textContent: hooks.textContent,
        nodeValue: hooks.nodeValue,
        createTextNode: hooks.createTextNode,
        fillText: hooks.fillText,
      },
      dom: { jaFound: dom.jaFound, enFound: dom.enFound, hits: dom.hits },
      onScreen: dom.sample.slice(0, 45),
    });
  }

  // The tour. Each entry is [description, action] run sequentially with a gap
  // so React can settle and the canvas can paint.
  function runTour() {
    var steps = [
      ["baseline (main screen)", null],
      ["open Research Lab", function () { return clickLabel("研究ラボ"); }],
      ["research lab settled", null],
      ["select Research tab", function () { return clickLabel("研究"); }],
      ["research tree drawn", null],
      ["research tree still drawn", null],
      ["open Marketplace", function () { return clickLabel("マーケット"); }],
      ["marketplace settled", null],
      ["open Stats", function () { return clickLabel("統計"); }],
      ["stats settled", null],
      ["close overlay", function () { return clickLabel("閉じる") || clickLabel("close"); }],
      ["RETURN to Research Lab (remount test)", function () { return clickLabel("研究ラボ"); }],
      ["research lab remounted", null],
      ["toggle Hide UI", function () { return clickLabel("UIを隠す"); }],
      ["UI hidden", null],
      ["restore UI", function () { return clickLabel("UIを表示"); }],
      ["final state", null],
    ];

    var i = 0;
    function next() {
      if (i >= steps.length) {
        note("driver tour complete");
        return;
      }
      var step = steps[i++];
      var ok = true;
      if (step[1]) {
        try {
          ok = step[1]();
        } catch (e) {
          fail("driver:" + step[0], e);
          ok = false;
        }
        note("driver: " + step[0] + " -> " + (ok ? "clicked" : "TARGET NOT FOUND"));
      }
      setTimeout(function () {
        snapshot(step[0] + (step[1] && !ok ? " [click failed]" : ""));
        next();
      }, 2600);
    }
    next();
  }

  // ------------------------------------------------------------------ start
  function begin() {
    note(
      "document ready; fonts.status=" +
        (document.fonts ? document.fonts.status : "n/a")
    );
    var go = function () {
      runGlyphTests();
      runWrapTests();
    };
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () {
        // The game injects @font-face at bundle-eval time; give the face a beat
        // to actually load before rasterising with it.
        setTimeout(go, 1200);
        setTimeout(runGlyphTests, 6000); // re-run in case it loaded late
      });
    } else {
      setTimeout(go, 2500);
    }
    setInterval(tick, 3000);
    setTimeout(tick, 1500);
    // Give the game time to boot, load the save and settle before driving it.
    setTimeout(runTour, 12000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", begin);
  } else {
    begin();
  }

  window.addEventListener("error", function (ev) {
    report({
      kind: "error",
      where: "window.onerror",
      message: String(ev.message) + " @ " + ev.filename + ":" + ev.lineno,
    });
  });
})();
