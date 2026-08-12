/*
 * Particul Japanese Translation - dictionary and lookup
 *
 * localization/ja.json is the single source of truth (Phase 3). This module
 * turns it into three lookup structures and nothing else is ever consulted.
 *
 *   exact      - whole text node / whole fillText argument equals the source
 *   substring  - the source only ever reaches the screen glued to neighbouring
 *                text, because the game builds it with .concat()
 *   fragment   - a sentence React renders as several sibling text nodes
 *
 * FRAGMENT STRATEGY
 * -----------------
 * React owns the expression nodes inside a fragment group, so the engine cannot
 * reorder children without fighting reconciliation. Instead each literal slot is
 * rewritten in place: the translation template is split on its placeholders and
 * segment i is assigned to source slot i. Phase 3 guarantees the placeholders
 * stay in ascending order precisely so this alignment is possible, and Japanese
 * word order is achieved by redistributing text between the fixed slots.
 */
(function () {
  "use strict";

  var PJP = window.__PARTICUL_JP__;
  if (!PJP) return;

  var PLACEHOLDER = /\{\d+\}/g;
  var WORD_EDGE = /[A-Za-z0-9]/;

  var exact = new Map();        // source -> { t, id }
  var substrings = [];          // [{ source, t, id, boundedStart, boundedEnd }]
  var fragmentParts = new Map();// source slot -> { t, id }
  var cache = new Map();        // any input -> output (post-translation)
  var regexRules = [];        // anchored full-string rules
  var collisions = [];

  function addExact(source, t, id, kind) {
    if (!source) return;
    var prev = exact.get(source);
    if (prev && prev.t !== t) {
      collisions.push({ source: source, a: prev.id, b: id, kept: prev.id });
      return; // first writer wins; reported at load
    }
    if (!prev) exact.set(source, { t: t, id: id, kind: kind });
  }

  /*
   * Split a fragment template into the text that surrounds each placeholder.
   * "{0}を15個、{1}秒ごとに売却" -> ["", "を15個、", "秒ごとに売却"]
   */
  function segmentsOf(pattern) {
    return String(pattern).split(PLACEHOLDER);
  }

  function expandFragment(id, rec) {
    var parts = rec.parts || [];
    var srcSegments = segmentsOf(rec.source);
    var trSegments = segmentsOf(rec.translation);

    if (srcSegments.length !== trSegments.length) {
      PJP.warn("fragment " + id + " has mismatched slots; left in English");
      return 0;
    }

    // Walk the parts list, grouping runs of consecutive text parts. A run's
    // segment index is the number of EXPRESSIONS seen before it, not the number
    // of runs: segment 0 is the text before the first placeholder, so a group
    // that starts with an expression has an empty segment 0 and its first text
    // run belongs to segment 1.
    var added = 0;
    var exprSeen = 0;
    var i = 0;
    while (i < parts.length) {
      if (parts[i].type !== "text") {
        exprSeen++;
        i++;
        continue;
      }
      var run = [];
      while (i < parts.length && parts[i].type === "text") {
        run.push(parts[i].value);
        i++;
      }
      var replacement = trSegments[exprSeen] !== undefined ? trSegments[exprSeen] : "";
      // A run of several literals collapses into its first slot so the rendered
      // order is preserved; the remainder are blanked.
      for (var k = 0; k < run.length; k++) {
        var slot = run[k];
        var value = k === 0 ? replacement : "";
        if (!slot) continue;
        var prev = fragmentParts.get(slot);
        if (prev && prev.t !== value) {
          collisions.push({ source: slot, a: prev.id, b: id, kept: prev.id });
          continue;
        }
        if (!prev) {
          fragmentParts.set(slot, { t: value, id: id, kind: "fragment" });
          added++;
        }
      }
    }
    return added;
  }

  var engine = {
    load: function (db) {
      exact.clear();
      fragmentParts.clear();
      substrings.length = 0;
      regexRules.length = 0;
      cache.clear();
      collisions.length = 0;

      Object.keys(db).forEach(function (id) {
        var rec = db[id];
        if (!rec || typeof rec !== "object") return;
        var src = rec.source;
        var t = rec.translation;

        // Untranslated or deliberately unchanged entries are skipped entirely,
        // so they fall through to English.
        if (typeof src !== "string" || typeof t !== "string" || !t || t === src) return;

        // Reject anything that looks like markup: translations are plain text.
        if (/[<>]/.test(t)) {
          PJP.warn("translation for " + id + " contains markup; skipped");
          return;
        }

        if (rec.fragmentGroup) {
          expandFragment(id, rec);
          return;
        }

        if (rec.runtimeMatch === "regex") {
          try {
            regexRules.push({
              id: id,
              re: new RegExp(rec.pattern),
              replacement: rec.replacement,
              replacementNoGroup2: rec.replacementNoGroup2,
            });
          } catch (e) {
            PJP.warn("bad regex rule " + id, e);
          }
          return;
        }

        if (rec.runtimeMatch === "substring" || rec.alsoSubstring) {
          substrings.push({
            source: src,
            t: t,
            id: id,
            boundedStart: WORD_EDGE.test(src.charAt(0)),
            boundedEnd: WORD_EDGE.test(src.charAt(src.length - 1)),
          });
          if (rec.runtimeMatch === "substring") return;
          // alsoSubstring entries stay in the exact map as well: a standalone
          // label still matches whole-value first, which is cheaper.
        }

        addExact(src, t, id, "exact");
      });

      // Longest first, so "Slot Machine spin" is consumed before "spin".
      substrings.sort(function (a, b) {
        return b.source.length - a.source.length;
      });

      if (collisions.length) {
        PJP.warn(collisions.length + " source collision(s); first definition kept", collisions.slice(0, 5));
      }
      PJP.collisions = collisions;
    },

    count: function () {
      return exact.size + substrings.length + fragmentParts.size;
    },
    exactCount: function () {
      return exact.size;
    },
    substringCount: function () {
      return substrings.length;
    },
    fragmentPartCount: function () {
      return fragmentParts.size;
    },

    /* Whole-value lookup, used by both DOM and canvas. */
    lookupExact: function (text) {
      var hit = exact.get(text);
      if (hit) return hit;
      hit = fragmentParts.get(text);
      if (hit) return hit;
      return null;
    },

    /*
     * Anchored full-string rules. Used only for text the game composes from
     * single-character literals, where substring replacement would be unsafe.
     */
    applyRegex: function (text) {
      for (var i = 0; i < regexRules.length; i++) {
        var r = regexRules[i];
        var m = r.re.exec(text);
        if (!m) continue;
        var tpl = m[2] === undefined && r.replacementNoGroup2
          ? r.replacementNoGroup2
          : r.replacement;
        var out = text.replace(r.re, tpl);
        if (out !== text) return { text: out, id: r.id };
      }
      return null;
    },

    /*
     * Substring pass, restricted to the entries Phase 3 marked as concatenated.
     * The general dictionary is never applied this way - that is what would
     * turn "Researcher" into "研究er".
     */
    applySubstrings: function (text) {
      var out = text;
      var hitId = null;
      for (var i = 0; i < substrings.length; i++) {
        var s = substrings[i];
        var at = out.indexOf(s.source);
        if (at === -1) continue;

        // Guard word boundaries when the source begins or ends mid-word.
        if (s.boundedStart && at > 0 && WORD_EDGE.test(out.charAt(at - 1))) continue;
        var after = at + s.source.length;
        if (s.boundedEnd && after < out.length && WORD_EDGE.test(out.charAt(after))) continue;

        out = out.split(s.source).join(s.t);
        hitId = s.id;
      }
      return hitId ? { text: out, id: hitId } : null;
    },

    /*
     * Full pipeline for a DOM text value. Returns the input unchanged when
     * nothing matches, so unknown strings simply stay in English.
     */
    translateDom: function (text) {
      var cached = cache.get(text);
      if (cached !== undefined) return cached;

      var result = text;
      var hit = engine.lookupExact(text);
      if (hit) {
        result = hit.t;
        PJP.state.note(hit.id);
        if (hit.kind === "fragment") PJP.stats.domFragment++;
        else PJP.stats.domExact++;
      } else {
        var sub = engine.applySubstrings(text);
        if (sub) {
          result = sub.text;
          PJP.state.note(sub.id);
          PJP.stats.domSubstring++;
        } else {
          PJP.state.noteUnknown(text);
        }
      }

      cache.set(text, result);
      // The output must also map to itself, so a re-scan of already-translated
      // text is a cache hit rather than another dictionary walk.
      if (result !== text && !cache.has(result)) cache.set(result, result);
      return result;
    },

    /* Same dictionary for canvas; the caller adds font handling. */
    translateText: function (text) {
      return engine.translateDom(text);
    },

    isTranslated: function (text) {
      return cache.get(text) === text && exact.get(text) === undefined;
    },

    dumpUnusedIds: function (db) {
      var seen = PJP.state.hitIds;
      return Object.keys(db).filter(function (id) {
        var r = db[id];
        if (!r.translation || r.translation === r.source) return false;
        return !seen[id];
      });
    },
  };

  PJP.engine = engine;
})();
