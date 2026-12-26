# aspect-ratioと内在寸法（1）

> この文書は、以前README.mdにあった段ごとの対応範囲と未対応事項の記録を、内容を変えずに移したものです。入口は[README.md](../../README.md)、段番号からの索引は[docs/spec/README.md](README.md)を参照してください。関係する節だけを検索して読んでください。

## 段6ci　表残り補完14（縦並びでの強い列の罫線による表罫線の省略）

段6ch で未対応としていた、縦並びの表での `hidden` でない強い列の罫線による表自身の罫線の省略を限定的に補います（`test_stage6ci.py`）。対象は `border-collapse: collapse` の表だけで、`separate`・未指定の表示は変えない。

### 対応範囲

- 列が収まらず縦並びになる表で、列要素・列グループの罫線が表自身の罫線に勝つ（太い、同じ太さで線種が上、同順位で色だけが違う。通常の表の段6cf と同じ規則）とき、列の罫線が実際に描かれる区間だけ表自身の罫線を描かない。
  - 上: 表の最初のセルがその列の最初のセルで、列の上罫線が勝つとき表の上罫線を省く。下: 表の最後のセルがその列の最後のセルで、列の下罫線が勝つとき表の下罫線を省く。ほかの列のセルは表の端ではないため残す。
  - 左右: 列の左（右）罫線が描かれるセルの高さの範囲だけ、表の左（右）罫線を省く（表の高さの指定による行の高さの配分・拡大率にも追従する）。
- 表自身の罫線を残す場合: 列の罫線が表より弱い・同じ（幅・線種・色）、セル自身にその辺の罫線がある、表の辺が `hidden`、`separate`・未指定、表自身に罫線がない。
- 段6ch の `hidden` による省略、縦並びでない通常の表の省略（段6ce〜6ch）は変えない。

### 現行維持の再確認

- 非 `hidden` の CSS 行・行グループの罫線は描かない。`border-spacing` が有効な `separate` は統合しない。行・行グループ・列どうしの色違いの細かい按分は構造上なし。`rowspan` を跨ぐ行の高さの按分は行わない。いずれも現行維持（新規の要素配置は行わない）。

### `@supports` と `@container style()`

新しく真になる宣言はない（`border-left: 4px solid blue` などは従来から真。不正な値は偽で、その宣言だけを無視し後続の規則を壊さない）。列の罫線が選択結果どおりに効くことを試験で確認した。

### 既存試験の期待値の差し替え

`test_stage6ch.py` の `test_a_strong_non_hidden_column_does_not_remove_the_table_line_when_stacked` を、本段の対応に合わせて期待値を差し替えた（縦並びで強い列の上罫線が表の上罫線を省く）。ほかは変更なし。

### 影響するページ・未対応

- 影響するのは、縦並びの表で表自身の罫線より強い列の罫線を使ったページだけ。使わないページ、`separate`・未指定の表、文字の位置は変えない。
- 未対応: 縦並びで複数列を跨ぐセルの内側の列の罫線と表罫線の按分、非 `hidden` の CSS 行・行グループの罫線、色違いの細かい按分、`border-spacing` 有効の `separate` の統合、`rowspan` の行高さ按分。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない。

### 実ページの確認（段6ci）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6ci.py`）で確認しました。


## 段6cj　表残り補完15（キャプション内の暗黙の CSS 表・縦並びで跨ぐセルの内側の列罫線）

段6ci までの未対応のうち、段6ch で範囲外として報告されていたキャプション内の暗黙の CSS 表の不具合を直し、縦並びで複数列を跨ぐセルの列罫線の扱いを確認して固定します（`test_stage6cj.py`）。

### キャプション内の暗黙の CSS 表（修正）

- `display: table-caption` の中に、`display: table` の指定のない行・セルだけの表を置くと、キャプションの罫線（太い青など）が暗黙の表自身の枠として扱われ、`border-collapse: collapse` では内側のセルの罫線（キャプションより細いもの）が省かれて消えていた。段6ch でセル（table-cell）を外側との境界とした規則に合わせ、キャプションも外側の表との境界とした。キャプション自身の罫線と内側のセルの罫線の両方が描かれ、明示した `table` を置いた場合と同じ結果になる。`separate`・未指定の表示は従来どおり。
- キャプションを使わないページ、暗黙の表を含まないキャプションの表示は変えない。

### 縦並びで複数列を跨ぐセル（現行の規則の確認・固定）

- 跨ぐセルの上・下の罫線は、覆う列のうち最初にその辺の罫線がある列（hidden は覆う列のどれか）で決まり、段6ci の規則で表の上・下罫線を省く。左は最初の列の左、右は最後の列の右だけが跨ぐセルの辺になり、表の左右罫線をそのセルの高さの範囲だけ省く。
- 未対応: 跨ぐセルの内側の境界（最初の列の右・最後の列の左・内側の列の左右）は、縦並びではセルが表の幅いっぱいに並び位置を持たないため、線を描かず、表罫線も従来どおり残す（試験で固定）。

### 現行維持の再確認

非 `hidden` の CSS 行・行グループの罫線、`border-spacing` が有効な `separate` の統合、行・行グループ・列どうしの色違いの細かい按分、`rowspan` を跨ぐ行の高さの按分は、現行維持（試験で再確認。新規の要素配置は行わない）。

### `@supports` と `@container style()`

新しく真になる宣言はない（`display: table-caption`・`border-top: 2px hidden red` などは従来から真。不正な値は偽で、その宣言だけを無視し後続の規則を壊さない）。キャプションの規則が選択結果どおりに効くことを試験で確認した。

### 既存試験の期待値の差し替え

なし。

### 影響するページ・未対応

- 影響するのは、`display: table-caption` の中に暗黙の CSS 表を置き、キャプションに罫線のあるページ（collapse のとき内側のセルの罫線が描かれるようになる）。使わないページ、`separate`・未指定の表、文字の位置は変えない。
- 未対応: 跨ぐセルの内側の境界の列罫線、非 `hidden` の CSS 行・行グループの罫線、色違いの細かい按分、`border-spacing` 有効の `separate` の統合、`rowspan` の行高さ按分。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない。

### 実ページの確認（段6cj）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cj.py`）で確認しました。

## 段6ck　aspect-ratio・object-fit・object-position（限定対応）

寸法の比率指定 `aspect-ratio` を限定的に解釈し、`object-fit`・`object-position` は宣言として解釈します（`test_stage6ck.py`）。画像・動画・サブリソースは取得せず、箱の寸法の計算だけを扱う（段6eの `alt` 表示は変えない）。

### aspect-ratio

- 書式: `<数>`・`<数> / <数>`・`auto`・`auto <比率>`・`<比率> auto`。`auto` と退化した比率（0 を含む。`0/1`・`1/0`）は「比率なし」で、先に宣言された比率を打ち消す。負の値・不正な値はその宣言だけを無視する。継承しない。
- 対象: ブロック・`inline-block` など箱を作る要素（`html`・`body`・表の部品は対象外で、従来どおり）。
- 幅から高さ: 幅が `px` で高さが `auto` なら、`min-width` / `max-width`（`px`）で挟んだ幅から高さを求め、最小の高さとして働かせる（内容が高ければ伸びる。`max-height` が上限、`min-height` が下限）。幅が `auto`・`%`・`calc()`・`cq` 単位の箱、または `min-width` / `max-width` が `px` でない箱（ブロック・`inline-block`）は、配置で決まった幅から閉じるときに高さを求める。
- 高さから幅: 高さが `px` で幅が `auto` なら、`min-height` / `max-height` で挟んだ高さから幅を求める。
- 両方指定されているときは指定を優先する。`box-sizing: border-box` では比率は外寸（枠の寸法）に、`content-box` では内容の寸法に掛ける。
- 比率で決めた寸法が親の幅を超えるとき: 幅は従来どおり親に収め、高さは指定の寸法から求めたままにする（試験で固定）。
- 未対応: `min-height` が比率より大きいときの幅への反映、`max-height` による幅の制限、flex・grid のアイテムでの伸長との組み合わせ、置換要素（`img` など）の `auto <比率>`（行内要素は `width` / `height` の指定自体が効かないため）。

### object-fit・object-position

- `object-fit`: `fill`・`contain`・`cover`・`none`・`scale-down`。`object-position`: `<position>` の 1〜4 語（1 語はキーワードか長さ、2 語は「横 縦」またはキーワード 2 つ、3〜4 語は横（`left`/`right` に長さ、または `center`）と縦（`top`/`bottom` に長さ、または `center`）を 1 組ずつ。長さは `px`・`em`・`rem`・`%`・`0`）。`left left`・`top 10px` のような軸の合わない形は不正で、その宣言だけを無視する。
- 反映先なし: 本ビューアは画像・動画を取得せず、`img` の `alt` を行内の文字として表示するだけで、`width` / `height` も行内要素には効かない。そのため `object-fit` / `object-position` は表示に反映しない（宣言の解釈と `@supports`・`@container style()` の真偽だけ。試験で現行の表示が変わらないことを固定）。

### `@supports` と `@container style()`

新しく真になる宣言: `aspect-ratio`（上記の書式。符号 `+` 付きの数も可）・`object-fit`・`object-position`（上記の値）。`@container style()` では、宣言のない要素は初期値（`aspect-ratio: auto`・`object-fit: fill`・`object-position: 50% 50%`）として一致する。不正な値（`aspect-ratio: bogus`・`-1`、`object-fit: bogus`、`object-position: bogus` など）は偽で、その宣言だけを無視し後続の規則を壊さない。

### 既存試験の期待値の差し替え

なし。

### 影響するページ・未対応

- 影響するのは `aspect-ratio` を使ったページ（箱の高さ・幅が変わり、後続の要素が押し下げられる）。使わないページ、`object-fit` / `object-position` だけを使ったページの表示、文字の位置（上記の押し下げを除く）は変えない。
- 未対応: 上記の「未対応」、画像・動画の取得と描画（行わない）。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6ck）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6ck.py`）で確認しました。

## 段6cl　aspect-ratio 残り補完（min-height / max-height の幅への移し・flex / grid アイテム・inline-block の % / calc() 幅）

段6ck の `aspect-ratio` の未対応のうち、構造上可能な範囲を補い、残りは現行の挙動を試験で固定します（`test_stage6cl.py`）。画像・動画・サブリソースは取得しない。

### min-height / max-height の幅への移し（新規対応）

- 幅も高さも `auto` の収縮幅の箱（`inline-block`・`inline-flex`・`inline-grid`。float・絶対配置・flex / grid の子としてブロック化されたものも含む）で、`min-height` / `max-height` を比率で幅の下限・上限へ移す。収縮幅が `min-height × 比率` より狭ければ広げ、`max-height × 比率` より広ければ狭める。広げた幅から高さが比率で決まる（段6ck の閉じるときの経路）。`min-width` / `max-width`（`px`）があればそれとも合わせ、`min` が `max` より優先される（CSS と同じ）。`box-sizing: border-box` では外寸に掛かる。
- `min-height` が `max-height` より大きいときは min が優先し、幅も高さも min 側に従う（比率が保たれる）。このため `inline-block` の高さの切り詰めの順を、上限で切ってから下限を掛ける順に改めた（比率のない `inline-block` で `min-height` > `max-height` と併記したページだけ高さが変わる。従来は max 優先。ブロックは従来から min 優先）。
- `min-height` / `max-height` が `%`・`calc()` でも、親の高さが確定していて `px` に解決できれば移しが効く（解決できないとき `min-height` 自体が効かない現行のまま）。
- ブロックは幅が収縮でなく親いっぱいのため、`min-height` / `max-height` を幅へは移さない（高さは従来どおり、比率で求めた高さに `min-height` / `max-height` が掛かる。試験で固定）。幅または高さが指定されている場合は段6ck の規則のまま。
- 明示した `min-width` / `max-width` が `%`・`calc()` など `px` でないときは、段6cm で移しに含めるようになった（`max(<px>, <式>)` / `min(<px>, <式>)`）。
- 未対応: 幅が `%` などで決まる箱の幅への移し。

### inline-block の % / calc() 幅

段6ck のレビュー対応で、幅が `%`・`calc()`・`cq` 単位、または `min-width` / `max-width` が `px` でない `inline-block` も、配置で決まった幅から閉じるときに比率の高さを求めるようになっている。本段では空の箱を含めた代表ケースを試験で固定した（実装の変更なし）。

### flex・grid アイテム（現行の確認・固定）

- アイテムの幅（`px`・`calc()`）から高さ、高さから幅は、通常の箱と同じ規則で決まる（行・列の flex、grid のトラック内。試験で固定）。`flex: 1` で伸びたアイテムは、伸びた幅から比率で高さを求める（現行の動作を固定）。
- 未対応: `align-self: stretch` などで交差軸が引き伸ばされる場合の比率との優先関係、`flex-basis` と比率の相互作用（`flex-basis: <px>` は `width` と同じ配置になることだけ固定）、grid の自動配置での比率による行の高さの再計算。`aspect-ratio` を使わない flex・grid の表示は変えない。

### 置換要素の `auto <比率>`

`img` は行内要素で、取得せず `alt` を文字として表示するだけのため、`aspect-ratio`（`auto <比率>` を含む）・`width` / `height` は効かない（現行維持。試験で固定）。`object-fit` / `object-position` は段6ck のとおり解釈のみ。

### `@supports` と `@container style()`

新しく真になる宣言はない（`aspect-ratio` は段6ck で対応済み）。`@supports` で選ばれた規則が効くこと、不正な比率がその宣言だけを無視することを試験で確認した。

### 既存試験の期待値の差し替え

なし。

### 影響するページ・未対応

- 影響するのは、幅・高さが `auto` の収縮幅の箱（`inline-block`・`inline-flex`・`inline-grid`）に `aspect-ratio` と `min-height` / `max-height` を併用したページ（幅が変わる）と、比率のない `inline-block` に `min-height` > `max-height` を併記したページ（高さが min 優先になる）。使わないページ、`aspect-ratio` を使わない flex・grid、文字の位置（押し下げ・幅の変化を除く）は変えない。
- 未対応: 上記の各「未対応」。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6cl）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cl.py`）で確認しました。

## 段6cm　aspect-ratio 残り補完2

### 対応範囲

- 段6cl の `min-height` / `max-height` → 幅の移しで、明示した `min-width` / `max-width` が `%`・`calc()` のときも合わせる（`max(<px>, <式>)` / `min(<px>, <式>)`）。`min` が `max` より優先される（CSS と同じ）。
- `inline-block` の指定高さ（`height`）に、より小さい `max-height`（と `min-height`）を掛ける（比率なし・比率あり。`min-height` > `max-height` なら min 優先）。比率ありのときの幅は切り詰め後の高さから決まる（`height:50px; max-height:30px; aspect-ratio:2` は内容幅 60）。ブロックは従来どおり。

### 現行維持（試験で固定。未対応）

- flex で交差軸が引き伸ばされる場合は stretch が比率の高さに優先する（`align-items: flex-start` では比率の高さ）。`flex-basis` と比率の相互作用（`flex-basis: <px>` は `width` と同じ配置になることだけ固定）、grid の行高の比率による再計算は行わない。

### `@supports` と `@container style()`

新しく真になる宣言はない。`@supports (aspect-ratio: 2)` は真、不正な値は偽、不正な比率は宣言だけが無視される。

### 既存試験の期待値の差し替え

`test_stage6cl.py` の 1 件（`min-width` / `max-width` が `%` のとき移さない → 移しに含める）。

### 影響するページ

`aspect-ratio` と `min-height` / `max-height` を `%` / `calc()` の `min-width` / `max-width` と併用した収縮幅の箱、および `inline-block` に `height` と小さい `max-height` を併記したページ（高さが切り詰められる）。使わないページは変えない。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6cm）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cm.py`）で確認しました。

## 段6cn　aspect-ratio 残り補完3

### 対応範囲

- `flex-basis`（`auto` 以外）のある `aspect-ratio` アイテムは、主軸の大きさが `width` とは別に決まるため、高さを `width` ではなく配置後の幅（`flex-basis`・`flex-grow`・`flex-shrink` を反映した幅）から比率で求める。従来は `flex-basis:200px; width:300px; aspect-ratio:2` のとき高さが `width` 側（300）から決まっていた。`flex:1` に `width` を併記したアイテムも同様。

### 現行維持（試験で固定）

- 幅が確定した flex アイテムで交差軸が引き伸ばされると stretch が比率の高さに優先する（CSS と同じ）。`align-items: flex-start` では比率の高さ。
- 列方向の flex では、幅が引き伸ばされ高さは比率から求める。列方向の `flex-basis` は段6bh のとおり高さの下限として扱い、比率の高さが大きければそちらが残る（未対応: `flex-basis` による高さの確定）。
- grid の自動行は、引き伸ばされた（または `justify-items` で決まる）幅から比率で求めた高さに従う。`min-height`・`height` との併用も固定。
- 幅が `%` で確定している箱では `min-height` / `max-height` は高さだけに掛かり、幅へは移さない（CSS と同じ。幅が `auto` の箱だけ段6cl・6cm の移しの対象）。

### `@supports` と `@container style()`

新しく解釈する宣言はない。`@supports (aspect-ratio: 2)`・`(flex-basis: 80px)` は真、不正な比率は偽で、不正な宣言はその宣言だけが無視され後続の規則が効く。

### 既存試験の期待値の差し替え

なし。

### 影響するページ・未対応

- 影響するのは、`flex-basis` と `width`（または `flex:` ＋ `width`）を併記した `aspect-ratio` の flex アイテム（高さが変わる）のみ。flex 外（grid アイテム・ブロック・絶対配置など）では `flex-basis` は無効のため、導出を止める条件を flex アイテムに限っている（試験で固定）。`aspect-ratio` や `flex-basis` を使わないページは変えない。
- 未対応: 列方向の `flex-basis` による高さの確定、`flex-wrap` との組み合わせの網羅、flex・grid の `min-content` 系の交差軸。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6cn）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cn.py`）で確認しました。

## 段6co　grid/flex 残り補完

### 対応範囲

- `grid` 短縮形の `auto-flow`: `grid: auto-flow [dense] [<自動行>] / <列>`（`grid-auto-flow: row`、列は `grid-template-columns`）と `grid: <行> / auto-flow [dense] [<自動列>]`（`grid-auto-flow: column`）。短縮形が設定する他の長手（テンプレートの行・領域、自動の列・行・フロー）は初期値に戻る。それ以外の形（`grid-template` と同じ形・`none`）は `grid-template` として解釈し、暗黙トラック（`grid-auto-flow`・`grid-auto-columns`・`grid-auto-rows`）も初期値に戻す。語はタブ・改行を含む任意の空白で区切れ、大文字小文字を区別しない。
- `minmax(auto, fit-content(<長さ|%|calc>))` は `fit-content(<…>)` と同じ。
- `align-content` の `safe <値>` / `unsafe <値>`（`center`・`start`・`end`・`flex-start`・`flex-end`）は修飾なしの値と同じ（余りがあるときだけ配るため、`safe` と `unsafe` に差は出ない）。`baseline` / `first baseline` は `start`、`last baseline` は `end` に倒す（CSS の fallback alignment と同じ）。grid・flex 共通。
- 列方向の flex 折り返し（`flex-direction: column` ＋ `flex-wrap: wrap`。`height` が確定しているときだけ）: アイテムを上から積み、`height` を超える手前で右隣の列へ送る。`gap` は列の高さに数える。列の幅は全列で共通（最も広いアイテムの幅。段6cq で列ごとの幅に変更）。`flex-basis` は列方向の折り返しなしと同じく高さの下限（`%` の基準は `height`）として列送りの判定に数え、`align-items` / `align-self` は列の中での横位置（`stretch` は幅 auto のアイテムを列幅いっぱいに広げる）に効く。`wrap-reverse` は `wrap` と同じ（段6cq で列の逆順に変更）。コンテナの高さは `height`。

### 未対応（現行維持。試験で固定）

- `grid` 短縮形で `auto-flow` が両側にある形、`auto-flow` の後の不正な値、`grid` 本体にだけある暗黙トラックの組み合わせ以外（宣言を無視）。
- `minmax(<auto 以外>, fit-content())`・`minmax(auto, fit-content(<fr>))`（宣言を無視）。
- `subgrid` の行の高さの共有: `grid-template-rows: subgrid` を指定しても親の行はアイテムの中身の高さで決まり、行ごとの共有は行わない。
- `align-content` の `safe` / `unsafe` 単独・`baseline` と他の値の併記など不完全な値（宣言を無視）。
- 列方向の折り返し（段6cq で列ごとの幅・`margin: auto`・`align-content`・`wrap-reverse` は対応）: `height` が未確定のとき（従来どおり折り返さない）、列ごとの幅の違い、`margin: auto` による横位置、列ごとの `justify-content`・`flex-grow` の配分、`align-content` による列の配置、`wrap-reverse` の逆順。

### `@supports` と `@container style()`

上記の対応した書き方は真、未対応・不正な書き方は偽。不正な宣言はその宣言だけが無視され後続の規則が効く。

### 既存試験の期待値の差し替え

`test_stage6bh.py::test_column_basis_grow_and_wrap_scope` の 1 件（`height:40px` の列方向 `flex-wrap: wrap` は以前は折り返さず 1 列だった。本段で折り返すため期待値を更新し、`height` 未確定では 1 列のままの確認を足した）。

### 影響するページ・未対応

- 影響するのは、`grid` 短縮形に `auto-flow` を使うページ、`minmax(auto, fit-content())` を使うグリッド、`align-content` に `safe`・`unsafe`・`baseline` を使うページ、`height` を指定した列方向の `flex-wrap: wrap` の flex。これらを使わないページは変えない。
- 未対応: 上記の各「未対応」。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6co）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6co.py`）で確認しました。

## 段6cp　aspect-ratio 残り補完4

### 対応範囲

- 列方向 flex の `flex-basis`（高さ）: 内容の高さとして扱い、`box-sizing: content-box` の枠線・padding は外側に足す（従来は枠線・padding を含めた外寸として数えていた）。`%` の基準は確定した `height`。内容が大きければ内容の高さが残る（`min-height: auto` と同じ）。枠線・padding のないアイテムの表示は変わらない。
- 列方向 flex で `flex-basis` と `aspect-ratio` があり、幅が `auto`（`stretch` でない揃え）のアイテムは、幅を `flex-basis × 比率` から決める（`box-sizing: border-box` では外寸の比率）。`width` が指定されていればその幅のまま。段6co の列折り返しでも、列の幅の決定に同じ規則を使う。収縮幅のコンテナ（`inline-flex`・float・絶対配置の列 flex）でも、`flex-basis × 比率` の幅は同じになる（ただし収縮幅の計算は `min-width` / `max-width` の clamp と下限（最小 1px）を数えない。既存の `height` 経路と同じで、未対応。ブロックの flex では clamp が効く。試験で固定）。

### 現行維持（試験で固定）

- 行方向の折り返しでは、`flex-basis` は `width` と同じ配置になり、`flex-grow` で伸びた幅から比率の高さを求める（段6cn のとおり）。
- 列方向で幅が `stretch` で確定する `aspect-ratio` アイテムは、`flex-basis` による高さの確定を行わず、比率の高さを使う（未対応）。`flex-basis` と `height` を併記したアイテムは、`flex-basis` を主軸の大きさとして数えるが描画の高さは `height`（既存の挙動）。
- `min-height: min-content` / `max-content`・`height: min-content` などの内在寸法のキーワードは解釈せず（宣言を無視）、ブロックでは内容の高さと同じ結果になる。flex・grid アイテムの交差軸の `min-content` 扱い（`min-height: auto` による縮小の下限）は未対応。
- `box-sizing: border-box` で比率のない列方向 `flex-basis` は、content-box と同じく内容の高さ（枠線は外側）として扱う（比率があるときだけ外寸の比率）。
- 列方向で `flex-grow` により伸びた高さには、比率の幅は追随しない（幅は `flex-basis × 比率` のまま。行方向は伸びた幅から高さを求める）。
- 列方向のコンテナの高さが `flex-basis` の合計より小さいとき、コンテナの高さは内容に合わせて伸びる（従来どおり。CSS ではあふれるだけ）。

### `@supports` と `@container style()`

新しく解釈する宣言はない。`(flex-basis: <長さ|%>)`・`(aspect-ratio: 2)` は真、不正な比率と `min-height: min-content` は偽。

### 既存試験の期待値の差し替え

`test_stage6co.py::test_flex_basis_is_a_height_lower_bound_like_nowrap` の 1 件（枠線つきアイテムの列方向 `flex-basis:80px` の間隔が 80px から枠線ぶん増えて 84px になる）。枠線・padding のない列方向の `flex-basis` の既存試験は変わらない。

### 影響するページ・未対応

- 影響するのは、列方向 flex で枠線・padding のあるアイテムに `flex-basis` を指定したページ（高さが枠線・padding の分だけ大きくなる）と、列方向で `flex-basis` と `aspect-ratio` を併用し幅が `auto` のアイテムを含むページ（幅が変わる）。使わないページ、行方向の表示は変えない。
- 未対応: 上記の各「未対応」。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6cp）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cp.py`）で確認しました。

## 段6cq　grid/flex 残り補完2

### 対応範囲

- 列方向 flex の折り返し（`height` 確定時）の**列ごとの幅**: 列の幅は、その列に入ったアイテムの幅（`width`・内容幅・`flex-basis`×比率）の最大値。次の列は前の列の実幅 + `column-gap` の直後から始まる（段6co は全列で共通の幅だった）。`align-items`・`margin: auto`・`stretch` は、アイテム自身の列の幅の中で解決する。列への振り分けは、アイテムを仮に置いて高さを測り（`flex-basis` の下限を含む）、上から積んで `height` を超える手前で次の列へ送る。仮置きした行・予算は取り消す。
- 列の配置 `align-content`: 余りの横幅（コンテナの内容幅 − 列の幅の合計 − `column-gap`）を `flex-end` / `center` / `space-between` / `space-around` / `space-evenly` で配る。`normal`・`stretch`・`flex-start` は先頭寄せ（列を広げる `stretch` は行わない）。
- `flex-wrap: wrap-reverse`: 列を右端から左へ並べる（1 列目が右）。`align-content` の `start`/`end` と `align-items` の `start`/`end` は交差軸の反転に従って入れ替わる。列の幅の合計がコンテナより広いときは、左へはみ出す。
- 列内の横方向の `margin: auto`: 列の余りを吸収する（`align-items` より優先）。
- `grid-template-columns` / `grid-template-rows` の `minmax(<長さ|%|calc()>, fit-content(<長さ|%>))`: 列は `max(下限, min(max-content, max(min-content, 上限)))`、行は `max(下限, min(内容の高さ, 上限))`（`%` は基準が確定しているときだけ。行の `%` の基準がなければ上限は内容の高さ、下限は 0）。伸びない。`inline-grid` の幅の計算も同じ。`minmax(auto, fit-content())`（段6co）は従来どおり `fit-content()` と同じ。

### 現行維持（試験で固定）

- `minmax(<fr・min-content・max-content>, fit-content())`・`fit-content()` の引数が長さ・% 以外のもの（`2fr` など）・空は宣言ごと無視する。
- 列方向折り返しの列ごとの `justify-content` / `flex-grow` の配分、`height` 未確定時の折り返し、列を広げる `align-content: stretch` は未対応（従来どおり）。
- `subgrid`（`grid-template-rows: subgrid`）の行高共有は未対応のまま（親の行高に子の行が影響しない。段6co の代表ページで固定）。1 段に収まらないため、この段では扱わない（別 Issue への切り出しは PR 本文で報告）。

### `@supports` と `@container style()`

`(grid-template-columns: minmax(50px, fit-content(120px)) 1fr)` などの `minmax(<長さ|%>, fit-content(<長さ|%>))` は真、`minmax(1fr, fit-content(...))`・`fit-content(2fr)`・`minmax(min-content, fit-content(...))` は偽。不正な宣言は宣言ごと無視し、後続の規則は壊さない。

### 既存試験の期待値の差し替え

- `test_stage6co.py::test_other_lower_bounds_are_not_supported` の `minmax(20px, fit-content(60px))`（宣言を無視する固定）の行を、段6cq で対応したため外し、同じ書き方を `test_stage6cq.py` で新しい挙動として固定した。
- `test_stage6co.py` の `@supports (grid-template-columns: minmax(20px, fit-content(60px)))` を偽から真へ変更。
- `test_stage6co.py::test_wrap_reverse_is_the_same_as_wrap`（wrap-reverse が wrap と同じ配置）は、段6cq で列を右から左へ並べるようになったため `test_wrap_reverse_reverses_the_column_order` に差し替えた（座標は 258/194/130 の順）。
- 段6co・段6cp の列折り返しの代表ケース（アイテムの幅がそろっている場合）の座標は変わらない（`test_stage6cq.py::test_uniform_column_wrap_matches_the_older_representative_case`）。

### 影響するページ・未対応

- 影響するのは、列方向 flex の折り返し（`height` 確定）で幅の違うアイテムを含むページ、列方向折り返しで `align-content`・`wrap-reverse`・横方向の `margin: auto` を使うページ、`minmax(<長さ|%>, fit-content())` を使うページだけ。使わないページ、行方向の flex・nowrap の列方向の表示は変えない。
- 未対応: 上記「現行維持」の各項目。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6cq）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cq.py`）で確認しました。

## 段6cr　aspect-ratio 残り補完5

### 対応範囲

- 列方向 flex（折り返しを含む）で、幅が `stretch`（`align-items` / `align-self: stretch`、幅 `auto`）で確定し、`flex-basis` と `aspect-ratio` を併用するアイテム: 高さを比率ではなく `flex-basis` から決める（内容が大きければ内容の高さ。`box-sizing: content-box` の枠線・padding は外側に足し、`border-box` の比率つきでは外寸）。例: 幅 200px の列 flex で `flex-basis:60px; aspect-ratio:2` は高さ 60px（比率なら 100px）。背景・枠線は `flex-basis` の高さまで伸びる。`height` または `width` を指定したアイテム、`flex-basis` のないアイテム、行方向の表示は変えない。CSS では `flex-basis` が主軸（縦）の大きさを決め、幅は stretch で決まるため、比率の高さを使わないのが正しい。
- 列方向 `flex-grow` で伸びた高さへの比率幅の追随: 幅 `auto`・stretch でない揃え・`flex-basis` つきの `aspect-ratio` アイテムは、伸びた高さ（`border-box` の比率では外寸）に比率を掛けた幅になる（`min-width` / `max-width` の clamp と最小 1px を数える）。伸びた高さが分かってから、その幅でもう一度置き直す。例: `flex-basis:80px; aspect-ratio:2; flex-grow:1` を高さ 300px の列に 2 つ → 幅は 164px から 296px（高さは 150px）。`stretch` のアイテム・横方向の `margin: auto` のあるアイテム・`flex-grow` のないアイテムは変えない。
- 収縮幅コンテナ（`inline-flex`・float・絶対配置の列 flex）の幅の計算で、`flex-basis × 比率` の幅にアイテムの `min-width` / `max-width`（% は基準がないので数えない）と下限（最小 1px）を数える。ブロックの flex と同じ幅になる。段6cp の「clamp を数えない」固定を差し替えた。

### 現行維持（試験で固定）

- `min-height: min-content` / `max-content`・`height: min-content` などの内在寸法キーワードは解釈せず（宣言を無視）、ブロックでは内容の高さと同じ結果になる（段6cp と同じ）。flex・grid アイテムの交差軸の `min-height: auto` の縮小下限も、この段では扱わない（1 段に収まらないため未対応。別 Issue への切り出しは見張りの判断に委ねる）。
- `box-sizing: border-box` で比率のない列方向 `flex-basis` は content-box と同じ扱い、コンテナ高さ不足時のあふれは従来どおり（Issue の必須範囲外）。
- `min-width` / `max-width` の % は、収縮幅コンテナの幅の計算では数えない（基準が決まらないため）。

### `@supports` と `@container style()`

新しく解釈する宣言はない（`(aspect-ratio: 2)`・`(flex-basis: 60px)` は真、不正な比率と `min-height: min-content` は偽のまま）。

### 既存試験の期待値の差し替え

- `test_stage6cp.py::test_stretch_keeps_the_ratio_height` → `test_stretch_uses_the_basis_height`（高さ 162 → 84）。
- `test_stage6cn.py::test_column_flex_basis_stays_a_height_lower_bound` → `test_column_flex_basis_decides_the_height_when_stretched`（高さ 162 → 66）。
- `test_stage6cp.py::test_grow_does_not_follow_the_ratio_in_a_column` → `test_grow_follows_the_ratio_in_a_column`（幅 164 → 296）。
- `test_stage6cp.py` の収縮幅の clamp を数えない固定 4 件（`test_shrink_to_fit_widths_*`・`test_container_width_*`・`test_float_and_absolute_*`）を、clamp を数える期待（min-width 200px → アイテム 204、container 206、max-width 100px → 104・106）へ差し替えた。`flex-basis:0` の最小 1px は幅 1px のアイテムと同じ表示のまま。

### 影響するページ・未対応

- 影響するのは、列方向 flex で `flex-basis` と `aspect-ratio` を併用するアイテム（stretch の高さ・`flex-grow` の幅）と、収縮幅の列 flex（`inline-flex`・float・絶対配置）でアイテムに `min-width` / `max-width` を指定したページだけ。使わないページ、行方向の flex・grid・ブロックの表示は変えない。
- 未対応: 上記「現行維持」の各項目。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6cr）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cr.py`）で確認しました。

## 段6cs　grid/flex 残り補完3

### 対応範囲

- 列方向 flex の折り返し（`height` 確定時）の**列ごとの `justify-content`**: 各列の中で、その列の高さの余り（`height` − 列のアイテムの高さ − `row-gap`）を `flex-end` / `center` / `space-between` / `space-around` / `space-evenly` で配る（`column-reverse` では始端・終端が入れ替わる）。列の高さの合計が違えば、列ごとに余りも違う。
- 列ごとの **`flex-grow`**: 各列の余りを、その列のアイテムの `flex-grow` の比で配る（合計が 1 未満なら余りの一部だけ。nowrap の列方向と同じ式）。伸びたアイテムの背景・枠線も伸びた高さまで広がる。アイテムが 1 件だけの列でも、`flex-grow` があればその列の高さいっぱいまで伸びる。
- 縦方向の `margin: auto`（`margin-top: auto` など）は、`flex-grow` の後の列の余りを吸収する（`justify-content` より優先）。
- `align-content: stretch`: 余りの横幅を列へ等分して列幅を広げる（列の中の `align-items: stretch` のアイテムも広がった幅になる）。`wrap-reverse` との組み合わせも同じ。余りがなければ変わらない。

### 現行維持（試験で固定）

- `align-content: normal`（既定）は先頭寄せのまま、列を広げない。CSS の `normal` は flex では `stretch` と同じ振る舞いだが、広げると既存の列折り返しのページ（段6co・6cp・6cq の代表ケース）の列の位置が一斉に変わるため、この段では行わない（明示の `stretch` だけが広げる）。
- `height` 未確定時の列方向の折り返し（従来どおり折り返さない）、`subgrid`（`grid-template-rows: subgrid`）の行高共有は未対応のまま（段6co・6cq の代表ページで固定）。いずれも 1 段に収まらないため、別 Issue への切り出しは見張りの判断に委ねる。

### `@supports` と `@container style()`

新しく解釈する宣言はない（`justify-content`・`align-content: stretch`・`flex-grow` は従来から真、不正値は偽）。

### 既存試験の期待値の差し替え

- `test_stage6cq.py::test_stretch_and_normal_keep_the_columns_at_the_start` を、`stretch` を外した `test_normal_and_start_keep_the_columns_at_the_start` へ差し替えた（`stretch` は本段で列を広げる。試験は `test_stage6cs.py`）。
- 段6co・6cp・6cq の列折り返しの代表ケース（`justify-content` と `flex-grow` が既定）の座標は変わらない（`test_stage6cs.py::test_column_wrap_with_start_justify_and_no_grow_matches_the_old_placement`）。

### 影響するページ・未対応

- 影響するのは、列方向 flex の折り返し（`height` 確定）で `justify-content`（先頭寄せ以外）・`flex-grow`・縦方向の `margin: auto`・`align-content: stretch` を使うページだけ。使わないページ、nowrap の列方向、行方向の表示は変えない。
- 未対応: 上記「現行維持」の各項目。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6cs）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cs.py`）で確認しました。

## 段6ct　aspect-ratio 残り補完6

### 対応範囲

- `height: min-content` / `max-content` / `fit-content`: 内容の高さとして、高さ `auto` と同じ（指定なし）に扱う。`aspect-ratio` と併用したときは、比率で高さを決めない（段6cr までは宣言を無視して比率の高さになっていた）。例: `width:100px; aspect-ratio:2; height:min-content` は高さが比率の 50px ではなく内容の高さ。後から指定した長さ・`auto` が優先する（`height:min-content; height:80px` は 80px、`height:80px; height:min-content` は内容の高さ）。`min-height` / `max-height` の同じキーワードは、内容の高さを下限・上限にするので効果がなく、`min-height: min-content` などを宣言しても表示は変わらない（宣言として受理する。`max-height: min-content` で内容の高さに抑える動作は未対応）。`var()`・`calc()` で後から勝った宣言にも追随する（キーワードの印は `height` の値そのものに持たせ、勝つ宣言が常に一致する）。
- `box-sizing: border-box` で比率のない列方向 `flex-basis`: 外寸（枠線・padding を含む高さ）として扱う（段6cp では content-box と同じ扱いで、枠線の分だけ大きかった）。折り返しの列でも同じ。`content-box`・行方向・比率つき（外寸の比率）は変わらない。内容が `flex-basis` より高ければ内容の高さが残る。上下の `margin` は外寸の外側に別に足す（`flex-basis:80px; margin:10px 0` は 80 + 20 の位置を占める）。比率つきでも同じ（`flex-grow` で伸びた後の幅の置き直しでも、外寸の高さは margin を除いた分で比率の幅を決める）。

### 現行維持（試験で固定）

- `width` / `min-width` / `max-width` の `min-content` / `max-content` は解釈せず（宣言を無視）、`fit-content` 以外の不正値も従来どおり無視する。
- flex・grid アイテムの交差軸の `min-height: auto` の縮小下限は、この環境の配置ではすでに効いている（指定した `height` より内容が高ければ内容の高さまで伸びる。`overflow:hidden` なら指定の高さのまま）。ブロックも同じ扱い（CSS の「指定サイズ以下に抑える」自動最小サイズとは異なる。範囲外のため変更しない）。
- 収縮幅コンテナの幅の計算は `min-width` / `max-width` の `%` を数えない（段6cr のとおり）。アイテムの配置では `%` がコンテナの幅を基準に解決されるため、`inline-flex` とブロックの flex で結果が異なる。
- コンテナの `height` がアイテムの `flex-basis` の合計より小さいとき、コンテナは内容に合わせて伸びる（CSS ではあふれるだけ。従来どおり）。
- `flex-grow` で伸びた高さに比率の幅を追随させる置き直しは 1 回だけ。内容の折り返しが変わる入れ子の再追随は行わない。

### `@supports` と `@container style()`

`(height: min-content)`・`(height: max-content)`・`(height: fit-content)`・`(min-height: min-content)`・`(max-height: max-content)` は偽から真へ。`(height: content)` など不正なキーワードは偽のまま（その宣言だけを無視し、後続の規則は壊さない）。

### 既存試験の期待値の差し替え

- `test_stage6cp.py::test_border_box_without_a_ratio_is_treated_as_content_box` → `test_border_box_without_a_ratio_is_the_outer_height`（高さ 84 → 80）。`test_stage6cp.py`・`test_stage6cr.py` の `@supports (min-height: min-content)` の期待を偽から真へ。

### 影響するページ・未対応

- 影響するのは、`height` に `min-content` / `max-content` / `fit-content` を書いたページ（比率との併用で高さが変わる）と、`box-sizing: border-box` で比率のない列方向 `flex-basis` を使うページ（高さが枠線の分だけ小さくなる）だけ。使わないページは変えない。
- 未対応: 上記「現行維持」の各項目。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6ct）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6ct.py`）で確認しました。

## 段6cu　aspect-ratio・内在寸法残り補完7

### 対応範囲

- `width: min-content` / `max-content` / `fit-content`（ブロック）: 内容の幅に縮む。`max-content`・`fit-content` は折り返さない最長行の幅（利用できる幅が上限）、`min-content` は最長の語（全角文字の間も折り返せる）の幅。左右の `margin: auto` は縮んだ幅の余りに効く（`width:fit-content; margin:0 auto` は中央寄せ）。幅の値そのものにキーワードの印を持たせるため、`var()`・`calc()`・後から書いた長さ・`auto` の勝つ宣言に追随する（`width:100px; width:fit-content` は内容の幅、`width:fit-content; width:100px` は 100px）。幅が内容で決まるときは、`aspect-ratio` で高さ（px）から幅を求めない。ブロックの `display:flex` / `grid` / `flow-root` コンテナも内容の幅に縮む。
- `box-sizing: border-box` の行方向 `flex-basis`: 外寸（枠線・padding を含む幅。左右の margin は含まない）として扱う（段6ct までは content-box と同じ扱いで、枠線・padding の分だけ広かった）。`%` の基準・折り返し・`inline-flex` の内容幅の計算も同じ。列方向（段6ct）・content-box は変わらない。基準が枠線・padding より小さいときは、枠線・padding の幅が残る。
- `max-height: min-content` / `max-content` / `fit-content`（`aspect-ratio` 併用）: 高さが auto のとき、比率から決まる最小の高さは max-height に抑えられるため、内容の高さになる（`min-height` を長さで書いたときは `min-height` が勝つ）。後から書いた長さ・`var()` の勝つ宣言に追随する。

### 現行維持（試験で固定）

- `min-width` / `max-width` の `min-content` / `max-content` / `fit-content` は解釈せず、宣言を無視する（`@supports (min-width: min-content)` は偽のまま）。
- flex・grid アイテム、`inline-block`、表・表のセル（`td`/`th`）・表の部品の `width` の内在寸法キーワードは、従来どおり auto と同じに扱う（3 つのキーワードとも。flex・grid アイテムの内側の配置へキーワードの印を渡さないので、アイテム自身の幅と次のアイテムの位置が割れない。行方向の flex アイテムの auto は元から内容の幅。列方向で stretch を止める動作は未対応）。
- 枠線・padding・margin・背景の無いブロックでも、キーワードの印は枠に残る（枠を作る条件と、枠の数の上限の数え方に含める）。
- `height` が長さのときに `max-height: min-content` で内容の高さへ抑える動作は未対応（比率の最小の高さだけを抑える）。
- `height` が内容キーワード＋`min-height`／`max-height`＋`aspect-ratio` の組み合わせでは、比率から幅を求めない（ブロックの幅は auto のまま満たす）。この現行の結果を試験で固定した。
- 幅の内在寸法キーワードを使うコンテナの `@container` の寸法測定は、キーワードを数えず auto として測る。

### `@supports` と `@container style()`

`(width: min-content)`・`(width: max-content)`・`(width: fit-content)` は偽から真へ。`(max-height: min-content)` は段6ct から真のまま。`(width: content)` など不正なキーワードと `(min-width: min-content)` は偽のまま（不正な宣言だけを無視し、後続の規則は壊さない）。

### 既存試験の期待値の差し替え

- `test_stage6ct.py::test_width_keywords_are_still_not_interpreted` は削除（`test_stage6cu.py` へ移して置き換え）。`test_row_direction_is_unchanged` → `test_row_direction_is_now_the_outer_width`（幅 84 → 80）。`test_min_and_max_height_keywords_change_nothing` から `max-height` の組を除いた（段6cu で比率の最小の高さを抑える）。

### 影響するページ・未対応

- 影響するのは、ブロックの `width` に `min-content` / `max-content` / `fit-content` を書いたページ、`box-sizing: border-box` で行方向 `flex-basis` を使うページ（枠線・padding の分だけ狭くなる）、`aspect-ratio` と `max-height: min-content` 等を併用したページだけ。使わないページは変えない。
- 未対応: 上記「現行維持」の各項目、`fit-content(<長さ>)`、`height:inherit/initial/unset`、`@container style(width: …)` の判定、grid アイテムの `flex-basis` 相当、zoom 時の margin 換算。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6cu）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cu.py`）で確認しました。

