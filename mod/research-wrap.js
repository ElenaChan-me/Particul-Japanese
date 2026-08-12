/*
 * Particul Japanese Translation - research description wrapping
 *
 * The research card wraps its description with `text.split(" ")`, which does
 * nothing useful for Japanese. Worse, the split happens before any hook can see
 * the text, so a description that needs more than one line arrives as a series
 * of English fragments that match nothing in the dictionary. That is why 33 of
 * 73 descriptions were still English after Phase 4.
 *
 * See docs/RESEARCH_WRAP_ANALYSIS.md for the static analysis. The short version:
 *
 *   [A] the card HEIGHT is computed by one wrap loop
 *   [B] the description is DRAWN by an identical second loop
 *
 * Both loops decide where to break purely from `measureText(...).width > 296`.
 * So instead of drawing anything ourselves, we steer those two loops: return a
 * wide value at exactly the points where Japanese needs a break, and a narrow
 * one everywhere else. The game then breaks the right number of times, sizes
 * the card correctly, and calls fillText at the right y for each line - we only
 * swap each English fragment for its Japanese line.
 *
 * This keeps every coordinate, the card geometry and the draw order in the
 * game's hands, and touches no game code.
 */
(function () {
  "use strict";

  var PJP = window.__PARTICUL_JP__;
  if (!PJP) return;

  var MAX_WIDTH = 296;
  // Wrap slightly narrower than the card. The kinsoku rule below may pull one
  // more character onto a line to avoid stranding a closing mark, and without
  // this margin that pull-back can push the line a fraction over the limit.
  var WRAP_WIDTH = MAX_WIDTH - 6;
  var LINE_HEIGHT = 14;

  // The font the description is actually drawn with (set by the game right
  // before loop [B]). Loop [A] runs while a different font is still active -
  // a pre-existing game bug - so plans are always computed against this one and
  // the width map is keyed by string alone, never by font. If the two loops
  // disagreed, the card height would not match the number of lines drawn.
  var DESC_FONT = 'normal 12px Pixelify, "Yu Gothic UI", "Yu Gothic", Meiryo, "MS Gothic", sans-serif';

  var NO_LINE_START = "、。，．・）］｝」』〉》〕】!?！？：；ー…";
  var NO_LINE_END = "（［｛「『〈《〔【";

  var descriptions = new Map();  // english description -> japanese
  var descId = new Map();        // english description -> translation id
  var fragmentId = new Map();    // emitted english fragment -> translation id
  var byFirstToken = new Map();  // "FirstWord " -> [english descriptions]
  var testWidth = new Map();     // measured string -> forced width
  var fragmentJa = new Map();    // emitted english fragment -> japanese line
  var planned = new Set();       // descriptions already planned
  var stats = { plans: 0, lines: 0, merged: 0, overflow: [] };

  function measure(ctx, text) {
    return PJP.originalCanvas.measureText.call(ctx, text).width;
  }

  /* Character-by-character wrap with light kinsoku handling. */
  function cjkWrap(ctx, text, maxWidth) {
    var lines = [];
    var line = "";
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i);
      if (ch === "\n") {
        lines.push(line);
        line = "";
        continue;
      }
      var candidate = line + ch;
      if (line && measure(ctx, candidate) > maxWidth) {
        // Do not strand a closing mark at the start of the next line - but only
        // if hanging it still fits the card. A full-width character is ~12px,
        // so an unconditional pull-back can push the line past the real limit;
        // when it would, break normally and accept the mark at line start.
        if (
          NO_LINE_START.indexOf(ch) !== -1 &&
          measure(ctx, candidate) <= MAX_WIDTH
        ) {
          lines.push(candidate);
          line = "";
          continue;
        }
        // Do not leave an opening mark alone at the end of this line.
        var last = line.charAt(line.length - 1);
        if (NO_LINE_END.indexOf(last) !== -1 && line.length > 1) {
          lines.push(line.slice(0, -1));
          line = last + ch;
          continue;
        }
        lines.push(line);
        line = ch;
      } else {
        line = candidate;
      }
    }
    if (line) lines.push(line);
    return lines.length ? lines : [text];
  }

  /*
   * Work out which word indices must trigger a break so the English loop emits
   * exactly `count` fragments, then record the measurement results needed to
   * make that happen.
   */
  function planBreaks(words, count) {
    var breaks = [];
    for (var k = 1; k < count; k++) {
      var at = Math.round((words.length * k) / count);
      if (at < k) at = k;                       // must be strictly increasing
      if (at > words.length - (count - k)) at = words.length - (count - k);
      breaks.push(at);
    }
    return breaks;
  }

  function buildPlan(ctx, english) {
    if (planned.has(english)) return;
    planned.add(english);

    var japanese = descriptions.get(english);
    if (!japanese) return;

    var saved = ctx.font;
    var lines;
    try {
      ctx.font = DESC_FONT;
      lines = cjkWrap(ctx, japanese, WRAP_WIDTH);
    } finally {
      ctx.font = saved;
    }

    var words = english.split(" ");
    var maxLines = words.length; // one break per word boundary at most

    if (lines.length > maxLines) {
      // Not enough English word boundaries to express this many Japanese lines.
      // Merge the tail rather than lose text; recorded so it can be shortened.
      var head = lines.slice(0, maxLines - 1);
      head.push(lines.slice(maxLines - 1).join(""));
      lines = head;
      stats.merged++;
    }

    var breaks = planBreaks(words, lines.length);

    // Simulate the game's loop to learn the exact strings it will measure and
    // the exact fragments it will draw.
    var line = "";
    var emitted = [];
    var breakSet = {};
    for (var b = 0; b < breaks.length; b++) breakSet[breaks[b]] = true;

    for (var i = 0; i < words.length; i++) {
      var test = line + words[i] + " ";
      var shouldBreak = !!breakSet[i] && i > 0;
      // The loops compare `> 296`, so anything at or below keeps accumulating.
      testWidth.set(test, shouldBreak ? MAX_WIDTH + 100 : 1);
      if (shouldBreak) {
        emitted.push(line);
        line = words[i] + " ";
      } else {
        line = test;
      }
    }
    emitted.push(line);

    for (var j = 0; j < emitted.length; j++) {
      var jaLine = lines[j] !== undefined ? lines[j] : "";
      if (emitted[j]) {
        fragmentJa.set(emitted[j], jaLine);
        fragmentId.set(emitted[j], descId.get(english));
      }
    }

    stats.plans++;
    stats.lines += lines.length;

    // Record any line still wider than the card for the overflow report.
    try {
      var savedFont = ctx.font;
      ctx.font = DESC_FONT;
      for (var m = 0; m < lines.length; m++) {
        var w = measure(ctx, lines[m]);
        if (w > MAX_WIDTH) {
          stats.overflow.push({ text: lines[m], width: Math.round(w * 10) / 10 });
        }
      }
      ctx.font = savedFont;
    } catch (e) {}

    PJP.log("wrap plan", english.slice(0, 30) + "...", lines.length + " line(s)");
  }

  var wrap = {
    load: function (db) {
      descriptions.clear();
      byFirstToken.clear();
      testWidth.clear();
      fragmentJa.clear();
      fragmentId.clear();
      descId.clear();
      planned.clear();

      Object.keys(db).forEach(function (id) {
        var r = db[id];
        if (!r || r.category !== "research_description") return;
        if (!r.translation || r.translation === r.source) return;
        descriptions.set(r.source, r.translation);
        if (!descId.has(r.source)) descId.set(r.source, id);
        var first = r.source.split(" ")[0] + " ";
        if (!byFirstToken.has(first)) byFirstToken.set(first, []);
        byFirstToken.get(first).push(r.source);
      });
      PJP.log("research wrap: " + descriptions.size + " description(s) registered");
    },

    /*
     * Called from the measureText hook. Returns a forced width, or null to let
     * the real measurement through.
     */
    widthFor: function (ctx, text) {
      var hit = testWidth.get(text);
      if (hit !== undefined) return hit;

      // First measurement of a description always looks like "<FirstWord> ".
      // Build the plans for every description starting with that word; their
      // measurement strings diverge immediately afterwards.
      var candidates = byFirstToken.get(text);
      if (candidates) {
        for (var i = 0; i < candidates.length; i++) buildPlan(ctx, candidates[i]);
        hit = testWidth.get(text);
        if (hit !== undefined) return hit;
      }
      return null;
    },

    /* Which translation id a drawn fragment belongs to (for coverage stats). */
    idFor: function (text) {
      var hit = fragmentId.get(text);
      return hit === undefined ? null : hit;
    },

    /* Called from the fillText hook. Returns the Japanese line, or null. */
    lineFor: function (text) {
      var hit = fragmentJa.get(text);
      return hit === undefined ? null : hit;
    },

    stats: function () {
      return {
        registered: descriptions.size,
        planned: planned.size,
        plans: stats.plans,
        lines: stats.lines,
        mergedTails: stats.merged,
        overflow: stats.overflow,
      };
    },
  };

  PJP.researchWrap = wrap;
})();
