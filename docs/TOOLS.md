# 解析ツール一覧

Phase 1 の解析で使用したツールと、その採用理由。

## 方針

**外部ツールは一切導入していない。** すべて標準環境で動くもので完結させた。

理由:
- 指示書24章「不要な依存関係を増やさない」に従う
- AssetRipper / UABEA / ILSpy 等は Unity/.NET 向けであり、Electron アプリには無意味
- 本作は素のJavaScriptなので、専用ツールを入れるより自作スクリプトの方が確実かつ再現性が高い

## 実行環境

| ツール | バージョン | 用途 |
|---|---|---|
| PowerShell 5.1 | Windows同梱 | ファイル列挙・ハッシュ計算・Steam manifest読み取り |
| Python | 3.10.10 (`py` ランチャ経由) | 解析スクリプトの実行 |
| ripgrep | Claude Code内蔵 | バンドル内文字列検索 |

> 注: `node` / `npm` はこの環境に**存在しない**。
> そのため js-beautify 等のNode製ツールは使えず、整形器も自作した。
> Phase 5 以降でビルド作業が必要になった場合は、Node の導入是非を改めて判断する。

## 自作スクリプト (`tools/`)

いずれも**ゲームインストール先を読み取るのみ**で、書き込みは
本プロジェクトの `build/` 配下に限定している。

### `read_fuses.py`

`particul.exe` に焼き込まれた Electron fuse の状態を読む。

- **なぜ必要か**: `OnlyLoadAppFromAsar` と `EnableEmbeddedAsarIntegrityValidation` の
  状態が、MODが成立するかどうかを直接決める。推測では判断できないため実測した。
- **手法**: sentinel 文字列 `dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX` を検索し、
  直後のバージョン・個数バイトに続く8個のフラグバイトを解釈する。

```
py tools/read_fuses.py <path>\particul.exe
```

### `font_info.py`

TrueType の `name` / `cmap` テーブルを直接パースし、
フォント名・ライセンス・Unicodeカバレッジを報告する。

- **なぜ必要か**: 「このフォントで日本語が出るか」を推測で済ませないため。
  ファイルサイズからの推測（約100KB→CJKは無理そう）ではなく、
  cmapを実際に読んでひらがな・カタカナ・漢字が **0個** であることを確定させた。
- **手法**: cmap format 4 / 6 / 12 に対応。外部ライブラリ（fontTools等）不要。

```
py tools/font_info.py <font.ttf> [<font.ttf> ...]
```

### `beautify.py`

1行980KBのwebpackバンドルを、読める形に改行・インデントする。

- **なぜ必要か**: ミニファイされた1行のファイルは grep も目視も不可能。
  ゲームのロジック（Canvas描画、研究ツリー、折り返し処理）を理解するには整形が要る。
- **手法**: 文字列リテラル・テンプレートリテラル・正規表現リテラル・コメントを
  正しく識別する字句スキャナで走査し、**それらの外側でのみ** `{` `}` `[` `]` `;` `,`
  の位置に改行を挿入する。
  → 文字列の中身を壊さないことを最優先した設計。完全なフォーマッタではない。

```
py tools/beautify.py <in.js> <out.js>
```

### `extract_ui_text.py`

**Phase 2 の主力ツール。** 実際に画面へ描画される文字列を抽出する。

- **なぜ必要か**: 単純な文字列リテラル総なめでは、CSS値・React内部エラー・
  ミニファイヤの内部文字列が大量に混ざり、翻訳対象が判別できない。
- **手法**:
  1. 本バンドルは Babel の **classic JSX runtime** でビルドされている
     （`children:` プロパティが0件だったことから確定）。
     よって画面テキストは `createElement(type, props, ...children)` の
     **第3引数以降の文字列リテラル**に現れる。
     括弧の深さを追う引数スキャナで、そこだけを取り出す。
  2. 併せて `name:` / `description:` 等のデータテーブル項目を収集
     （研究ツリーの名称・説明文がここに入っている）。
  3. 各文字列に含まれる書式トークン（`{0}`, `%s`, `${}` 等）を記録し、
     Phase 3 の保護対象として引き継ぐ。

```
py tools/extract_ui_text.py <bundle.js> <out.json>
```

### `extract_strings.py`

補助ツール。バンドル内の全文字列を文脈付きで列挙する（取りこぼし確認用）。
`extract_ui_text.py` が漏らしたテキストが無いかを人手で照合するために使う。

```
py tools/extract_strings.py <bundle.js> <out-prefix>
```

### `dump_css.py`

style-loader がランタイム注入するCSSをバンドルから復元する。

- **なぜ必要か**: `@font-face` の実体（Home Video）とフォールバック指定
  （`'Pixelify', sans-serif`）、および `.scale-container` のレスポンシブ倍率を
  知る必要があった。これらは Phase 4（フォント）と Phase 6（UI崩れ）の前提になる。

```
py tools/dump_css.py <bundle.js> <outdir>
```

## 生成物 (`build/`)

解析の中間生成物。Gitに含める必要はない。

| ファイル | 内容 |
|---|---|
| `renderer.pretty.js` | レンダラバンドルの整形版（33,460行） |
| `main.pretty.js` | メインプロセスの整形版（16,173行） |
| `worker.pretty.js` | Workerバンドルの整形版 |
| `ui-text.json` | **翻訳対象テキスト 298件**（Phase 2 の入力） |
| `renderer.all.json` 他 | 全文字列の文脈付き一覧（照合用） |
| `css/injected.css` | 復元したゲームCSS |
