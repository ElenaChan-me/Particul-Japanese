/*
 * Particul Japanese Translation - canvas
 *
 * The research tree is drawn with fillText, not DOM, so it needs its own path.
 * Three things matter here:
 *
 * 1. CONSISTENCY. The game measures a string and then draws it. If only
 *    fillText were translated, the layout would be computed from English
 *    metrics and painted with Japanese glyphs. measureText therefore receives
 *    exactly the same substitution.
 *
 * 2. COST. fillText runs ~5,500 times a second in this game (measured in
 *    Step 0), overwhelmingly for floating money popups on a separate canvas.
 *    Every path here is cache-first, and the font is only touched for text that
 *    actually contains Japanese.
 *
 * 3. FONT. The shipped font (Home Video) has zero CJK glyphs. Step 0 proved
 *    Chromium already falls back per-glyph, so Japanese renders rather than
 *    turning into tofu. A fallback list is appended anyway so the choice is
 *    explicit rather than left to the default, and ctx.font is always restored.
 */
(function () {
  "use strict";

  var PJP = window.__PARTICUL_JP__;
  if (!PJP) return;

  var CJK = /[　-〿぀-ゟ゠-ヿ一-鿿＀-￯]/;
  var RESEARCH_CARD_WIDTH = 296;

  // Fonts that ship with Windows Japanese support. Only appended - the game's
  // own family always stays first so Latin text keeps the pixel look.
  var FALLBACK = '"Yu Gothic UI", "Yu Gothic", Meiryo, "MS Gothic", sans-serif';

  var fontCache = new Map();   // original ctx.font -> font with fallback
  var textCache = new Map();   // source -> translated (canvas-specific stats)

  function withFallback(font) {
    if (!font) return font;
    var hit = fontCache.get(font);
    if (hit !== undefined) return hit;
    var out = font;
    // Only append when the declaration ends in a family list we recognise and
    // has not already been extended.
    if (font.indexOf("sans-serif") === -1 && font.indexOf("Yu Gothic") === -1) {
      out = font + ", " + FALLBACK;
    }
    fontCache.set(font, out);
    return out;
  }

  function originalMeasure(ctx, text) {
    return PJP.originalCanvas.measureText.call(ctx, text);
  }

  var canvas = {
    /*
     * Called from both the fillText and measureText hooks so the two can never
     * disagree.
     */
    translate: function (ctx, text) {
      // Research descriptions are steered by research-wrap.js: the game's own
      // wrap loop emits one English fragment per line, and each is swapped for
      // the matching Japanese line. Checked before the cache because these
      // fragments are plan-specific.
      var w = PJP.researchWrap;
      if (w) {
        var line = w.lineFor(text);
        if (line !== null) {
          PJP.stats.canvasWrapped++;
          // Attribute the line back to its translation id so coverage
          // reporting counts wrapped descriptions as observed.
          var owner = w.idFor(text);
          if (owner) PJP.state.note(owner);
          if (line) canvas.applyFont(ctx, line);
          return line;
        }
      }

      var cached = textCache.get(text);
      if (cached !== undefined) {
        if (cached !== text) canvas.applyFont(ctx, cached);
        return cached;
      }

      var out = text;
      var hit = PJP.engine.lookupExact(text);

      /*
       * The research card's word-wrap routine builds each line as
       * `line + word + " "`, so a description that fits on one line arrives
       * here with a trailing space and misses the dictionary by one character.
       * Retry without it - trailing space is invisible on a canvas, and only
       * the trailing side is trimmed so leading separators are untouched.
       *
       * Descriptions too long for one line arrive pre-split into fragments and
       * cannot be matched at all; those are recorded for the Phase 5 CJK
       * wrapper rather than guessed at here.
       */
      if (!hit && /\s$/.test(text)) {
        var trimmed = text.replace(/\s+$/, "");
        if (trimmed) hit = PJP.engine.lookupExact(trimmed);
      }

      if (hit) {
        out = hit.t;
        PJP.state.note(hit.id);
        PJP.stats.canvasExact++;
        canvas.measureAndRecord(ctx, hit.id, out);
      } else {
        var rx = PJP.engine.applyRegex(text);
        if (rx) {
          out = rx.text;
          PJP.state.note(rx.id);
          PJP.stats.canvasSubstring++;
          textCache.set(text, out);
          canvas.applyFont(ctx, out);
          return out;
        }
        var sub = PJP.engine.applySubstrings(text);
        if (sub) {
          out = sub.text;
          PJP.state.note(sub.id);
          PJP.stats.canvasSubstring++;
        } else {
          PJP.state.noteUnknown(text);
        }
      }

      textCache.set(text, out);
      if (out !== text && !textCache.has(out)) textCache.set(out, out);

      if (out !== text) canvas.applyFont(ctx, out);
      return out;
    },

    /*
     * Extend ctx.font with a Japanese fallback for this one call. The caller's
     * font is restored by the microtask below so the game's own state is never
     * observed as modified.
     */
    applyFont: function (ctx, text) {
      if (!CJK.test(text)) return;
      try {
        var current = ctx.font;
        var extended = withFallback(current);
        if (extended !== current) {
          ctx.font = extended;
          // Restore synchronously after the current draw completes. Canvas
          // state is synchronous, so restoring on the next microtask is early
          // enough for the game's next measurement and late enough for this
          // draw to use the fallback.
          Promise.resolve().then(function () {
            try {
              if (ctx.font === extended) ctx.font = current;
            } catch (e) {}
          });
        }
      } catch (e) {
        /* font handling must never break a draw */
      }
    },

    /*
     * Replace the Phase 3 width estimate with a real measurement. Only research
     * text is measured, and only once per id, so this costs nothing in the hot
     * path.
     */
    measureAndRecord: function (ctx, id, translated) {
      if (!id || id.indexOf("research.") !== 0) return;
      if (PJP.state.widths[id]) return;
      try {
        var font = ctx.font;
        var w = originalMeasure(ctx, translated).width;
        PJP.state.noteWidth(id, translated, w, RESEARCH_CARD_WIDTH, font);
        if (w > RESEARCH_CARD_WIDTH) {
          PJP.log("canvas_overflow", id, Math.round(w) + "px >", RESEARCH_CARD_WIDTH + "px", translated);
        }
      } catch (e) {
        /* measurement is diagnostic only */
      }
    },

    stats: function () {
      return { cached: textCache.size, fonts: fontCache.size };
    },
  };

  PJP.canvas = canvas;
})();
