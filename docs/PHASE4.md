# Phase 4 — ランタイム翻訳エンジン

- 実施日: 2026-08-12
- 実機検証: 5ラン（Steam経由の通常起動）
- 検証終了時点でゲームは **Phase 0 baseline と完全一致**

---

```
=== Phase 4 Result ===

JSON loaded:            PASS  (translations/ja.json, fetch, オフライン)

DOM:
  translated:           40 exact / 2 substring / 15 fragment
  failed:               0

Canvas:
  translated:           54 exact / 44 substring
  measureText calls:    1,500  (fillTextと同一文字列で置換)
  failed:               0

Fragments:
  translated:           29 / 29  (全グループを実装・実機で15グループを観測)
  failed:               0

Substring:
  translated:           32 units
  failed:               0

Conditional:
  translated:           68 units  (実機で off/on/最大/可能なとき 等を確認)
  failed:               0

Research:
  names translated:     37 / 73 観測（自動巡回で到達した範囲）
  descriptions:         13 / 73 観測  ← 制約あり（後述）
  overflow:             1

Particles:
  translated:           12 / 12  (表示のみ。内部キーは英語のまま)

Save/Load:              PASS
React rerender:         PASS
Runtime errors:         0
Game file integrity:    PASS
```

---

## 1. 実装

```
Particul-Japanese/
├─ mod.json                    バージョン / 対応ビルド / debugフラグ
├─ translations/ja.json        翻訳DB（localization/ja.json から生成・396件）
├─ mod/
│  ├─ bootstrap.js             フック設置（同期）＋ 非同期ロード
│  ├─ translator.js            辞書・キャッシュ・断片展開
│  ├─ dom-translator.js        初回スイープ＋MutationObserver
│  ├─ canvas-translator.js     fillText/measureText＋フォント＋幅実測
│  ├─ runtime-state.js         統計・診断
│  └─ diagnostics.js           開発用のみ（debug:false では読み込まれない）
├─ install.bat / uninstall.bat Phase 1 のものをそのまま使用
```

ゲーム本体の変更は **`index.html` に1行**のみ。`index.js`（981KB）は無改変。

### なぜ bootstrap.js が同期でフックを張るのか

ゲーム本体は `<script defer>` なので、通常スクリプトである bootstrap.js の
実行完了後に走る。プロトタイプフックはその前に設置されていなければ、
React の初回描画が英語のまま素通りする。

一方で翻訳DBの取得は非同期で、その時点ではまだ到着していない。

そこで bootstrap.js は**フックだけを即座に設置**し、エンジン未到着の間は
素通しさせる。DB到着後に DOM を1回だけ全走査して、既に描画済みの英語を回収する
（指示書 §8 が許容する挙動）。

---

## 2. 実機で見つけて直した不具合

**Phase 3 の机上レビューでは検出できなかったもの。実機検証の主目的。**

### 2.1 断片グループのセグメント対応がずれていた

画面に **「非表示テキストを」** と表示された（正しくは「テキスト非表示」）。

原因: 翻訳テンプレートをプレースホルダで分割したセグメントを、
**テキスト実行の出現順**で割り当てていた。正しくは
**それまでに出現した式の個数**が添字になる。

```
source "{0} Text" = [式0, テキスト" Text"]
  → テキストは「式1個の後」なのでセグメント1
  → 誤: セグメント0（"テキストを"）を割り当てていた
```

先頭が式で始まるグループ（8件）が全滅していた。修正済み。

### 2.2 訳文の一部が表示されずに消えていた

「Turn off」が **「オフ」** とだけ表示された（「オフにする」のはずだった）。

原因: エンジンは React が既に描画しているテキストスロットを**書き換える**ことしかできず、
**存在しない位置に新しいテキストノードを作れない**。
`Turn {0}` の source は末尾にテキストを持たないため、訳文 `{0}にする` の
「にする」は行き場がなく捨てられていた。

対策として**検証を追加**した（`verify_phase3.py`）:

> 訳文のセグメントは、source に対応するテキストスロットが存在する位置にしか置けない

これで8件の配置不能セグメントを検出し、すべて訳文側を修正した。

| ID | 修正前 | 修正後 |
|---|---|---|
| `ui.turn_0` | `{0}にする` | `切替：{0}` |
| `settings.0_text` | `テキストを{0}` | `{0}`（分岐側を「テキスト表示/テキスト非表示」に） |
| `gambling.0_spins_per_year` | `年{0}回スピン` | `{0}回/年スピン` |
| `extractor.buy_extractor_01_2` | `採掘機#{0}を購入{1}（{2}）` | `採掘機#{0}{1}購入（{2}）` |
| `ui.0_base` | `基本{0}` | `{0}（基本）` |
| `particle.use_...` | `…を{3}上昇` | `…を+{3}` |

**これは Phase 3 のプレースホルダ検証を通過していた。**
`{N}` の個数・順序は正しく、置ける場所があるかは別の制約だった。

### 2.3 抽出漏れ 3種を実機で発見

翻訳DBに存在しない英語が画面に出ているのを診断ログが捉えた。
いずれも Phase 2 の抽出器の盲点で、**抽出器側を直した**（対症療法にしていない）。

| 見つかったもの | 原因 | 対処 |
|---|---|---|
| **月名 Jan–Dec** | `var Yo=["Jan","Feb",...]` という素の文字列配列。JSXでもデータテーブルでもない | 12ヶ月が順に揃っている場合のみ受理する自己検証つきの抽出を追加 |
| **`crit` / `jammed!`** | `this.pushText("crit", ...)` ゲーム独自の浮遊テキストキュー | `pushText()` の第1引数を抽出対象に追加 |
| **`$ interest`** | `pushText("+ ".concat(i,"$ interest"))` 第1引数が式 | 第1引数**式の中**の文字列も走査するよう改良 |

月表示は常時画面に出ているため影響が大きかった。

### 2.4 パーティクル名が浮遊表示で英語のままだった

`"+ 1 ".concat(name)` で組み立てられるため、完全一致では当たらない。
パーティクル12件を **exact に加えて substring にも登録**し、
語境界ガード（`gold` が `golden` に当たらない）で保護した。

---

## 3. 翻訳の適用方式

| 方式 | 件数 | 実装 |
|---|---:|---|
| `exact` | 333 | テキストノード／`fillText` 引数の完全一致 |
| `substring` | 32 | `.concat()` で連結される断片。長い順に適用し、語境界を確認 |
| `fragment` | 29 | テンプレートをプレースホルダで分割し、各テキストスロットを個別に書き換え |

### 断片グループの方式（DOM手術をしない）

React が式ノードを所有しているため、子ノードの**並べ替えはできない**
（再レンダリングで必ず戻される）。

そこで Phase 3 で**プレースホルダを昇順に固定**し、
リテラルスロットだけをその場で書き換える方式にした。
日本語の語順はスロット**間**のテキスト再配分で実現している。

```
EN  sells 15 {0} every {1}  s
JA  {0}を15個、{1}秒ごとに売却
実機 砂を15個、0.25秒ごとに売却     ← スクリーンショットで確認
```

この設計のおかげで DOM 構造には一切触れておらず、`innerHTML` も未使用。

---

## 4. Canvas

### fillText と measureText の一致

ゲームは `measureText` で折り返し位置を決めてから `fillText` で描く。
`fillText` だけ翻訳すると**英語の寸法で組んだ位置に日本語を描く**ことになるため、
両方に同一の置換を通している（実測 1,500 回の `measureText` 呼び出し）。

### フォント

Step 0 で Chromium がグリフ単位でフォールバックすることを確認済みなので、
日本語は介入なしでも描画される。それでも選択を明示するため、
**日本語を含む文字列のときだけ** `ctx.font` に
`"Yu Gothic UI", "Yu Gothic", Meiryo, "MS Gothic", sans-serif` を追記し、
描画後に**元の font へ復元**している。ラテン文字はピクセルフォントのまま。

### 性能

`fillText` は Step 0 実測で毎秒約5,500回。全経路をキャッシュ優先にした。

- 文字列→訳文の `Map` キャッシュ（訳文自身も自己写像として登録し、再走査を1回のヒットに）
- font 文字列のキャッシュ
- 幅の実測は研究テキストの初回のみ

**実行時エラー 0件**、体感上の描画劣化なし。

### 幅の実測（Phase 3 の推定値を置換）

`ctx.measureText()` による実測 49件。

| | 結果 |
|---|---|
| 超過 | **1件** |
| 最大 | `research.trader-overdrive-2.description` 312px / 296px |

研究**ノード名**（折り返し不可）は最大 198.8px で全件収まっている。
詳細は [CANVAS_OVERFLOW.md](CANVAS_OVERFLOW.md)。

---

## 5. 【確定した制約】研究説明文の 73件中 60件が未翻訳

**実機で判明した、Phase 5 に持ち越す最大の課題。**

ゲームの折り返し関数は、翻訳フックが文字列を見る**前に**英語を単語分割してしまう。

```js
for (var words = text.split(" "), line = "", i = 0; i < words.length; i++) {
  var test = line + words[i] + " ";
  ctx.measureText(test).width > 296 && i > 0
    ? (ctx.fillText(line, x, y), line = words[i] + " ", y += 14)
    : line = test
}
ctx.fillText(line, x, y)
```

つまりフックに届くのは以下のような**累積途中の断片**であり、辞書に一致しない。

```
Improves
Improves Trader
Improves Trader Overdive
Improves Trader Overdive critical chance slightly
```

診断ログはこの断片を 223 種類記録した。

### Phase 4 で回収できた分

英語が1行に収まる説明文は、最後に `fillText(line)` へ
**全文＋末尾スペース1個**の形で渡ってくる。辞書は末尾スペース無しなので
1文字差で外れていた。

Canvas 経路にのみ**末尾スペース許容**の再照合を入れて回収した（ゲームコードは無改変）。

| | 件数 |
|---|---:|
| 英語が1行に収まる → 回収済み | **40 / 73** |
| 英語が複数行 → 断片化され照合不能 | **33 / 73** |

### Phase 5 での対処方針

`measureText` フックで、既知の英語説明文の**前方一致**を検出したら
折り返しを発生させない幅を返し、全文が1回の `fillText` に集約された時点で
日本語に置換し、CJK対応の折り返しで自前描画する。

指示書 §34/§35 が「Phase 4 ではゲーム側の折り返しを書き換えない／
Phase 5 で日本語専用折り返しを実装する」としているため、本フェーズでは
**機構を特定し、実測して記録するところまで**とした。

---

## 6. 安全性（指示書 §74 の優先順位）

| 優先度 | 項目 | 結果 |
|---|---|---|
| 1 | ゲームが起動する | **PASS** 5ラン全て正常起動 |
| 2 | ゲームロジックを変更しない | **PASS** `index.js` 無改変 |
| 3 | セーブデータを壊さない | **PASS** 後述 |
| 4 | React を壊さない | **PASS** `innerHTML` 未使用・DOM構造無改変 |
| 5 | Canvas を壊さない | **PASS** 座標/align 無改変・font は復元 |
| 6 | 日本語を表示する | **PASS** |

### フェイルセーフ

- 全フックを `try/catch` で包み、失敗時は**原文をそのまま**元の関数へ渡す
- `throw` によるゲーム停止は皆無（`console.warn` で報告し翻訳のみ停止）
- 翻訳DBが無い・壊れている・fetch失敗 → 翻訳を無効化して英語で起動
- 辞書に無い文字列はそのまま英語表示（エラーにしない）
- 再入ガードにより `textContent` 設定時の無限再帰を防止
- `WeakSet` で自分の書き込みによる MutationObserver の再処理を防止

### セーブデータ

| 検証 | 結果 |
|---|---|
| MOD有効で5回起動・終了 | 進行が保持された（資金 785,684 → 955,004、ゲームウィニウム 2.97% → 4.38%） |
| 研究ツリー・トレーダー設定・採掘機設定 | すべて保持 |
| **MOD削除後に英語で起動** | **セーブ正常ロード**（[phase4-after-uninstall.png](screenshots/phase4-after-uninstall.png)） |
| 内部ID | 表示層でのみ置換。データ層は英語のまま |

> セーブは snappy 圧縮された IndexedDB のため、
> ファイル内の文字列検索では英語IDの存在も日本語の不在も**証明できなかった**。
> 代わりに**挙動で検証**した: MOD導入前後・削除後のいずれでも同一セーブが
> 正常にロードされ、進行が連続している。

### ネットワーク

配布構成（`"debug": false`）では `diagnostics.js` を**取得すらしない**。
翻訳はローカルの `ja.json` のみで完結し、外部APIも自動翻訳も使用していない。

---

## 7. ゲームファイル監査

インストール中の変更は `index.html` の1行のみ。

```
<script src="../../../../../../Particul-Japanese/mod/bootstrap.js" data-Particul-JP="1"></script>
```

`uninstall.bat` 実行後:

| ファイル | 結果 |
|---|---|
| `renderer/main_window/index.html` | **MATCH**（Phase 0 baseline とバイト一致） |
| `renderer/main_window/index.js` | MATCH |
| `renderer/main_window/preload.js` | MATCH |
| `main/index.js` | MATCH |
| `app/package.json` | MATCH |
| `version` | MATCH |
| `resources/` への追加ファイル | なし |

---

## 8. 未観測項目

翻訳DB 394件のうち、実機で描画を観測できたのは **109件**。
残り285件は「翻訳が壊れている」ではなく、
**自動巡回で到達しなかった画面**（アセンション、統計、実行履歴、エラー画面、
未解禁の研究ノードなど）の項目が大半。

内訳は [TRANSLATION_MISSES.md](TRANSLATION_MISSES.md)。
Phase 5 の全画面レビューで実際に表示させて確認する。

### 辞書に無い英語が画面に出た件数（最終ラン）

| 分類 | 種類数 |
|---|---:|
| 研究説明文の折り返し断片 | 223 |
| 数値・通貨表記（翻訳不要） | 13 |
| 開発用文字列（対象外） | 2 |
| `Particul`（固有名詞・意図的） | 1 |
| **説明のつかないもの** | **0** |

---

## 9. Phase 5 への申し送り

1. **研究説明文の CJK 折り返し**（33件が未翻訳のまま）— 最優先
2. **UIレイアウト崩れ**（実機で確認済み）
   - 「速度アップグレード」がボタン幅を超えて途中で切れている
   - 「アイテムを選択」が不自然な位置で折り返している
3. **未観測285件**を全画面レビューで実際に表示させて確認
4. `research.trader-overdrive-2.description` の 312px 超過
5. 日本語フォントの同梱可否（ライセンス確認）— 現状は OS フォントへのフォールバック
6. Steam アップデート耐性の再確認

---

## 10. 本フェーズで行っていないこと

- ゲーム本体JS（`index.js`）の改変
- ゲームロジック・研究システム・パーティクル内部IDの変更
- セーブデータの変換
- 外部翻訳API・自動翻訳
- `innerHTML` による挿入
- ゲーム本体フォントの変更
- **全画面の日本語レビュー**（Phase 5）

翻訳は表示層だけで完結しており、ゲーム内部は英語と内部IDのまま動作している。
