# 用語集 — Particul 日本語化

- 確定日: 2026-08-12
- 収録: 64語
- 機械可読版: [`localization/glossary.json`](../localization/glossary.json)
- 検証: `tools/verify_phase3.py`（用語揺れ **0件**）

---

## 1. この用語集の作り方

指示書 §7 は候補語のリスト（Particle / Storage / Inventory / Tier …）を挙げているが、
**それをそのまま採用していない。**

推測した語のリストで用語集を作ると、ゲームに存在しない語を統一し、
実際に使われている語を取りこぼす。そこで `tools/analyze_terms.py` で
**Phase 2 の抽出結果そのもの**から候補語を機械的に抽出し、
「何カテゴリにまたがって出現するか」で優先順位を付けた。

複数画面に登場する語ほど訳語がぶれたときの被害が大きいため、そこを固定した。

実測の結果、指示書の候補語のうち **Storage / Inventory / Mining / Production /
Tier / Level / Multiplier / Requirement はゲーム内に存在しない**か、
UI用語として使われていなかったため、用語集に含めていない。

出現分布の実測（上位）:

| 用語 | 出現 | カテゴリ数 |
|---|---:|---:|
| Extractor | 23 | 5 |
| Price | 16 | 5 |
| Slot | 26 | 4 |
| Machine | 18 | 4 |
| Wheel | 17 | 4 |
| particles | 15 | 4 |
| Select | 9 | 6 |
| Trader | 12 | 3 |
| Research | 12 | 3 |

---

## 2. 中核用語

| 英語 | 日本語 | 判断理由 |
|---|---|---|
| Particle | パーティクル | 粒子 は物理学の教科書語に読める。本作は収集資源として扱うため、アイドルゲームの語感に合うカタカナを採用 |
| **Particul** | **Particul**（訳さない） | ゲームタイトルそのもの。Steamストアの表記と切り離さないためラテン文字のまま |
| Extractor | 採掘機 | **3文字**。エクストラクターは9文字。研究ノード名は296pxのCanvasカードに**折り返しなし**で描画されるため、長さは好みではなく制約 |
| Mouse Drill | マウスドリル | |
| Trader | トレーダー | 商人 の方が短いが、本作は利息・ヘッジファンド・交渉と金融系の world building。カタカナが語感に合う |
| Marketplace | マーケット | 画面見出しとして2emで描画されるため短縮 |
| Research | 研究 | |
| Research Lab | 研究ラボ | |
| Gemstone | 宝石 | |
| resource | 資源 | |

---

## 3. 訳し分けが必要な語（最重要）

### 3.1 slot — 2つの意味を1語が兼ねている

| 文脈 | 訳語 | 例 |
|---|---|---|
| スロットマシンとその列 | **スロット** | Slot Machine → スロットマシン / Slot Column → スロット列 |
| 収容枠 | **枠** | Extra Extractor Slot → 採掘機枠追加 / Extra Trader Spot → トレーダー枠追加 |

両方を「スロット」にすると `Extra Slot Column`（スロットのスロット列）が
意味不明になる。`glossary.json` の `skipWhenSourceMatches` で
機械側にもこの区別を教えてある。

### 3.2 spin と roll — ゲームが区別している

原文は Slot Machine に **spin**、Price Wheel に **roll** を一貫して使い分けている。
両方を扱う説明文（`Better Rolls` 系）で曖昧にならないよう、この区別を保持する。

| 英語 | 日本語 |
|---|---|
| spin（スロットマシン） | スピン |
| roll（プライスホイール） | ロール |

ただし**1文が両方の機械を指す場合**は自然な動詞「回す」を使う
（例: `Automatically spins the Slot Machine and Price Wheel` →
「スロットマシンとプライスホイールを…自動で回す」）。
`acceptAlso` に登録済み。

### 3.3 second — 時間単位ではない場合がある

`Allows hiring a second trader!` の second は序数。
→ 「2人目のトレーダーを雇用可能！」（秒 ではない）

### 3.4 iron — 金属とアセンション名

| 文脈 | 訳語 |
|---|---|
| パーティクル | 鉄 |
| アセンション `Iron Man` | アイアンマン（固有名詞） |

### 3.5 interest / rates

`Your interest rates are doubled` は「利息」＋「レート」に分解せず、
日本語の複合語**利率**を使う → 「利率が2倍」

---

## 4. 機構・アクション

| 英語 | 日本語 | 備考 |
|---|---|---|
| Overdrive | オーバードライブ | |
| Efficiency | 効率 | |
| Negotiation | 交渉 | |
| Ascension / Ascend | アセンション / アセンド | |
| Boost | ブースト | |
| jam | 詰まり | ジャムは食品と紛らわしい。機械の不調としては詰まり が即座に伝わる。動詞形「詰まる」も同一用語として許容 |
| drop chance | ドロップ率 | アイドル/ガチャ系で定着した語。排出率 は硬い |
| base price | 基本価格 | |
| interest | 利息 | |
| sell / buy / hire | 売却 / 購入 / 雇用 | |
| upgrade | アップグレード | **強化・改良と混在させない**（別の機構に読める）。幅が足りないコントロールに限り **アップ** を許容（Phase 4 実機で「速度アップグレー」と切れたため）。これは同一カタカナ語の短縮であり、同義語への置換ではない |
| Mastery | 熟練 | |

---

## 5. パーティクル 12種

**内部キーと表示名を兼ねている。** 表示層でのみ置換し、データ層は英語のまま維持する
（セーブデータ互換性に直結）。

| 内部キー | 表示 | 日本語 |
|---|---|---|
| `sand` | sand | 砂 |
| `iron` | iron | 鉄 |
| `copper` | copper | 銅 |
| `silver` | silver | 銀 |
| `gold` | gold | 金 |
| `emerald` | emerald | エメラルド |
| `sapphire` | sapphire | サファイア |
| `ruby` | ruby | ルビー |
| `diamond` | diamond | ダイヤモンド |
| `copium` | copium | コーピウム |
| `hopium` | hopium | ホーピウム |
| `gamewinnium` | gamewinnium | ゲームウィニウム |

砂・鉄・銅・銀・金 を1文字の漢字にしたのは Canvas 幅対策でもある。

**copium / hopium / gamewinnium はネットスラング／架空元素**であり、
一般名詞へ意訳しない（「勝利元素」のような訳は禁止）。ネタが失われる。

---

## 6. アセンション 5種

| 内部ID | 英語 | 日本語 |
|---|---|---|
| `iron-man` | Iron Man | アイアンマン |
| `merchant` | Merchant | 商人 |
| `scientist` | Scientist | 科学者 |
| `industry-specialist` | Industrial Specialist / Industry Specialist | 産業スペシャリスト |
| （表示のみ） | Gambler | ギャンブラー |

原文は同一アセンションを `Industrial Specialist` と `Industry Specialist` の
2表記で持っているが、日本語は1つに統一する。

---

## 7. 研究名の命名規則

ローマ数字の階梯（II / III / IV / V）は**原文どおり維持**する。

```
Lab Equipment      → 実験設備
Lab Equipment II   → 実験設備II
Lab Equipment V    → 実験設備V
```

主要な研究系統:

| 英語 | 日本語 |
|---|---|
| Lab Equipment | 実験設備 |
| Research Queue | 研究キュー |
| Parallel Research | 並列研究 |
| Extractor Efficiency | 採掘機効率 |
| Extractor Overdrive | 採掘機オーバードライブ |
| Lubricants | 潤滑剤 |
| Extra Extractor Slot(s) | 採掘機枠追加 |
| Mouse Drill Speed | マウスドリル速度 |
| Trader Overdrive | トレーダーオーバードライブ |
| Extra Trader Spot(s) | トレーダー枠追加 |
| Sell Capacity | 売却容量 |
| Market Negotiation | 価格交渉 |
| Negotiation Mastery | 交渉熟練 |
| Loyalty Program | ロイヤリティ制度 |
| Professional Gambler | プロギャンブラー |
| Better Rolls | ロール強化 |
| Extra Slot Column | スロット列追加 |
| Gemstone Mastery | 宝石熟練 |
| Term Deposit / Investment Strategy / Hedge Fund | 定期預金 / 投資戦略 / ヘッジファンド |
| Hope/Cope Technology | ホープ/コープ技術 |
| The Gamewinnium | ゲームウィニウム |

`Loyalty Program` を「ロイヤリティ制度」（8文字）としたのは、
カタカナ表記「ロイヤリティプログラム」（11文字）が研究カード見出しを
はみ出すリスクがあるため。

---

## 8. 文体ルール

### UI・ボタン

簡潔に。説明文の文体を持ち込まない。

```
Settings   → 設定
Save Game  → ゲームを保存
New Game   → 新しいゲーム
Continue   → 続ける
Close      → 閉じる
Exit       → 終了
```

### 説明文

英語の語順を保持しない。日本語として自然な語順にする。

```
Speeds up research time by 25%
→ 研究速度が25%上昇        （×「研究時間を25%高速化する」）

Allows hiring a second trader!
→ 2人目のトレーダーを雇用可能！
```

### 数値・単位

数値は変更しない。単位は日本語表現にする。

```
every 15 s      → 15秒ごと
0.5s            → 0.5秒
1 in 100        → 1/100
```

日本語では**数詞と助数詞の間に空白を入れない**ため、
原文の区切り空白は落としてよい（例: `" years "` → `"年"`）。
この例外は `tools/build_ja.py` の `ALLOW_EDGE_TRIM` に明示列挙してある。

### 空白の保持

上記の例外を除き、**原文の前後空白は保持する**。
ゲームは兄弟要素を連結して表示するため、空白を落とすと数値がラベルに密着する。

```
"Slot Spins – "  →  "スロットスピン – "    ← 末尾のNBSPは数値との区切り
```

---

## 9. 翻訳しないもの

| 対象 | 理由 |
|---|---|
| 内部ID（`research-speed-5`, `iron-man`） | ゲームロジックのキー |
| パーティクル内部キー | セーブデータ互換性 |
| enum・CSSクラス・HTML属性 | 表示されない |
| `.wgsl` シェーダ名 | 表示されない |
| デバッグ／開発者向け文字列（13件） | 通常プレイで到達しない |
| Steam実績 | **ゲームファイル外**（Steamサーバ側）。技術的に不可能 |
| `Particul` | 固有名詞（ゲームタイトル） |

---

## 10. 用語揺れの自動検出

`tools/verify_phase3.py` が毎回2種類の検査を行い、
結果を [`GLOSSARY_REVIEW.md`](GLOSSARY_REVIEW.md) に出力する。

1. **同一英文に複数の訳語** — 現在 **0件**
2. **用語集の訳語が反映されていない箇所** — 現在 **0件**

素朴な「原文に用語があれば訳文にも固定訳語があるはず」という検査は
誤検出だらけになる（動詞の活用、1語2義、固有名詞）。
そのため用語集自体に以下を持たせ、機械にも区別を教えている。

- `acceptAlso` — 同一用語の別形（詰まり / 詰まる、利息 / 利率）
- `skipWhenSourceMatches` — その語が別義で使われている原文パターン
