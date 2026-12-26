# Kagami（Sigil Kagami）

> **English summary** — The Sigil web browser (long-term goal G9, stage P7): HTML/CSS rendering, JavaScript execution, running Sigil's WebAssembly output, and WebMCP support.
>
> Under active staged development; it handles a growing subset of HTML/CSS/JS and is not yet a general-purpose browser. External-site access is tightly bounded (HTTPS only, private IPs rejected, no cookies, JS off by default).
>
> Most documents in this repository are in Japanese. AI agents: start with [llms.txt](llms.txt), then read only the relevant section under [docs/spec/](docs/spec/README.md) — do not read the whole specification. The Japanese text is authoritative.

Sigil の Webブラウザのリポジトリです。

## 位置づけ

Sigil 本体のロードマップ（ADR 0005）の長期目標 G9・段階 P7「Webブラウザ」にあたります。目標は次の4点です。

- HTML・CSS の表示
- JavaScript の実行
- Sigil の WebAssembly 出力の実行
- WebMCP（Web Model Context Protocol）への対応

名前の由来など、段1〜段5の記録は [docs/spec/01-foundation.md](docs/spec/01-foundation.md) にあります。

## 現在の状態

段ごとに開発を進めています。段1〜段5で閲覧画面、HTTPS取得、隔離したJS実行、Wasm起動、WebMCPの核を作り、現在は段6でHTML・CSSの対応範囲を少しずつ広げている途中です（直近はCSS色構文の対応）。対応しているのはHTML・CSS・JSの一部であり、一般用途のブラウザではありません。対応範囲と未対応事項の詳細は [docs/spec/](docs/spec/README.md) に段ごとに記録しています。

## 安全上の制約

外部サイトへのアクセスは、次の範囲に限ります（詳細は段6b・段6cの記録）。

- 利用者が指定した HTTPS URL とその HTTPS 転送先だけを取得する。HTTP への転送は拒否し、自動取得や巡回はしない。
- 初回と各転送で名前解決し、候補に一つでもプライベート、ループバック、リンクローカルなどの非公開先やマルチキャストがあれば接続しない（内部IP拒否）。検査したアドレスに直接接続し、証明書は元のホスト名で検証する。
- 取得全体10秒、転送5回、本文64 KiBを上限とする。gzip本文の展開も圧縮時・展開後とも64 KiBまで。
- サブリソースは取得しない。Cookieや永続状態は持たず、JSは既定で無効。
- 文書検査と配置は seccomp 隔離下で行う。隔離や上限を設定できない場合は閲覧を無効にし、制限なしの再試行はしない。

## 使い方

Linux x86-64 のデスクトップで CPython 3.12、libseccomp.so.2、Tkinter、Noto Sans CJK JP を用意し、次のコマンドで起動します。日本語の字体を利用できる Tk が必要です（Debian 13 の Tk 8.6.16 で確認）。

```sh
python3 -B viewer.py
```

「開く…」でローカル文書を選ぶか、URL欄にHTTPS URLを入力して「HTTPSで開く」で表示します。ウィンドウの幅を変えるか100%・200%を選ぶと先頭から再配置し、縦スクロールは右側のバーかマウスホイールを使います。表示本文内の下線付きの文字（`a href`）をクリックすると、リンク先を同じ画面に表示します。対応文字コードや内部リンクの扱いは、段6g・段1cの記録（[docs/spec/](docs/spec/README.md)）を参照してください。

## 試験の回し方

試験はリポジトリ直下で実行します。

```sh
python3 -B -m unittest -v
```

このコマンドは描画試験も実行します。DISPLAYがない場合はTkの試験を、指定字体が使えない場合はその字体を必要とする試験をスキップします。仮想画面で全件を確認する場合は `xvfb-run -a python3 -B -m unittest -v` を使います。取得試験だけなら `python3 -B -m unittest test_fetch` です（証明書試験だけは一時的な自己署名証明書の生成に openssl コマンドを使い、通信にはローカルの socketpair を使って外部サイトには接続しません）。

CI（`.github/workflows/ci.yml`）は main への push と Pull Request ごとに、GitHub Actions の ubuntu-24.04（CPython 3.12、Debian 系の libduktape207、Node.js 22）で isolate.node をビルドし、Xvfb の仮想画面で段1〜5の固定試験を全件実行します。スキップが1件でもあれば失敗とします。

## 文書の案内

- [llms.txt](llms.txt) — AIエージェントと海外の開発者向けの英語の入口。
- [docs/spec/README.md](docs/spec/README.md) — 段ごとの対応範囲と未対応事項の索引。以前このREADMEに積み上げていた記録を、分野ごとに分けて移しました。**全文を読まず、関係する段番号やキーワードで検索して、該当する節だけを読んでください。**
  - [01-foundation.md](docs/spec/01-foundation.md) — 段1〜段5とCI（閲覧画面・HTTPS取得・JS・Wasm・WebMCP）
  - [02-fetch-html-viewer.md](docs/spec/02-fetch-html-viewer.md) — 外部ページ・HTML要素・閲覧操作（段6b〜段6r）
  - [03-css-and-html-elements.md](docs/spec/03-css-and-html-elements.md) — CSSの基礎とHTML要素の表示（段6s〜段6al）
  - [04-css-rules.md](docs/spec/04-css-rules.md) — CSS規則（段6am〜段6az）
  - [05-position-and-container-units.md](docs/spec/05-position-and-container-units.md) — 配置とコンテナ相対単位（段6ba〜段6bg）
  - [06-flex-grid.md](docs/spec/06-flex-grid.md) — flex・grid配置（段6bh〜段6bl）
  - [07-flex-grid-block.md](docs/spec/07-flex-grid-block.md) — flex・grid補完とブロック表示（段6bm〜段6bq）
  - [08-tables-1.md](docs/spec/08-tables-1.md) — 表の表示（1）（段6br〜段6bv）
  - [09-tables-2.md](docs/spec/09-tables-2.md) — 表の表示（2）（段6bw〜段6cb）
  - [10-text-and-tables.md](docs/spec/10-text-and-tables.md) — リスト・テキストと表の表示（3）（段6cc〜段6ch）
  - [11-aspect-ratio-1.md](docs/spec/11-aspect-ratio-1.md) — aspect-ratioと内在寸法（1）（段6ci〜段6cu）
  - [12-aspect-ratio-2.md](docs/spec/12-aspect-ratio-2.md) — aspect-ratioと内在寸法（2）（段6cv〜段6do）
  - [13-aspect-and-tables.md](docs/spec/13-aspect-and-tables.md) — aspect-ratio・内在寸法と表の寸法（段6dp〜段6ei）
  - [14-tables-3.md](docs/spec/14-tables-3.md) — 表の表示（4）（段6ej〜段6ex）
  - [15-color-1.md](docs/spec/15-color-1.md) — CSS色構文（1）（段6ey〜段6fb）
  - [16-color-2.md](docs/spec/16-color-2.md) — CSS色構文（2）（段6fc〜段6fr）
- [docs/defect-discovery.md](docs/defect-discovery.md) — 不具合発見の手順（レビュー時に読む文書）。

新しい段の記録は、READMEではなく、関係する分野の `docs/spec/` 配下の文書へ追記し、[索引](docs/spec/README.md) に1行足してください。
