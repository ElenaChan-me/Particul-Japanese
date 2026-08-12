# Phase 2 — テキスト抽出・翻訳単位確定

- 実施日: 2026-08-11
- 対象: `renderer/main_window/index.js`（980,870 bytes, SHA-256 `07F3FE89...415C88`）
- **ゲームファイルは読み取りのみ。一切変更していない。**
- **翻訳は1件も行っていない**（`translation` はすべて空文字）

---

```
=== Particul Japanese Translation — Phase 2 ===

Total extracted:          394
  DOM:                    229
  Canvas:                 146
  DOM + Canvas:            12
  fillText (status):        7

Fragment groups:           29
Duplicate candidates:      49 clusters
Conditional branches:      68
High complexity:           41

Extraction coverage:      100.0%  (Phase 1 の全文字列を保持。未説明の欠落 0)

Known omissions:          8  (すべて .wgsl シェーダファイル名／表示対象外)

Translation units:        381  (dev専用13件を除外)

Next:                     Phase 3 — Translation Database
```

---

## 1. 抽出件数と Phase 1 との差分（指示書 §27）

| | 件数 |
|---|---:|
| Phase 1 の想定 | 約 290 |
| **Phase 2 の実測** | **394** |
| 差分 | **+104** |

**増えた理由（すべて Phase 1 の取りこぼし）:**

| 要因 | 件数 | 説明 |
|---|---:|---|
| 条件分岐内の文字列 | **+68** | `c?"Saving...":p?"Saved!":"Save Game"` のように三項演算子の内部にある文字列。Phase 1 の抽出器は `createElement` の**引数がリテラルの場合のみ**を見ていたため、式の内部を一切見ていなかった |
| 研究ノードの実数化 | **+15** | Phase 1 は説明文を**文字列単位で重複排除**していた（例:「Increases Extractor speed」は5ノードで共有）。Phase 2 は**ノード単位**で保持するため、`research-speed-5` などが個別に翻訳できる |
| データテーブル | **+24** | アセンション特典（`ir=[{id,name,prosDescription}]`）、研究モーダルのタブ名（`po=[{id:"research",name:"Research"}]`）、モーダルタイトル（`title:"Price upgrade roll"`）。いずれも JSX ではないため Phase 1 の JSX 走査では拾えなかった |
| その他の内訳調整 | −3 | 分類変更・ノイズ除外による差 |

### 抽出漏れ検証

`tools/verify_phase2.py` が Phase 1 の抽出結果（`build/ui-text.json`）と
機械的に突き合わせる。

```
Phase 1 strings : 298
Phase 2 strings : 385
not carried over:   8
  engine/CSS noise   8
  dev-only           0
  UNEXPLAINED        0     ← 未説明の欠落なし
```

**意図的に除外した8件**（すべてシェーダのファイル名で、画面には出ない）:

```
compute.wgsl   count.wgsl   delete.wgsl        gamewinnium.wgsl
render.wgsl    markForDelete.wgsl   plincoCompute.wgsl   plincoRender.wgsl
```

---

## 2. 抽出中に判明した重要な事実

### 2.1 三項演算子の中に UI テキストがある

最大の発見。以下はすべて Phase 1 では**存在すら把握できていなかった**:

```js
c ? "Saving..." : p ? "Saved!" : "Save Game"     // セーブボタンの3状態
n.current.ascensions.length < 5 ? "Continue" : "New Game"
g[x].enabled ? "off" : "on"                       // 「Turn off / Turn on」
_ ? "Show" : "Hide"                               // 「Show Text / Hide Text」
B ? "ON" : "OFF"
K.includes("professional-gambler-3") ? "when possible"
  : K.includes("professional-gambler-2") ? "twice a year" : "once a year"
```

これらは**同一コントロールの排他的な状態**なので、各分岐を独立した翻訳単位
（`jsx_conditional_text`）として抽出し、`context` に兄弟分岐を併記した。

```json
{
  "id": "menu.save_game",
  "source": "Save Game",
  "type": "jsx_conditional_text",
  "context": "... - one branch of a conditional; alternatives: ['Saving...', 'Saved!']"
}
```

翻訳時に「Saving... / Saved! / Save Game」で表記や文字数を揃える判断ができる。

### 2.2 内部IDと表示テキストの区別が必須だった

条件分岐から文字列を拾うと、**ゲーム内部のキーが大量に混入した**:

```js
K.includes("iron-man")            // アセンションID
K.includes("professional-gambler-3")
"research" === s                  // タブID
```

これらを翻訳対象に含めると、翻訳者に無意味な作業をさせるうえ、
実行時に誤って置換すればゲーム挙動を壊しかねない。

そこで**文字列の使われ方**で判定するフィルタを実装した:

- `.includes(` / `.indexOf(` / `.has(` / `addResearch(` 等の引数 → 内部キー
- `===` / `!==` / `==` / `!=` の被比較値 → 内部キー

結果、**19件の内部ID**を除去（68件が残存）。
`off` / `on` / `ON` / `OFF` のような表示用文字列は正しく保持されている。

### 2.3 前後の空白（特に U+00A0）が意味を持つ

抽出初期に `.strip()` をかけていたところ、**末尾の NBSP (U+00A0) が消えて**
Phase 1 との突合で9件が不一致になった。

```
"Slot Spins – "  ← 末尾のNBSPは数値との区切り
" (MAX)"         ← 先頭のNBSPは前の数値との区切り
```

ゲームは兄弟要素を連結して表示するため、**この空白を落とすと翻訳後に
数値がラベルに密着する**。`source` は原文のまま保持し、該当36件には
`preserveEdgeWhitespace: true` と `edgeNote` を付与した。

### 2.4 研究ノードの正規表現バグ

`icon:$e` のようにミニファイ識別子が `$` を含むため、`icon:\w+` では
**研究ノードを2件取りこぼしていた**（`Lab Equipment V` / `Extra Trader Spots V`）。
`[\w$]+` に修正し 71 → **73ノード**。

---

## 3. 断片グループ（指示書 §8〜§11）— 最重要成果

**29グループ**を検出。JSX の兄弟 children が1つの文を構成しているケース。

### データ構造

式には**インデックス付きプレースホルダ**を割り当てた。
日本語は英語と語順が異なるため、`{0}` `{1}` を**並べ替えられる**ことが必須。

```json
{
  "id": "trader.sells_15_every_s",
  "type": "jsx_fragment_group",
  "source": "sells 15 {0} every {1}  s",
  "placeholders": ["{0}", "{1}"],
  "rule": "reuse every placeholder exactly once; order may change",
  "parts": [
    { "type": "text",       "value": "sells 15 " },
    { "type": "expression", "index": 0, "source": "null===(c=f.types.find(...))?void 0:c.name" },
    { "type": "text",       "value": " every " },
    { "type": "expression", "index": 1, "source": "e.createElement(\"span\",{className:...})" },
    { "type": "text",       "value": "  s" }
  ],
  "context": "<Component> > y.card > y > span#clicksPerSecond"
}
```

Phase 3 では例えば以下のように**語順を入れ替えて**翻訳できる:

```
英: sells 15 {0} every {1}  s
日: {1}秒ごとに{0}を15個販売
```

元の JSX 断片順に縛られない設計になっている（指示書 §10 準拠）。

### 検出した29グループ（抜粋）

| id | source |
|---|---|
| `trader.sells_15_every_s` | `sells 15 {0} every {1}  s` |
| `marketplace.negotiate_prices` | `Negotiate {0} prices{1}({2}){3}{4}` |
| `extractor.buy_extractor` | `buy extractor #{0}{1} ({2})` |
| `particle.use_to_increase_chance_by` | `Use {0} {1}To increase {2} chance by {3}` |
| `ui.turn` | `Turn {0}` |
| `stats.total_score_2` | `Total Score: {0}` |
| `gambling.spins` | `Spins {0}` |
| `settings.text` | `{0} Text` |
| `ui.1_in` | `1 in {0}` |

全29件は `localization/fragments.json` に格納。

---

## 4. 翻訳ID（指示書 §7）

英語本文をキーにしていない。既存コード内の識別子を最優先で利用した。

| 種別 | ID形式 | 例 | 安定性 |
|---|---|---|---|
| 研究 | `research.<コード内id>.name` / `.description` | `research.research-speed-5.name` | **最高**（コード側のidを流用） |
| パーティクル | `particle.<コード内name>` | `particle.gamewinnium` | **最高** |
| データテーブル | `data.<category>.<ownerId>.<field>` | `data.ascension.iron-man.name` | 高 |
| Canvas状態 | `canvas.research_status.<slug>` | `canvas.research_status.researching` | 高 |
| JSX | `<category>.<英文slug>` | `menu.save_game` | 中（英文変更で要再割当） |

IDの一意性・英文非依存はテストで検証済み。

---

## 5. カテゴリ分類（指示書 §16）

| カテゴリ | 件数 | | カテゴリ | 件数 |
|---|---:|---|---|---:|
| ui | 86 | | settings | 13 |
| research_description | 73 | | dev | 13 |
| research_name | 73 | | research | 13 |
| gambling | 23 | | ascension | 10 |
| particle | 21 | | extractor | 8 |
| marketplace | 18 | | canvas | 7 |
| menu | 16 | | error | 4 |
| stats | 13 | | trader | 3 |

`dev`（13件）は開発用チートメニュー等で、`translation_work.json` から除外している。

### 描画経路別（指示書 §17）

| render | 件数 | 意味 |
|---|---:|---|
| `dom` | 229 | `textContent` / `nodeValue` フックで処理 |
| `canvas` | 146 | 研究ツリー（`fillText`） |
| `dom+canvas` | 12 | **パーティクル名。両経路に出る** |
| `fillText` | 7 | 研究カードのステータス行 |

**DOM辞書とCanvas辞書は分離すべき**と結論した。理由:

1. Canvas 側は 296px の折り返し制約があり、DOM 側には無い
2. Canvas の `fillText` は約 5,500回/秒 呼ばれるため、辞書を小さく保つ必要がある
   （Step 0 実測）
3. パーティクル名12件のみ両方に出るため、**共有辞書として別管理**する

---

## 6. 優先度（指示書 §22）

| 優先度 | 件数 | 内容 |
|---|---:|---|
| P0 | 20 | メニュー・エラー（ゲーム操作に必須） |
| P1 | 185 | 通常UI・マーケット・トレーダー・採掘機 |
| P2 | 103 | 研究名・統計・アセンション・Canvas状態 |
| P3 | 73 | 研究説明文 |
| P4 | 13 | 開発用（翻訳対象外） |

---

## 7. 翻訳困難項目（指示書 §21）

`complexity: high` = **41件**

| 種別 | 件数 | 理由 |
|---|---:|---|
| 断片グループ | 29 | 語順再構成が必要 |
| パーティクル名 | 12 | **内部キーと表示名を兼ねている** |

### パーティクル名の扱い（最重要の注意点）

12種（`sand`〜`gamewinnium`）は、**表示テキストであると同時に
セーブデータ・研究価格テーブルのキー**でもある。

```js
{ id:1, name:"sand", threshold:1, cost:2, color:"#deb887" }
price: { 1:100 }          // ← キーはパーティクルID
rarity.types[0].name === "sand"   // ← 名前で比較している箇所がある
```

`context` に明記した:

> `ALSO USED AS AN INTERNAL KEY - translate at display time only, never in save data`

Phase 5 では**表示直前のみ**置換し、データ層は英語のまま維持する。

---

## 8. 重複候補（指示書 §20）

**49クラスタ**を検出。**統合はしていない**（`duplicates.json` に報告のみ）。

判定は正規化（大小文字・空白・記号を無視）した一致。
各エントリには `sameSource: true` を付与。

文脈で訳し分ける可能性があるため、Phase 3 で個別に判断する。例:

- `Research`（タブ名） / `research`（内部ID・除外済み） / `Research Lab`（画面名）
- `Marketplace`（画面名） / `The Marketplace`（研究名）
- `Extractor`（見出し） / `Extractors`（タブ名）

---

## 9. 研究ツリー（指示書 §18）

**73ノード**。各ノードについて以下を保持:

```json
{
  "researchId": "research-speed-5",
  "name": "Lab Equipment V",
  "description": "Speeds up research time by 200%",
  "requirements": ["research-speed-4"],
  "price": { "2": 40000, "3": 30000, "4": 1000 },
  "duration": 16,
  "x": 640, "y": 0,
  "offset": 794515
}
```

`price` のキーはパーティクルID（1=sand … 11=hopium）。
`requirements` により前提関係が復元できるため、Phase 3 で
**研究ツリーの系統ごとに用語を統一**できる。

---

## 10. パーティクル（指示書 §19）

**12種すべて**抽出。

| id | name | threshold | cost | color |
|---:|---|---:|---:|---|
| 1 | sand | 1 | 2 | `#deb887` |
| 2 | iron | 100 | 10 | `#cccccc` |
| 3 | copper | 200 | 30 | `#cc7733` |
| 4 | silver | — | — | — |
| 5 | gold | — | — | — |
| 6 | emerald | — | — | — |
| 7 | sapphire | — | — | — |
| 8 | ruby | — | — | — |
| 9 | diamond | — | — | — |
| 10 | copium | — | — | — |
| 11 | hopium | — | — | — |
| 12 | gamewinnium | — | — | — |

（数値は `particles.json` に全件収録）

---

## 11. 自動テスト（指示書 §26）

`tools/verify_phase2.py` — **24項目すべて PASS**。

```
[PASS] all output files are valid JSON
[PASS] every entry has the required fields
[PASS] every entry records a source location
[PASS] translation ids are unique
[PASS] ids are not the raw English text
[PASS] every entry has a category
[PASS] JSX text was extracted                       -- 137 entries
[PASS] canvas text was extracted                    -- 165 entries
[PASS] canvas status lines were found
[PASS] fragment groups were detected                --  29 groups
[PASS] every fragment group keeps its expressions
[PASS] every fragment group has >= 2 parts
[PASS] placeholders in source match the expression parts
[PASS] text parts preserve original order
[PASS] duplicate candidates were detected           --  49 clusters
[PASS] duplicates were reported, not merged
[PASS] entries in duplicate clusters are flagged sameSource
[PASS] research nodes carry their own stable id     --  73 nodes
[PASS] research ids used as translation keys
[PASS] research requirements captured
[PASS] all 12 particles extracted
[PASS] translation_work has empty translations
[PASS] translation_work excludes dev-only strings
[PASS] no unexplained omissions                     --   0 unexplained
```

---

## 12. 成果物

```
localization/
├─ source.json            394件 — 全エントリ（文脈・位置・分類・優先度つき）
├─ fragments.json          29件 — 断片グループ（parts / expressions / placeholders）
├─ research.json           73件 — 研究ツリー（前提・価格・座標つき）
├─ particles.json          12件 — パーティクル定義
├─ canvas.json            165件 — Canvas描画対象
├─ duplicates.json         49件 — 重複候補（統合せず報告のみ）
└─ translation_work.json  381件 — 翻訳作業用（translation はすべて空）

tools/
├─ extract_phase2.py      抽出器
└─ verify_phase2.py       テスト + カバレッジ監査
```

既存ツール（`extract_ui_text.py` / `extract_strings.py`）は
**Phase 1 の独立した検証源として残す**。Phase 2 のカバレッジ監査は
この2系統の突合で成立しているため、統合はしない。

---

## 13. Phase 3 への申し送り

1. **断片グループ29件**は `{N}` を並べ替えて自然な日本語にする。
   全プレースホルダを過不足なく1回ずつ使うこと（自動検証を Phase 3 で追加する）
2. **前後空白36件**は原文の空白を保持する。落とすと数値が密着する
3. **パーティクル名12件**は表示層のみで置換。データ層は英語のまま
4. **研究説明文73件**は Canvas 296px 折り返しの制約下に入る。
   CJK折り返しを Phase 5 で実装する前提で、**1行あたりの文字数を意識した訳文**にする
5. **重複49クラスタ**は文脈ごとに訳し分けるか統一するかを判断する
6. **条件分岐68件**は兄弟分岐と表記・文字数を揃える
   （例: `Saving...` / `Saved!` / `Save Game`）
7. **用語集（GLOSSARY.md）を先に確定**してから本文翻訳に入る

---

## 14. 本Phaseで行っていないこと

- 翻訳（`translation` はすべて空文字）
- ゲームファイルへの適用
- ランタイム翻訳処理の実装
- 用語集の確定
- Steam実績の翻訳（ゲームファイル外のため技術的に不可能。Phase 1 で確定済み）
