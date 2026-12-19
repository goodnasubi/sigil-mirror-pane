# Kagami（Sigil Kagami）

Sigil の Webブラウザのリポジトリです。

## 位置づけ

Sigil 本体のロードマップ（ADR 0005）の長期目標 G9・段階 P7「Webブラウザ」にあたります。目標は次の4点です。

- HTML・CSS の表示
- JavaScript の実行
- Sigil の WebAssembly 出力の実行
- WebMCP（Web Model Context Protocol）への対応

## 段 1 の閲覧画面

Linux x86-64 のデスクトップで CPython 3.12、libseccomp.so.2、
Tkinter、Noto Sans CJK JP を用意し、次のコマンドで起動する。
日本語の字体を利用できる Tk が必要（Debian 13 の Tk 8.6.16 で確認）。

```sh
python3 -B viewer.py
```

「開く…」でローカル文書（対応文字コードは段6g参照）を選ぶ。ウィンドウの幅を変えるか、
100%・200% を選ぶと先頭から再配置する。縦スクロールには右側のバーか
マウスホイールを使う。表示本文内の下線付きの文字（`a href`）をクリックすると、
リンク先を同じ画面に表示する。

### 段 1c の内部リンク

「開く…」で選んだ文書のあるフォルダを次の選択まで移動範囲の上限とする。
現在の文書からの相対パスを使い、`.` と連続する区切りを読み飛ばす。
`..` は上限を越えない場合のみ許可する。一度外へ出て戻る参照も拒否する。
途中のフォルダと末尾のファイルのいずれも記号リンクはたどらない。
絶対パス、URL スキーム、バックスラッシュを含む参照は開かない。
ファイル名は UTF-8 の文字列をそのまま使い、パーセント復号は行わない。
ファイル名からクエリとフラグメントを除く。ファイル名のない参照は段6hの `#` で始まる参照だけを扱う。
遮断時は現在の文書を残して理由を表示する。

下記の試験コマンドは描画試験も実行する。DISPLAY がない場合は Tk の試験を、
指定字体が使えない場合はその字体を必要とする試験をスキップする。
仮想画面で全件を確認する場合は `xvfb-run -a python3 -B -m unittest -v` を使う。

## 段 1a の配置計算

[ADR 0104](https://github.com/goodnasubi/sigil/blob/main/docs/decisions/0104-p7-kagami.md)
と [Issue #3](https://github.com/goodnasubi/sigil-mirror-pane/issues/3) に基づく。
Linux x86-64、CPython 3.12、libseccomp.so.2 を使用する。試験はリポジトリ直下で実行する。

```sh
python3 -B -m unittest -v
```

閲覧器からは文書のバイト列、幅、拡大率を渡して
`layout(data, width, zoom=100)` を呼ぶ。行ごとに要素名、テキスト、文字色、
左上座標、文字サイズを返す。ファイル選択と描画は 1b、リンク移動は 1c で扱う。

### 表示の約束

- 1b は Linux のデスクトップアプリで Tk Canvas の文字と矩形を使う。
  Noto Sans CJK JP の標準字体をピクセル指定し、各文字を計算したセルの左上に置く。
  ホスト側で再改行しない。字体がない場合は理由を示して表示を無効にする。
- UTF-8 の明示的に閉じた h1〜h6 と p を出現順に並べる。段 1c ではリンク先も保持する。
  空白の連続は半角空白にまとめ、前後の空白と空のブロックは除く。
  画像、外部スタイル、スクリプト、イベント属性は処理しない。
- 段6a では `div`、`blockquote`、`pre` とリストをブロックとして配置する。
  `ul` の `li` には「・」、`ol` の `li` にはリストごとに「1. 」「2. 」と番号を付ける。
  `span`、`strong`、`em`、`code` は標準字体のまま行内に並べ、`br` で改行する。
  `pre` 内は空白と改行を保ち、表示幅で折り返す。固定例は `fixtures/stage6a.html`。
- 段6d では表要素を読み、セルを列に並べて境に「│」を置く。`th` は太字で描く（詳細は段6d）。
- 段6e では画像の代替テキスト、詳細、図、説明リストを読む（詳細は段6e）。
- 段6f では区切り、区分要素、連絡先、行内意味要素を読む（詳細は段6f）。
- style 内の単一の要素名（見出し、p、段6a の追加要素のうち br 以外、段6d の表要素、段6e・段6f の追加要素）と `color: #RRGGBB` のみ。
  英字の大小は問わず最後の有効な指定を使う。指定がなければ親の文字色を継承し、既定は黒。
  クラス、複合セレクター、インライン指定、短縮色、名前色、他のプロパティは対象外。
  CSS のコメントや入れ子、不正な HTML の復元は保証しない。
- 見出しは 24 px、段落と段6a の本文は 16 px。行送りは文字サイズの 1.25 倍で余白なし。
  幅は 1〜16384 px。日本語も英数字も Unicode コードポイントごとに正方形の
  1 セルを使い、行に収まる数（最低 1）で折り返す。禁則処理、結合文字の合成、
  単語境界での折り返しは行わない。100% と 200% に対応し、拡大時は文字と
  行送りを倍にして同じ画面幅で再配置する。

### 文書処理の境界

親は入力を 64 KiB まで受け付ける。1b では読み込み自体も 64 KiB + 1 バイトで
打ち切り、超過を判定する。文書ごとに環境変数を空にした独立の子プロセスを起動し、
標準入出力のパイプで文書と配置結果を渡す。子は入力を読む前に仮想アドレス空間を
128 MiB（RLIMIT_AS）に制限し、seccomp でファイルのオープン、通信、プロセス生成
などを禁止する。親は子の応答を最大 2 秒待ち、時間切れで終了させる。
隔離や上限を設定できない場合は閲覧を無効にし、制限なしの再試行はしない。
超過時は配置を破棄して ViewerError で理由を返す。1b で閲覧器側にその理由を表示する。

## 名前の由来

Kagami は「鏡」。鏡は向こう側の世界を映すもので、Web の向こう側にある世界を映し出すブラウザの比喩として名付けました。

アバターのモチーフは、白雪姫に出てくる「嘘をつかない鏡」です。アバター画像は Sigil 本体のリポジトリ（goodnasubi/sigil）の `assets/avatars/muse/sigil-mirror-pane.png` に登録されています。

## 段 2a の HTTPS 取得

閲覧器側の `fetch.fetch(url)` は最終 URL と UTF-8 文書のバイト列を返す。
入力は ASCII の HTTPS URL とし、日本語のパスはパーセント符号化する。
標準の証明書検証を使い、取得用プロセス全体を10秒、転送を5回、
本文を64 KiBまでに制限する。圧縮応答は扱わない（段6c で gzip のみ対応）。文書は段1の隔離下で
混在コンテンツを検査する。失敗時は本文を返さず `ViewerError` で理由を示す。
サブリソースは取得しない。

取得試験は `python3 -B -m unittest test_fetch` で実行できる。
証明書試験だけは一時的な自己署名証明書の生成に openssl コマンドを使う。
通信にはローカルの socketpair を使い、外部サイトに接続しない。

## 段 2b の HTTPS 閲覧

URL 欄に HTTPS URL を入力し、Enter または「HTTPSで開く」で表示する。
下線付きリンクは転送後の最終 URL を基準に解決する。取得中は画面操作を待つ。
証明書検証失敗、混在コンテンツ、平文への降格などで開けないときは、
直前の本文も消して理由を表示する。

「戻る」は検査済みの最終 URL と本文を使い、再取得せず移動前のスクロール位置に戻る（段6h）。
履歴は閲覧器のメモリ内に直近32件まで保持し、ローカル文書を開くと破棄する。
文書処理には現在の本文だけを渡す。Cookie や永続状態は持たず、JS は既定で無効。

## 段3a　隔離した JS 実行の核

Linux x86-64 で段1の依存に加え、Debian の
`libduktape207` を使う。Codex Cloud で 2.7.0-2+b2 の共有ライブラリを読み込み、
`Duktape.version` が 20700 であることを確認した。配布物の
`/usr/share/doc/libduktape207/copyright` では本体は Expat（MIT）、
再配布には著作権表示と許諾文の保持が必要。本リポジトリには同梱しない。
Debian IoT Maintainers が保守する [duktape パッケージ](https://tracker.debian.org/pkg/duktape)
を OS 経由で更新し、更新時は下記の実行・停止試験を再実行する。
異なる ABI への自動切替はしない。

- 閲覧器は段2の検査を通した文書を `javascript.Page(document, sources)` に渡す。
  `sources` は閲覧器が取得・検査した外部 JS のバイト列を下記の対象 script の src 出現順に並べる。
  核は取得を行わず、不足・余分なソースを拒否する。文書と JS 合計はそれぞれ 64 KiB まで。
- 初期値は 0。`allow()` 後の `click()` だけが子を起動する。`reload()` と
  `navigate(...)` は許可と表示値を破棄する。失敗時も許可を取り消し、
  表示用の理由を `ViewerError` で返す。永続保存はしない。
- 対象は固定試験のカウンターだけ。`getElementById` で button の `add.onclick`
  と span の `count.textContent` を扱う。押下ごとにスクリプトを評価して
  ハンドラーを1回呼び、10桁までの非負整数だけを返す。押下間で JS の変数は保持しない。
- Duktape は組み込み用の共有ライブラリとして子だけで使う。モジュールローダー、
  ファイル、端末、通信の API を登録しない。環境変数を空にし、段1の
  seccomp と 128 MiB のアドレス空間上限を設定してから文書を解釈する。
  エンジンのメモリ確保失敗時は子を即時終了する。初期化・評価・イベントを含む
  1回の押下全体を親が2秒で打ち切る。ライブラリや隔離が利用できない場合は実行しない。

固定試験は `python3 -B -m unittest -v test_javascript`。
段1・段2を含む全件は上記の仮想画面のコマンドで実行する。

## 段3b　閲覧画面でのカウンター操作

`button#add` と `span#count` を持つ文書では、この組を専用欄の「+」と数値で表示する。
初期値は 0。「この文書の JS を許可」を選び「+」を押すと、次の例では 1 になる。

```html
<button id="add">+</button><span id="count">0</span>
<script>
var count = document.getElementById("count");
document.getElementById("add").onclick = function () {
    count.textContent = String(Number(count.textContent) + 1);
};
</script>
```

チェックを外すと 0 に戻る。「再読込」、リンク移動、「戻る」、別文書の読み込みでも
許可と値を破棄する。無効のまま「+」を押しても 0。実行失敗時には理由を表示し、
許可を取り消す。許可は保存しない。画面では埋め込みだけに対応し、外部 JS を
取得しない。対象の外部 script があればソース不足で実行を拒否する。

### script の収集契約

- `type` は省略、空、`text/javascript`、`application/javascript` のみ。
  前後の HTML 空白を除き、大文字小文字を区別しない。パラメーター付き、
  `module`、`application/json`、`application/ld+json` などは収集・評価せず、
  外部ソースも消費しない。段2の混在コンテンツ検査は維持する。
- `src` なしは埋め込み。値なし・空・空白だけの `src` は本文も含め無視し、
  その他の `src` は出現順に外部ソースを1件ずつ消費する。
- `textarea` と `template` 内の script は収集しない。
  HTML の `<script src="a"/>` は開始タグであり、直後の
  `<script>…</script>` は最初の終了タグまで外部要素の本文となり実行しない。
  その後の独立した script は収集する。完全な HTML 構文回復は対象外。

固定試験は `test_javascript.py` と `test_viewer.py`。画面試験には上記の字体と
X ディスプレイが必要。段3b は Debian 13 の CPython 3.13.5 と Xvfb でも確認した。

## 段4a　隔離した Wasm 起動の核

[Issue #13](https://github.com/goodnasubi/sigil-mirror-pane/issues/13) の P2 疎通例に限る。
画面操作は下記の段4bを参照。段3は引き続き Duktape を使う。

### ビルドと確認

Linux x86-64（mseal 対応の Linux 6.10 以降、procfs、seccomp TSYNC）、
段1の Python 環境、C コンパイラ、libseccomp-dev、公式 Linux x64 版の
Node.js 22 を使う。node は PATH 上に用意する。リポジトリ直下で実行する。

```sh
cc -Wall -Wextra -shared -fPIC isolate.c -lseccomp -o isolate.node
python3 -B -m unittest -v test_wasm
```

isolate.node 未ビルド時は実行試験をスキップする。段4a の確認では
スキップなしで通す。Node の別メジャー、隔離・上限の設定失敗時には実行しない。
実行ファイル、アドオン、橋渡しは閲覧器の信頼する配布物として管理する。

### エンジンの判断

Codex Cloud の Debian 13、Linux 6.18.64、Node.js 22.24.0 で確認した。
[Node.js の許諾文](https://github.com/nodejs/node/blob/v22.24.0/LICENSE) は本体が MIT で、
再配布時は著作権表示と許諾文を保持し、V8 等の同梱物の個別条件にも従う。
ここには同梱しない。[Node.js Release WG](https://github.com/nodejs/Release#release-schedule)
の 22 系 LTS のセキュリティ更新を適用する。VM Modules と Promise の処理に
実験的 API と内部 API を使うため、更新時は上の試験で再確認する。
22 系のサポート終了前に次の版を再選定する。

仮想予約と常駐量を /proc で区別した。初期1・最大16384ページの
Node 24、SpiderMonkey 140、JavaScriptCoreGTK 2.54 では仮想サイズが
それぞれ約 9.2、6.2、68.6 GiB に達した（詳細は Issue #13）。
Node 22 は Wasm のトラップハンドラーを切って明示的な境界検査を使う。
文書を読む前に、匿名のアクセス不能な予約の一部を mseal で固定し、
アクセス権の変更・解放・再配置ができなくなった分だけを RLIMIT_AS の計算から除く。
残りは未使用分も含め 256 MiB 以下に制限する。P2 起動後の一例で
VmSize は 825876 KiB、VmRSS は 52816 KiB。数値を固定せず毎回封印量を測る。
初期 2048 ページ以上は拒否し、V8 にも 2047 ページの上限を指定する。
sigil.memory の最大値 16384 をそのまま割り当てない。

子は環境変数を空にし、seccomp の許可一覧を全スレッドに適用する。
ファイルを開く操作、通信、プロセス生成は許可しない。Node の vm は
モジュールと DOM の名前空間に使い、権限分離は OS で行う。
親は応答時に子を停止し、次の操作または通信応答で再開する。
起動全体と各イベントはそれぞれ 2 秒。通信待ちだけを除き、応答後も
同じ操作の残り時間を使う。超過・失敗時は子を破棄し ViewerError を返す。

### 橋渡しと固定試験

`wasm.Page(url, transport)` は既定無効。文書ごとに `allow()` して
`start()`、`input("name", "ann")`、`input("age", "42")`、`submit()` の順に呼ぶ。
戻り値は #out と #n の組。続けて年齢を "200" にして送信する。
`reload()`、`navigate(url)`、`back(url)`、失敗で許可を取り消す。
破棄時も `reload()` で子を終了する。履歴の管理は呼出側が行う。

transport は閲覧器側の試験用関数で、HTTPS の検査済み資源を注入する。
引数は URL、POST 本文（取得時は None）、読み取り上限（超過検出の1バイト込み）。
転送せず HTTP 状態と bytes を返す。試験では同一オリジンの文書、
boot.mjs、app.mjs、app.wasm と POST /api/greet だけを扱う。
証明書検証を変更せず、外部通信も行わない。文書は段2の混在検査を通す。
文書 64 KiB、JS 合計 256 KiB、Wasm 1 MiB、応答を含む取得合計 1.5 MiB・10 秒。
モジュール名とインポートの名前・種別、必須の sigil_host.memory、SHA-256 を検査し、
Wasm のインスタンスを作れない場合は失敗する。

fixtures/p2 は [Sigil の P2 試験](https://github.com/goodnasubi/sigil/blob/cd52b80d4a9b8927e60c8e3ef72839640a76c693/tests/fullstack_browser_949.rs)
の build と同じ手順で作成した。空の作業フォルダの app/ に同コミットの
tests/fullstack_browser_949/*.sigil をコピーし、その親で次を実行する。
dist/client の4ファイルはそのまま収録した。応答は試験用関数で再現する。

```sh
sigil build --target fullstack --emit wasm --root . --client app/client.sigil start \
  --server app/server_main.sigil serve_public -o dist
```

## 段4b　閲覧画面からの Wasm 起動

段4a のビルド後、`python3 -B viewer.py` で起動する。P2 一式の
index.html を HTTPS で開き、表示された最終 URL を確認して
「この文書の JS / Wasm を許可」を選ぶ。許可前は起動資源を取得しない。
許可時に同じ URL の本文を再取得し、表示したバイト列と異なる場合は
起動を止める。再読込してから改めて許可する。外部の起動資源は許可後に
取得するため、本文の一致はそれらの版まで固定するものではない。

起動すると名前・年齢欄、送信ボタン、#out と #n が現れる。
送信時に名前、年齢の順で input を渡し、送信イベントを実行する。
各値は UTF-8 で最大 4096 バイト。許可解除、再読込、遷移、戻る、
失敗、終了で実行子と入力・結果を破棄する。Wasm 起動失敗時に
段3のカウンターへは切り替えない。

実通信は段2と同じく空の環境の別プロセスで証明書を検証する。
起動資源・API の転送は禁止。Node 側の隔離境界は seccomp と
RLIMIT_AS を適用したプロセスで、文書間で共有しない。

X ディスプレイと openssl がある環境で次を実行する。

```sh
python3 -B -m unittest -v test_wasm_viewer
```

試験はループバックの HTTPS サーバーで fixtures/p2 を配信し、
試験用証明書を取得子だけに信頼させる。名前 ann、年齢 42 の送信で
`hi ann`／`42`、年齢を 200 に変えて再送信すると `422`／`42` を確認する。
別ポートの試験用モジュールで文書間の状態分離も確認する。

## 段5a　WebMCPの列挙と一回許可の核

[Issue #16](https://github.com/goodnasubi/sigil-mirror-pane/issues/16) の
5a。画面への接続は下記の5b。外部のAIエージェントや外部プロセスへの
公開・接続は範囲外で、接続相手は閲覧器内の許可画面を介した利用者本人に限る。

試験ページは `navigator.modelContext.registerTool`（または
`document.modelContext.registerTool`）で操作を公開する。列挙するのは
`annotations.readOnlyHint` が真の読み取り専用操作一つだけであり、
書き込み系や読み取り専用と明示されていない操作は理由を示して列挙しない。

```js
navigator.modelContext.registerTool({
    name: "greet",
    description: "greeting",
    annotations: {readOnlyHint: true},
    execute: function (args) { return "hello " + args.name; }
});
```

閲覧器側は `webmcp.Page(origin, document)` を作り、文書ごとのページ実行を
`allow_page_execution()` で許可してから `enumerate_tools()` で列挙する。
ページ実行許可だけでは操作を呼び出せない。`request(name, arguments)` は
提供元、操作名、引数、結果の送付先（閲覧器の利用者画面）を返し、
呼び出しは行わない。利用者が `allow_once()` で一回許可した場合だけ
`execute` を呼び、文字列の結果を返す。`deny()`、再読込、遷移、戻る操作で
未使用の許可は破棄され、呼出回数（`call_count`）は増えない。許可は
永続保存しない。

操作の実行は段3と同じ Duktape を、環境変数を空にした隔離サブプロセスで
行う。文書64 KiB、操作名128バイト、引数の合計4 KiB、結果文字列16 KiB、
実行時間2秒、メモリ256 MiBを上限とし、超過時は理由を示して止める。
隔離と上限を強制できない環境では無効化する。混在コンテンツの遮断は
WebMCPの許可で迂回できない。

固定試験は `python3 -B -m unittest -v test_webmcp`。

## 段5b　閲覧画面でのWebMCP許可

`modelContext.registerTool` を含む文書を開くと、閲覧画面にWebMCP欄が現れる。
「この文書の実行を許可（WebMCP列挙用）」を選んで「読み取り専用操作を列挙」を
押すと、読み取り専用操作一つと、列挙しなかった操作の理由を表示する。
引数をJSONのオブジェクトで入力して「呼出を要求」を押すと、提供元、操作名、
引数、結果の送付先（閲覧器の利用者画面）を示す。この時点ではまだ呼び出さない。
「一回だけ許可」を押した場合だけ操作を呼び、結果文字列を表示する。
「拒否」では呼び出さない。ページ実行許可だけでは呼び出せず、許可は保存しない。
実行許可の解除、再読込、遷移、「戻る」で、未使用の一回許可と結果を破棄する。
別オリジンの文書から元の文書や保存状態（Cookie・localStorage等）は読めない。

![段5bの許可画面](docs/stage5b.png)

固定試験は `xvfb-run -a python3 -B -m unittest -v test_webmcp_viewer`。

## CI

`.github/workflows/ci.yml` が main への push と Pull Request ごとに、GitHub Actions の
ubuntu-24.04（CPython 3.12、Debian 系の libduktape207、Node.js 22）で isolate.node を
ビルドし、Xvfb の仮想画面で段1〜5の固定試験を全件実行する。スキップが1件でもあれば失敗とする。

## 段6b　外部の静的ページ

段2の文書取得は利用者が指定した HTTPS URL とその HTTPS 転送先に限る。
HTTP への転送は拒否し、自動取得や巡回はしない。初回と各転送で名前解決し、
IPv4・IPv6（IPv4 射影アドレスを含む）の候補に一つでもプライベート、
ループバック、リンクローカルなどの非公開先やマルチキャストがあれば接続しない。
検査したアドレスに直接接続し、証明書は元のホスト名で検証する。
段4b のループバック接続は試験子だけで試験サーバーに限定して行う。

取得全体10秒、転送5回、本文64 KiB の上限を維持する。サブリソース取得、
Cookie、永続状態はなく、JS は既定で無効。文書検査と配置は引き続き
seccomp 隔離下で行う。終了タグが省略されたリスト項目などは親要素の終了時に
まとめて閉じ、同じリストの次の項目にも文字色を持ち越さない。
`template` 内の項目は番号に含めない。

### 実ページの確認（2026-12-19 JST、Codex Cloud）

この環境では直接の名前解決ができず、`fetch.fetch` は下記3件とも
「HTTPS取得に失敗しました」となった。本文の読解を別途確認するため、
Cloud の許可済みプロキシ経由で各 URL を個別に
`curl --max-time 10 --max-filesize 65536 -H 'Accept-Encoding: identity'`
で取得した（証明書検証あり、転送追跡なし）。非圧縮の本文をそのまま
`check_https_document` と `layout`（幅900）に渡した結果を示す。
閲覧器からの直接接続の成功は未確認。

| URL | 本文の確認結果 |
| --- | --- |
| https://deb.debian.org/ | 読める（1,876 バイト）。Debian ミラーの説明と、先頭が「・/debian/」のリストを確認。 |
| https://archive.apache.org/ | 読める（3,596 バイト）。Apache Software Foundation の過去の資料を収録する旨の本文を確認。 |
| https://apt.llvm.org/ | 開けない。非圧縮を指定しても HTTP 200 の応答が gzip 符号化されており、段2の対象外。展開は行わなかった。 |

## 段6c　gzip 本文の展開

[Issue #24](https://github.com/goodnasubi/sigil-mirror-pane/issues/24)。
段2の文書取得で `Content-Encoding: gzip`（英字の大小は問わない）の本文を展開する。
要求は従来どおり `Accept-Encoding: identity` のままで、gzip で返った応答だけを扱う。

- 圧縮された本文の受信を64 KiBまでとする。`Content-Length` が上限を超える場合は
  読まずに、長さの宣言がない場合は 64 KiB + 1 バイトで受信を打ち切って拒否する。
- 全量を受信してから取得子の中で展開する。展開後も64 KiBまでとし、出力を
  上限 + 1 バイトで打ち切るため、小さな圧縮から大きく展開される本文（展開爆弾）も
  全量は展開せずに上限超過として拒否する。連結された複数メンバーは合計で判定する。
- 壊れた gzip（ヘッダー、圧縮データ、CRC、長さの不一致、末尾の余分なデータ）と
  途中で切れた gzip は、それぞれ理由を示して拒否する。失敗時は部分的に展開した
  本文を返さず、閲覧画面には段2bと同じく理由だけを表示する。
- `br`、`deflate`、`zstd`、`x-gzip` などの別名、`gzip, br` のような複数指定は
  対象外のまま、理由を示して開かない。段4の起動資源と API は従来どおり無符号化のみ。

展開後の本文は段2と同じく seccomp 隔離下で混在コンテンツを検査してから配置する。
信頼境界と上限（利用者が入力した HTTPS URL とその HTTPS 転送先のみ、内部IP拒否、
HTTP 転送拒否、取得全体10秒・転送5回、サブリソースなし、Cookie なし、JS 既定無効、隔離）は
段6bから変えていない。

固定試験は `python3 -B -m unittest -v test_fetch` の `GzipTests`。実際の
`http.client.HTTPResponse` で応答を解釈し、正常展開、圧縮時・展開後それぞれの
上限ちょうどと1バイト超過、展開爆弾、壊れた gzip と途中で切れた gzip、
gzip 以外の符号化を確認する。外部サイトには接続しない。

### 実ページの確認（2026-12-19 JST、Claude Code のクラウド環境）

この環境では直接の名前解決ができず、`fetch.fetch` は https://apt.llvm.org/ と
https://deb.debian.org/ のいずれも「HTTPS取得に失敗しました」となった。
許可済みプロキシも apt.llvm.org への接続を許可しておらず、段6bのような
個別取得もできなかった。apt.llvm.org の gzip 応答を閲覧器で読めるかは未確認で、
直接接続できる環境での確認が残る。

## 段6d　表要素

[Issue #26](https://github.com/goodnasubi/sigil-mirror-pane/issues/26)。
`table`・`caption`・`thead`・`tbody`・`tfoot`・`tr`・`th`・`td` を読む。

- `caption` は表の上に表の幅で置く。行は `thead`、本体（`tbody` と行グループ外の行）、
  `tfoot` の順に並べ、`tfoot` は文書中の位置によらず最後に置く。
- セルは列に並べ、列の境（セルの左端の1文字分）に表の文字色で「│」を置く。
  行の高さは最も高いセルに合わせ、区切りも行の高さまで続ける。
  列幅は文字数で決める。各列は内容の最長行の文字数（表示幅まで）を自然な幅とし、
  収まらない場合は狭い列を自然な幅のまま残して残りを広い列で等しく分ける。
  セルの中では従来どおり折り返す。列と区切りが表示幅に収まらない表
  （列数×2−1 が1行の文字数を超える表）は、セルを順に縦へ並べる。
- `th` のセルの文字は太字で描き（配置結果の `bold`）、通常のセルと区別する。
  セル内のリンク、`strong`・`em`・`code`・`span`、`br`、リスト、`p` などは従来どおり読み、
  リンク先は表の外のリンクと同じ規則（HTTPS のみ等）で開く。
- `</td>`・`</th>`・`</tr>` の省略と `thead`／`tbody` の省略に耐える。新しいセル・行・行グループの
  開始や表の終了で、最も内側の表の中の要素をまとめて閉じる。`tr` のないセルには行を補う。
  表の外で開いた要素の終了タグはセルや表を越えて閉じない。表の外の `tr`・`td` などは無視し、
  セルの外にある表内の文字は表の後の本文として残す。
- 空セル、行ごとにセル数が違う表、入れ子の表を読む。入れ子は8段までセルの中に配置し、
  それより内側の表は構造を作らず、行を改行、セルを空白で区切って文字だけを残す。
- `colspan` は配置に反映する（またがる列の幅と区切りの合計）。0・不正値は1、1000 を上限とし、
  さらに表の1行の最大セル数で打ち切るため、`colspan=100000` でも列数は増えない。
  `rowspan` の配置は段6nを参照。
- `table`・`caption`・`thead`・`tbody`・`tfoot`・`tr`・`th`・`td` への `color: #RRGGBB` は
  既存要素と同じく要素名セレクターで効き、親から継承する。クラスセレクター、インライン指定、
  `background-color`、`font-size` などは対象外のまま。

信頼境界と上限（利用者が入力した HTTPS URL とその HTTPS 転送先のみ、内部IP拒否、
HTTP 転送拒否、取得全体10秒・転送5回・本文64 KiB、サブリソースなし、Cookie なし、
JS 既定無効、隔離）は段6cから変えていない。配置は従来どおり隔離した子プロセスで
2秒以内に行い、64 KiB いっぱいの表（1万行近い表や1万6千セルの行）も上限内に終わる。

固定試験は `python3 -B -m unittest -v test_tables`（tkinter 不要）と、
`test_viewer` の `test_stage6d_canvas`・`test_table_height_and_bold`。固定例は `fixtures/stage6d.html`。

### 実ページの確認（2026-12-19 JST、Claude Code のクラウド環境）

この環境では直接の名前解決ができず、`fetch.fetch` は https://www.kernel.org/ と
https://deb.debian.org/ のいずれも「HTTPS取得に失敗しました」となった。
許可済みプロキシも www.kernel.org、deb.debian.org、www.rfc-editor.org、www.python.org への
接続を許可しておらず、段6bのような個別取得もできなかった。表を含む実ページを閲覧器で
読めるかは未確認で、直接接続できる環境での確認が残る。

## 段6e　画像の代替テキストと本文要素

- `img` の `alt` はリンクや段落の途中でもその位置に表示する。未指定・空なら何も挿入しない。
  画像は取得しない。
- `details` は開閉状態にかかわらず本文を表示し、`summary` を太字にする。
  `figure` は前後で改行し、`figcaption` を文書中の位置に太字で置く。
- `dl` の `dt` は太字、`dd` は入れ子ごとに1文字分字下げする。狭い幅でも本文用に
  最低1文字分を残す。次の `dt`・`dd` または `</dl>` で直前の項目を閉じる。
- 追加した8要素にも既存の要素名による文字色指定が効く。取得・隔離の条件は段6dと同じ。

固定試験は `python3 -B -m unittest -v test_stage6e`。64 KiB の項目列と深い入れ子も
通常の隔離プロセスの配置上限（2秒）で確認する。

### 実ページの確認（2026-12-19 JST、Codex Cloud）

`fetch.fetch` で https://www.kernel.org/ と https://deb.debian.org/ に直接接続を試みた。
どちらも「HTTPS取得に失敗しました」となり、実ページでの表示は未確認。

## 段6f　区切り・区分要素・連絡先・行内意味要素

- `hr` は独立した行に「─」を1文字置く。終了タグは不要。
- `header`・`footer`・`main`・`nav`・`article`・`section`・`aside`・`address` の前後で
  行を分ける。空の区分は行を消費しない。
- `q` は「」で囲み、`mark` と `kbd` は太字にする。`small`・`sub`・`sup`・`time`・
  `abbr`・`cite`・`samp`・`var`・`ins`・`del`・`s`・`u` は通常の行内文字として読む。
- 全24要素に既存の要素名による文字色指定が効く。取得・隔離の条件と上限は段6eと同じ。

固定試験は `python3 -B -m unittest -v test_stage6f`。64 KiB の連続した区切り、
深い入れ子と終了タグを省略した引用も通常の配置上限（2秒）で確認する。

### 実ページの確認（段6f、Codex Cloud）

`fetch.fetch` で https://www.kernel.org/ と https://deb.debian.org/ に直接接続を試みた。
ともに「HTTPS取得に失敗しました」となり、実ページでの表示は未確認。

## 段6g　日本語の文字コード

- HTTPS では最終応答の `Content-Type` の `charset` を優先する。指定がなければ、
  ローカル文書と同じく、文書中で最初の文字コード宣言を使う。
  `<meta charset="Shift_JIS">` と
  `<meta http-equiv="Content-Type" content="text/html; charset=EUC-JP">` に対応する。
- 大文字・小文字を区別せず、UTF-8（UTF8）、Shift_JIS（Shift-JIS、SJIS、CP932、
  Windows-31J、MS932）、EUC-JP（EUC_JP）、ISO-2022-JP（ISO2022JP）を受け付ける。
  Shift_JIS 系は一律に CP932 として読み、丸数字などの拡張文字も扱う。
- 宣言なしは従来どおり UTF-8 として読む。ISO-2022-JP の漢字指定
  （ESC $ B、ESC $ @）が宣言なしで現れた場合は拒否する。自動推定はしない。
  未対応の宣言や指定の文字コードで復号できない入力は理由を表示し、文書全体を開かない。
  宣言と実体が違っても復号可能な場合は宣言に従うため、文字化けすることがある。
- 取得全体10秒、転送5回のまま、gzip 圧縮時・展開後の変換前・UTF-8 変換後の
  本文をそれぞれ最大64 KiBとする。ローカルでも変換前後に同じ上限を適用する。
  隔離内で全文を復号し、HTTPS では復号した文書を混在コンテンツ検査に通す。
  UTF-8 以外の文書は閲覧専用で、JS・Wasm・WebMCP の操作を有効にしない。
  接続先の制限、サブリソースと Cookie を使わない方針は変わらない。

固定試験は `python3 -B -m unittest -v test_stage6g test_fetch test_kagami`。

### 実ページの確認（段6g、Codex Cloud）

`fetch.fetch` で https://www.kernel.org/ と https://deb.debian.org/ に直接接続を試みた。
いずれも「HTTPS取得に失敗しました」となり、実ページの表示は未確認。
日本語の各文字コードは固定の HTTP 応答とローカル文書で確認した。

## 段6h　ページ内フラグメント移動

ローカル文書と HTTPS 文書で `#id` リンクをクリックすると、本文を読み直さず、
対象の開始タグ以降で最初に配置される文字の行までスクロールする。
末尾付近ではスクロールできる範囲まで移動する。別文書へのリンクに付いた
フラグメントも文書を開いた後に適用する。HTTPS では転送後の最終 URL を基準に
解決し、フラグメントを除いた URL が現在と同じなら再取得しない。
フラグメントは閲覧器で扱い、サーバーに送らない。

- フラグメントのパーセント符号を UTF-8 で一度だけ復号し、大小文字を区別して
  `id` と完全一致で照合する。`+` はそのまま扱う。
- 重複時は文書順で最初の `id` を使う。対象の行がない場合と UTF-8 として
  復号できない場合は移動せず、履歴も増やさない。`#` だけなら先頭へ移動する。
- 有効なページ内移動ごとに直前の位置を1件記録する。「戻る」は本文を再取得せず、
  保存した縦スクロールの割合を復元する。HTTPS の文書間移動と合わせて直近32件まで保持する。
  ローカル文書の履歴はその文書内に限り、別文書を開くと破棄する。

固定試験は `python3 -B -m unittest test_stage6h test_links test_tables test_viewer`。

### 実ページの確認（段6h、Codex Cloud）

`fetch.fetch` で https://www.kernel.org/ と https://deb.debian.org/ に直接接続を試みた。
いずれも「HTTPS取得に失敗しました」となり、実ページでの移動は未確認。

## 段6i　ページ内検索

「検索」または Ctrl+F で検索欄を開き、文字列を入力する。「次」または Enter で
先頭の一致へ、「前」または Shift+Enter で最後の一致へ移動する。続けて押すと
前後を循環する。現在の一致だけを黄色の背景で示し、検索欄の横に「3件中2件目」
のように表示する。検索語を編集すると強調と件数を消す。空欄や一致なしで検索すると
「0件」と表示し、文書を開いたまま位置を変えない。

- ローカル・HTTPS とも、配置済みの各表示行を配置順に、左から重複なしで検索する。
  大文字と小文字、全角と半角を区別し、空白も表示どおりに照合する。元の改行が
  空白にまとまった場合はその空白で一致する。表示上の改行・折り返し・表のセル境界は
  またがない。正規表現は使わず、検索語に独自の長さ制限は設けない。
- 表示されたリンク文字列と画像の代替テキストを含む。表示行にない本文は対象外。
  Kagami が閉じた details の本文も表示するため、その本文は含む。
- 「終了」または検索欄で Esc を押すと検索語と強調を消し、移動先に留まる。
  検索は URL・フラグメント・履歴を変えない。フラグメント移動時には検索を終了し、
  「戻る」で移動直前の位置に戻れる。文書の切替や幅・倍率の変更による再配置でも
  検索を終了する。文書の再取得や検索語の送信は行わない。

固定試験は `python3 -B -m unittest test_stage6i test_stage6h test_viewer`。

### 実ページの確認（段6i、Codex Cloud）

`fetch.fetch` で https://www.kernel.org/ と https://deb.debian.org/ に直接接続を試みた。
どちらも「HTTPS取得に失敗しました」となり、実ページでの検索は未確認。

## 段6j　見出し・リンク一覧からの移動

ローカル文書でも HTTPS 文書でも、F6 で見出し一覧、F7 でリンク一覧を開く。
上下キーで選んで Enter、ダブルクリック、または「移動」で、項目の最初の文字がある行へ
縦スクロールする。末尾付近ではスクロールできる範囲まで移動する。
外部 URL やフラグメントも本文中のリンクの位置へ移動するだけで、宛先を開く操作は
従来どおり本文のリンクをクリックする。移動するとページ内検索は終了する。
URL・フラグメント・履歴は変えず、「戻る」の行き先も変えない。

- 配置順に、見出しは階層を示す h1〜h6 と本文、リンクは表示文字列と「→」の後に
  href の値（相対 URL や #fragment はそのまま）を表示する。空白類は一覧では一つにまとめる。
  折り返しや色の変化で項目を分けず、同名の見出しや同じ宛先の別リンクは個別に残す。
- Kagami が実際に文字を配置した見出しブロックと、空でない href を持つ a のリンク文字が対象。
  表示した画像の代替テキストも含む。非表示や折りたたみで配置されない文字は含めず、
  Kagami が展開して表示する内容は含む。独自に CSS や開閉状態を判定しない。
- 件数上限や切り捨ては設けず、縦横にスクロールできる。該当項目がなければ
  「見出しはありません」「リンクはありません」と表示し、文書を開いたままにする。
  Esc または「閉じる」では位置も検索状態も変えない。背後で再配置された場合は
  古い位置へ移動せず一覧を閉じる。
- 表示中の配置結果を使い、再取得も一覧内容の送信もしない。取得・隔離の条件は従来どおり。

固定試験は `python3 -B -m unittest test_stage6j test_stage6i test_stage6h test_viewer`。

### 実ページの確認（段6j、Codex Cloud）

`fetch.fetch` で https://www.kernel.org/ と https://deb.debian.org/ に直接接続を試みた。
どちらも「HTTPS取得に失敗しました」となり、実ページでの一覧表示と移動は未確認。

## 段6k　ふりがな・計測値・進捗などの表示

ローカル文書と HTTPS 文書で同じ表示規則を使う。

- ruby は本文に続けて rt を全角括弧で囲む（例「鏡（かがみ）」）。rp の代替括弧は表示しない。
  wbr は改行機会で、空白も強制改行も入れない。従来どおり全セルの境界で折り返せる。
- bdi・bdo・data は行内の本文を記述順に表示する。dir や data の value は欠落・不正時も含めて無視する。
- meter は `[値 (最小〜最大)]`、progress は `[値/最大]` を行内に置き、子の本文もその後に残す。
  前後の空白を除いた有限の十進数（指数表記可）を使い、空・不正・非有限の値は欠落扱いにする。
  meter の min・max・value の既定値は順に 0・1・0。max が min 未満なら min に揃える。
  progress の最小は常に 0、max が欠落または 0 以下なら 1、value が欠落なら `?` とする。
  どちらも数値は範囲内に収め、その他の属性（low・high・optimum など）は使わない。
- dialog は open の有無や値にかかわらず本文を独立した区分に表示する。開閉操作はない。
  menu は ul と同じ箇条書き、search と hgroup はそれぞれ独立した区分とする。
  caption は段6dと同じく、表内での記述順によらず表の行より上に置く。
- 表示文字には既存の要素名による文字色指定と継承が効く。段6iの検索は括弧や数値を含む
  配置済みの文字が対象。段6jの一覧には h1〜h6 と空でない href を持つ a の表示文字を使う。
  hgroup 自体は見出しに数えず、rp と wbr は検索にも一覧にも文字を加えない。

固定試験は `python3 -B -m unittest test_stage6k`。深い入れ子と連続要素は本文 64 KiB、
配置 2 秒のまま確認する。取得全体 10 秒、転送 5 回、接続先の制限と隔離の条件も従来どおり。

### 実ページの確認（段6k、Codex Cloud）

`fetch.fetch` で https://www.kernel.org/ と https://deb.debian.org/ に直接接続を試みた。
どちらも「HTTPS取得に失敗しました」となり、実ページでの表示は未確認。

## 段6l　フォーム部品の読み取り表示

ローカル文書と HTTPS 文書で、欄の種類や初期状態を角括弧内に表示する。
入力・選択変更・送信はできない。action や formaction へのリンクは作らず、画像も取得しない。

- form・fieldset・legend は独立した区分にし、本文を記述順に置く。
  label は本文を表示し、入れ子の部品はその位置に置く。離れた部品とは
  ラベルの `[for=user]` と欄の `id=user` を照合して読める。参照先がなくても表示し、本文の複製はしない。
- input は `[text id=user name=u placeholder=例 value=鏡]` のように表示する。
  欄の id・name・list・placeholder は空でないものだけをこの順に添える。
  重複属性は表示に先頭の値を使う。type は前後の空白と大文字小文字を区別せず、欠落・未知なら text とする。
  text・search・email・url・tel・number・date・datetime-local・month・week・time・range・color は
  空でない value を検証や補正なしに表示する。checkbox・radio は同じく value を添え、
  checked 属性があれば「選択中」、なければ「未選択」とする。
- hidden は欄ごと省略する。password は値の有無や長さによらず「非表示」とし、file も value を出さない。
  submit・button・reset は種類と空でない value、image は種類と alt（空なら「送信」）を表示する。
  button 要素は種類（button・reset・submit、欠落や未知なら submit）に続けて本文を表示する。
- select は全 option の本文と空でない label・value を表示する。optgroup は label、空なら種類名を置く。
  選択項目は `[選択中]`、他は `[ ]`。multiple があれば selected 属性のある全項目、
  なければ最後の selected を選択扱いとする。単一選択で指定がなければ size にかかわらず
  自身にも所属グループにも disabled がない最初の項目を使い、該当なしなら印を付けない。
  datalist は id を欄の list と照合でき、select 外の option は `[候補]` とする。
- textarea は文字参照を戻し、空白と改行を保って初期本文を表示する。output は本文をそのまま使う。
  要素名による文字色と継承、セル配置・折り返しは従来どおり。段6iの検索は印を含む表示文字が対象。
  段6jの一覧には見出し・リンク内に表示された文字としてのみ含まれる。

固定試験は `python3 -B -m unittest test_stage6l`。取得全体 10 秒、転送 5 回、本文 64 KiB、
配置 2 秒、接続先の制限・隔離は変更していない。

### 実ページの確認（段6l、Codex Cloud）

`fetch.fetch` で https://httpbin.org/forms/post への直接接続を試みたが、
「HTTPS取得に失敗しました」となり、実ページでの表示は未確認。固定試験では模擬 HTTPS 応答を使用した。

## 段6m　メディア・埋め込み要素の読み取り表示

ローカル文書と HTTPS 文書で、次の要素を本文中に `[video aria-label=海]` のように表示する。
どの要素も alt、aria-label、title の順に、track はさらに label を表示する。
同名属性は先頭を使い、前後の空白を除く。欠落・値なし・空ならその属性を省き、
説明が一つもなければ `[video]` のように種類だけを残す。

- audio・video は子の source・track と代替本文、canvas・object は代替内容を文書順に続ける。
  embed・source・track は印だけを置き、後続の文字色に影響しない。
- picture は source に続く img の alt を従来どおり読める。map は子の area ごとに印を置く。
  area の href からリンクは作らない。
- iframe は印だけで、srcdoc や内部の本文は表示しない。svg は印に続けて
  `[title]`・`[desc]` とその説明文だけを読み、図形の描画や内部のリンク・スタイルの適用はしない。

src・srcset・poster・data・href 等の参照先は、不正な値も含めて印に出さない。
HTTPS の混在コンテンツ検査は従来どおり行う。サブリソースの取得、再生、埋め込みの実行はしない。
要素名による文字色と継承、セル配置・折り返しは従来どおり。段6i の検索は印を含む表示文字が対象。
段6j の一覧では印自体は項目を作らず、見出しやリンクの中にあればその表示文字に含める。

固定試験は `python3 -B -m unittest test_stage6m`。取得全体 10 秒、転送 5 回、本文 64 KiB、
配置 2 秒の上限と信頼境界は変更していない。

### 実ページの確認（段6m、Codex Cloud）

`fetch.fetch` で https://www.w3.org/AudioVideo/ への直接接続を試みたが、
「HTTPS取得に失敗しました」となり、実ページでの表示は未確認。固定試験では模擬 HTTPS 応答を使用した。

## 段6n　表の rowspan

ローカル文書・HTTPS 文書とも、`th`・`td` の本文は開始行に一度だけ置き、
折り返した分も開始行の高さに含める。後続行では占有列を空け、各セルを左から順に、
`colspan` 分の空きが連続する最初の位置に置く。両属性があるセルはその列幅全体を
指定行数だけ占める。先頭列以外に置くセルの左に表の色で「│」を描き、空けた部分には
文字を補わない。列が幅に収まらない表は従来どおり本文を縦に並べる。

- `rowspan` は `colspan` と同じく、先頭の空白と任意の「+」に続く十進数字を読む。
  省略・0・数字を読めない値は1、上限は開始行を含め1000行。行は追加しない。
- 表示順は thead、本体、tfoot。占有は各 thead・tbody・tfoot の末尾で打ち切り、
  隣り合う別の tbody にも持ち越さない。表直下の連続する行も一組とし、表末や文書末で終了する。
- セル本文には従来の要素名による文字色指定と継承が効く。段6i の検索は表示文字が対象で、
  セル境界をまたがない。段6j の見出し・リンク一覧にもセル内の見出しやリンクを一度だけ載せる。
  占有による空きは検索にも一覧にも項目を加えない。

### 実ページの確認（段6n、Codex Cloud）

`fetch.fetch` で https://www.w3.org/WAI/tutorials/tables/irregular/ への直接接続を試みたが、
「HTTPS取得に失敗しました」となり、実ページでの表示は未確認。固定試験では模擬 HTTPS 応答を使用した。
