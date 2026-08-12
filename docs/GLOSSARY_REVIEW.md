# 用語揺れレビュー (GLOSSARY_REVIEW)

- 生成: `tools/verify_phase3.py`
- 対象: 397 件

この一覧は**自動検出**であり、すべてが誤りではない。
文脈により訳し分けが正しい場合もあるため、判断結果を記録する。

## 1. 同一英文に複数の訳語

検出なし。同一英文はすべて同一訳語。

## 2. 用語集の訳語が反映されていない箇所

| 用語 | 期待 | ID | 実際の訳 |
|---|---|---|---|
| ON | 入 | `research.interest-1.description` | 毎年末に残高の1%を利息として獲得 |
| ON | 入 | `research.interest-2.description` | 毎年末に残高の3%を利息として獲得 |
| ON | 入 | `research.interest-3.description` | 毎年末に残高の5%を利息として獲得 |
| ON | 入 | `particle.warning_if_you_have_already_started_the` | 警告！大きい画面でシミュレーションを開始済みの場合、小さい画面に移すとパーティクルが失われる可能性があります。 |
