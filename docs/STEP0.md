# Step 0 Verification — 実機前提検証

- 実施日: 2026-08-11
- 目的: ランタイムフック方式が実機で成立するかの検証（**翻訳作業は行っていない**）
- 結果: **PASS**（既知の問題1件あり）

すべての PASS / FAIL は**実機で計測した数値に基づく**。推測による記載は無い。

---

## Environment

| 項目 | 値 |
|---|---|
| Game | Particul — Steam AppID `4273120` / buildid `21967676` |
| Electron | 39.2.7 |
| Chromium renderer | React 18 / WebGPU |
| OS | Windows 11 Enterprise 10.0.26200 |
| Display | 1920x1080 |
| 実行方法 | Steam 経由 (`steam://rungameid/4273120`) — 通常プレイと同一条件 |
| 計測時間 | 最終ラン 174 秒 |
| 検証ラン数 | 3回（run1: 初回, run2: UI駆動修正, run3: 最終） |

### ゲームファイルのハッシュ

```
Original SHA-256: 22CA7796AC6DB93F868CE4C0E815660754DB8EF44E75612352FE10A5F8630FB0
Modified SHA-256: 25CB8B65FBAFE0DA69741632BDC351171CEC167AE4025EC3D8C3305345E59720
Restored SHA-256: 22CA7796AC6DB93F868CE4C0E815660754DB8EF44E75612352FE10A5F8630FB0
```

対象は `resources/app/.webpack/renderer/main_window/index.html` のみ。
**復元後、Phase 1 のベースラインとバイト単位で一致。**

---

## 変更内容（検証中のみ）

`index.html`（181バイト）に **1行のみ** 追加した。

```html
<script src="file:///E:/.../Particul-Japanese/probe/step0_probe.js" data-Particul-JP-STEP0="1"></script>
```

プローブ本体は MOD プロジェクト側に置き、**ゲームフォルダには1ファイルも追加していない**。
これによりクリーンアップの完全性が保証される（後述の検証で確認済み）。

---

## DOM

| 検証項目 | 結果 | 実測値 |
|---|---|---|
| `Node.prototype.textContent` フック | **PASS** | 19,253 回呼び出し / 11 回置換 |
| `CharacterData.prototype.nodeValue` フック | **N/A** | **プロパティが存在しない**（後述） |
| `Node.prototype.nodeValue` フック | **PASS** | 1,764 回呼び出し |
| `CharacterData.prototype.data` フック | **PASS（未使用）** | 記述子は存在。呼び出し 0 回 |
| `Document.prototype.createTextNode` フック | **PASS** | 190 回呼び出し / 1 回置換 |
| React 再レンダリング耐性 | **PASS** | 全14ステップで英語残存 **0** |

### ★ 指示書 §5 の前提が誤っていた点

指示書は `CharacterData.prototype.nodeValue` の検証を求めていたが、実機で
記述子を列挙した結果:

```
desc:CharacterData.nodeValue   False   ← 存在しない
desc:Node.nodeValue            True    ← 実際のフックポイント
desc:CharacterData.data        True
nodeValueHookedOn              Node.nodeValue
```

`nodeValue` は DOM 仕様上 **`Node` インターフェースで定義**されており、
`CharacterData` は `data` を追加するのみ。したがって
`CharacterData.prototype` から `nodeValue` の記述子は取得できない。

**正しいフックポイントは `Node.prototype.nodeValue`。**
実際に 1,764 回呼び出されており、React はこの経路も使用している。

なお `CharacterData.prototype.data` は記述子こそ存在するが、
本ゲームでは **呼び出し 0 回**。React はテキスト更新に `data` を使っていない。

→ 本番MODで必要なフックは以下の3点:

```
Node.prototype.textContent   (主経路 / 19,253回)
Node.prototype.nodeValue     (副経路 / 1,764回)
Document.prototype.createTextNode  (生成時 / 190回)
```

---

## React 再レンダリング耐性（検証C）

指示書 §6 が要求する画面遷移を、**プローブ自身が自動操作**して実施した
（`element.click()` は実クリックと同じ DOM イベントを発火し、React の
デリゲートリスナが同様に処理する）。手動クリックより再現性が高い。

破壊的操作の防止のため、`New Game` / `Ascend!` / `Yes` / `reset*` / `Exit` /
cheats 系は**明示的な拒否リスト**に入れ、ラベルが一致しても押さない実装とした。
プレイヤーの実セーブに対して実行するため。

| ステップ | textContent置換 | DOM日本語 | **英語残存** |
|---|---:|---:|---:|
| baseline (メイン画面) | 6 | 7 | **0** |
| 研究ラボを開く | 7 | 8 | **0** |
| 研究ラボ 描画完了 | 7 | 8 | **0** |
| マーケットを開く | 8 | 9 | **0** |
| マーケット 描画完了 | 8 | 9 | **0** |
| オーバーレイを閉じる | 8 | 8 | **0** |
| **研究ラボへ再進入（再マウント）** | **9** | **9** | **0** |
| 研究ラボ 再マウント完了 | 9 | 9 | **0** |
| UIを隠す | 10 | 10 | **0** |
| UI非表示状態 | 10 | 10 | **0** |
| UIを戻す | 10 | 9 | **0** |
| 最終状態 | 10 | 9 | **0** |

**判定根拠:**

1. 画面遷移のたびに `textContent` 置換カウンタが **増加**している
   （6→7→8→9→10）。これはコンポーネントがアンマウント／再マウントされ、
   **新しいテキスト書き込みがフックを通過した**ことの直接的証拠。
2. 全ステップを通じて**英語残存が常に 0**。React が翻訳を上書きして
   英語へ戻す現象は一度も発生しなかった。
3. 174秒間に `textContent` が **19,253回**呼ばれる高頻度再レンダリング下でも、
   置換は 11 回に留まり、かつ英語へ戻らなかった。
   （アイドルゲームのため数値表示は常時更新されているが、翻訳対象の
   静的ラベルは React が差分検知で書き換えないため置換回数は少ない。）

**→ React re-render: PASS**

---

## Canvas

| 検証項目 | 結果 | 実測値 |
|---|---|---|
| `fillText` フック | **PASS** | 957,197 回呼び出し / 71 回置換 |
| `measureText` フック | **PASS** | 2,507 回呼び出し |
| 日本語グリフ描画 | **PASS** | 豆腐ではないことを対照実験で確定 |
| フォントフォールバック | **PASS** | 分類 **B** |
| 日本語折り返し | **FAIL** | 624px / 上限296px（**111% 超過**） |
| 実行時エラー | **0件** | 全ラン通算 |

### 発見: Canvas は3枚構成

Phase 1 では把握できていなかった構成が判明した。

| canvas id | サイズ | fillText呼び出し | 用途 |
|---|---|---:|---|
| `screen` | 1920x1032 | 0 | パーティクル本体（WebGPU） |
| `text` | 1920x1032 | 551,374 | **数値ポップアップ層**（`+12945$`, `crit` 等） |
| `researchCanvas` | 1024x768 | 241 | **研究ツリー**（翻訳対象） |

`text` canvas が呼び出しの大半を占める。これは翻訳対象ではないが、
フックは全 `fillText` を通過するため**性能上の注意点**となる（後述）。

### 日本語グリフ判定（分類の根拠）

同一文字列を複数フォントスタックで描画し、ピクセル署名を比較した。
**Private Use Area 文字（U+E000〜）を対照群**として使用している。
どのフォントもこれをマップしないため、豆腐描画時の署名が確定的に得られる。

| ケース | ink | 幅 | 署名 |
|---|---:|---:|---|
| latin / Pixelify | 383 | 57.60 | `8d8028f1` |
| latin / sans-serif | 251 | 50.78 | `70e45512` |
| **kanji / Pixelify** | **364** | **48.00** | **`e1e43b19`** |
| kanji / Pixelify, sans-serif | 364 | 48.00 | `e1e43b19` |
| **kanji / sans-serif** | 364 | 48.00 | **`e1e43b19`** |
| kanji / Yu Gothic UI | 323 | 48.00 | `8a691712` |
| kanji / MS Gothic | 205 | 48.00 | `64e7c77a` |
| kanji / Meiryo | 335 | 48.00 | `933d5d3f` |
| katakana / Pixelify | 220 | 72.00 | `df760586` |
| **TOFU対照 / Pixelify** | 252 | 28.80 | **`6983055b`** |
| TOFU対照 / sans-serif | 352 | 48.00 | `40f0564d` |

**読み取れること:**

1. `latin/Pixelify` ≠ `latin/sans-serif` →
   **Pixelify (Home Video) は Canvas で実際に適用されている**。
2. `kanji/Pixelify` ≠ `TOFU対照/Pixelify` かつ ink=364 →
   **日本語は豆腐ではなく実グリフが描画されている**。
3. `kanji/Pixelify` == `kanji/sans-serif` →
   フォールバック先は**既定の sans-serif**（Yu Gothic UI / MS Gothic /
   Meiryo のいずれとも署名が一致しないため、Chromium 既定の
   日本語フォントに解決されている）。

**分類: B — Home Video では日本語不可だが、OSフォントへ正常にフォールバックする。**
`ctx.font` にフォールバック指定が無くても、Chromium は**グリフ単位**で
フォールバックするため問題にならない。

確認項目（指示書 §8）:

```
日本語グリフが表示される     ☑
豆腐（□）にならない          ☑
英語フォントへのフォールバックが発生する  ☑（sans-serif へ）
Canvas幅からはみ出さない     ☒  ← 折り返し不成立のため超過
文字が欠落しない             ☑
```

### 実機の研究ラボで確認

合成テストだけでなく、**ゲーム本体の `researchCanvas` に対しても確認**した。
研究カードのステータス行が `クリックで研究を予約` として日本語で正しく描画された
（`docs/screenshots/step0-canvas-research.png`）。
これはゲームが実際に生成したピクセルをそのまま取得したもので、
OS のスクリーンショットより証拠として厳密。

### 日本語折り返し（検証・§12）

ゲーム本体の折り返しアルゴリズム（`text.split(" ")` + `measureText > 296`）を
そのまま再実装して比較した。

| | 行数 | 最大幅 | 上限 | 判定 |
|---|---:|---:|---:|---|
| English | 3 | 295.2px | 296px | **ok** |
| **Japanese** | **1** | **624.0px** | 296px | **OVERFLOW** |

英語は 295.2px で上限 296px にちょうど収まる（3行に分割）。
日本語は**単語区切りの空白が無いため分割が一度も発生せず**、1行 624px となり
枠を **2.1倍** 超過する。

```
日本語折り返し: FAIL
```

これは Phase 1 でコードから予測した通りの結果であり、**実測で確定した**。

---

## Result

```
Runtime DOM hook:
PASS

Runtime Canvas hook:
PASS

Japanese font:
PASS  (表示は可能。ただし見た目はピクセルフォントと不一致)

Overall:
PASS  (既知の問題1件: Canvas折り返し)
```

指示書 §14 の分岐判定:

```
DOM hook          PASS
React re-render   PASS
Canvas Japanese   PASS
→ ケースA: ランタイムフック方式を正式採用する
```

Canvas の折り返し超過は**フォントやフックの失敗ではなく、ゲーム側の
折り返し実装が CJK 非対応であるという別問題**であるため、ケースB には該当しない。
同じ `fillText` / `measureText` フック内で解決可能（後述）。

---

## Evidence

### スクリーンショット

| ファイル | 内容 |
|---|---|
| `screenshots/step0-canvas-japanese.png` | フォント比較レンダリング。豆腐対照群を含む |
| `screenshots/step0-canvas-wrapping.png` | 296px枠に対する英語/日本語の折り返し比較 |
| `screenshots/step0-canvas-research.png` | **実機の研究ツリー Canvas**（`クリックで研究を予約` が日本語表示） |
| `screenshots/step0-dom.png` | **実機ゲーム画面全体**（DOM日本語表示） |

`step0-dom.png` で実際に日本語表示を確認したUI要素:

```
採掘機#1        (Extractor)
トレーダー       (Trader)
マーケット       (Marketplace)
スロットマシン    (Slot Machine)
研究ラボ         (Research Lab)
プライスホイール   (Price Wheel)
UIを隠す        (Hide UI)
閉じる          (Close)
```

いずれも文字化け・欠落なし。同一画面内で英語部分（`SELL` / `BOOST` /
`OPTIONS` 等）は Pixelify のまま描画されており、**混在時の見た目の差が明確に確認できる**。

### 生ログ

| ファイル | 内容 |
|---|---|
| `build/step0/reports.jsonl` | 最終ランの全レポート（JSONL） |
| `build/step0/reports-run2.jsonl` | UI駆動修正前のラン |
| `build/step0/reports-run3.jsonl` | Researchタブ追加前のラン |

---

## Known Issues

### 1. 【確定・要対応】Canvas の折り返しが日本語で機能しない

- 実測: 624px / 上限296px（111%超過）
- 原因: ゲーム本体の `text.split(" ")` が日本語に空白が無いため1トークン扱いになる
- 影響範囲: 研究ツリーの説明文（65件すべて）
- 対策案: `measureText` / `fillText` フック内で CJK 対応の折り返しを実装し、
  元の折り返し結果を破棄して自前で再描画する。
  → **Phase 6 の最優先項目。Phase 5 の設計時点で織り込む必要がある。**

### 2. 【確定】フォントの見た目が不統一

- 日本語は sans-serif にフォールバックするため、ピクセルフォント（Home Video）と
  並んだときに明らかに浮く（`step0-dom.png` で確認可能）
- 表示自体は正常なので**機能的な問題ではない**
- 対策案: ピクセル調の日本語フォント（DotGothic16 / PixelMplus / Misaki 等）を
  同梱し `@font-face` で `Pixelify` を上書き
  → Phase 4 で決定。**フォントを差し替える場合、字幅が変わるため §1 の
  折り返し対策と併せて検証すること。**

### 3. 【確定】`fillText` の呼び出し頻度が非常に高い

- 174秒で **957,197回**（約 5,500回/秒）
- うち 551,374回 は翻訳対象外の `text` canvas（数値ポップアップ）
- 現状のプローブ実装（毎回 辞書ルックアップ）でも体感上の問題は出なかったが、
  本番では以下を入れるべき:
  - `canvas.id !== 'researchCanvas'` による早期リターン
  - 翻訳結果のメモ化
  → Phase 5 の実装要件に含める。

### 4. 【未確認】自動操作できなかった画面

プローブの自動操作で以下は到達できなかった。ラベル不一致が原因であり、
**機能の不在を意味しない**。

- `Stats`（統計）画面 — 開くための導線が別ラベルの可能性
- 研究モーダル内の `Research` / `Extractors` / `Traders` タブ
  （バンドル内に `po=[{id:"research",name:"Research"},...]` として存在は確認済み。
  ただしタブは既定で Research が選択されているため、
  `researchCanvas` の描画自体は確認できている）

→ Phase 7 の本格テストで手動確認する。

### 5. 【未確認】チュートリアル

Phase 1 同様、チュートリアルらしき画面には遭遇しなかった。
既存セーブでのプレイのため新規開始時の挙動は未確認。
**新規ゲームは実セーブを破壊するため Step 0 では意図的に実行していない。**

---

## Recommended Architecture

**ランタイムフック方式を正式採用する。**

```
変更するゲームファイル:
  renderer/main_window/index.html  … 1行追加のみ

追加するファイル:
  ゲームフォルダ外（MODプロジェクト側）に配置し、絶対 file:/// URL で読み込む
```

### 必要なフック（実測に基づく確定版）

| フック | 用途 | 実測呼び出し |
|---|---|---:|
| `Node.prototype.textContent` (setter) | DOMテキスト主経路 | 19,253 |
| `Node.prototype.nodeValue` (setter) | DOMテキスト副経路 | 1,764 |
| `Document.prototype.createTextNode` | 生成時 | 190 |
| `CanvasRenderingContext2D.prototype.fillText` | 研究ツリー | 957,197 |
| `CanvasRenderingContext2D.prototype.measureText` | CJK折り返し是正 | 2,507 |

`CharacterData.prototype.nodeValue` は**存在しないため不要**。
`CharacterData.prototype.data` は存在するが**本ゲームでは未使用のため不要**。

### Phase 5 の設計要件（Step 0 で判明した分）

1. `researchCanvas` 以外の canvas は `fillText` フック冒頭で早期リターンする
2. 研究説明文は「英語のまま折り返された行断片」として渡ってくるため、
   先頭断片から全文を復元し、CJK対応の折り返しで自前描画、後続断片は抑止する
3. 翻訳辞書は前後の空白を保存したまま置換する（断片連結が詰まるのを防ぐ）
4. ウィンドウリサイズでページがリロードされるため、注入スクリプトは冪等にする
5. 破壊的UI（New Game / Ascend / reset）に触れないこと

---

## Cleanup 検証（指示書 §18 / §19）

```
Step 0 開始
  ↓ index.html に probe 追加      → 25CB8B65...E59720
  ↓ 実機検証（3ラン / 計 約5分）
  ↓ 結果記録
  ↓ probe 削除                    → 22CA7796...630FB0
Step 0 終了
```

終了時点の検証結果:

| 対象 | 結果 |
|---|---|
| `renderer/main_window/index.html` | **MATCH**（Phase 1 ベースラインと一致） |
| `renderer/main_window/index.js` | MATCH |
| `renderer/main_window/preload.js` | MATCH |
| `main/index.js` | MATCH |
| `app/package.json` | MATCH |
| `version` | MATCH |
| probe マーカーの残存 | **なし** |
| ゲームフォルダへの追加ファイル | **なし** |

**Step 0 終了時点でゲーム本体に変更は残っていない。**

---

## Distribution Architecture

配布版設計の検証結果。詳細は [DISTRIBUTION.md](DISTRIBUTION.md) を参照。

```
=== Distribution Architecture ===

External Mod Loading:
FAIL   — Electronにフォルダ自動ロード機構は存在しない

External JS Loading:
PASS   — Particul-Japanese/mod/bootstrap.js が相対パスでロード・実行された

No Game JS Modification:
PASS   — index.js (981KB) は一切変更しない

Folder-Only Installation:
FAIL   — index.html への1行追加が技術的に不可避

Index.html Modification Required:
YES    — 181バイトのファイルに1行のみ

Recommended Distribution:
外部JS + 1行Bootstrap（install.bat による自動適用）

User Installation Steps:
① SteamでParticulをインストール
② 配布ZIPを展開
③ Particul-Japanese フォルダをゲームフォルダへコピー
④ install.bat をダブルクリック
⑤ Steamから通常どおり起動

Game Update Risk:
MEDIUM — 更新時は1行が消えて英語に戻るのみ。install.bat 再実行で復旧
```

### 「フォルダを置くだけ」が不可能である根拠

`particul.exe` 内オフセット `0xA75C3E7` の Electron ブートストラップは、
`resources/` を `app` → `app.asar` → `default_app.asar` の順に探索し、
**最初に `package.json` が読めた時点で確定**する。
本作は `resources/app/` が実在するため、`app.asar` シムは永久に読まれない。

順序の根拠2点（いずれも実行ファイルから読み出し、**ゲームは未変更**）:

1. Electron自身の診断文字列（`0xA75C93B`）が同順で列挙:
   `Failed to locate a valid package to load (app, app.asar or default_app.asar)`
2. 独立した `app\0` 文字列が存在せず、`app` は `app.asar`（`0x0A733F96`）の
   先頭3バイトを指す `string_view`。これは C++ 側が
   `{"app", "app.asar", "default_app.asar"}` と定義した場合の典型的レイアウト。

加えて Phase 1 の fuse 実測により `RunAsNode` / `NODE_OPTIONS` / `--inspect`
はすべて無効化済み。**ファイルを触らない注入経路は存在しない。**

> この判定は当初、実際に `resources/app.asar` を置いて試す予定だったが、
> 万一 app.asar が優先された場合にシムの不具合でゲームが起動しなくなる
> リスクがあるため、**実行ファイルの静的解析で確定させた**。
> ゲームフォルダには一切書き込んでいない。

### 検証結果（指示書 §12 A〜G）

| # | 項目 | 結果 | 根拠 |
|---|---|---|---|
| A | 外部フォルダからJSロード | **PASS** | bootstrap.js 実行確認 |
| B | `../` 相対パスでの読み込み | **PASS** | `../../../../../../Particul-Japanese/mod/bootstrap.js` |
| C | `file://` での相対パス動作 | **PASS** | 解決先URLを実測 |
| D | CSP制限の有無 | **PASS** | 制限なし |
| E | フォルダ配置のみでロード | **FAIL** | index.html 1行が必須 |
| F | index.js無変更でDOMフック | **PASS** | 前掲 DOM セクション |
| G | index.js無変更でCanvasフック | **PASS** | 前掲 Canvas セクション |

### ★ 翻訳データを JSON で配布できることを確認

`file://` では `fetch`/XHR が既定でブロックされるため懸念していたが、
fuse `GrantFileProtocolExtraPrivileges` = ENABLED により**全て成功した**。

| 方式 | 結果 | 実測 |
|---|---|---|
| `fetch()` で `translations/ui.json` | **PASS** | `status 200`, `Marketplace=マーケット` |
| `XMLHttpRequest` | **PASS** | `status=200` |
| `<script>` 注入（`.js` データ） | **PASS** | フォールバックとして利用可 |
| `fetch()` で `mod.json` | **PASS** | バージョン判定に使用可能 |

→ 翻訳データは素の JSON として配布・編集できる。

### install.bat / uninstall.bat 実機検証

Windows標準コマンド（`copy` / `certutil` / `findstr` / `set` / `echo`）のみを使用。
**Python・Node.js・npm・Git・PowerShellスクリプトを一切要求しない。**

```
インストール前          : 22CA7796...630FB0  (181 bytes)
install.bat            : [5/5] Installed
ゲーム起動              : MODロード成功・JSON読み込み4件すべて PASS
uninstall.bat          : [2/2] Removed
アンインストール後       : 22CA7796...630FB0  (181 bytes)   ← 完全一致
```

主要6ファイルすべて **MATCH**。往復でゲームは完全に元の状態へ戻る。

実装上の落とし穴（実機で判明し修正済み）:

1. `echo !LINE! | findstr` はパイプで cmd が再パースするため、
   HTML内の `<` `>` がリダイレクトと解釈され失敗する
   → 変数ではなく**ファイル**に対して `findstr` を実行する
2. バッチの `!VAR:search=replace!` は最初の `=` で分割するため、
   検索文字列に `=` を含められない → 検索キーは `<script defer`
3. `[System.IO.Path]::GetRelativePath` は .NET Core 専用で
   PowerShell 5.1 では使えない → `Uri.MakeRelativeUri` を使用

---

## Next

**Phase 2（テキスト抽出の確定）へ進める。**

Step 0 の結果を Phase 2 以降へ引き継ぐ事項:

1. 翻訳データは DOM 用と Canvas 用で描画経路が異なるため、
   **同じ辞書でも適用箇所を区別できる構造**にする
2. 研究説明文（65件）は折り返し対策込みで設計する
3. 断片グループ（Phase 1 で特定した30件）は前後空白を保持したまま扱う
4. フォント方針（Phase 4）は、字幅が折り返し対策に影響するため
   Phase 6 と一体で検討する
