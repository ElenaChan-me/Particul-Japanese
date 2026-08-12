# 研究説明文の折り返し — 静的解析

- 対象: `renderer/main_window/index.js`（**読み取りのみ。無改変**）
- 目的: Phase 4 で未翻訳だった研究説明文 33件の原因特定と、ランタイム層での解決方式の確定

---

## 1. 呼び出し経路

```
研究ノードにホバー
  ↓
研究カード描画関数            renderer.pretty.js:28955  (匿名関数, 引数 e=ctx, n=node, t=zoom, a=researched[])
  ↓
[A] カード高さ計算            renderer.pretty.js:28977-28994  (即時実行される無名関数)
  ↓
e.roundRect(A, u.y-(f+16), 296, f, 4)   カード枠を描く
  ↓
e.font = "bold 14px Pixelify"
e.fillText(n.name, ...)                  ノード名（折り返しなし）
  ↓
e.font = "normal 12px Pixelify"
  ↓
[B] 説明文の折り返し描画      renderer.pretty.js:29014-29040  (即時実行される無名関数)
```

`n.description` は英語の全文としてこの2つの関数に渡される。

---

## 2. [A] 高さ計算（29977-28994）

```js
f = function (e, t) {                       // e=ctx, t=n.description
  for (var n = t.split(" "), r = "", i = 0, o = 0; o < n.length; o++) {
    var a = r + n[o] + " ";
    e.measureText(a).width > 296 && o > 0
      ? (r = n[o] + " ", i += 14)           // 改行1回につき高さ+14
      : r = a
  }
  return i + 14
}(e, n.description) + 78;
```

- 戻り値 = `14 × 改行回数 + 14 + 78`
- 行数 N のとき `f = 14N + 78`

## 3. [B] 折り返し描画（29014-29040）

```js
function (e, t, n, r) {                     // ctx, text, x, y
  for (var i = t.split(" "), o = "", a = r, l = 0; l < i.length; l++) {
    var c = o + i[l] + " ";
    e.measureText(c).width > 296 && l > 0
      ? (e.fillText(o, n, a), o = i[l] + " ", a += 14)
      : o = c
  }
  e.fillText(o, n, a)                        // 最終行
}(e, n.description, A + 8, u.y - (f + 16) + 28);
```

**[A] と [B] は同一のアルゴリズム**で、同じ `measureText` 呼び出し列を生成する。
つまり [A] が数えた行数と [B] が描く行数は必ず一致する。

---

## 4. なぜ Phase 4 で 33件が未翻訳だったか

翻訳フックが文字列を見るのは `measureText` / `fillText` の時点だが、
**その前に `t.split(" ")` が済んでいる**。

フックに届くのは以下のような累積途中の断片であり、辞書と一致しない。

```
"Improves "
"Improves Trader "
"Improves Trader Overdive "
"Improves Trader Overdive critical "
"Improves Trader Overdive critical chance "
"Improves Trader Overdive critical chance slightly "
```

Phase 4 の診断ログはこの断片を 223 種類記録した。

### Phase 4 で 40件だけ翻訳できた理由

英語が1行に収まる説明文では改行が一度も起きないため、
ループを抜けた後の `e.fillText(o, n, a)` に**全文が渡る**。
ただし `o` は必ず `+ " "` で終わるため、辞書キー（末尾空白なし）と1文字ずれる。

Phase 4 では Canvas 経路にのみ末尾空白許容の再照合を入れてこれを回収した。
英語が複数行になる 33件は断片化されるため、この方法では届かない。

---

## 5. 発見: 高さ計算のフォントが描画時と違う

[A] が実行される時点で `ctx.font` はまだ **`"<zoom>px sans-serif"`**（ノード描画で設定した値）であり、
説明文の実際の描画フォント `"normal 12px Pixelify"` に切り替わるのは [A] の**後**（29013行）。

```
28941  e.font = Math.round(20 * zoom) + "px sans-serif"   ← ノードのラベル用
28977  [A] 高さ計算  ← このフォントのまま measureText している
29009  e.font = "bold 14px Pixelify"
29013  e.font = "normal 12px Pixelify"
29014  [B] 折り返し描画
```

**ゲーム本体の既存の不具合**（高さを実際より大きいフォントで見積もる）。
本MODは修正しない。ただし以下の設計上の意味を持つ:

> 幅を細工する場合、**フォントで条件を変えてはならない**。
> [A] と [B] で同じ判定にならないと、カード高さと描画行数がずれる。

したがって MOD 側の幅マップは**文字列のみをキー**にし、フォントでは分岐しない。

---

## 6. Phase 5 で採用する方式

指示書 §9 の優先順位 1〜3 に沿う。**ゲーム本体は無改変。**

### 方針

`measureText` の戻り値を制御して、**英語のループが日本語に必要な行数だけ改行するよう誘導**し、
各行の英語断片を対応する日本語の行に差し替える。

```
1. 説明文 D の日本語訳 J を、実フォントで CJK 折り返し → N 行 L[0..N-1]
2. 英語の単語列に N-1 箇所の改行点を決める
3. ループが生成する測定文字列を先読みし、
   改行させたい箇所だけ幅 > 296、それ以外は幅 < 296 を返す
4. ループが出力する k 番目の英語断片を L[k] に差し替える
```

**利点**

- [A] と [B] が同じ幅マップを見るため、カード高さ `14N + 78` が自動的に日本語の行数と一致する
- `fillText` はゲーム自身が正しい y 座標（`a += 14`）で呼ぶため、
  MOD 側で座標計算も自前描画もしない
- ゲームの描画コードには一切触れない

**制約**

英語の単語数を W とすると改行は最大 W-1 回しか作れない。
日本語が W 行より多くを必要とする場合は行を結合し、その旨を記録する
（日本語は英語より狭いため実際には発生しにくい）。

### CJK 折り返し

`measureText` による実測で1文字ずつ積む。あわせて軽い禁則処理を行う。

- 行頭に置かない: `、。，．・）］｝」』〉》〕】!?！？ー`
- 行末に置かない: `（［｛「『〈《〔【`

過剰実装は避け、上記のみとする（指示書 §13）。
