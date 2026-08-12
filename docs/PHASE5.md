# Phase 5 — UI調整・CJK折り返し・全画面レビュー・配布品質確認

- 実施日: 2026-08-12
- 実機検証: 6ラン（Steam経由 + 直接起動）
- 終了時点でゲームは **Phase 0 baseline と完全一致**

---

```
=== Particul Japanese Translation — Phase 5 ===

Research:
  Names:            73/73 翻訳済み（実機観測 42/73）
  Descriptions:     73/73 翻訳済み（実機観測 38/73）
  CJK wrap:         PASS
  Overflow:         0

UI:
  Reviewed:         395 ユニット
  PASS:             163（実機で描画を確認）
  PASS_VIA_DUPLICATE: 38（同一英文の別IDが確認済み）
  FIXED:            7 件（下記）
  REVIEW:           0

Canvas:
  Translated:       exact 38 / substring 20 / wrapped 66 行
  Overflow:         0
  Font fallback:    PASS（豆腐なし）

Fragments:          29/29
Particles:          12/12

Translation:
  Verified:         201（PASS + PASS_VIA_DUPLICATE）
  Unobserved:       109
  Not reached:      54（研究ノード）+ 15（実セーブでは到達不可）
  Dynamic:          16
  Unsupported:      0

Save/Load:          PASS
React:              PASS
Runtime errors:     0
Game file integrity: PASS
Install:            PASS
Uninstall:          PASS
Distribution:       PASS

Phase 5 status:     PASS
```

---

## 1. 最優先課題: 研究説明文 33件（解決）

### 原因（静的解析）

[RESEARCH_WRAP_ANALYSIS.md](RESEARCH_WRAP_ANALYSIS.md) に詳細。

研究カードは**2つの同一アルゴリズムのループ**で描かれる。

```
[A] カード高さ計算   renderer.pretty.js:28977-28994   →  f = 14 × 行数 + 78
[B] 説明文の描画     renderer.pretty.js:29014-29040
```

どちらも `t.split(" ")` を先に実行するため、翻訳フックに届くのは
`"Improves "` → `"Improves Trader "` → … という**累積途中の断片**であり、
辞書と一致しない。

### 解決方式（ゲーム本体は無改変）

`measureText` の戻り値を制御して、**英語のループが日本語に必要な行数だけ改行するよう誘導**する。

```
1. 説明文の日本語訳を実フォントで CJK 折り返し → N 行
2. 英語の単語列に N-1 箇所の改行点を決める
3. ループが生成する測定文字列を先読みし、
   改行させたい箇所だけ幅 > 296、それ以外は幅 < 296 を返す
4. ループが出力する k 番目の英語断片を日本語の k 行目に差し替える
```

**この方式の要点は [A] と [B] が同じ幅マップを見ること。**
そのためカード高さ `14N + 78` が日本語の行数と自動的に一致し、
`fillText` はゲーム自身が正しい y 座標で呼ぶ。
MOD 側は座標計算も自前描画も行わない。

### 副次的な発見

[A] が実行される時点で `ctx.font` はまだ `"<zoom>px sans-serif"` であり、
説明文の実際の描画フォント `"normal 12px Pixelify"` に切り替わるのは [A] の後。
**ゲーム本体の既存の不具合**（高さを実際より大きいフォントで見積もる）。

MODは修正しないが、設計上の含意がある:

> 幅マップは**文字列のみをキー**にし、フォントで分岐してはならない。
> 分岐すると [A] と [B] の判定がずれ、カード高さと描画行数が食い違う。

### 結果

```
wrap plans:  58 / 65（ユニーク説明文）
lines:       66
overflow:    0
errors:      0
```

実機の研究カードで確認（[phase5-tooltip.png](screenshots/phase5-tooltip.png)）:

```
ヘッジファンド
毎年末に残高の5%を利息として獲得
🪙1000 💎10
⏱4年                                    研究済み
```

---

## 2. Phase 5 で修正した 7 件

| 項目 | 問題 | 修正 |
|---|---|---|
| 研究説明文 33件 | 英語が単語分割されてから描画され未翻訳 | CJK折り返しを `measureText` 誘導方式で実装 |
| `research.trader-overdrive-2.description` | 312px で 296px 超過 | 折り返しで2行に分割 → 解消 |
| `extractor.upgrade_speed` | 「速度アップグレー」で切れる | 「速度アップ」に短縮 |
| `trader.select_item` | 「アイテムを選 択」と折り返す | 「アイテム選択」に短縮 |
| `ui.select_seller_item` | 同上 | 「売却アイテム選択」に短縮 |
| `ui.on_2/3`, `ui.off_2/3` | 26px バッジ内で「オン」が2行に折り返す | 「入」「切」（1文字）に変更 |
| 研究カードの残り期間 `4Y 8M` | 1文字リテラルで置換不能 | 全文アンカーの正規表現ルールを追加 → `4年8ヶ月` |

### 用語集の更新（指示書 §50 準拠）

短縮訳は**用語集を破らず、用語集に記録**した。

| 用語 | 追加した許容形 | 理由 |
|---|---|---|
| upgrade | `アップ` | 幅が足りないコントロールに限る。**強化/改良は引き続き禁止**（別語であり別機構に読めるため） |
| ON / OFF | `入` / `切` | バッジ枠が26px。`オン`/`オフ` は文中では引き続き正しい（「切替：オフ」） |

`tools/verify_phase3.py` の用語揺れ検出は **0件**。

---

## 3. CJK 折り返しの実装

`mod/research-wrap.js`。`measureText` による実測で1文字ずつ積む。

### 禁則処理（指示書 §13、過剰実装は回避）

- 行頭に置かない: `、。，．・）］｝」』〉》〕】!?！？：；ー…`
- 行末に置かない: `（［｛「『〈《〔【`

### 実装中に踏んだ不具合

行頭禁則の「追い出し」を無条件に行っていたため、
1文字（全角=12px）分あふれて **296.2px** になるケースが出た。

```
ゲームウィニウムが解禁。ドロップするとゲームクリアとなる最終パー   ← 296.2px
```

**追い出しは上限内に収まる場合のみ実行**するよう修正。現在 overflow 0。

固定マージンを引く方法では全行が不必要に狭くなるため採らなかった。

---

## 4. Canvas 幅（実測）

`ctx.measureText()` による実測。推定値は使用していない。

| 対象 | 結果 |
|---|---|
| 研究ノード名（折り返し不可） | 最大 198.8px / 296px — **全件収まる** |
| 研究説明文（折り返し後の全行） | **超過 0** |
| 単一描画テキスト | **超過 0** |

詳細は [CANVAS_OVERFLOW.md](CANVAS_OVERFLOW.md)。

---

## 5. 全画面レビュー

自動巡回で以下を訪問し、DOM を実測した。

| 画面 | テキストノード | はみ出し |
|---|---:|---:|
| オプション | 189 | 6 |
| グラフィック | 194 | 6 |
| 統計 | 241 | 6 |

**はみ出していた6件はすべてゲーム本来の数値カウンタ**（`125056`, `1481525Q` など、
パーティクル所持数）であり、日本語化とは無関係の既存挙動。

> **翻訳文によるはみ出しは1件も検出されなかった。**

各画面に残っていた英語は `Particul`（固有名詞・意図的）と
`research++` / `chance++`（開発用・対象外）のみ。

### 状態の内訳（指示書 §24/§29）

| 状態 | 件数 | 意味 |
|---|---:|---|
| PASS | 163 | 実機で描画を確認 |
| PASS_VIA_DUPLICATE | 38 | 同一英文の別IDが確認済み |
| NOT_REACHED | 54 | 研究ノード。カードはホバー時のみ描画され、ツリーはキャンバスより広い |
| NOT_REACHABLE | 15 | 実セーブを壊さずには到達不可（アセンション、新規ゲーム確認、クラッシュ画面） |
| DYNAMIC | 16 | 乱数・進行依存（ジャックポット、保存中など） |
| UNOBSERVED | 109 | 今回の巡回では描画されず |

`PASS_VIA_DUPLICATE` は engine の集計仕様による。同一英文に複数IDがある場合
（`Close` は6ID）、exact マップは最初のIDに集計するため兄弟IDは加算されない。
画面上では同じ文字列が確認済みである。

研究ツリーのカバレッジ向上のため、自動巡回にキャンバスのドラッグ操作
（パン）を追加し、名称 37→42、説明文 31→38 に改善した。

---

## 6. 安全性の再確認

### セーブデータ

| 検証 | 結果 |
|---|---|
| MOD有効で複数回 起動→終了→再起動 | 進行保持（資金 785,684 → 2,084,654） |
| ゲームウィニウム進捗 | 2.97% → 10.26%（連続） |
| **MOD削除後に英語で起動** | **セーブ正常ロード**（[phase5-modoff.png](screenshots/phase5-modoff.png)） |
| 内部ID | 表示層のみ置換。データ層は英語のまま |

### Fragment 全29件の再確認（指示書 §33-§35）

Phase 4 で判明した「source に存在しない slot へは日本語を配置できない」制約は、
`tools/verify_phase3.py` の自動検証で担保されている。

```
[PASS] fragment placeholders stay in ascending order
[PASS] every translated segment has a text slot to live in
```

29件すべてが両方を満たす。

### 自動テスト

| ツール | 結果 |
|---|---|
| `verify_phase2.py`（抽出カバレッジ） | **24 passed, 0 failed** |
| `verify_phase3.py`（翻訳DB整合性・用語揺れ） | **20 passed, 0 failed** |
| `phase5_test_matrix.ps1`（導入/削除/更新） | **12 passed, 0 failed** |
| `audit_distribution.py`（配布物監査） | **PASS** |

---

## 7. テストマトリクス

[PHASE5_TEST_MATRIX.md](PHASE5_TEST_MATRIX.md) — 12項目すべて PASS。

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

### Steamアップデート / 整合性チェック

`index.html` を原本で上書きしてアップデートを再現。

```
Bootstrap行が消える → ゲームは正常起動、英語表示に戻るだけ
install.bat 再実行 → 日本語化が復旧
```

**ゲームが壊れる状態にはならない。**

> 注: `cmd /c` で起動した .bat は、コピーした内容がこのプロセスから見える前に
> 戻ることがある。判定前に待機を入れていない初版のテストは**誤った FAIL** を
> 報告した。プロダクト側の不具合ではない。

---

## 8. 配布物

`tools/audit_distribution.py --package` が `dist/Particul-Japanese/` を生成する。

```
README.md              6,593 B
install.bat            4,852 B
uninstall.bat          3,004 B
mod.json                 853 B
mod/bootstrap.js      10,087 B
mod/translator.js      9,781 B
mod/dom-translator.js  3,430 B
mod/canvas-translator.js 6,727 B
mod/research-wrap.js   9,446 B
mod/runtime-state.js   2,619 B
mod/index.html.original  181 B
translations/ja.json 179,706 B
────────────────────────────
合計 12ファイル / 0.23 MB
```

監査結果:

| 検査 | 結果 |
|---|---|
| ゲーム資産（exe/dll/pak/save）の混入 | **なし** |
| 開発用ファイル（tools/localization/build/probe/docs） | **除外** |
| `mod/diagnostics.js` | **除外**（開発専用） |
| `mod.json` の `debug` | **false** |
| shipped コード内の外部URL | **なし** |
| 翻訳データ内のマークアップ | **なし** |

配布版は**完全にオフライン**で動作する。

---

## 9. 残存する制約

| 項目 | 状態 | 理由 |
|---|---|---|
| Steam実績のテキスト | **対応不可** | ゲームファイル外（Steamサーバ側）。Phase 1 で確定 |
| `Particul` | 意図的に英語 | 固有名詞（ゲームタイトル） |
| 数値カウンタのはみ出し | 既存挙動 | 日本語化前から存在。翻訳とは無関係 |
| 開発用文字列 | 対象外 | 通常プレイで表示されない |
| UNOBSERVED 109件 | 未確認 | 翻訳は投入済み。到達しなかっただけで失敗ではない |

**UNSUPPORTED（技術的に解決不能）と分類した項目は 0 件。**

---

## 10. Phase 6 候補

1. **UNOBSERVED 109件の手動確認** — 特にアセンション画面（実際に5回アセンドが必要）
2. 研究ツリー全73ノードのホバー確認（自動巡回では到達しきれない）
3. 日本語フォントの同梱検討（現状はOSフォントへフォールバック。ピクセル調フォントを
   同梱すればラテン文字との見た目の差が解消するが、ライセンス確認が必要）
4. ゲームアップデート追従機構（ハッシュ差分から翻訳漏れを自動検出）
5. GitHub配布パッケージ / CHANGELOG / Issueテンプレート

---

## 11. 本フェーズで行っていないこと

- ゲーム本体JS（`index.js`）の改変
- ゲームロジック・研究システム・パーティクル内部IDの変更
- セーブデータの変換
- 外部翻訳API・自動翻訳
- `innerHTML` による挿入
- ゲーム本体フォントの変更
- Chromium の `locales/*.pak` への変更

翻訳は表示層だけで完結しており、ゲーム内部は英語と内部IDのまま動作している。
