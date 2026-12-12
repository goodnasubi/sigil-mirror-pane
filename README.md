# Kagami（Sigil Kagami）

Sigil の Webブラウザのリポジトリです。

## 位置づけ

Sigil 本体のロードマップ（ADR 0005）の長期目標 G9・段階 P7「Webブラウザ」にあたります。目標は次の4点です。

- HTML・CSS の表示
- JavaScript の実行
- Sigil の WebAssembly 出力の実行
- WebMCP（Web Model Context Protocol）への対応

## 現在の段階と次の一歩

- **段階**: 計画のみ。実装はまだありません。範囲を決める ADR も未起草です（Sigil 本体の `docs/roadmap/index.html` の記載）。
- **着手の前提**: ADR 0005 は、P7 を P2（UI の記述モデルと WebAssembly / JavaScript 出力）ができた後に始めるとしています。P2 は完了しており（Sigil 本体のロードマップと `docs/p2-completion-check.md`、2026-12-11）、この前提は満たされています。OS には依存せず、P3〜P6 と並行して進められます。
- **次の一歩**: Kagami の範囲（HTML・CSS・JavaScript・WebAssembly・WebMCP のどこまでを最初に作るか）を決める ADR を Sigil 本体の側で起草します。この ADR が決まるまで、このリポジトリに実装は入れません。
- **未決**: 最初に対応する範囲、描画の土台、JavaScript 実行環境の方式は、いずれも未決です。

## 名前の由来

Kagami は「鏡」。鏡は向こう側の世界を映すもので、Web の向こう側にある世界を映し出すブラウザの比喩として名付けました。

アバターのモチーフは、白雪姫に出てくる「嘘をつかない鏡」です。アバター画像は Sigil 本体のリポジトリ（goodnasubi/sigil）の `assets/avatars/muse/sigil-mirror-pane.png` に登録されています。
