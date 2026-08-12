# 技術資料 — Particul 日本語化MOD

一般ユーザー向けの説明は [README.md](../README.md) を参照。
本書は実装・保守・移植のための技術資料。

各フェーズの詳細:
[ANALYSIS.md](ANALYSIS.md) /
[STEP0.md](STEP0.md) /
[DISTRIBUTION.md](DISTRIBUTION.md) /
[PHASE2.md](PHASE2.md) /
[PHASE3.md](PHASE3.md) /
[PHASE4.md](PHASE4.md) /
[PHASE5.md](PHASE5.md) /
[RESEARCH_WRAP_ANALYSIS.md](RESEARCH_WRAP_ANALYSIS.md)

---

## 1. ゲームの構成

| 項目 | 内容 |
|---|---|
| エンジン | Electron 39.2.7 + React 18.3.1 + WebGPU |
| ゲームコード | `resources/app/.webpack/renderer/main_window/index.js`（981KB, 平文JS） |
| ASAR | **なし**。`resources/app` は展開ディレクトリ |
| i18n機構 | **なし**。全テキストが英語ハードコード |
| フォント | Home Video (GGBotNet, CC0)。**日本語グリフ 0個** |
| CSP | **未設定** |
| Electron fuse | `OnlyLoadAppFromAsar` / ASAR整合性検証ともに **DISABLED** |

### なぜ「フォルダを置くだけ」にできないか

Electron は `resources/` を `app` → `app.asar` → `default_app.asar` の順に探索し、
最初に `package.json` が読めた時点で確定する。本作は `resources/app/` が実在するため、
`app.asar` にシムを置いても永久に読まれない。

根拠（`particul.exe` の静的解析、オフセット `0xA75C93B`）:

```
Failed to locate a valid package to load (app, app.asar or default_app.asar)
```

加えて fuse により `RunAsNode` / `NODE_OPTIONS` / `--inspect` はすべて無効。
**ファイルを一切変更しない注入経路は存在しない。**

→ 最小変更として `index.html`（181バイト）に1行追加する方式を採用。

---

## 2. Bootstrap 方式

`index.html` に追加するのは以下の1行のみ。

```html
<script src="../../../../../../Particul-Japanese/mod/bootstrap.js" data-Particul-JP="1"></script>
```

- **相対パス**。ドライブ・Steamライブラリ位置・ユーザー名に依存しない
- 依存するのは `Particul-Japanese` というフォルダ名だけ
- ゲーム本体は `<script defer>` なので、この通常スクリプトが**先に**完了する

### 起動順序

```
bootstrap.js（同期）
  └─ プロトタイプフックを即座に設置       ← ゲーム本体より前に必須
  └─ mod.json / モジュール / ja.json を非同期取得
        ↓
ゲーム本体バンドル（defer）
        ↓
React 初回描画
        ↓
翻訳DB到着 → DOM を1回全走査して既描画分を回収
        ↓
MutationObserver で以降の描画を追跡
```

翻訳DBが到着するまでフックは素通しする。DB取得失敗時は翻訳のみ無効化し、
**ゲームは英語で正常起動する**。

---

## 3. DOM フック

Step 0 で実機検証した結果に基づく。

| フック | 実測呼び出し | 備考 |
|---|---:|---|
| `Node.prototype.textContent` (setter) | 19,253 | 主経路 |
| `Node.prototype.nodeValue` (setter) | 1,764 | 副経路 |
| `Document.prototype.createTextNode` | 190 | 生成時 |

### `CharacterData.prototype.nodeValue` は存在しない

DOM仕様上 `nodeValue` は **`Node`** インターフェースで定義されており、
`CharacterData` は `data` を追加するのみ。実機で記述子を列挙して確認した。

```
desc:CharacterData.nodeValue   False   ← 存在しない
desc:Node.nodeValue            True    ← 実際のフックポイント
desc:CharacterData.data        True    ← 存在するが本作では未使用（呼び出し0回）
```

### 再入・無限ループ対策

- 翻訳値の代入は同じ setter を再入させるため、`busy` フラグでガード
- MutationObserver が自分の書き込みを再処理しないよう `WeakSet<Node>` で記録
- 変換は冪等（訳文を自己写像としてキャッシュに登録）
- 全DOM再走査は**DB到着時の1回のみ**。以降は挿入されたサブツリーだけを見る

`innerHTML` は使用しない。テキストノードの値のみを書き換えるため、
React の要素構造には触れない。

---

## 4. Canvas フック

研究ツリーは DOM ではなく `<canvas>` に `fillText` で描かれる。

| canvas id | 用途 | fillText 呼び出し |
|---|---|---:|
| `screen` | パーティクル本体（WebGPU） | 0 |
| `text` | 数値ポップアップ | 551,374 |
| `researchCanvas` | 研究ツリー | 241 |

### fillText と measureText の一致

ゲームは `measureText` で折り返し位置を決めてから `fillText` で描く。
`fillText` だけ翻訳すると**英語の寸法で組んだ位置に日本語を描く**ことになるため、
両方に同一の置換を通す。

### 性能

`fillText` は Step 0 実測で毎秒約5,500回。全経路をキャッシュ優先。

- 文字列→訳文の `Map`（訳文自身も自己写像として登録し、再走査を1ヒットに）
- `ctx.font` 文字列のキャッシュ
- 幅の実測は研究テキストの初回のみ

### フォント

Home Video に日本語グリフは無いが、Chromium が**グリフ単位でフォールバック**する
ことを Step 0 でピクセル署名比較により確認済み（豆腐にならない）。

選択を明示するため、**日本語を含む文字列のときだけ** `ctx.font` に
`"Yu Gothic UI", "Yu Gothic", Meiryo, "MS Gothic", sans-serif` を追記し、
描画後に**元の font へ復元**する。ラテン文字はピクセルフォントのまま。

---

## 5. measureText 制御と CJK 折り返し

**本MODで最も込み入った部分。** 詳細は [RESEARCH_WRAP_ANALYSIS.md](RESEARCH_WRAP_ANALYSIS.md)。

### 問題

研究カードは2つの同一アルゴリズムのループで描かれる。

```
[A] カード高さ計算  index.js 内   →  f = 14 × 行数 + 78
[B] 説明文の描画
```

どちらも `text.split(" ")` を**先に**実行するため、フックに届くのは
`"Improves "` → `"Improves Trader "` → … という累積断片であり、辞書と一致しない。

### 解決

`measureText` の戻り値を制御し、**英語のループが日本語に必要な行数だけ改行するよう誘導**する。

```
1. 説明文の日本語訳を実フォントで CJK 折り返し → N 行
2. 英語の単語列に N-1 箇所の改行点を決める
3. ループが生成する測定文字列を先読みし、
   改行させたい箇所だけ幅 > 296、それ以外は幅 < 296 を返す
4. ループが出力する k 番目の英語断片を日本語の k 行目に差し替える
```

[A] と [B] が同じ幅マップを見るため、カード高さ `14N + 78` が日本語の行数と
自動的に一致する。`fillText` はゲーム自身が正しい y 座標（`a += 14`）で呼ぶため、
**MOD側は座標計算も自前描画もしない。**

### 幅マップをフォントで分岐させてはならない

[A] が実行される時点の `ctx.font` はまだ `"<zoom>px sans-serif"` であり、
説明文の実際の描画フォントに切り替わるのは [A] の**後**。
これはゲーム本体の既存の不具合（高さを実際より大きいフォントで見積もる）だが、
MOD側の含意として:

> 幅マップは**文字列のみをキー**にする。フォントで分岐すると
> [A] と [B] の判定がずれ、カード高さと描画行数が食い違う。

### 禁則処理

- 行頭に置かない: `、。，．・）］｝」』〉》〕】!?！？：；ー…`
- 行末に置かない: `（［｛「『〈《〔【`

行頭禁則の「追い出し」は**上限内に収まる場合のみ**実行する。
無条件に行うと全角1文字（12px）分あふれる（実測 296.2px の事例あり）。

---

## 6. 翻訳の適用方式

`translations/ja.json` が唯一のデータソース。コードに翻訳文を埋め込まない。

| 方式 | 件数 | 適用 |
|---|---:|---|
| `exact` | 333 | テキストノード／`fillText` 引数の完全一致 |
| `substring` | 32 | `.concat()` で連結される断片。長い順に適用し語境界を確認 |
| `fragment` | 29 | React が兄弟ノードとして描く文 |
| `regex` | 1 | 1文字リテラルの合成（研究カードの `4Y 8M`）。全文アンカー |

### substring の安全性

Phase 3 で `runtimeMatch: "substring"` と明示された項目**だけ**に限定する。
辞書全体に部分一致を適用しない。加えて語境界ガードにより、
`gold` が `golden` に、`Research` が `Researcher` に当たることはない。

### fragment（分割された文）

React は変数を挟んだ文を複数の兄弟テキストノードとして描く。

```js
createElement("span", {id:"clicksPerSecond"},
  "sells 15 ", <expr>, " every ", <expr>, "  s")
```

React が式ノードを所有しているため、**子ノードの並べ替えはできない**
（再レンダリングで必ず戻される）。

そこでプレースホルダを**昇順に固定**し、リテラルスロットだけをその場で書き換える。
日本語の語順はスロット**間**のテキスト再配分で実現する。

```
EN  sells 15 {0} every {1}  s
JA  {0}を15個、{1}秒ごとに売却
実機 砂を15個、0.25秒ごとに売却
```

#### 2つの構造的制約（自動検証で担保）

1. **プレースホルダは昇順**でなければならない（並べ替え不可）
2. **訳文のテキストは、source にテキストスロットが存在する位置にしか置けない**

制約2は Phase 4 の実機で発覚した。`Turn {0}` は末尾にテキスト枠を持たないため、
訳文 `{0}にする` の「にする」は行き場がなく捨てられていた（画面に「オフ」とだけ表示）。
`tools/verify_phase3.py` が両方を検証する。

---

## 7. 翻訳DB

```
localization/ja.json        開発用（整形済み・全メタデータ）
translations/ja.json        配布用（同内容を最小化）
```

`tools/build_ja.py` が `localization/translations.ja.json`（手書き訳）と
`localization/source.json`（抽出結果）から両方を生成する。**手でコピーしない。**

### レコード形式

```json
"trader.sells_15_0_every_1_s": {
  "source": "sells 15 {0} every {1}  s",
  "translation": "{0}を15個、{1}秒ごとに売却",
  "status": "translated",
  "category": "trader",
  "runtimeMatch": "exact",
  "fragmentGroup": true,
  "placeholders": ["{0}", "{1}"],
  "parts": [ ... ]
}
```

### 翻訳キーに英文を使わない

コード側の識別子を最優先で流用している。

| 種別 | キー形式 | 例 |
|---|---|---|
| 研究 | `research.<コード内id>.name` / `.description` | `research.research-speed-5.name` |
| パーティクル | `particle.<コード内name>` | `particle.gamewinnium` |
| データテーブル | `data.<category>.<ownerId>.<field>` | `data.ascension.iron-man.name` |
| JSX | `<category>.<英文slug>` | `menu.save_game` |

---

## 8. 内部IDの保護

パーティクル名は**表示名と内部キーを兼ねている**。

```js
{ id:1, name:"sand", threshold:1, cost:2 }   // 内部キー
rarity.types[0].name === "sand"              // 名前で比較している箇所がある
```

翻訳は**表示直前のみ**。データ層・比較・セーブは英語のまま。
`tools/verify_phase3.py` が以下を検証する。

```
[PASS] research ids in the database match the bundle exactly
[PASS] particle records still carry the internal key as source
[PASS] particles.json still holds the original English keys
```

---

## 9. 安全性

### フェイルセーフ

- 全フックを `try/catch` で包み、失敗時は**原文をそのまま**元の関数へ渡す
- `throw` によるゲーム停止は皆無（`console.warn` で報告し翻訳のみ停止）
- 翻訳DBが無い・壊れている・取得失敗 → 翻訳を無効化して英語で起動
- 辞書に無い文字列はそのまま英語表示（エラーにしない）
- 訳文に `<` `>` が含まれる項目は読み込み時に拒否（マークアップ注入の防止）

### セーブデータ

翻訳は表示層のみ。内部ID・パーティクルキー・研究IDは英語のまま維持される。

実機検証: MOD導入で複数回プレイ後、**MODを削除した英語状態で同じセーブが
正常にロード**され、進行が連続していることを確認済み。

### ネットワーク

配布構成（`"debug": false`）では `diagnostics.js` を**パッケージに含めない**。
翻訳はローカルの `ja.json` のみで完結。外部APIも自動翻訳も使用しない。

---

## 10. アンインストールとアップデート

### アンインストール

`uninstall.bat` が `backup/index.html.orig` から復元する。
バックアップが失われている場合は `mod/index.html.original` から復元する。

復元後、`index.html` は Phase 0 baseline と**バイト単位で一致**する。

### Steamアップデート / 整合性チェック

Steam が `index.html` を上書きすると Bootstrap の1行が消える。

```
Bootstrap行が消える → ゲームは正常起動、英語表示に戻るだけ
install.bat 再実行 → 日本語化が復旧
```

**ゲームが壊れる状態にはならない。** これは設計上の安全弁でもある。

`install.bat` は `certutil` で `index.html` のSHA-256を検証し、
Phase 0 baseline と異なる場合は警告を出したうえで続行する。
`index.html` の形式が想定外の場合は**変更せずに中断**する。

---

## 11. 開発ツール

すべて Python 3.10 で動作。**ユーザー側には不要**。

| ツール | 用途 |
|---|---|
| `extract_phase2.py` | バンドルから翻訳単位を抽出 |
| `verify_phase2.py` | 抽出カバレッジ監査（24項目） |
| `build_ja.py` | 翻訳DBの生成（開発用＋配布用） |
| `verify_phase3.py` | 翻訳DB整合性・用語揺れ検出（20項目） |
| `phase4_report.py` / `phase5_report.py` | 実機診断の集計 |
| `audit_distribution.py` | 配布物監査＋パッケージ生成 |
| `verify_release.py` | リリース前の総合検証 |
| `phase5_test_matrix.ps1` | 導入/削除/更新テスト（12項目） |
| `beautify.py` / `read_fuses.py` / `font_info.py` 他 | 解析補助 |

実機での検証は `mod/diagnostics.js`（`debug: true` のときのみ読み込み）が
ループバックの収集サーバへ統計を送る方式。ゲームは `devTools: false` かつ
サンドボックス有効のため、コンソールもファイルアクセスも使えないため。

> **注:** `mod/diagnostics.js` は配布パッケージにも本リポジトリにも**含まれていない**。
> 公開物のどれもソケットを開かないようにし、テレメトリと誤解されないようにするため。
> `bootstrap.js` がこれを要求するのは `mod.json` の `debug: true` のときだけで、
> リリース構成では常に `false`。再現が必要な場合は
> [PHASE4.md](PHASE4.md) / [PHASE5.md](PHASE5.md) に計測方法を記載している。
