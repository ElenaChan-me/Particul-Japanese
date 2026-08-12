# 配布アーキテクチャ — Step 0 検証結果に基づく確定版

- 確定日: 2026-08-11
- 対象: Particul (Steam AppID `4273120`, buildid `21967676`, Electron 39.2.7)
- すべて**実機検証済み**。推測による採用はしていない。

---

## 1. 結論: 「フォルダを置くだけ」は**技術的に不可能**

指示書 §2 / §14 の理想（`Particul-Japanese/` をコピーするだけ）は、
**Particul の構造上、実現できない**ことが確定した。

理由は Electron のアプリ探索順序にある。

### 根拠（`particul.exe` から直接読み出し）

Electron のブートストラップは `resources/` 配下を決まった順で探索し、
**最初に `package.json` が読めたところで停止する**。
該当コードは実行ファイル内オフセット `0xA75C3E7` にある:

```js
for (c of p)                                   // p = appSearchPaths
  try {
    c = path.join(process.resourcesPath, c);
    if (u && !h?.(c)) continue;                // u = appSearchPathsOnlyLoadASAR
    d = Module._load(path.join(c, "package.json"));
    break;                                     // ← 最初に見つかった時点で確定
  } catch { continue }
if (d == null) throw new Error("Unable to find a valid app");
```

探索順序が `app` → `app.asar` → `default_app.asar` であることの根拠2点:

1. Electron 自身の診断メッセージ（オフセット `0xA75C93B`）が
   **その順序で列挙している**:
   ```
   Failed to locate a valid package to load (app, app.asar or default_app.asar)
   ```
2. 文字列プールに **`app\0` という独立した文字列が存在しない**。
   `app` は `app.asar`（`0x0A733F96`）の先頭3バイトを指す `string_view` であり、
   これは C++ 側が `{"app", "app.asar", "default_app.asar"}` と定義した場合に
   生じる典型的なレイアウト。

本作は `resources/app/` が実ディレクトリとして存在するため、
**`resources/app.asar` を追加しても永久に読まれない。**

### 併せて封じられている経路（Phase 1 の fuse 実測より）

| 手法 | 状態 |
|---|---|
| `ELECTRON_RUN_AS_NODE` | `RunAsNode` **DISABLED** |
| `NODE_OPTIONS` によるプリロード | `EnableNodeOptionsEnvironmentVariable` **DISABLED** |
| `--inspect` 経由の注入 | `EnableNodeCliInspectArguments` **DISABLED** |
| `app.asar` シム | 上記のとおり探索順で敗北 |
| MODローダー / プラグイン機構 | **存在しない** |

→ **ゲームファイルを1つも変更せずにコードを注入する方法は存在しない。**

### 最小変更

変更が必要なのは **`index.html`（181バイト）に1行だけ**。
ゲーム本体の 981KB のJSコードは**一切変更しない**（指示書 §6 準拠）。

```html
<!-- 変更前 -->
<script defer="defer" src="../main_window/index.js"></script>

<!-- 変更後: 1行を前に挿入 -->
<script src="../../../../../../Particul-Japanese/mod/bootstrap.js" data-Particul-JP="1"></script><script defer="defer" src="../main_window/index.js"></script>
```

---

## 2. 検証結果（指示書 §12 A〜G）

| # | 検証項目 | 結果 | 根拠 |
|---|---|---|---|
| A | 外部フォルダからJSをロードできるか | **PASS** | `Particul-Japanese/mod/bootstrap.js` が実行された |
| B | `../` 相対パスで外部ファイルを読めるか | **PASS** | `../../../../../../Particul-Japanese/mod/bootstrap.js` で成功 |
| C | `file://` 環境で相対パスが動作するか | **PASS** | 解決先 `file:///E:/.../Particul-Japanese/mod/bootstrap.js` |
| D | CSPによる制限がないか | **PASS** | CSP未設定。`<script>`・`fetch`・XHR いずれもブロックされず |
| E | フォルダ配置だけでロード可能か | **FAIL** | `index.html` の1行が必須（上記1章） |
| F | index.jsを変更せずReact DOMをフックできるか | **PASS** | 前回検証で確定（textContent 19,253回 / 英語残存0） |
| G | index.jsを変更せずCanvasをフックできるか | **PASS** | 前回検証で確定（fillText 957,197回 / 実機で日本語描画） |

### ★ 重要な副産物: 翻訳データを JSON で配布できる

`file://` では `fetch()` / `XMLHttpRequest` が既定でブロックされるため、
翻訳データを `.json` で置けない可能性を懸念していたが、**実機で全て成功した**。

| 方式 | 結果 | 実測 |
|---|---|---|
| `fetch()` で `translations/ui.json` | **PASS** | `status 200`, `Marketplace=マーケット` |
| `XMLHttpRequest` で同ファイル | **PASS** | `status=200` |
| `<script>` 注入（`.js` データ） | **PASS** | フォールバックとして利用可 |
| `fetch()` で `mod.json`（バージョン判定） | **PASS** | `modVersion` / `supportedGameBuild` 取得成功 |

これは Phase 1 で確認した fuse `GrantFileProtocolExtraPrivileges` = **ENABLED**
が効いているため。`file://` から他の `file://` リソースへのアクセスが許可されている。

→ **翻訳データは素の JSON ファイルとして配布・編集できる**（指示書 §7 の構成が成立）。
　 有志による翻訳修正のハードルも下がる。

### 相対パスがなぜ重要か

絶対パス（`file:///E:/SteamLibrary/...`）は**検証者のPCの構成に固定**されてしまい、
他のユーザーでは必ず壊れる。相対パスであることを実機で確認したため、
**ドライブ・ライブラリ位置を問わず同一のZIPが動作する**。

なお相対パスは `index.html` から6階層上がってゲームルートに到達する。
ゲームフォルダ名（`Particul`）には依存せず、
**依存するのは `Particul-Japanese` というフォルダ名のみ**。

---

## 3. 配布方式の比較（指示書 §13）

| 方式 | ユーザー操作 | 本体変更 | 実現性 | 判定 |
|---|---|---|---|---|
| 外部MOD自動ロード | フォルダ配置のみ | なし | **不可能** | Electron に機構なし（1章） |
| **外部JS + 1行Bootstrap** | **ZIP展開 + install.bat** | **index.html のみ** | **検証済** | **★採用** |
| 自動パッチャー(EXE) | EXE実行 | index.html のみ | 可能 | 不採用（EXEは警告が出て不信感を招く） |
| JS直接置換 | パッチ | index.js (981KB) | 可能 | 不採用（指示書 §6 で禁止） |
| アセット直接改変 | パッチ | 複数 | 可能 | 不採用 |

---

## 4. 採用する配布構成

```
Particul/                                  ← Steamのゲームフォルダ
├─ particul-win32-x64/
│   └─ resources/app/.webpack/renderer/main_window/
│       └─ index.html                      ← ここに1行だけ追加される
│
└─ Particul-Japanese/                      ← ZIPを展開してここへ置く
    ├─ install.bat                         ← ダブルクリック
    ├─ uninstall.bat                       ← ダブルクリック
    ├─ README.txt
    ├─ backup/                             ← install.bat が自動生成
    │   └─ index.html.orig
    └─ mod/
        ├─ bootstrap.js                    ← 起動・フック・バージョン判定
        ├─ mod.json                        ← MOD/対応ゲームバージョン
        ├─ index.html.original             ← 復元用リファレンス
        ├─ translations/
        │   ├─ ui.json
        │   ├─ research.json
        │   ├─ particles.json
        │   └─ canvas.json
        └─ fonts/
```

配布物には `tools/` `probe/` `build/` `docs/` および Python スクリプトを**含めない**
（指示書 §8）。開発リポジトリと配布パッケージを分離する。

---

## 5. install.bat / uninstall.bat（実機検証済み）

### 依存関係ゼロ

使用するのは Windows 標準搭載のコマンドのみ:

```
copy  /  mkdir  /  findstr  /  certutil  /  set  /  echo
```

**Python・Node.js・npm・Git・PowerShellスクリプト・コンパイラを一切要求しない**
（指示書 §1 / §4 準拠）。

### install.bat の動作

```
[1/5] ゲームフォルダを探索（.bat の位置からの相対）
[2/5] MODファイルの存在確認（ZIP展開漏れの検出）
[3/5] certutil でゲームバージョン判定（SUPPORTED / WARNING）
[4/5] index.html を backup/ へバックアップ
[5/5] 1行挿入 → 挿入されたことを findstr で検証
```

失敗時は**ゲームを変更しないまま中断**する。
パッチ後の検証に失敗した場合は自動的にバックアップから復元する。

### 実機テスト結果

```
インストール前 index.html : 22CA7796...630FB0  (181 bytes)
install.bat 実行          : [5/5] Installed
インストール後             : 相対パス1行が正しく挿入されたことを目視・hashで確認
ゲーム起動                 : MOD が実際にロードされ、JSON読み込み4件すべて PASS
uninstall.bat 実行        : [2/2] Removed
アンインストール後 index.html: 22CA7796...630FB0  (181 bytes)  ← 完全一致
```

| ファイル | 往復後の状態 |
|---|---|
| `renderer/main_window/index.html` | **MATCH（バイト単位で一致）** |
| `renderer/main_window/index.js` | MATCH |
| `renderer/main_window/preload.js` | MATCH |
| `main/index.js` | MATCH |
| `app/package.json` | MATCH |
| `version` | MATCH |

**install → 起動確認 → uninstall の往復で、ゲームは完全に元の状態へ戻る。**

### 実装上の注意点（実機で判明）

1. `echo !LINE! | findstr ...` は**使えない**。
   パイプで cmd が再パースするため、HTML内の `<` `>` がリダイレクトとして
   解釈され `< was unexpected at this time.` で失敗する。
   → 変数ではなく**ファイルに対して** `findstr` を実行する。
2. バッチの部分文字列置換 `!VAR:search=replace!` は
   **最初の `=` で検索/置換を分割する**ため、検索文字列に `=` を含められない。
   → 検索キーは `<script defer`（`=` を含まない）とする。
3. `[System.IO.Path]::GetRelativePath` は .NET Core 専用。
   PowerShell 5.1（.NET Framework）では使えない
   → 開発用スクリプト側は `Uri.MakeRelativeUri` を使用。

---

## 6. ユーザーの導入手順

```
① SteamでParticulをインストール
② 配布ZIPを展開
③ 出てきた「Particul-Japanese」フォルダを
   Particulのゲームフォルダへコピー
   （particul-win32-x64 と並ぶ位置）
④ Particul-Japanese\install.bat をダブルクリック
⑤ Steamから通常どおりParticulを起動
```

ゲームフォルダの開き方:
Steam ライブラリ → Particul を右クリック → 管理 → ローカルファイルを閲覧

### アンインストール

```
① Particul-Japanese\uninstall.bat をダブルクリック
② Particul-Japanese フォルダを削除
```

専用ランチャーは**不要**。`particul.exe` / Steam から通常起動する（指示書 §15 準拠）。

---

## 7. ゲームアップデート対策

### バージョン管理（指示書 §9 / §10）

MODバージョンとゲームバージョンを `mod/mod.json` で分離管理する。

```json
{
  "modName": "Particul Japanese Translation",
  "modVersion": "0.0.1-step0",
  "supportedGameBuild": "21967676",
  "supportedElectron": "39.2.7",
  "supportedHashes": {
    "renderer/main_window/index.js": "07F3FE89...415C88",
    "renderer/main_window/index.html": "22CA7796...630FB0"
  }
}
```

`mod.json` が実行時に `fetch()` で読めることは**検証済み**。

### 2段階の判定

| タイミング | 判定 | 手段 |
|---|---|---|
| インストール時 | `index.html` のSHA-256 | `certutil`（install.bat） |
| 起動時 | 翻訳の当たり具合 | bootstrap.js が未ヒット率を集計 |

判定結果:

| 状態 | 条件 | 挙動 |
|---|---|---|
| `SUPPORTED` | ハッシュ一致 | 通常動作 |
| `WARNING` | ハッシュ不一致だが注入は成功 | 警告表示のうえ動作継続 |
| `UNSUPPORTED` | `index.html` の形式が想定外 | **変更せず中断** |

### アップデート時に起きること

Steam がゲームを更新すると `index.html` は**上書きされ、MODの1行が消える**。
結果として**ゲームは正常に起動し、表示が英語に戻るだけ**。
壊れた状態にはならない。

→ ユーザーは `install.bat` を再実行するだけで復旧する。
　 この点は README に明記する。

---

## 8. Steam整合性チェック（指示書 §11）

`index.html` を変更するため、Steam の「ゲームファイルの整合性を確認」を実行すると
**MODの1行は元に戻される**（＝日本語化が解除される）。

これは**安全側に倒れる挙動**である:

- 変更しているのが 181バイトのHTML 1ファイルだけなので、
  整合性チェックはこれを検出して復元する
- `Particul-Japanese/` フォルダ自体は Steam の管理外なので削除されない
- 復旧は `install.bat` の再実行のみ

README.txt に必ず以下を記載する:

```
■ 注意
Steamの「ゲームファイルの整合性を確認」を実行すると、
日本語化が解除されます。
その場合は install.bat をもう一度実行してください。
セーブデータには影響しません。
```

### セーブデータへの影響

**なし。** セーブは以下にあり、ゲームフォルダの外なので MOD の導入・削除・
整合性チェックのいずれの影響も受けない（Phase 1 で確認済み）。

```
%APPDATA%\particul\IndexedDB\      … ゲーム本体セーブ (Dexie)
%APPDATA%\particul\storage\        … 設定
```

---

## 9. リスク評価

| 項目 | リスク | 根拠 |
|---|---|---|
| ゲームが起動しなくなる | **低** | 変更は181バイトのHTML1行のみ。失敗時は自動復元 |
| セーブデータ破損 | **なし** | セーブはゲームフォルダ外。MODは読み書きしない |
| ゲーム更新でMODが壊れる | **中** | 1行が消えて英語に戻るだけ。再実行で復旧 |
| Steam整合性チェックで解除 | **中** | 同上。README に明記 |
| ゲーム本体JSの破損 | **なし** | 981KBのバンドルは一切変更しない |
| アンチウイルス誤検知 | **低** | EXEを含めず .bat のみ |

**Game Update Risk: MEDIUM**
（壊れ方が「英語に戻る」のみで、復旧手段が install.bat の再実行だけであるため）

---

## 10. 未確定事項（Phase 5 で決定）

1. `bootstrap.js` の本実装（フック + 辞書適用 + Canvas折り返し対策）
2. 翻訳JSONのスキーマ（DOM用/Canvas用/断片グループの表現）
3. 日本語フォントの同梱可否とライセンス
   （同梱する場合、配布ZIPのサイズと再配布条件を確認する）
4. `README.txt` の最終文面
5. 配布ZIPのビルド手順（`dist/` に配布用サブセットを生成する仕組み）
