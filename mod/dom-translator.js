/*
 * Particul Japanese Translation - DOM sweep
 *
 * The prototype hooks in bootstrap.js catch everything React writes from the
 * moment they are installed, which is before the game bundle runs. This module
 * covers the one gap they cannot: text already painted while the translation
 * database was still being fetched.
 *
 * It therefore does ONE full sweep when the database arrives, then switches to
 * a MutationObserver that only inspects the nodes it is told about. There is no
 * polling and no repeated full-tree walk - fillText alone runs ~5,500 times a
 * second in this game, and the DOM must not add to that.
 *
 * Translation is applied through nodeValue on text nodes only. innerHTML is
 * never used, so React's element structure is untouched.
 */
(function () {
  "use strict";

  var PJP = window.__PARTICUL_JP__;
  if (!PJP) return;

  // Nodes whose current value we produced. Prevents a mutation record caused by
  // our own write from being processed again. WeakSet so nothing is retained.
  var ours = new WeakSet();
  var observer = null;
  var started = false;

  function translateTextNode(node) {
    var value = node.nodeValue;
    if (typeof value !== "string" || !value) return false;
    if (ours.has(node)) return false;

    var out = PJP.engine.translateDom(value);
    if (out === value) return false;

    ours.add(node);
    // Assigning re-enters the hooked setter, which re-translates the value.
    // That is harmless because translateDom is idempotent - its output maps to
    // itself in the cache - but the WeakSet keeps the observer quiet.
    node.nodeValue = out;
    return true;
  }

  function sweep(root) {
    var n = 0;
    try {
      var walker = document.createTreeWalker(
        root || document.body || document.documentElement,
        NodeFilter.SHOW_TEXT,
        null
      );
      var node;
      while ((node = walker.nextNode())) {
        if (translateTextNode(node)) n++;
      }
    } catch (e) {
      PJP.warn("DOM sweep failed", e);
    }
    return n;
  }

  function handleMutations(records) {
    for (var i = 0; i < records.length; i++) {
      var rec = records[i];
      if (rec.type === "characterData") {
        translateTextNode(rec.target);
        continue;
      }
      for (var j = 0; j < rec.addedNodes.length; j++) {
        var node = rec.addedNodes[j];
        if (node.nodeType === 3) {
          translateTextNode(node);
        } else if (node.nodeType === 1) {
          // Only the subtree that was just inserted, never the whole document.
          sweep(node);
        }
      }
    }
  }

  var dom = {
    start: function () {
      if (started) return;
      started = true;

      var swept = sweep();
      PJP.log("initial DOM sweep translated " + swept + " text node(s)");

      try {
        observer = new MutationObserver(function (records) {
          try {
            handleMutations(records);
          } catch (e) {
            PJP.stats.errors++;
          }
        });
        observer.observe(document.documentElement, {
          childList: true,
          subtree: true,
          characterData: true,
        });
      } catch (e) {
        PJP.warn("MutationObserver unavailable; relying on prototype hooks only", e);
      }
    },

    stop: function () {
      if (observer) observer.disconnect();
      observer = null;
      started = false;
    },

    sweep: sweep,
  };

  PJP.dom = dom;
})();
