# Phase 6 — リリース準備・最終監査・配布版確定

- 実施日: 2026-08-12
- リリースバージョン: **v1.0.0**
- 方針: 新しい翻訳方式・フック・ゲーム改造は**追加していない**（指示書 §59）

---

```
=== Particul Japanese Translation — Release ===

Version:            1.0.0
Game compatibility: Particul (Steam buildid 21967676, Electron 39.2.7)

Translation:
  Units:            397
  Translated:       395  (+2 proper noun = 意図的に英語)
  Unobserved:       109  (翻訳投入済み。自動巡回で描画されなかっただけ)
  Unsupported:      0

UI:
  Reviewed:         395
  Fixed:            7  (Phase 5)
  Overflow:         0

Canvas:
  Research:         名称73/73・説明文73/73 翻訳済み
  Particle:         12/12
  CJK wrap:         PASS

Safety:
  Runtime errors:   0
  Save/Load:        PASS  (MOD ON/OFF 双方向で確認)
  Game integrity:   PASS  (Phase 0 baseline と一致)
  External network: なし  (完全オフライン)

Installer:
  Install:          PASS
  Uninstall:        PASS
  Reinstall:        PASS

Distribution:
  ZIP:              Particul-Japanese-v1.0.0.zip
  Size:             49,098 bytes (47.9 KB) / 展開後 240.6 KB / 15ファイル
  Game assets:      0
  External deps:    0  (Python / Node.js / Git 不要)

Tests:
  Passed:           98
  Failed:           0

Release status:     READY
```

---

## 1. Phase 6 で行ったこと

Phase 5 完了時点を Release Candidate として固定し、**配布に必要な整備のみ**を行った。

| 項目 | 内容 |
|---|---|
| バージョン確定 | `0.1.0` → **`1.0.0`**。ゲーム側バージョンとは分離 |
| `mod.json` | 配布用メタデータとして整理（id / language `ja-JP` / offline / 免責） |
| `README.md` | 専門用語を排除。バージョン表・不具合報告項目・免責事項を追加 |
| `CHANGELOG.md` | 新規作成 |
| `LICENSE` | 新規作成。MIT + ゲーム資産・フォント非再配布の明記 |
| `docs/TECHNICAL.md` | 技術資料を新規作成（READMEから技術説明を分離） |
| `.gitignore` | 新規作成 |
| `tools/verify_release.py` | リリース前の総合検証（42項目）を新規作成 |
| `release-manifest.json` | ファイル一覧とSHA-256を自動生成 |
| リリースZIP | `dist/Particul-Japanese-v1.0.0.zip` を生成 |

**翻訳文・翻訳方式・フック・ゲーム本体への変更は一切していない。**

---

## 2. Source と Release の分離（指示書 §31）

| | Source（開発リポジトリ） | Release ZIP |
|---|---|---|
| `mod/*.js`（6モジュール） | ○ | ○ |
| `mod/diagnostics.js` | ○ | **×** |
| `translations/ja.json` | ○ | ○ |
| `localization/*` | ○ | × |
| `tools/*` | ○ | × |
| `docs/*` | ○ | × |
| `build/` `probe/` `dist/` | ○ | × |
| `README` / `CHANGELOG` / `LICENSE` / `mod.json` | ○ | ○ |
| `install.bat` / `uninstall.bat` | ○ | ○ |
| `release-manifest.json` | 自動生成 | ○ |

`mod/diagnostics.js` は開発時のみ `mod.json` の `debug: true` で読み込まれる
検証用モジュール。**配布パッケージには含まれない**ため、リリース版が
ループバックであれ何であれ接続を試みることはない。

---

## 3. 最終テスト結果

### 3.1 リリース検証（`tools/verify_release.py`）— 42項目 PASS

```
=== package contents ===
  [PASS] all required files present
  [PASS] no game assets redistributed
  [PASS] no forbidden filenames
  [PASS] no font files bundled
  [PASS] no development files shipped
  [PASS] diagnostics module excluded
  [PASS] package size is reasonable          -- 240.6 KB

=== offline / security ===
  [PASS] no network endpoints in shipped code
  [PASS] no obfuscated/minified code
  [PASS] no XHR / no beacon / no websocket / no innerHTML / no eval
  [PASS] fetch is used only for local MOD files

=== metadata ===
  [PASS] mod id / version 1.0.0 / language ja-JP / debug disabled
  [PASS] declared offline
  [PASS] baseline hash recorded

=== installer ===
  [PASS] installer verifies the game version
  [PASS] installer backs up before writing
  [PASS] installer refuses a double install
  [PASS] installer aborts on unexpected format
  [PASS] uninstaller restores from backup
  [PASS] uninstaller is safe when not installed
  [PASS] no user dependency on Python/Node
  [PASS] reference copy of the original index.html shipped

=== translation database ===
  [PASS] 397 units / 395 translated
  [PASS] no markup in translations
  [PASS] placeholders intact
  [PASS] fragment placeholders ascending   -- 29 groups
  [PASS] particle internal keys unchanged  -- 12 particles
  [PASS] research ids preserved as keys    -- 146 keys

=== game files ===
  [PASS] core game files match the Phase 0 baseline
  [PASS] index.html is baseline or baseline + exactly one line
  [PASS] nothing added to resources/

=== release artefacts ===
  [PASS] ZIP has a single top-level folder
  [PASS] ZIP contains no game assets
```

#### 検証器側の誤検出を2件修正

初回実行で `no innerHTML` と `no user dependency on Python/Node` が FAIL になった。
調査の結果、**どちらもコメント文への誤マッチ**だった。

```
dom-translator.js:14  * ... innerHTML is never used ...
install.bat:9         rem require Python, Node.js, npm, Git or any PowerShell script
```

つまり「使っていない」と明記している文言そのものに反応していた。
ルールを緩めるのではなく、**コメントを除去してから判定する**よう検証器を修正した。
実際の `x.innerHTML = ...` は引き続き FAIL になる。

### 3.2 クリーンインストール検証（指示書 §24）

**リリースZIPを実際に展開して**検証した。開発用フォルダが暗黙に補っている
ファイルがないことを確認するため、開発ツリーを一時的に退避したうえで実施。

```
1. dist/Particul-Japanese-v1.0.0.zip をゲームフォルダへ展開   → 15ファイル
2. install.bat 実行                                          → [5/5] Installed
3. ゲーム起動                                                 → 完全に日本語表示
4. install.bat を追加で2回実行                                → Bootstrap 1行のまま
5. uninstall.bat 実行                                        → baseline とバイト一致
6. uninstall.bat をもう一度実行                               → 安全に「未導入」と応答
```

起動確認（[phase6-cleaninstall.png](screenshots/phase6-cleaninstall.png)）:

```
採掘機#1 / 125/秒 / 売却上限：1000 / 売却 / ブースト / ドロップ率+
トレーダー / 砂を15個、0.25秒ごとに売却 / アイテム選択 / 切替：オフ
ギャンブラー 上限を設定 / スピン：可能なとき / スロット 入 / ホイール 入
マーケット / スロットマシン / 研究ラボ / ゲームウィニウム 11.06%
12月 3452 / 音量 / オプション / UIを隠す / テキスト非表示
```

セーブも継続（ゲームウィニウム進捗 10.26% → 11.06%）。

### 3.3 導入/削除/更新マトリクス — 12項目 PASS

[PHASE5_TEST_MATRIX.md](PHASE5_TEST_MATRIX.md) を再実行し、全項目 PASS を再確認。

| Test | Result |
|---|---|
| Baseline restore (precondition) | PASS |
| Wrong-folder install refused | PASS |
| Fresh install | PASS |
| Only one line added (280 bytes) | PASS |
| Double install is a no-op | PASS |
| Steam update simulation | PASS |
| Recovery after update | PASS |
| Uninstall | PASS |
| Baseline restore (byte-exact) | PASS |
| Uninstall twice is safe | PASS |
| Other game files untouched | PASS |
| No files added to resources/ | PASS |

### 3.4 既存の自動検証も再実行

| ツール | 結果 |
|---|---|
| `verify_phase2.py`（抽出カバレッジ） | **24 passed, 0 failed** |
| `verify_phase3.py`（翻訳DB・用語揺れ） | **20 passed, 0 failed** |
| `audit_distribution.py`（配布物監査） | **PASS** |

**合計 98項目 PASS / 0 failed。**

---

## 4. セキュリティ監査（指示書 §18）

| 項目 | 結果 |
|---|---|
| 外部URL | **なし**（コメント除去後のコードを走査） |
| 外部HTTP通信 | **なし** |
| 外部API | **なし** |
| テレメトリ | **なし** |
| 個人情報取得 | **なし** |
| ダウンロード処理 | **なし** |
| 難読化コード | **なし**（1行500文字超のJSファイルが存在しないことを確認） |
| `eval` / `innerHTML` / `XMLHttpRequest` / `WebSocket` / `sendBeacon` | **未使用** |
| `fetch` | ローカルの MOD ファイルのみ（`MOD_ROOT` 相対） |

配布版は**完全オフライン**で動作する。

---

## 5. 配布物

```
dist/
├─ Particul-Japanese-v1.0.0.zip      49,098 bytes (47.9 KB)
└─ Particul-Japanese/                展開後 240.6 KB / 15ファイル
   ├─ README.md
   ├─ CHANGELOG.md
   ├─ LICENSE
   ├─ mod.json
   ├─ release-manifest.json
   ├─ install.bat
   ├─ uninstall.bat
   ├─ mod/
   │  ├─ bootstrap.js
   │  ├─ translator.js
   │  ├─ dom-translator.js
   │  ├─ canvas-translator.js
   │  ├─ research-wrap.js
   │  ├─ runtime-state.js
   │  └─ index.html.original
   └─ translations/
      └─ ja.json
```

`release-manifest.json` に全ファイルのSHA-256を記録している。

### 含まれていないもの

```
× particul.exe        × *.dll         × *.pak / *.pck
× index.js            × app.asar      × セーブデータ
× Steamファイル        × Chromium locales
× フォントファイル      × 開発用ツール    × diagnostics.js
```

---

## 6. ライセンスと権利関係（指示書 §49/§50）

- MOD部分（翻訳データ・スクリプト・ドキュメント）は **MIT**
- **ゲーム本体の著作権を主張しない**。Particul とその素材は権利者に帰属
- **ゲーム資産を一切再配布しない**
- **フォントファイルを同梱しない**
  - ゲーム同梱の Home Video (GGBotNet, CC0) には日本語グリフがない
  - 日本語はユーザーのWindowsに既存のフォントへフォールバックして描画される
  - よってフォントの再配布ライセンスは本パッケージに適用されない
- README と LICENSE に**非公式・非提携の免責**を明記

---

## 7. 残存する制約

| 項目 | 分類 | 理由 |
|---|---|---|
| Steam実績の名称・説明 | **Unsupported by architecture** | テキストがゲームファイルではなく Steam サーバ側にある。Phase 1 で確定 |
| `Particul` | 意図的に英語 | 固有名詞（ゲームタイトル） |
| 数値カウンタのはみ出し | 既存挙動 | 日本語化前から存在。翻訳とは無関係 |
| 開発用文字列 | 対象外 | 通常プレイで表示されない |
| UNOBSERVED 109件 | 未確認 | **翻訳は投入済み**。自動巡回が到達しなかっただけ |

**技術的に解決不能（UNSUPPORTED）と分類したのは Steam実績のみ。**

> `Unobserved != untranslated`（指示書 §38）。
> 未観測109件はすべて翻訳データが存在し、engine に読み込まれている。

---

## 8. リリース手順（再現可能）

```
py tools/build_ja.py                       # 翻訳DBを生成（開発用＋配布用）
py tools/verify_phase2.py                  # 抽出カバレッジ    24項目
py tools/verify_phase3.py                  # 翻訳DB整合性      20項目
py tools/audit_distribution.py --package   # 配布物監査＋dist/生成
py tools/verify_release.py --zip           # 総合検証42項目＋ZIP生成
powershell -File tools/phase5_test_matrix.ps1   # 導入/削除/更新 12項目
```

すべて再実行可能で、手作業のコピーは介在しない。

---

## 9. Phase 7 以降の候補

1. UNOBSERVED 109件の手動確認（特にアセンション画面は実際に5回アセンドが必要）
2. 研究ツリー全73ノードのホバー確認
3. ピクセル調の日本語フォント同梱（ライセンス確認が前提。現状はOSフォント）
4. ゲームアップデート追従機構（バンドルのハッシュ差分から翻訳漏れを自動検出）
5. GitHub公開（Issueテンプレート、リリースワークフロー）

---

## 10. 最終状態

```
ゲームファイル: Phase 0 baseline と完全一致（index.html を含む）
resources/    : app のみ（追加ファイルなし）
リリースZIP   : dist/Particul-Japanese-v1.0.0.zip
Release status: READY
```

検証終了時点でMODはアンインストール済み。ゲームは英語状態。
日本語で遊ぶには `install.bat` を実行する。
