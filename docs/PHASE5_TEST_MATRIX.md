# Phase 5 — テストマトリクス

`tools/phase5_test_matrix.ps1` による実機実行結果。

| Test | Result | Detail |
|---|---|---|
| Baseline restore (precondition) | PASS | 22CA7796AC6D |
| Wrong-folder install refused | PASS | game untouched |
| Fresh install | PASS | 6576070F8636 |
| Only one line added | PASS | 280 bytes |
| Double install is a no-op | PASS | unchanged |
| Steam update simulation | PASS | bootstrap line gone |
| Recovery after update | PASS | re-install restored translation |
| Uninstall | PASS | marker removed |
| Baseline restore (byte-exact) | PASS | 22CA7796AC6D |
| Uninstall twice is safe | PASS | still baseline |
| Other game files untouched | PASS | 5 files |
| No files added to resources/ | PASS | app |

## 補足

- **Wrong-folder install refused**: 配布ZIPを誤った場所で実行した場合、
  ゲームを一切変更せずに中断することを確認。
- **Steam update simulation**: Steam が `index.html` を上書きした状況を再現。
  Bootstrap行が消えるが**ゲームは正常に起動し、英語表示に戻るだけ**。
  `install.bat` の再実行で復旧する。
- **Baseline restore (byte-exact)**: アンインストール後、`index.html` が
  Phase 0 で記録したハッシュとバイト単位で一致することを確認。

> `cmd /c` で起動した .bat は、コピーした内容がこのプロセスから
> 見えるようになる前に戻ることがある。各手順は判定前に待機を入れている。
> （これを入れていない初版は誤った FAIL を報告した）
