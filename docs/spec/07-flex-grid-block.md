# flex・grid補完とブロック表示

> この文書は、以前README.mdにあった段ごとの対応範囲と未対応事項の記録を、内容を変えずに移したものです。入口は[README.md](../../README.md)、段番号からの索引は[docs/spec/README.md](README.md)を参照してください。関係する節だけを検索して読んでください。

## 段6bm　flex 残り補完（`inline-flex`・`align-content`・`wrap-reverse`・`margin: auto` の余り吸収）

段6bh の `display: flex` に、実ページで頻出する行内配置・複数行の位置揃え・折り返しの反転・余りの吸収を限定範囲で補完する。

- `display: inline-flex`（`inline flex` の二語指定を含む）:
  - 段6bk の `inline-grid` と同じ仕組みで、行内に収縮して置く。幅指定があればその幅、なければ直接の子の幅
    （`flex-basis`・`width`・内容幅）の合計と `gap`（列方向は最大の子の幅）で、利用できる幅を上限にする。
    前後の文字と同じ行に並び、行の高さは `inline-flex` の高さまで広がり、後続の要素はその下に続く。
    `flex-wrap` が `wrap` / `wrap-reverse` のときの最小幅は最大の子の幅で、収まらなければ次の行へ折り返す。
  - 浮動・`position: absolute` / `fixed`・flex / grid コンテナの子では行内にせず、従来の flex コンテナ（ブロック）と同じ扱い。
  - 中の配置（方向・折り返し・`gap`・`justify-content`・`align-*`・`order`・`flex-*`・`margin: auto`）は `display: flex` と同じ。
    直接の子がアイテムになる条件も `display: flex` と同じ（ブロック要素）。段6bh と同じく、`span` などの行内要素の子は
    1 つの匿名アイテムにまとめる。
- `align-content`（折り返すコンテナ。`flex-wrap: wrap` / `wrap-reverse` のとき）:
  - 対応する値: `normal`・`stretch`（行の高さを余りで均等に広げ、`align-items: stretch` のアイテムの背景・罫線もその高さまで伸ばす）、
    `flex-start`・`start`、`flex-end`・`end`、`center`、`space-between`・`space-around`・`space-evenly`。
    `left`・`right`・不正値は宣言だけを無視する。
  - 配るのはコンテナの `height` が確定していて、行の高さの合計より大きいとき（余りが正のとき）だけ。余りがない・負のとき、
    高さが確定しないとき、`nowrap`（1 行）のときは動かさない。行が 1 本でも折り返すコンテナは `align-content` に従う
    （`center` は 1 本でも中央）。`space-between` は行が 1 本なら `flex-start`。
  - 配置後のコンテナの高さは確定した `height` で、後続の要素はその下に続く。`align-content` は継承しない。
- `flex-wrap: wrap-reverse`:
  - 行の積み順を反転する（最初の行が一番下、最後の行が一番上）。行の中の主軸の並びは `wrap` と同じ。
  - 交差軸の始端と終端が入れ替わるので、`align-items` / `align-self` / `align-content` の `flex-start`・`flex-end` は上下が逆になる
    （`center`・`stretch`・`space-*` は変わらない）。`row-reverse` との組み合わせも可。
  - 列方向では折り返さず 1 列に積むが、交差軸（横）の始端と終端が入れ替わる（`align-items: flex-start` は右寄せ）。
- アイテムの `margin: auto`（`margin`・`margin-top/right/bottom/left` の `auto` を flex アイテムの辺でだけ余りの吸収に使う）:
  - 主軸（行方向は左右、列方向は上下。`row-reverse` / `column-reverse` では物理の左右・上下のまま、始端・終端が入れ替わる）:
    `flex-grow` などで配った後の余りを、その行の `auto` の辺で等分して吸収する。吸収が起きる行では `justify-content` は無視する
    （`auto` の辺がない行は従来どおり `justify-content`）。余りがない・負のときは動かさない。列方向は `height` が確定しているときだけ。
  - 交差軸（行方向は上下、列方向は左右）: 行（列方向は全体）の余りを吸収し、`align-items` / `align-self`・`stretch` より優先する。
    両側が `auto` なら中央、片側なら反対側へ寄せる。
  - flex アイテム以外（ブロック・grid アイテム・表など）では `auto` は 0 のまま（従来どおり。ブロックの左右中央寄せは未対応）。
    `margin: auto` を含む宣言は `@supports` で真。`auto` と長さ以外の語を含む宣言や 5 語以上は従来どおり宣言ごと無視する。
    後続の宣言（`margin-left: 5px` や `margin: 0`）は `auto` を取り消す。`var()` 経由の `auto` も同じ。
- 未対応: `align-content` の `baseline`・`safe` / `unsafe`、列方向の折り返し（`flex-wrap: wrap` の列）、ブロックの `margin: auto` による中央寄せ（段6bo で対応）、`@layer`・`subgrid`（宣言を無視し、`@supports` も偽）。
- `@supports`・`@container style()`・カスケード: `display: inline-flex`・`align-content` の各値・`flex-wrap: wrap-reverse`・`margin` の
  `auto` は `@supports` で真、`@container style()` で比較できる。未対応・不正値は偽。詳細度・出現順序・`!important`・`var()`・`@media` は
  他のプロパティと同じ。不正な値は宣言だけを無視し、後続の規則・要素を壊さない。
- 上限: `MAX_FLEX_ITEMS = 64`・`MAX_GRID_ITEMS = 64`・`MAX_GRID_TRACKS = 32`・`MAX_STICKY = 64`・全体10秒・転送5回・本文64 KiB・配置2秒・メモリ128 MiB は
  変えていない。信頼境界（HTTPS のみ、プライベート／ループバック／リンクローカル拒否、HTTP 転送拒否、サブリソース・Cookie なし、JS 既定無効、隔離、
  WebMCP 読み取り専用）は変えていない。段6bh〜6bl の配置、float・`position`・grid・表・リスト・行内要素・リンク・非表示、検索・コピー・
  見出し・リンク一覧、拡大率100%・200%は変えていない。

### 実ページの確認（段6bm）

この実装環境（クラウド実装セッション）は外部へ直接接続できないため、`fetch.fetch` による実ページの取得は行っていない。固定の試験ページ
（`test_stage6bm.py` 30件）で、`inline-flex` の行内配置・行の高さ・後続要素・収縮幅・折り返し・二語指定・flex アイテムとしての扱い・リンク・拡大率追従、
`align-content` の各値（`normal`/`stretch`/`start`/`end`/`center`/`space-*`）・適用条件（折り返し・高さ確定・余りの正負）・コンテナの高さ・
不正値・背景の伸長、`wrap-reverse` の積み順・`align-items`/`align-content` の始端終端の入れ替え・`row-reverse`・列方向、`margin: auto` の主軸・
交差軸・`justify-content`/`flex-grow` との関係・`row-reverse`・列方向・カスケード・`var()`・不正値・flex アイテム以外、段6bh の既存 flex との共存、
`@supports` / `@container style()` の真偽一致、非表示・リンク・検索・コピーの一致、拡大率100%・200%、既存上限の維持を確認した。
従来 `inline-flex`・`wrap-reverse`・`margin: auto` を未対応代表値として検証していた `test_stage6ae.py`・`6at.py`・`6ax.py`・`6be.py`・
`6bh.py`・`6bi.py`・`6bj.py`・`6bk.py` の期待は、未対応の値（`inline-block`・`display: table`・`wrap-bogus`・`margin: 1px bogus`）へ差し替えた。
全量試験は CI に任せる。

## 段6bn　grid 残り補完4（`subgrid`・`grid-template` 短縮形・`repeat(auto-fill|auto-fit)` の中の行名と内在寸法）

段6bl で未対応としていた grid の残りのうち、実ページで使われやすい 3 つを限定範囲で補完する。

- `subgrid`（`grid-template-columns: subgrid` / `grid-template-rows: subgrid`）:
  - 書き方: `subgrid` に続けて、線の名前 `[名前 ...]` だけを並べられる（`subgrid [a b] [c]`。i 番目が部分格子の i 本目の線に足す名前。
    線は 33 本まで、1 本の線の名前は 16 個まで）。トラックの大きさ・`repeat()`・閉じない括弧・予約語の名前は不正で、宣言だけを無視する。
  - 列: 親 grid が配置の直前に、部分格子が跨ぐ列の幅（`justify-content`・`auto-fit` の畳み・`fr` の配分を済ませた寸法）と親の列の間隔
    （`column-gap`）を渡し、部分格子はそれをそのまま列にする。親と列の位置・幅がそろい、拡大率100%・200%に追従する。
    部分格子自身の `column-gap` は使わず、親の間隔を使う。
  - 行名: 親の対応する線の名前（`grid-template-areas` の領域が作る暗黙の `<名>-start`・`<名>-end` を含む）に、`subgrid` の後ろに書いた名前を
    足す。配置側（`grid-column`・`grid-row`・`grid-area` の名前・序数・`span <名前>`）は通常の grid と同じに使える。
  - 行（`grid-template-rows: subgrid`）: 親の跨ぐ行の本数と行名を引き継ぐ。**行の高さは親の行と共有しない**（高さは部分格子の中身で決まる。
    親の行をそろえる用途は未対応）。
  - 親が grid でない（通常の流れ・flex・`display:grid` のアイテムではない、`inline-grid` の直接の中身でない）ときは、`none` と同じ（宣言を無視した
    のと同じ表示）。アイテムが指定のスパンを持たなければ 1 トラックを跨ぐ。
  - 跨ぐ本数を超える数のアイテムは、通常の grid と同じく暗黙のトラック（`grid-auto-columns`/`rows`、既定は `auto`）へ置く。
  - 部分格子の `padding`・`border` は、トラックを内側へずらす（親のトラックの位置から padding ぶんずれる近似）。入れ子の `subgrid`
    （部分格子の中のアイテムがさらに `subgrid`）は対応する。
  - 数え方: 部分格子のトラックは親の跨ぐトラック（親の `MAX_GRID_TRACKS = 32` の内）で、新しいトラックを増やさない。アイテムの上限
    `MAX_GRID_ITEMS = 64` は、通常の入れ子 grid と同じくコンテナごとに数える（部分格子の中のアイテムも 64 まで。超えた分は縦に積む）。
- `grid-template` 短縮形:
  - `none`（列・行・領域をすべて解除）。
  - `<行の一覧> / <列の一覧>`: どちらも `grid-template-rows` / `grid-template-columns` の値（行名・`repeat()`・`calc()`・内在寸法・
    `none` 可。`subgrid` は不可）。`/` は必須。
  - 領域名つき: `[名前]? "領域の行" <高さ>? [名前]? ... [ / <列の一覧> ]`。文字列は `grid-template-areas` と同じ規則（列数一致・矩形）で検査し、
    行の高さは文字列の直後に 1 つだけ置ける（省略は `auto`）。名前は文字列の前後に置ける。列を省くと `none`。行は 32 本まで。
  - 3 つの個別指定（`grid-template-columns`・`-rows`・`-areas`）をまとめて置き換える。宣言の順序・詳細度・`!important`・`@media` は個別指定と同じ。
    不正な値は宣言だけを無視する。
  - 未対応（宣言を無視し、`@supports` も偽）: `auto-flow` を含む `grid` 本体の書き方、`/` のない行だけの指定（領域なし）、`/` が 2 つ以上。
- `repeat(auto-fill|auto-fit, ...)` の中の行名と内在寸法:
  - 1 回ぶんの中に `[名前]` を置ける。展開後は、繰り返しの継ぎ目の線は前後の名前を合わせた線になり（`[a] 100px [b]` を 3 回なら
    `a`、`b a`、`b a`、`b`）、繰り返しの前後に書いた名前もその線にまとまる。`auto-fit` で畳まれた列も、行名の位置は変わらない。
  - 内在寸法は、回数を決められる形だけ使える: 片側が固定の `minmax()`（`minmax(min-content, 100px)`・`minmax(10px, max-content)`）。
    回数は固定の側で決める。`min-content`・`max-content`・`fit-content()` だけのトラック、両側が内在寸法の `minmax()`、`fr`・`auto` だけの
    トラックは CSS でも自動繰り返しに使えないので、宣言を無視する。自動繰り返しは 1 宣言に 1 つ。
  - 1 回ぶんと他のトラックの合計が `MAX_GRID_TRACKS = 32` を超える宣言、自動繰り返しの外に固定でないトラックがある宣言は、従来どおり無視する。
- 任意範囲の `fit-content()` を `minmax()` の引数にすること、`subgrid` の行の高さの共有、`grid` 本体の短縮形は本段でも未対応。
- `@supports`・`@container style()`・カスケード:
  - 上記の `subgrid`・`grid-template`・自動繰り返しの行名と内在寸法は `@supports` で真、`@container style()` で比較できる。不正値・未対応は偽。
  - 宣言の扱い（詳細度・出現順序・`!important`・`@media`・継承しない）は段6bi〜6bl と同じ。
  - 段6bi〜6bm の配置（固定・`%`・`fr`・`auto`・`minmax()`・`auto-fill`/`auto-fit`・領域・自動/明示配置・`span`・`order`・`justify`/`align`・
    `inline-grid`・`grid-auto-flow`・個別指定・負行番号・行名・`calc()`・内在寸法・flex・`inline-flex`）、float・`position`・表・リスト・行内要素・
    リンク・非表示、検索・コピー・見出し・リンク一覧、拡大率100%・200%は変えていない。上限（全体10秒・転送5回・本文64 KiB・配置2秒・
    メモリ128 MiB・`MAX_GRID_TRACKS`・`MAX_GRID_ITEMS`・`MAX_FLEX_ITEMS`・`MAX_STICKY`）と信頼境界（HTTPS のみ、プライベート／ループバック／
    リンクローカル拒否、HTTP 転送拒否、サブリソース・Cookie なし、JS 既定無効、隔離、WebMCP 読み取り専用）は変えていない。

### 実ページの確認（段6bn）

この実装環境（クラウド実装セッション）は外部へ直接接続できないため、`fetch.fetch` による実ページの取得は行っていない。固定の試験ページ
（`test_stage6bn.py` 32件）で、`subgrid` の構文（名前・不正値・上限）、列の位置・幅・間隔の引き継ぎ、親の他のアイテムとの整列、拡大率200%、
行名の引き継ぎと追加（領域の暗黙の線を含む）、跨ぐ本数を超えるアイテム、行の `subgrid`、親が grid でないときの `none` 相当、入れ子の
`subgrid`、`padding` による位置、アイテム上限と時間、検索・コピー・非表示の一致、`grid-template` 短縮形の構文・不正値・配置・拡大率・
個別指定とのカスケード・`@supports`・`@container style()`、自動繰り返しの行名（展開と継ぎ目の合成・配置・`auto-fit` の畳み・32 本の上限）と
`minmax()` の内在寸法を確認した。従来の未対応代表値だった `subgrid`・自動繰り返しの中の行名・内在寸法の期待は、
`test_stage6bi.py`・`test_stage6bj.py`・`test_stage6bk.py`・`test_stage6bl.py` で別の未対応値（`masonry`・閉じない `[a`・内在寸法だけの自動繰り返し）へ
差し替えた。全量試験は CI に任せる。

## 段6bo　ブロック残り補完（`display: inline-block`・ブロックの `margin: auto` 左右中央寄せ）

実ページで頻出するボタン・バッジ・ナビゲーションの行内ブロックと、幅指定コンテナの中央寄せを限定範囲で補完する。

- `display: inline-block`:
  - 書き方: `inline-block`、二語指定は CSS の仕様どおり `inline flow-root`（Issue の `inline block` は CSS では不正な値なので、
    他の不正な `display` と同じく宣言だけを無視する）。`@supports (display: inline-block)` は真、`inline block`・`flow-root` 単独・
    `inline-table` は偽。
  - 行内配置: 段6bk の `inline-grid`・段6bm の `inline-flex` と同じ仕組み（行内の 1 つの箱）で、前後の文字・行内要素と同じ行に並ぶ。
    箱の幅に収まらない行では箱ごと次の行へ折り返す。行の高さは箱の高さ（`height` 指定があればそれ）で決まり、後続の要素・親の高さを押し下げる。
    親の `text-align`（`center`・`right`）に追従する。
  - 収縮幅（shrink-to-fit）: `width` がなければ中身の自然な幅（内側の文字を折り返さない幅）に `padding`・`border` を足した幅になり、
    利用できる幅を上限にする（収まらないときは利用できる幅まで縮み、中身は折り返す）。`width`（`%` を含む）・`min-width`・`max-width`・
    `height`・`min-height`・`max-height` は指定どおり。`margin`・`padding`・`border`・背景は箱の外寸に反映する。`margin` の `auto` は 0。
  - 中身は通常の流れ（ブロックの並び）で、中のブロック・行内要素・リンク・リスト・表・flex / grid・浮動・絶対配置は箱の中の独立した領域に置く。
    中身が空でも `width` / `height` / 枠 / 背景があれば、その大きさの箱として場所を取る。入れ子の `inline-block` も使える。
  - ブロック化: flex・grid コンテナの直接の子、`float`・`position: absolute` / `fixed` を指定した要素は、CSS と同じくブロックとして扱い、
    行内の箱にしない（これまでと同じ表示）。`visibility: hidden` の箱は `inline-grid` と同じく箱を作らず、`display: none` は表示対象にしない。
    表の部品（`table`・`td` など）と `html`・`body` の `display` は無視する。
  - 検索・コピー・見出し一覧・リンク一覧は、箱の中の文字を含めて表示と一致する。リンク（`a`）に `inline-block` を付けても 1 つのリンクのまま。
- ブロックの `margin: auto`（左右の中央寄せ）:
  - 通常の流れのブロック（`div`・`p`・`ul`・`li`・`section` など。`body` を含む）の `margin-left` / `margin-right`（`margin` 短縮形を含む）の
    `auto` が、親の幅と箱の外寸の幅の差（余り）を吸収する。両側 `auto` は半分ずつ（中央寄せ。奇数なら右が 1px 多い）、左だけ `auto` なら右寄せ、
    右だけ `auto` なら左のまま（`auto` を 0 と扱うのと同じ）。
  - `width` が確定している（`px`・`%`・`em` など）ときのほか、`width: auto` でも `max-width` で幅が決まって余りが出るときは余りを吸収する。
    `width: auto` で全幅に広がるときは余りがなく、これまでと同じ。余りが負（箱が親より広い）ときは 0 として、これまでと同じに左端から置く。
  - 上下の `margin: auto` は 0 のまま（任意範囲の縦方向の中央寄せは未対応）。
  - 宣言の順序・詳細度・`!important`・`@media` は他の `margin` と同じ（後ろの `margin-left: 10px` は `auto` を取り消す）。不正な値は宣言だけを無視する。
  - 対象外（`auto` は従来どおり 0）: 浮動する要素、`position: absolute` / `fixed`、grid アイテム、表（`table` の `margin: auto` による中央寄せは段6bp で対応）、行内要素。
    flex アイテムの `margin: auto` は段6bm のまま。
- 未対応: `display: flow-root`・`table`・`inline-table` など他の表示形式、`vertical-align`、`inline-block` の baseline 揃え（箱の下端は行の
  最下部に近似）、上下の `margin: auto`、`float` した要素の `margin: auto`。
- 上限・信頼境界: 全体10秒・転送5回・本文64 KiB・配置2秒・メモリ128 MiB・`MAX_GRID_ITEMS`・`MAX_GRID_TRACKS`・`MAX_FLEX_ITEMS`・`MAX_STICKY` は変えていない。
  信頼境界（HTTPS のみ、プライベート／ループバック／リンクローカル拒否、HTTP 転送拒否、サブリソース・Cookie なし、JS 既定無効、隔離、
  WebMCP 読み取り専用）も変えていない。段6bh〜6bn の配置、float・`position`・表・リスト・行内要素・リンク・非表示、拡大率100%・200%は変えていない。

### 実ページの確認（段6bo）

この実装環境（クラウド実装セッション）は外部へ直接接続できないため、`fetch.fetch` による実ページの取得は行っていない。固定の試験ページ
（`test_stage6bo.py` 26件）で、`inline-block` の収縮幅・前後の文字との並び・折り返し・`text-align` 追従・`width` / `height`・中のブロック・
`margin` の反映・空の箱・入れ子・flex / float / 絶対配置でのブロック化・拡大率200%・非表示と検索・コピー・リンク・300 個の箱の時間、
`@supports` / `@container style()` の真偽、ブロックの `margin: auto` の両側・片側・`%` 幅・`max-width`・`padding` / `border` つき・余りが負のとき・
カスケードと不正値・`@media`・入れ子・`body`・`li`・拡大率200%・対象外（浮動・絶対配置・grid アイテム・表）・flex アイテム（段6bm）を確認した。
従来 `inline-block` を未対応の代表値として検証していた `test_stage6at.py`・`test_stage6ax.py`・`test_stage6be.py`・`test_stage6bh.py`・
`test_stage6bi.py`・`test_stage6bj.py`・`test_stage6bk.py`・`test_stage6bm.py` の期待は `inline-table` へ、段6bm の「ブロックの `margin: auto` は 0 のまま」の
試験はこの段の対応に合わせて差し替えた。全量試験は CI に任せる。

## 段6bp　表示形式残り補完（`display: flow-root`・`table` / `inline-table`・表の `margin: auto` 左右中央寄せ）

段6bo で未対応だった表示形式を限定範囲で補完する。

- `display: flow-root`（`block flow-root` の二語指定を含む）:
  - ブロック要素（`div`・`section`・`ul` など。表の部品を除く）が浮動要素を内包する。内側の `float: left` / `right` の下端までを箱の高さに含め、
    後続の要素・親ボックスは箱の下から始まる（通常のブロックのように浮動要素の横へ回り込まない）。内側の浮動要素は箱の外へ影響しない
    （箱の外の `clear` は内側の浮動要素を見ない）。入れ子の `flow-root` も使える。`width`・`margin: auto` は通常のブロックと同じ。
  - 親子の `margin` の相殺: このエンジンは通常のブロックでも親子の `margin` を相殺しないため、`flow-root` でも余白は変わらない
    （変わるのは浮動要素を含めた高さだけ）。
  - 適用外（`display` の指定を無視してこれまでと同じ表示）: flex・grid の子、`float`・`position: absolute` / `fixed` の要素、`span` などブロックでない要素、
    表の部品。箱の外の浮動要素との回り込み回避（BFC が外の浮動要素を避けること）は未対応。
- `display: table`（`block table` を含む）:
  - ブロック要素に指定すると、幅が中身に収縮する（shrink-to-fit）ブロックになる。`width` / `min-width` / `max-width` は指定どおり。`margin: auto` で中央寄せ
    できる（段6bo と同じ規則）。中身は通常のブロックの並びで、`table-row`・`table-cell` を持つ本物の表としては扱わない（近似）。
  - 表の部品（`table-row`・`table-cell`・`table-row-group`・`table-caption`・`table-column` など）の `display` は未対応（宣言を無視し、`@supports` も偽）。
    表の見た目が要るときは `<table>` 要素を使う。`table` 要素の `display` は従来どおり無視する（`inline-table` だけ後述）。
  - flex・grid の子、`float`・絶対配置、ブロックでない要素（`span` など）の `display: table` は無視する。
- `display: inline-table`（`inline table` を含む）:
  - 段6bo の `inline-block` と同じ行内の箱で並べる（収縮幅・折り返し・行の高さ・`text-align` 追従・`margin` / `padding` / `border` の反映・拡大率追従）。
    `span` などの要素のほか `<table>` 要素に指定すると、表を行内の箱に包んで前後の文字や別の `inline-table` と同じ行に並べる。
  - flex・grid の子、`float`・絶対配置の `inline-table` はブロックとして置く（`inline-block` と同じ）。`visibility: hidden` は箱を作らない。
- 表（`<table>`）の `margin: auto`:
  - 左右の `margin: auto` で左右中央（または右寄せ）に寄る。`width` がなければ表を中身の幅（収縮幅）に合わせたうえで余りを分ける。`width` があればその幅で寄せる。
    規則（両側は半分ずつ・左だけは右寄せ・右だけは左のまま・余りが負なら 0・上下の `auto` は 0）は段6bo のブロックと同じ。
  - 対象外: flex アイテムの表（段6bm の規則）、`float` を指定した表（これまでどおり `float` は無視されるが、`auto` は 0 のまま）。`margin` の宣言順序・
    詳細度・`!important`・`@media` は他の `margin` と同じ。
- 未対応: `vertical-align`、`inline-block` / `inline-table` の baseline 揃え、上下の `margin: auto` による中央寄せ、表の部品の `display`、箱の外の浮動要素を避ける
  `flow-root`。
- `@supports`・`@container style()`: `flow-root`・`block flow-root`・`table`・`block table`・`inline-table`・`inline table` は真。`table-cell` など表の部品・
  `flow`・`inline block` は偽（不正な値は宣言だけを無視する）。
- 上限・信頼境界: 全体10秒・転送5回・本文64 KiB・配置2秒・メモリ128 MiB・`MAX_GRID_ITEMS`・`MAX_GRID_TRACKS`・`MAX_FLEX_ITEMS`・`MAX_STICKY` は変えていない。
  信頼境界（HTTPS のみ、プライベート／ループバック／リンクローカル拒否、HTTP 転送拒否、サブリソース・Cookie なし、JS 既定無効、隔離、WebMCP 読み取り専用）も変えていない。
  段6bh〜6bo の配置、float・`position`・表・リスト・行内要素・リンク・非表示、拡大率100%・200%は変えていない。

### 実ページの確認（段6bp）

この実装環境（クラウド実装セッション）は外部へ直接接続できないため、`fetch.fetch` による実ページの取得は行っていない。固定の試験ページ
（`test_stage6bp.py` 26件）で、`flow-root` の浮動要素の内包（左・右・入れ子・`clear`）・margin・適用外（flex の子・`display: none`・`span`）・検索・コピー・非表示、
`display: table` の収縮幅と中央寄せ・表の部品の未対応・拡大率、`inline-table`（`span`・`<table>` 要素・`text-align`・拡大率・リンク・非表示・200 個の時間）、
表の `margin: auto`（収縮幅・`width` 指定・片側・負の余り・カスケードと不正値・`@media`・flex アイテム・`float`・リンク）、`@supports` / `@container style()` の真偽、
従来の表・ブロック・`inline-block` が変わらないことを確認した。従来 `inline-table`・`table` を未対応の代表値として検証していた
`test_stage6at.py`・`test_stage6ax.py`・`test_stage6be.py`・`test_stage6bh.py`・`test_stage6bi.py`・`test_stage6bj.py`・`test_stage6bk.py`・`test_stage6bm.py` の期待は
`table-cell`・`table-row` へ、段6bo の「表の `margin: auto` は 0 のまま」の試験はこの段の対応に合わせて差し替えた。全量試験は CI に任せる。

## 段6bq　CSS `@layer`（カスケードレイヤー）の限定対応

これまで読み飛ばしていた `@layer` を、実ページで頻出する範囲に限って解釈します。レイヤーを使わないページの表示は変わりません。

- 対応する書き方:
  - ブロック `@layer 名前 { ... }`、順序宣言 `@layer a, b;`、匿名レイヤー `@layer { ... }`。
  - 入れ子は 2 通りとも対応します。`@layer a { @layer b { ... } }` と、ドット区切りの `@layer a.b { ... }` / `@layer a.b, a.c;`（レイヤー内の宣言は親からの相対）。
  - レイヤー内の `@media` / `@supports` / `@container`（寸法・`style()`）、`@media` / `@supports` / `@container` の中の `@layer`、CSS 変数 `var()` を組み合わせられます。
- 優先順位（通常の宣言）: レイヤー外の規則 > レイヤー内の規則。レイヤー同士は、最初に現れた順（順序宣言を含む）で後のものが優先で、詳細度よりレイヤーの順序が先に決まります。同じレイヤー内は従来どおり詳細度、出現順。親レイヤー自身の宣言は、子レイヤーの宣言より優先です。インライン `style` は従来どおりレイヤーに勝ちます。
- `!important`: レイヤーの順序が反転します。先に宣言したレイヤーが優先で、レイヤー外の `!important` が最下位です（子レイヤーの `!important` は親レイヤー自身より優先）。`!important` は通常の宣言より常に優先、インラインの `!important` は従来どおり最優先です。
- 順序の決まり方: 名前の最初の登場（宣言文または規則）で位置が決まり、同じ名前を再び開いても位置は変わりません。偽の `@media` / `@supports` の中の宣言は順序に影響しません。匿名レイヤーは出現ごとに別のレイヤーです。
- 不正な規則: 名前が不正（数字始まり・空・`a b`・`a,b {`・`.a`・`a.` など）なブロックは、その規則だけを無視します。不正な名前を含む順序宣言は文全体を無視します。閉じない括弧は `@media` と同じ回復をし、後続の規則・要素を壊しません。
- 上限（本段で追加）: レイヤーは全体で 64 個まで（`MAX_LAYERS`）、入れ子は 8 段まで（`MAX_LAYER_DEPTH`）。超える宣言・規則は、途中までの親レイヤーも登録せずに丸ごと無視します（順序宣言 `@layer a, b;` は名前ごとに判定）。レイヤー名は ASCII の識別子のみで、Unicode 名・`--x`・エスケープ表記は不正として無視します。既存の上限（`MAX_GRID_ITEMS`・`MAX_GRID_TRACKS`・`MAX_FLEX_ITEMS`・`MAX_STICKY` など）と、全体 10 秒・転送 5 回・本文 64 KiB・配置 2 秒・メモリ 128 MiB は変えていません。
- 未対応: `@import ... layer(...)`、`<link>` による取り込み、`@supports at-rule(@layer)`（偽）、`layer()` を伴う `@import`、レイヤーのスクリプト操作。`@supports` と `@container style()` の真偽は、上記の対応範囲と一致します（対応した書き方は真、未対応は偽）。
- 信頼境界は変えていません（HTTPS のみ・サブリソースなし・Cookie なし・JS 既定無効・WebMCP 読み取り専用）。

### 実ページの確認（段6bq）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6bq.py` 47 件）で確認しました。レイヤーの順序・`!important` の反転・入れ子と匿名・条件規則との組み合わせ・不正規則の無視・上限・既存配置（flex）・非表示要素が検索とリンクに出ないこと・拡大率 200% を扱います。

