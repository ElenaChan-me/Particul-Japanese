/*
 * Particul Japanese Translation - runtime state and diagnostics
 *
 * Keeps the counters the Phase 4 report needs, and exposes a diagnostics dump
 * that the verification harness reads back over loopback. Nothing here writes
 * to disk or to the game's save data.
 */
(function () {
  "use strict";

  var PJP = window.__PARTICUL_JP__;
  if (!PJP) return;

  var state = {
    startedAt: Date.now(),

    // Which translation ids were actually observed being rendered. Used to
    // produce TRANSLATION_MISSES.md - a unit present in the database but never
    // seen at runtime is either unreachable or matched with the wrong strategy.
    hitIds: Object.create(null),

    // Canvas width measurements taken with the real ctx.measureText, replacing
    // the Phase 3 estimates.
    widths: Object.create(null),
    overflow: Object.create(null),

    // Strings that reached the DOM/canvas but had no dictionary entry.
    unknown: Object.create(null),

    note: function (id) {
      state.hitIds[id] = (state.hitIds[id] || 0) + 1;
    },

    noteUnknown: function (text) {
      if (!text) return;
      var t = text.trim();
      // Numbers, currency and single symbols are values, not missing strings.
      if (!t || t.length > 200) return;
      if (!/[A-Za-z]/.test(t)) return;
      if (Object.keys(state.unknown).length > 800) return;
      state.unknown[t] = (state.unknown[t] || 0) + 1;
    },

    noteWidth: function (id, text, width, limit, font) {
      var prev = state.widths[id];
      if (prev && prev.width >= width) return;
      state.widths[id] = { text: text, width: Math.round(width * 10) / 10, limit: limit, font: font };
      if (width > limit) {
        state.overflow[id] = state.widths[id];
      } else {
        delete state.overflow[id];
      }
    },

    snapshot: function () {
      var e = PJP.engine;
      return {
        version: PJP.version,
        ready: PJP.ready,
        initialized: PJP.initialized,
        uptimeSec: Math.round((Date.now() - state.startedAt) / 1000),
        installed: PJP.installed,
        stats: PJP.stats,
        database: e
          ? {
              units: e.count(),
              exact: e.exactCount(),
              substring: e.substringCount(),
              fragmentParts: e.fragmentPartCount(),
            }
          : null,
        wrap: PJP.researchWrap ? PJP.researchWrap.stats() : null,
        observedIds: Object.keys(state.hitIds).length,
        hitIds: state.hitIds,
        widths: state.widths,
        overflow: state.overflow,
        unknown: state.unknown,
      };
    },
  };

  PJP.state = state;
})();
