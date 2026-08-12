# Phase 3 — 用語集確定・翻訳DB構築

- 実施日: 2026-08-12
- **ゲームファイルは一切変更していない**（Phase 3 は読み取りのみ）
- 検証: `tools/verify_phase3.py` — **17項目すべて PASS / 用語揺れ 0件**

---

```
=== Phase 3 Result ===

Translation units:        381
Translated:               379
Not translated:             0
Needs review:               0
Proper nouns:               2   (Particul x2 — ゲームタイトル)
Technical:                  0

Fragment groups:           29   すべて翻訳済み
Placeholder validation:  PASS   （過不足・重複なし）

Glossary:                  64 terms
Terminology conflicts:      0

Canvas candidates:        165
Internal IDs modified:      0
Game files modified:        0

Next: Phase 4 — Runtime Translation Implementation
```

---

## 1. 作業順序（指示書 §4 厳守）

用語集を確定するまで本文の大量翻訳を開始していない。

```
1. 用語抽出        tools/analyze_terms.py  ← 実データから候補語を機械抽出
2. 文脈確認        出現カテゴリ数で優先順位付け
3-4. 用語集確定    localization/glossary.json / docs/GLOSSARY.md
5. 翻訳ルール確定  GLOSSARY.md §8
6-12. 本文翻訳     UI → 研究名 → 研究説明 → パーティクル → Canvas → 断片 → 条件分岐
13. 全体レビュー   verify_phase3.py + preview_fragments.py
```

---

## 2. 用語集（64語）

**指示書 §7 の候補語リストをそのまま採用していない。**

推測した語のリストで統一すると、ゲームに存在しない語を固定し、
実際に使われている語を取りこぼす。`tools/analyze_terms.py` で
Phase 2 の抽出結果そのものから候補語を抽出し、
**何カテゴリにまたがるか**で優先順位を決めた。

実測の結果、指示書が挙げた **Storage / Inventory / Mining / Production /
Tier / Level / Multiplier / Requirement は本作に存在しない**ため除外した。

代わりに実データ上位を固定:

| 用語 | 出現 | カテゴリ数 | 訳語 |
|---|---:|---:|---|
| Extractor | 23 | 5 | 採掘機 |
| Price | 16 | 5 | 価格 |
| Slot | 26 | 4 | スロット / 枠（文脈依存） |
| Machine | 18 | 4 | マシン |
| Wheel | 17 | 4 | ホイール |
| particles | 15 | 4 | パーティクル |
| Trader | 12 | 3 | トレーダー |
| Research | 12 | 3 | 研究 |

詳細は [GLOSSARY.md](GLOSSARY.md)。

### 訳し分けが必要だった語

| 語 | 問題 | 解決 |
|---|---|---|
| **slot** | Slot Machine（機械）と capacity slot（収容枠）で意味が違う | 機械=スロット / 枠=枠。両方スロットにすると `Extra Slot Column` が意味不明になる |
| **spin / roll** | 原文がスロット=spin、ホイール=roll と使い分けている | スピン / ロール で区別を保持。両機械を1文で扱う場合のみ動詞「回す」 |
| **second** | `a second trader` は序数 | 2人目（秒 ではない） |
| **iron** | 金属とアセンション名 `Iron Man` | 鉄 / アイアンマン |
| **interest + rates** | `interest rates` は複合語 | 利率（利息＋レートに分解しない） |

---

## 3. 断片グループ 29件（指示書 §21-§23）

Phase 2 で保持した `{N}` プレースホルダを**並べ替えて**自然な日本語にした。

| id | 英語 | 日本語 |
|---|---|---|
| `trader.sells_15_0_every_1_s` | `sells 15 {0} every {1}  s` | **`{1}秒ごとに{0}を15個売却`** ← 語順反転 |
| `ui.turn_0` | `Turn {0}` | `{0}にする` |
| `settings.0_text` | `{0} Text` | `テキストを{0}` |
| `gambling.0_spins_per_year` | `{0} spins per year` | `年{0}回スピン` |
| `ui.1_in_0` | `1 in {0}` | `1/{0}` |
| `extractor.buy_extractor_01_2` | `buy extractor #{0}{1} ({2})` | `採掘機#{0}を購入{1}（{2}）` |
| `marketplace.negotiate_0_prices1234` | `Negotiate {0} prices{1}({2}){3}{4}` | `{0}の価格を交渉{1}（{2}）{3}{4}` |

`tools/preview_fragments.py` が実行時の値を差し込んだ合成結果を表示する。
全29件を目視確認済み。

**プレースホルダ検証: PASS** — 全件で `{N}` が過不足なく1回ずつ使われている。

### レビューで直した箇所

`Spins {0}` を当初 `{0}スピン` としたが、`{0}` に `可能なとき` が入ると
「可能なときスピン」となり不自然だったため **`スピン：{0}`** に変更した。
合成プレビューを見なければ気付けない種類の不具合。

---

## 4. 【重要】.concat() で組み立てられる文字列 31件

Phase 3 の作業中に判明した、Phase 4 の設計を左右する事実。

条件分岐の一部は**独立した表示文字列ではなく、`.concat()` で連結される断片**だった。
実行時には1本の文字列になってDOMに届くため、
**完全一致での置換では永久にマッチしない。**

```js
// プレイ時間フォーマッタ
"".concat(t, " years ").concat(e % 12, " months (").concat(t, " min)")
//  → "3 years 5 months (3 min)" という1つの文字列になる
```

そこで各エントリを `runtimeMatch` で分類した:

| 種別 | 件数 | Phase 4 での扱い |
|---|---:|---|
| `exact` | 350 | テキストノード全体を比較して置換 |
| `substring` | 31 | 合成後の文字列に対する**部分置換**が必要 |

合成結果は検証済み:

```
EN  3 years 5 months (3 min)        JA  3年5ヶ月（3分）
EN  90 years 5 months (2 h 30 min)  JA  90年5ヶ月（2時間30分）
EN  25.00% effectiveness            JA  25.00% 効果
EN  Use 5 [img] to boost 実験設備 research by 5%
JA  5 [img]を使用して実験設備の研究を加速 +5%
```

> 分類は安全側に倒してある（`.concat()` を含む式内の文字列はすべて `substring`）。
> 部分置換は完全一致の上位互換なので、過剰分類は無害。逆は不具合になる。

---

## 5. Canvas 296px 制約（指示書 §18-§20）

文字数ではなく**推定ピクセル幅**で管理した（全角＝1em、半角＝0.5em）。

### 研究ノード名 — 折り返しなし。はみ出すと切れる

```
最大幅: 203px / 296px  （トレーダーオーバードライブIII）
→ 73件すべて収まる
```

`Loyalty Program` を「ロイヤリティプログラム」ではなく
**「ロイヤリティ制度」**にしたのはこの制約のため。

### 研究説明文 — CJK折り返し実装後の想定行数

| 行数 | 件数 |
|---:|---:|
| 1行 | 54 |
| 2行 | 18 |
| 3行 | 1 |

**日本語は英語より狭い**という実測結果が出た。

| | 平均幅 |
|---|---:|
| 英語 | 320.4px |
| 日本語 | 242.2px |
| 比 | **0.76x** |

英語は最大3行必要だが、日本語は54件が1行に収まる。
Phase 5 で CJK 折り返しを実装すれば、レイアウトは**英語より余裕が出る**。

> ただしこれは推定値。Phase 4 で `ctx.measureText()` による実測に置き換える。

---

## 6. 内部ID保護（指示書 §10-§11, §38）

**変更 0件。** 自動検証で担保している。

| 検査 | 結果 |
|---|---|
| 研究IDがバンドルの値と一致 | PASS（73件） |
| パーティクル内部キーが未変更 | PASS（12件） |
| パーティクルの `source` が内部キーのまま | PASS |
| `particles.json` が英語キーを保持 | PASS |

パーティクル名は**表示名と内部キーを兼ねている**ため、
翻訳DBでは `source: "gamewinnium"`（内部キー）と
`translation: "ゲームウィニウム"`（表示）を分離して保持する。
Phase 4 では表示直前でのみ置換する。

---

## 7. 自動テスト（指示書 §37）— 17項目すべて PASS

```
[PASS] every translatable unit is in the database        -- 0 missing
[PASS] no entries for unknown ids                        -- 0 unknown
[PASS] no dev-only strings leaked in
[PASS] every record has the required fields              -- 0 incomplete
[PASS] no empty source
[PASS] no unexplained empty translation                  -- 0 empty
[PASS] placeholders: each used exactly once, order free  -- 0 mismatched
[PASS] no numeric value dropped in translation           -- 0 lost
[PASS] research ids in the database match the bundle     -- 0 unknown ids
[PASS] all 12 particle names are in the database
[PASS] particle records still carry the internal key as source
[PASS] particles.json still holds the original English keys
[PASS] translations contain no replacement or surrogate characters
[PASS] canvas entries carry width metadata               -- 165 entries
[PASS] no non-wrapping canvas text exceeds 296px         -- 0 over
[PASS] all 29 fragment groups are translated             -- 29 found
[PASS] fragment groups keep their parts and expressions
```

### 用語揺れ検出（指示書 §34）— 0件

| 検査 | 結果 |
|---|---|
| 同一英文に複数の訳語 | **0件** |
| 用語集の訳語が反映されていない | **0件** |

初回実行では36件が検出されたが、精査した結果**すべて検出器側の誤り**だった。

| 誤検出 | 件数 | 実態 |
|---|---:|---|
| `slot` | 23 | Slot Machine（スロット）と収容枠（枠）の1語2義 |
| `jam` | 5 | 「詰まり」の動詞活用「詰まる」 |
| `iron` | 2 | 固有名詞 `Iron Man` |
| `second` | 2 | 序数「2人目」 |
| `interest`/`rates` | 2 | 複合語「利率」 |
| `spin` | 1 | **本物の揺れ**（回す／スピン）→ 修正済み |
| `Boost` | 1 | 断片の片割れ（ブーストは兄弟断片側にある） |

素朴な「原文に用語があれば訳文にも固定訳語があるはず」という検査は
誤検出だらけになる。そこで用語集自体に

- `acceptAlso` — 同一用語の別形（詰まり／詰まる、利息／利率）
- `skipWhenSourceMatches` — その語が別義で使われている原文パターン

を持たせ、**機械にも訳し分けの根拠を記録した**。
これにより残った検出は「本当に未レビューの揺れ」だけになる。

**本物の揺れは1件だけ見つかった**:
`Allows you to spin the machine` を「回して」と訳していたが、
UIボタンが「スピン！」である以上こちらに揃えるべきなので
「スロットマシンを**スピンして**」に修正。
同時に `price-wheel` の説明も「ロールして」に統一した。

---

## 8. 成果物

```
docs/
├─ PHASE3.md            本書
├─ GLOSSARY.md          用語集（判断理由つき）
└─ GLOSSARY_REVIEW.md   用語揺れ検出結果（自動生成・現在0件）

localization/
├─ glossary.json          62語（acceptAlso / skipWhenSourceMatches つき）
├─ translations.ja.json   手書き翻訳（ID→日本語）
├─ ja.json                ★翻訳DB（Phase 4 が読む唯一の成果物）
├─ source.json            Phase 2 抽出（runtimeMatch を追加）
├─ fragments.json         断片29件
├─ research.json          研究73件
├─ particles.json         パーティクル12件
└─ canvas.json            Canvas対象165件

tools/
├─ analyze_terms.py       用語候補の機械抽出
├─ build_ja.py            translations.ja.json + source.json → ja.json
├─ verify_phase3.py       17項目検証 + 用語揺れ検出
└─ preview_fragments.py   合成文のプレビュー
```

`ja.json` は**一方向参照**にしてある（`source.json` → `ja.json`）。
Phase 4 のランタイムは `ja.json` だけを読めばよい。

### ja.json のレコード形式

```json
"trader.sells_15_0_every_1_s": {
  "source": "sells 15 {0} every {1}  s",
  "translation": "{1}秒ごとに{0}を15個売却",
  "status": "translated",
  "category": "trader",
  "context": "<Component> > y.card > y > span#clicksPerSecond",
  "priority": "P1",
  "runtimeMatch": "exact",
  "fragmentGroup": true,
  "placeholders": ["{0}", "{1}"],
  "parts": [ ... ],
  "expressions": [ ... ]
}
```

---

## 9. Phase 4 への申し送り

1. **`runtimeMatch` を必ず見ること。** `substring` の31件は
   完全一致では絶対にマッチしない（4章）
2. **断片グループ29件**は `parts` の順に走査し、`{N}` を対応する式の
   出力で置換する。翻訳側は語順が変わっているため、
   元のDOM順にテキストを流し込む実装は破綻する
3. **パーティクル名は表示直前のみ置換。** データ層・比較・セーブは英語のまま
4. **Canvas幅は推定値**。`ctx.measureText()` で実測に置き換える
5. **`preserveEdgeWhitespace`** が立っている項目は前後空白を保持する。
   時間単位など例外は `ALLOW_EDGE_TRIM` に列挙済み
6. **DOM辞書とCanvas辞書を分離**する（Phase 2 の結論）。
   `fillText` は約5,500回/秒 呼ばれるため、Canvas辞書は小さく保つ

---

## 10. 本Phaseで行っていないこと

- ゲームファイルへの適用（`index.js` / `index.html` とも無改変）
- ランタイム翻訳エンジンの実装
- 実機での表示確認（Phase 4 以降）
- 日本語フォントの同梱（Phase 4）
- Canvas の CJK 折り返し実装（Phase 5）

**翻訳DBは完成したが、実機で1文字も表示確認していない。**
現時点の翻訳品質は「机上のレビュー済み」であり、
実際の表示幅・改行・文脈の妥当性は Phase 4 以降で検証する。
