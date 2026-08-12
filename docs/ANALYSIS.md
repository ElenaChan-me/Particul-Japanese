# Particul 日本語化MOD — Phase 1 解析結果

- 調査日: 2026-08-11
- 対象: Steam版 Particul (AppID `4273120`, buildid `21967676`)
- インストール先: SteamのParticulインストールディレクトリ
  （`<Steamライブラリ>\steamapps\common\Particul`）
- **ゲームファイルは一切変更していない**（本フェーズは読み取りのみ）

各項目には確度を明記する。

| 記号 | 意味 |
|---|---|
| ✅ 確認済み | ファイル/バイナリを実際に解析して裏付けを取った |
| ⚠️ 未確認 | 実際にゲームを起動して確認する必要がある |
| ❓ 推測 | 根拠が間接的。実装前に検証が必要 |

---

## 1. ゲームエンジン

### ✅ 確認済み: Electron 39.2.7 + React 18 + WebGPU

Unity / Godot / Unreal ではない。**Webアプリ**である。

根拠:

| 根拠 | 内容 |
|---|---|
| ディレクトリ名 | `particul-win32-x64/` — Electron Forge の `--platform=win32 --arch=x64` 出力形式 |
| `version` ファイル | `39.2.7` (Electron バージョン) |
| Chromium 同梱DLL | `libEGL.dll`, `libGLESv2.dll`, `vk_swiftshader.dll`, `d3dcompiler_47.dll`, `ffmpeg.dll` |
| Chromium リソース | `resources.pak` (6.0MB), `chrome_100_percent.pak`, `icudtl.dat`, `snapshot_blob.bin`, `v8_context_snapshot.bin` |
| Electron fuse署名 | `particul.exe` 内オフセット `0xA73B630` に fuse sentinel を検出 |
| `resources/app/package.json` | `"main": ".webpack/main"`, `electron: 39.2.7`, `react: ^18.3.1`, `@electron-forge/plugin-webpack` |

**Unity/Godot/Unreal の痕跡は皆無**（`*_Data/`, `globalgamemanagers`, `*.pck`, `Engine/`, `GameAssembly.dll` いずれも存在しない）。

> ⚠️ 注意: `locales/*.pak`（56ファイル、`ja.pak` を含む）は **Chromium自身のUI文言**であり、ゲームのテキストではない。右クリックメニュー等のブラウザ由来UIの翻訳データ。**ここを弄っても日本語化はできない。**

### 技術スタック詳細（✅ `package.json` より）

| 領域 | 実装 |
|---|---|
| UI | React 18.3.1 + react-router-dom 7 |
| ビルド | webpack 5 + Babel（`@babel/preset-react`） |
| 描画 | WebGPU（`.wgsl` コンピュートシェーダを内包） |
| セーブ | `dexie` 4 (IndexedDB) + `electron-json-storage` |
| Steam連携 | `steamworks.js` 0.4.0 |
| キー入力 | `mousetrap` |
| ライセンス | MIT（`package.json`）／作者 Ilya Lopukhin |

---

## 2. 実行ファイルとファイル構成

### ✅ 確認済み

総ファイル数 115／総容量 447MB。

```
Particul/
├─ SavesDir/
│   └─ steam_autocloud.vdf          ← Steam Cloud定義のみ。セーブ本体は無い
└─ particul-win32-x64/
    ├─ particul.exe                 (201MB)  ← Electron本体
    ├─ version                      "39.2.7"
    ├─ *.dll                        (48.8MB) Chromium/ANGLE/Vulkan
    ├─ icudtl.dat, *.bin            V8スナップショット
    ├─ locales/*.pak         (56個) ← Chromium UI用。ゲーム無関係
    ├─ resources.pak                ← Chromium UI用。ゲーム無関係
    └─ resources/
        └─ app/                     ★ ゲーム本体（非圧縮・非ASAR）
            ├─ package.json
            └─ .webpack/
                ├─ main/
                │   ├─ index.js              (175KB) メインプロセス
                │   └─ native_modules/       steamworks.js ネイティブ
                └─ renderer/
                    ├─ index.html            (178B)
                    ├─ main_window/
                    │   ├─ index.html        (181B)  ★ 注入ポイント
                    │   ├─ index.js          (981KB) ★ ゲーム全コード＋全テキスト
                    │   └─ preload.js        (1.2KB)
                    ├─ 134/index.js          (10KB) Worker
                    ├─ *.ttf                 (2個) フォント
                    ├─ *.png                 (2個)
                    └─ *.mp3 / *.ogg         (18個) BGM/SE
```

### ★ 最重要: `resources/app` は ASAR 化されていない

Electron アプリは通常 `resources/app.asar` にアーカイブされるが、**本作は素の
ディレクトリとして展開されている**。つまり **ゲームコードは平文のJavaScriptとして
ディスク上に存在し、そのまま読み書きできる**。

これが日本語化MODの成立可能性を決定づけている。

---

## 3. Electron Fuse（改変防止機構）の状態

### ✅ 確認済み — `particul.exe` から直接読み出し

`tools/read_fuses.py` で fuse wire を解析した結果:

| Fuse | 状態 | MODへの意味 |
|---|---|---|
| `RunAsNode` | DISABLED | exeをNodeとして起動する裏口は無い |
| `EnableCookieEncryption` | ENABLED | — |
| `EnableNodeOptionsEnvironmentVariable` | DISABLED | `NODE_OPTIONS` によるコード注入は**不可** |
| `EnableNodeCliInspectArguments` | DISABLED | `--inspect` によるデバッガ注入は**不可** |
| `EnableEmbeddedAsarIntegrityValidation` | **DISABLED** | **アプリファイルの完全性検証は行われない** |
| `OnlyLoadAppFromAsar` | **DISABLED** | **展開ディレクトリからのロードが許可されている** |
| `LoadBrowserProcessSpecificV8Snapshot` | DISABLED | — |
| `GrantFileProtocolExtraPrivileges` | ENABLED | `file://` に追加権限あり |

**結論:** `resources/app/` 配下のファイルを編集しても、Electron 側の検証で
弾かれることはない。一方、環境変数やコマンドライン経由の「ファイルを触らない注入」は
**すべて封じられている**。

→ **最低1つはゲームファイルを変更する必要がある。** これは回避不可能。
　 したがって「変更するファイル数と変更量を最小化する」方向で設計する。

---

## 4. Localization機構

### ✅ 確認済み: **存在しない**

- i18n / i18next / react-intl 等のライブラリは `package.json` に**無い**
- バンドル内に `LocalizationManager` 相当の仕組みは**無い**
- 言語切替UI・言語設定の保存項目も**無い**
- Steam の `appmanifest` は `"language" "english"` 固定だが、ゲーム側はこれを読んでいない

**全UIテキストは英語のハードコード文字列として `renderer/main_window/index.js` に
直接埋め込まれている。**

JSXは Babel の **classic runtime** でコンパイルされているため、画面に出る文字列は
`createElement` の第3引数以降に素の文字列リテラルとして現れる:

```js
e.createElement("button", { style:{ fontSize:"2em" } }, "New Game")
                                                        ^^^^^^^^^^ これが画面の文字
```

---

## 5. ゲーム内テキストの所在と規模

### ✅ 確認済み

すべて `resources/app/.webpack/renderer/main_window/index.js`（981KB）の中にある。
`tools/extract_ui_text.py` による抽出結果:

| 分類 | 件数 | 格納形式 | 描画方法 |
|---|---:|---|---|
| JSX直書きUIテキスト | **135** | `createElement(..., "text")` | DOM |
| 研究ツリー 名称 | **~66** | `{ name: "..." }` | **Canvas** |
| 研究ツリー 説明文 | **65** | `{ description: "..." }` | **Canvas** |
| アセンション特典名 | 5 | `{ name: "..." }` | DOM |
| パーティクル内部名 | 12 | `{ name: "sand" }` 等（小文字） | DOM + Canvas |
| Canvas研究ステータス文 | 6 | 三項演算子内の文字列 | **Canvas** |
| エラー画面 | 4 | JSX | DOM |
| **翻訳対象 合計（概算）** | **約 290** | | |

主なテキスト所在オフセット（`index.js` 内バイト位置）:

| オフセット | 内容 |
|---|---|
| `179,656 – 180,890` | パーティクル定義テーブル（sand〜gamewinnium） |
| `265,593 – 266,959` | スロットマシン演出（JACKPOT!, ALL BOOTS... RE-SPIN! 等） |
| `784,332 – 801,043` | **研究ツリー定義（名称＋説明文）** ← 翻訳量の最大部分 |
| `825,251 – 826,192` | アセンション特典（Industrial Specialist, Gambler, Scientist, Iron Man, Merchant） |
| `834,000 – 972,800` | 各種UI画面（統計、設定、マーケット、トレーダー、研究、オプション） |
| `980,267 – 980,713` | クラッシュ画面 |

### ⚠️ 未確認: チュートリアル

**コード上にチュートリアル/オンボーディング系の実装は発見できなかった。**
`tutorial` / `onboard` / `hint` のいずれの文字列も存在しない。
研究ツリーの進行そのものがチュートリアルを兼ねている可能性が高いが、
**実際にゲームを新規開始して確認する必要がある。**

（なお、スロットの `name:"boot"` はチュートリアルではなく、
スロットマシンのハズレ絵柄「ブーツ」。`ALL BOOTS... RE-SPIN!` に対応。）

---

## 6. 実績（Achievements）

### ✅ 確認済み: **ゲームファイル内に実績のテキストは存在しない**

実績は Steamworks 経由で API 名のみを送っている:

```js
window.electron.activateAchievement("getting_started")
window.electron.activateAchievement("iron_age")
...
```

検出した実績API名（22件）:

```
getting_started, iron_age, bronze_age, silver_age, gold_age, emeralds,
sapphires, rubies, diamonds, copium, hopium, winner, speedrunner,
jackpot, particul, marketplace, slot-spin, spin-wheel, house-always-wins,
just-skill, automation, trader, millionaire, billionaire, negotiator,
king-of-the-market, barter, space-constraints
```

**実績の表示名・説明文は Steam サーバ側（Steamworks管理画面）に保存されている。**
→ **本MODでは翻訳不可能。** 開発者にしか変更できない。
　 これは指示書 14章「実績」に対する明確な制約であり、翻訳範囲から除外する。

---

## 7. フォント

### ✅ 確認済み: 日本語グリフは 0 個

`tools/font_info.py` で TTF の `name` / `cmap` テーブルを直接パースした結果:

| ファイル | 実体 | サイズ |
|---|---|---|
| `782aa1ee171107f983f5.ttf` | **Home Video** Regular (GGBotNet) | 93.6KB |
| `7a370b0db8833f0d4c4f.ttf` | **Home Video** Bold (GGBotNet) | 105.6KB |

ライセンス: **Creative Commons Zero v1.0 Universal (CC0)** — フォント名レコードより。

Unicodeカバレッジ（両フォント共通、マップ済み 806 コードポイント）:

| ブロック | カバー率 |
|---|---:|
| Basic Latin | 100.0% |
| Latin-1 Supplement | 91.7% |
| CJK記号・句読点 | 1.6% |
| **ひらがな** | **0.0%** |
| **カタカナ** | **0.0%** |
| **CJK統合漢字** | **0.0%** |
| 半角・全角形 | 0.0% |

### CSS定義（✅ バンドル内注入CSSから抽出）

```css
@font-face { font-family:'Pixelify'; src:url('../assets/fonts/HomeVideo-BLG6G.ttf'); font-weight:normal; }
@font-face { font-family:'Pixelify'; src:url('../assets/fonts/HomeVideoBold-R90Dv.ttf'); font-weight:bold; }
body   { font-family: 'Pixelify', sans-serif; }
button { font-family: 'Pixelify', sans-serif; }
```

ファミリ名は `Pixelify` だが、中身は Home Video というピクセルフォント。

### ❓ 推測（要検証）: 文字化けは「起きない」が「見た目が崩れる」

- **DOM側**: `font-family: 'Pixelify', sans-serif` と**フォールバックが指定されている**ため、
  日本語文字は Chromium のフォントフォールバックで OS の日本語フォント
  （Windows 11 なら Yu Gothic UI / Meiryo 等）に落ちて**表示はされる**と予想される。
  豆腐（□）にはならないが、**ピクセルフォントと通常ゴシックが混在して見た目が破綻する。**

- **Canvas側**: `ctx.font = "normal 12px Pixelify"` と**フォールバック指定が無い**。
  Chromium の Canvas も通常はシステムフォールバックを行うが、
  **これは実機で必ず確認が必要。** 豆腐になる可能性が残る。

→ Phase 4 では、ピクセル調の日本語フォント（DotGothic16 / PixelMplus / Misaki 等）を
　 追加同梱し、`@font-face` を上書きする方式を推奨。**現時点では未検証。**

---

## 8. UIシステムと日本語化による崩れの予測

### ✅ 確認済み: Canvas の禁則処理が日本語で破綻する

研究ラボ画面は **DOM ではなく `<canvas>` に `fillText` で描画**されている。
その中に自前のワードラップ実装があり（`renderer.pretty.js:29014-29037`）:

```js
function(ctx, text, x, y) {
  for (var words = text.split(" "), line = "", ty = y, i = 0; i < words.length; i++) {
    var test = line + words[i] + " ";
    ctx.measureText(test).width > 296 && i > 0
      ? (ctx.fillText(line, x, ty), line = words[i] + " ", ty += 14)
      : line = test
  }
  ctx.fillText(line, x, ty)
}(ctx, node.description, A + 8, u.y - (f + 16) + 28);
```

**`text.split(" ")` は半角スペース区切り。日本語には単語間スペースが無いため、
説明文全体が「1単語」となり改行が一切発生せず、296px の枠を突き抜ける。**

→ これは推測ではなく、コードから確定する不具合。Phase 6 の最優先項目。
→ 対策には CJK 対応の折り返し処理を差し込む必要がある。

### ✅ 確認済み: 文が細切れに分割されている（翻訳品質上の最重要課題）

JSX 直書きテキスト 135 件のうち **30 件が文の断片**（先頭または末尾が空白）。
React が変数を挟んで連結しているため:

```js
// 実際のコード（トレーダー表示）
"sells 15 ", item, " every ", n, "  s"
// 英語: "sells 15 iron every 3 s"
```

**断片を個別に機械翻訳すると日本語の語順が崩壊する。**
断片は必ず**グループ単位**で訳し、変数の位置は固定したまま前後の文字列を
再配分する方針が必要:

```js
// 良い例: 変数位置はそのまま、周囲の語を日本語の語順に合わせて再配分
"",  item, " を15個、", n, "秒ごとに販売"
// → "iron を15個、3秒ごとに販売"
```

日本語は後置助詞・SOV なので、**数値の後ろに単位・助詞を置く**形にすれば
多くの断片は語順を変えずに自然な日本語にできる。

要グループ翻訳の断片一覧（30件）:

```
Slot Spins –          Wheel Rolls –         Market Negotiations –
Total Slot Spins –    Total Wheel Rolls –   Total Market Negotiations –
Playtime –            Playtime:             Total Score:
score x               spins per year        available
Use                   To increase            chance by
Negotiate              prices               sell cap:
 x 2                  Turn                  sells 15
 every                  s                   hire trader
Spins                  Text                  base
 bonus                 (MAX)                1 in
```

### ✅ 確認済み: UIスケーリング

CSS `.scale-container` が画面幅で `transform: scale()` される（0.3〜1.5）。
レイアウトはピクセル固定値ベース（`width:300`, `gap:7`, `fontSize:"2em"` 等）で、
**Flexbox による自動伸縮が乏しい**。日本語は英語より横幅が縮む場合が多いが、
説明文は逆に長くなる箇所もあるため、両方向の確認が必要。

### ✅ 確認済み: リサイズでリロードされる

メインプロセスに `window.on("resized", () => window.reload())` がある。
→ MOD のスクリプトは**リロード後も再実行される必要がある**（冪等性が必須）。

---

## 9. セキュリティ設定と注入可能性

### ✅ 確認済み

メインプロセスのウィンドウ生成（`main.pretty.js:15846-15872`）:

```js
new BrowserWindow({
  show:false, frame:false, autoHideMenuBar:m,
  fullscreen: !m && "fullscreen"===f,
  maximized:true, fullScreenable:true, resizable:true,
  webPreferences: {
    devTools: false,
    preload: path.resolve(__dirname, "../renderer", "main_window", "preload.js"),
    backgroundThrottling: false
  }
})
window.loadURL(`file://${path.resolve(__dirname,"..","renderer","main_window","index.html")}`)
```

| 項目 | 値 | MODへの意味 |
|---|---|---|
| `contextIsolation` | 未指定 → **true**（Electron 39 既定） | preload は隔離ワールド。**preload からページのDOMは操作できない** |
| `sandbox` | 未指定 → **true**（既定） | 同上 |
| `nodeIntegration` | 未指定 → **false**（既定） | レンダラで Node API は使えない |
| `devTools` | **false** | DevTools は開けない。デバッグ手段が限られる |
| **CSP** | **設定されていない** | `onHeadersReceived` も `<meta http-equiv>` も無し |
| ロード元 | `file://` ローカル | 外部通信なし |

**→ `index.html` に `<script>` タグを追加すれば、そのスクリプトはメインワールドで
無条件に実行される。CSP に阻まれない。** これが最も低侵襲な注入経路。

`preload.js` が公開しているブリッジ（✅）:

```
handleAppFocus, getAllDisplays, getCurrentDisplay, setCurrentDisplay,
getCurrentWindowMode, setCurrentWindowMode, activateAchievement,
getAchievements, clearSave, importSave, exportSave, exit
```

翻訳に使える API は含まれない（＝MODは純粋にレンダラ側で完結させる必要がある）。

---

## 10. セーブデータの所在

### ✅ 確認済み — 日本語化MODはセーブに一切触れない

| 種別 | 場所 |
|---|---|
| ゲーム本体セーブ | `%APPDATA%\particul\IndexedDB\file__0.indexeddb.leveldb\` (Dexie) |
| 設定 | `%APPDATA%\particul\storage\*.json`（現在は `current-display.json` のみ） |
| Steam Cloud | `SavesDir\steam_autocloud.vdf`（定義のみ、実体なし） |

セーブは**ゲームインストールフォルダの外**にある。
→ MODの導入・削除でセーブが失われることはない（Test 7/8 のリスクは低い）。

---

## 11. MOD方式の評価

指示書 7章の優先順位に沿って評価する。

| # | 方式 | 可否 | 判定 |
|---|---|---|---|
| 1 | 公式Localization機構を利用 | ❌ | **機構が存在しない** |
| 2 | 外部Localizationファイルを追加 | ❌ | 読み込む側の実装が無い |
| 3 | MODローダーを利用 | ❌ | MOD機構なし。Electron向けの汎用ローダーも無い |
| 4 | ランタイムフック | ⭕ | **`index.html` に1行追加してJSを注入。CSPなし・fuse制限なしで成立** |
| 5 | アセット差し替え | △ | フォント追加時に併用（ただし新規ファイル追加で足りる） |
| 6 | ゲームファイル直接改変 | △ | 981KB バンドルの文字列書き換え。実装は容易だが侵襲が最大 |

`NODE_OPTIONS` / `--inspect` / ASAR差し替えといった「ファイルを触らない」手法は
**fuse で全て封じられている**（3章）。よって**最低1ファイルの変更は不可避**。

### 推奨方式: ランタイムフック方式（方式4）

**変更するゲームファイルは `main_window/index.html`（181バイト）の1行のみ。**

```html
<!-- 変更前 -->
<script defer="defer" src="../main_window/index.js"></script>

<!-- 変更後: 1行を前に挿入するだけ -->
<script src="../ja/particul-ja.js"></script>
<script defer="defer" src="../main_window/index.js"></script>
```

注入スクリプト（`renderer/ja/` に新規追加、Steam の管理外ファイル）が、
バンドル読み込み**前**に以下のブラウザAPIをフックする:

| フック対象 | 目的 |
|---|---|
| `Node.prototype.textContent` (setter) | React が書き込むDOMテキストを翻訳 |
| `CharacterData.prototype.nodeValue` (setter) | 同上（React の text 更新経路） |
| `Document.prototype.createTextNode` | 初回生成時のテキストを翻訳 |
| `CanvasRenderingContext2D.prototype.fillText` | 研究ラボのCanvasテキストを翻訳 |
| `CanvasRenderingContext2D.prototype.measureText` | CJK折り返しの是正に利用 |

**利点**
- ゲーム本体のコード（981KBバンドル）は**一切改変しない**
- アンインストールは `index.html` の1行削除 + 追加フォルダ削除のみ
- Steam の「ファイル整合性チェック」で `index.html` は自動復元される（= 安全弁になる）
- 翻訳データ（JSON）とMODロジックが完全に分離される
- ゲーム更新後も、バンドルの中身が変わらなければ翻訳が生き残る可能性がある

**リスク / 未検証事項（⚠️）**
- React の再レンダリングと翻訳フックの競合 → **実機検証必須**
- Canvas 側は「英語のまま折り返された行の断片」が `fillText` に渡ってくる。
  説明文は先頭断片を検出して全文を自前で再描画し、後続断片を抑止する設計が必要。
  → **実装難度が高い箇所。ここだけ方式6（バンドル直接改変）に切り替える選択肢も残す。**
- `devTools:false` のためデバッグが困難。ログはメインプロセス側 or ファイル出力で行う。

### 代替方式（フォールバック）: バンドル文字列の静的置換（方式6）

`main_window/index.js` の文字列リテラルをオフセット単位で日本語に置換し、
原本を `.orig` として保全する。

- 利点: React との競合が原理的に起きない。Canvasの折り返し関数も直接修正できる。
- 欠点: 981KB のゲーム本体を書き換える。ゲーム更新のたびに完全に作り直しになる。

**方式4のCanvas部分が実機で成立しなかった場合の退避先とする。**

---

## 12. ゲームアップデート対応

### ✅ 確認済み: バージョン検出手段

`package.json` の `"version"` は `1.0.0` 固定で更新の指標にならない。
代わりに以下を `verify.ps1` の判定材料にする:

| 指標 | 現在値 |
|---|---|
| Steam buildid (`appmanifest_4273120.acf`) | `21967676` |
| Electron `version` ファイル | `39.2.7` |
| `main_window/index.js` SHA256 | `07F3FE89...415C88` |
| `main_window/index.html` SHA256 | `22CA7796...630FB0` |

### ✅ ベースラインハッシュ（SHA256）

```
22CA7796AC6DB93F868CE4C0E815660754DB8EF44E75612352FE10A5F8630FB0  renderer/main_window/index.html
07F3FE89624CC77407E608917F6E3DE06E1910AA86B46A69E882296956415C88  renderer/main_window/index.js
4A8C06DAEE1D1C0C2E38B511475F6FBEBC47A93168512E649A79732BC97A4F79  renderer/main_window/preload.js
FF932602E05DB5F88A126C1BB4F9082F1607369562975ED5B455DF76E3541573  main/index.js
4F2D2607162D306B02A58C47F78DE5C27143776C462052B72972DD4E8828698B  app/package.json
D9277C39A6CA71C93A033043C6A0662108831ED36DD5333E02A6C51ABD52EA41  version
```

`index.js` のハッシュが変わっていれば、翻訳キーの取りこぼしが発生している可能性を
警告する。

---

## 13. プレースホルダー

### ✅ 確認済み: `{0}` / `%s` 形式のプレースホルダーは**存在しない**

抽出した約290件の文字列に、`{0}`, `{name}`, `%s`, `%d`, `$VALUE` 等の
書式トークンは **1件も含まれていなかった**。

理由: 変数は文字列内ではなく **JSXの兄弟要素として連結**されているため
（8章「文が細切れ」参照）。

**したがって指示書11章のリスクは「プレースホルダーの破壊」ではなく、
「断片の語順崩壊」に置き換わる。** 自動テストもそちらを検査対象にする:

- 断片グループの構成要素数が翻訳前後で一致しているか
- 先頭/末尾の空白の有無が意図通りか（連結時の詰まり・余分な空白の検出）

---

## 14. 翻訳対象外とするもの

| 対象 | 理由 |
|---|---|
| Steam実績の表示名・説明 | ゲームファイル外（Steamサーバ側）。**技術的に不可能** |
| `locales/*.pak`, `resources.pak` | Chromium自身のUI。ゲーム無関係 |
| `.wgsl` シェーダ名 | 内部識別子 |
| Reactの内部エラーメッセージ | 開発者向け。指示書15章の方針に従い対象外 |
| `console.log` 系のデバッグ出力 | 同上 |
| Cheatsメニュー（`c h e a t s` / `d e v`） | 開発用。⚠️ 通常プレイで到達可能か未確認 |

---

## 15. 用語の初期候補（Phase 3 で確定）

コードから確認できたゲーム固有名詞。**世界観の確認後に確定する。**

| 英語 | 出現箇所 | 訳語候補 |
|---|---|---|
| Particul | タイトル／研究名 | パーティキュル（固有名詞・非翻訳） |
| Particle | 全体 | パーティクル |
| Extractor | 採掘装置 | 採掘機 / エクストラクター |
| Mouse Drill | クリック採掘 | マウスドリル |
| Trader | 自動売却 | トレーダー |
| Marketplace | 交換所 | マーケットプレイス |
| Research / Research Lab | 研究ツリー | 研究 / 研究ラボ |
| Slot Machine | ミニゲーム | スロットマシン |
| Price Wheel | ミニゲーム | プライスホイール |
| Ascend / Ascension | 転生要素 | アセンド / アセンション |
| Gamewinnium | 最終パーティクル | ゲームウィニウム |
| Hopium / Copium | 特殊パーティクル | ホーピウム / コーピウム |
| Boost | 研究加速 | ブースト |
| Negotiate | 価格交渉 | 交渉 |
| Term Deposit / Hedge Fund | 研究名 | 定期預金 / ヘッジファンド |

パーティクル12種: `sand, iron, copper, silver, gold, emerald, sapphire, ruby, diamond, copium, hopium, gamewinnium`

> ⚠️ 注意: パーティクル内部名は**小文字**で、ゲーム内表示にもそのまま使われている
> 可能性が高い（Canvas の `fillText(node.name)` 等）。
> 内部IDとしても使われているため、**翻訳は表示層でのみ行い、データ側は英語のまま
> 維持する**必要がある。セーブデータ互換性に直結するため最重要。

---

## 16. Phase 1 の結論と未確認事項

### 確定した事実（✅）

1. Electron 39.2.7 + React 18 の Web アプリ
2. `resources/app` は非ASARの平文ディレクトリ
3. i18n機構は存在せず、全テキストが英語ハードコード
4. 翻訳対象は約290件、すべて `main_window/index.js` に集約
5. 同梱フォント Home Video (CC0) に日本語グリフは0個
6. CSPが無いため `index.html` へのスクリプト注入が成立する
7. fuse により「ファイルを触らない注入」は全て不可能
8. 研究ラボはCanvas描画で、スペース区切り折り返しが日本語で破綻する
9. 実績テキストはゲームファイル外にあり翻訳不可能
10. セーブはインストールフォルダ外にあり、MODの影響を受けない

### 必ず実機で確認すべきこと（⚠️）

| # | 確認事項 | 影響するPhase |
|---|---|---|
| 1 | チュートリアルが存在するか | Phase 2（翻訳範囲） |
| 2 | Canvas で日本語が豆腐にならないか（フォールバック有無） | **Phase 4（最重要）** |
| 3 | DOM側で日本語がシステムフォントに落ちて表示されるか | Phase 4 |
| 4 | `textContent` フックが React の再レンダリングに耐えるか | **Phase 5（最重要）** |
| 5 | `fillText` フックで研究ラボを翻訳しきれるか | Phase 5 |
| 6 | Cheatsメニューへの到達手段 | Phase 2 |
| 7 | パーティクル名が画面にそのまま出るか（内部名との分離要否） | Phase 3 |
| 8 | 各画面の実際のレイアウト余白 | Phase 6 |

### 次のステップ（Phase 2 開始前の推奨作業）

**Step 0（推奨・破壊なし）: 実機での前提検証**

翻訳作業に着手する前に、`index.html` に**検証専用スクリプト1行**を入れて、
最大のリスク（フォント・フックの成否）を先に潰すことを強く推奨する。

- 固定の日本語文字列を数箇所に流し込むだけの最小スクリプト
- DOM / Canvas 両方で表示を確認
- `index.html` は Steam の整合性チェックで即座に復元可能

ここで方式4が成立しないと判明した場合、Phase 3以降の翻訳作業をやり直さずに
方式6へ切り替えられる。

**Step 1: Phase 2 — テキスト抽出の確定**

`build/ui-text.json` を `localization/source.json` へ昇格させ、
断片グループの定義（どの断片が1文を構成するか）を付与する。

---

## 付録: 解析に使用したツール

すべて本プロジェクト内で自作した Python スクリプト（`tools/`）。
外部ツールの導入は行っていない。詳細は [TOOLS.md](TOOLS.md) を参照。
