# flex・grid配置

> この文書は、以前README.mdにあった段ごとの対応範囲と未対応事項の記録を、内容を変えずに移したものです。入口は[README.md](../../README.md)、段番号からの索引は[docs/spec/README.md](README.md)を参照してください。関係する節だけを検索して読んでください。

## 段6bh　`display: flex` の限定範囲に対応

- `display: flex`（`block flex` を含む）のブロック要素を flex コンテナとして配置する。直接の子要素が
  アイテムになる。直接の文字・インライン要素の並びは1つの匿名アイテムにまとめる（インライン子は分割しない）。
  `html`・`body` の flex 指定は従来どおり無視する。`display: inline-flex` は段6bm で対応した（それ以前は通常の流れで置いていた）。
- 対応するプロパティと値（コンテナ）:
  - `flex-direction`: `row`・`row-reverse`・`column`・`column-reverse`（`row-reverse` は x を左右反転、
    `column-reverse` はアイテムの並びを逆にする）。
  - `flex-wrap`: `nowrap`・`wrap`・`wrap-reverse`（`wrap-reverse` は段6bm で対応）。
  - `gap`・`row-gap`・`column-gap`: 長さ（`px`・`em`・`rem`・`%`・`calc()`）、`normal`。負の値・`auto` は無視。
    `gap` は1〜2語の短縮形。`calc()` で負になる値も同じく無視する（`@supports` も偽。`flex-basis` も同様）。
  - `justify-content`: `flex-start`・`start`・`left`・`normal`・`flex-end`・`end`・`right`・`center`・
    `space-between`・`space-around`・`space-evenly`。
  - `align-items`: `stretch`・`normal`・`flex-start`・`start`・`self-start`・`flex-end`・`end`・
    `self-end`・`center`（`baseline` は `flex-start` と同じ扱いに近似する）。`align-content` は段6bm で対応した。
- 対応するプロパティと値（アイテム）: `align-self`（`auto` は `align-items` に従う）、`order`（整数、
  同順位は元の順）、`flex-grow`・`flex-shrink`（0以上の数）、`flex-basis`（長さ・`auto`）、
  `flex` 短縮形（`none`・`auto`・`initial`・数1つ（`flex: 1` は `1 1 0%`）・基準寸法を含む組）。
  主軸の寸法は `width`・`min-width`・`max-width` と `margin`・`padding` を反映する。縮小は
  最小内容幅（最長の語、`min-width` 指定があればそれ）を下限とし、`flex-shrink: 0` では溢れてもそのまま置く。
  余りの配分は `flex-grow` の比で、`max-width` に達したアイテムは固定して残りを再配分し、`min-width` を下回らない。
  `flex-grow`・`flex-shrink` の合計が 1 未満のときは、余り（不足）のその割合だけ配分する。
- 物理方向と主軸: `justify-content: left` / `right` は物理方向で、`row-reverse` では主軸の終端・始端に読み替える
  （列方向では始端）。`column-reverse` の始端は下で、既定の `flex-start` は下詰め、`flex-end` は上詰めになる。
  行方向で `height` が確定している1行のコンテナでは、その高さを行の高さとして `align-items` を適用する
  （`align-self`・`stretch` も同じ）。`stretch` は `height` が `auto` のアイテムだけに効く。
  入れ子の行方向 flex コンテナは、直接の子の自然幅の合計（`gap` を含む）を自分の自然幅とする。
- 方向ごとの範囲: 列方向では `flex-basis` を高さの下限、`flex-grow` を `height` が確定しているときの余りの
  配分として扱い、幅は `align-items` に従う（`flex-basis` は幅に使わない）。列方向の `flex-wrap: wrap`（列の折り返し）と
  `flex-shrink`（高さの縮小）は行わず、1列に積む。`@supports` / `@container style()` の真偽はプロパティと値の
  単位で判定し、方向との組み合わせまでは見ない。`margin: auto` による余りの吸収は段6bm で対応した。
- `nowrap` の扱い: `flex-shrink` と最小内容幅の下限まで縮めて1行に置く。明示幅などで下限まで縮めても
  収まらないが `flex-shrink: 0` のときは溢れたまま置く。最小内容幅（長い語）の合計が幅を超えるときだけ、
  溢れさせず収まる分ずつ行を分ける近似をとる（仕様の「溢れる」とは異なる）。
- 配置の扱い: 浮動（`float`）と `clear` はアイテムでは無視する。`position: absolute` / `fixed` の子は
  アイテムにせず、コンテナの内容領域を基準に従来どおり置く。`relative` / `sticky` はアイテム内で効く。
  `display:none`・`hidden` のアイテムは配置せず、`visibility:hidden` は場所だけ残す。
  交差軸の `center`・`end` は描画だけを縦にずらし、`stretch` はアイテムの背景・罫線を行の高さまで伸ばす。
  `column` で `height` を指定した場合の `justify-content` は、その高さの余りで配分する。
- 検索・コピー・見出し一覧・リンク一覧: コピー・検索の行は見えている順（上から、同じ高さなら左から）。
  アイテムごとに別の行として扱い、リンクの位置・フォーカス枠・選択は配置後の位置に合わせる。
  内容の集合は通常ページと一致する。拡大率100%・200%で寸法と間隔が比例する。
- `@supports`・`@container style()`: `display: flex` と上記のプロパティ・値は真、
  未対応の値と未知のプロパティは偽（`style()` は不明扱いで一致しない）。
  カスケード・詳細度・`!important`・`var()`・`@media` との関係は他のプロパティと同じ。不正な値は
  その宣言だけを無視し、後続の規則は壊さない。`@container style()` では `gap`・`flex` の短縮形を
  個別プロパティに展開して比較し、省略時は既定値（`nowrap`・`row`・`order: 0` など）として一致する。
- 範囲の限定・上限: 1つのコンテナで配置するアイテムは最大64個（`MAX_FLEX_ITEMS = 64`）で、超えた分は
  flex 行の後ろに縦に並べる（計算量はアイテム数に比例し、配置の予算内に収める）。粘着配置・絶対配置の
  個数上限（`MAX_STICKY = 64` など）はコンテナ内のアイテム全体で共有する。入れ子は既存の枠の深さ
  上限（8）の範囲。`@layer`・動的疑似クラス・
  JS/Wasm 有効化・サブリソース取得・Cookie は対象外で、上限（全体10秒、転送5回、本文64 KiB、配置2秒、
  メモリ128 MiB）と信頼境界は変えていない。

### 実ページの確認（段6bh）

この実装環境（クラウド実装セッション）は外部への直接接続ができないため、`fetch.fetch` による実ページの
取得は行っていない。固定の試験ページ（`test_stage6bh.py` 41件、レビュー指摘6件の再現と修正を含む）で、方向・折り返し・間隔・主軸／交差軸の
配置・伸縮・カスケードと `@supports`/`@container style()` の真偽・既存の配置との共存・拡大率100%・200%を確認した。
従来「flex は無視」と確かめていた `test_stage6at`・`test_stage6bb`・`test_stage6be` の期待値は本段に合わせて更新した。
関連試験（`test_stage6t`・`test_stage6bc`・`test_stage6bd`・`test_stage6bf`・`test_stage6bg`・`test_viewer`）も実行した。
この環境の Tk は文字を1文字ずつ別の Canvas 項目で描くため、変更前の main でも通らない
`test_stage6be.ViewerCanvasTests.test_fixed_and_sticky_scroll_tab_history_resize_zoom` が1件失敗する
（変更前後で同じ失敗）。全量試験を変更前後で比べると、失敗の差は上記の更新した3件だけだった。全量試験は CI に任せる。

## 段6bi　`display: grid` の限定範囲に対応

- `display: grid`（`block grid` を含む）のブロック要素を grid コンテナとして格子に置く。直接の子が grid
  アイテムになる。直接の文字・インライン要素の並びは1つの匿名アイテムにまとめる（段6bhの flex と同じ）。
  `html`・`body` の grid 指定は従来どおり無視する。`display: inline-grid` は未対応で、従来どおり通常の流れに置く
  （`@supports (display: inline-grid)` も偽）。
- 対応するプロパティと値（コンテナ）:
  - `grid-template-columns` / `grid-template-rows`: `none`、または空白区切りのトラック。トラックは長さ（`px`・`em`・
    `rem`、単位なしの `0`）・`%`・`fr`・`auto`、および `repeat(<回数>, <トラック>+)`（回数は整数。入れ子の `repeat`・
    `auto-fill`・`auto-fit`・`minmax()`・`fit-content()`・`calc()`・`[行名]`・`min-content`/`max-content` は未対応で、
    これらを含む宣言は丸ごと無視する）。列・行のトラックは合計 `MAX_GRID_TRACKS = 32` まで。超える宣言と負の値は無視する。
    指定のない列は 1 列（`auto`）、指定のない行は `auto`（暗黙の行）。暗黙の列は作らない。
  - `gap` / `row-gap` / `column-gap`: 段6bhと共通（長さ・`%`・`normal`、`gap` は1〜2語の短縮形、負の値は無視）。
  - `justify-items`（横）/ `align-items`（縦）: `stretch`・`normal`・`start`・`flex-start`・`self-start`・`left`・
    `end`・`flex-end`・`self-end`・`right`・`center`（`baseline` は `start` に近似）。既定は `stretch`。
    `left` / `right` は横方向（`justify-items`・`justify-self`）だけに効き、縦方向（`align-items`・`align-self`）では
    不正な値として宣言を無視する（`@supports` も偽）。
- 対応するプロパティと値（アイテム）:
  - `justify-self` / `align-self`（`auto` はコンテナの `justify-items` / `align-items` に従う）、`order`（整数、
    同順位は元の順に自動配置する）。
  - `grid-column` / `grid-row`: `auto`、行番号、`span <数>`、`<行番号> / <行番号>`、`<行番号> / span <数>`
    （行番号は 1 〜 65 の正の整数）。負の行番号・行名・`span` が先頭の2値形・`grid-column-start` などの個別指定・
    `grid-area`・`grid-template-areas`・`grid-auto-flow`・`grid-auto-columns` / `grid-auto-rows`・`justify-content` /
    `align-content` は未対応で、宣言を無視する（`@supports` も偽。詰め込みは行方向に固定）。
- 自動配置は行方向に詰める（行優先・sparse）。まず行・列とも明示されたアイテム、次に行だけ明示されたアイテム
  （その行の最初の空き）、最後に残りを順に置く。列を明示したアイテムは、現在位置より左なら次の行へ送る。
  `span` はコンテナの列数に収まるよう丸め、明示した開始列が列数を超えるときは最後の列に収める（暗黙の列は作らない）。
- 列の幅: `px`・`em`・`rem`・`%`（コンテナ幅の割合）は固定、`auto` はその列の1列分アイテムの自然幅の最大、`fr` は
  残りを比で分ける（アイテムの最小内容幅を下回らない。下回る列は固定して残りを再配分）。`fr` がなく空きがあるとき、
  `auto` の列は空きを等分して広がり、溢れるときは最小内容幅まで縮める。`span` するアイテムは列の幅の決定に使わない。
  固定幅の合計がコンテナ幅を超えても溢れたまま置く。
- 行の高さ: 行はアイテムの中身の高さで決め、`px` はその高さに固定する。`%` と `fr` の行は、コンテナの `height` が確定して
  いるときだけ `height` の割合・余りの配分に使い、確定していないときは `auto`（中身の高さ）として扱う。`height` が確定していて
  余りがあるとき、`fr` の行があれば比で、なければ `auto` の行へ等分して配る。複数行に `span` するアイテムの高さは、
  最後の行が不足分を受け持つ。
- アイテム内の位置揃え: 横は `justify`（`stretch` は `width` が `auto` のアイテムだけがセルの幅になり、それ以外は
  自然幅または `width`）、縦は `align`。`center`・`end` は描画だけを縦にずらし（コピー・検索の行は変えない）、
  `stretch` は `height` が `auto` のアイテムの背景・罫線をセルの高さまで伸ばす。
- 配置の扱い（段6bhの flex と同じ）: 浮動（`float`）と `clear` はアイテムでは無視する。`position: absolute` / `fixed`
  の子はアイテムにせず、コンテナの内容領域を基準に従来どおり置く。`relative` / `sticky` はアイテム内で効く。
  `display:none`・`hidden` のアイテムは配置せず、`visibility:hidden` は場所だけ残す。コピー・検索の行は見えている順
  （上から、同じ高さなら左から）で、アイテムごとに別の行として扱い、内容の集合は通常ページと一致する。
  リンクの位置・フォーカス枠・選択は配置後の位置に合わせる。flex と grid は互いに入れ子にできる。
  拡大率100%・200%で寸法と間隔が比例する。
- `@supports`・`@container style()`: `display: grid`、上記のプロパティと値は真、`inline-grid` と未対応の
  プロパティ・値は偽（`style()` は不明扱いで一致しない）。カスケード・詳細度・`!important`・`var()`・`@media` との関係は
  他のプロパティと同じで、`grid-*` は継承しない。不正な値はその宣言だけを無視し、後続の規則は壊さない。
  `@container style()` では省略時を既定値（`grid-template-*: none`・`justify-items: stretch`・`grid-column`/`grid-row: auto` など）
  として比較する。
- 範囲の限定・上限: 1つのコンテナで格子に置くアイテムは最大 64 個（`MAX_GRID_ITEMS = 64`）で、超えた分は格子の後ろに
  縦に積む。トラックは最大 32 本。計算量は（アイテム数 × 行数）程度に収まり、配置の予算（2秒）の範囲に入る。
  粘着配置・絶対配置の個数上限（`MAX_STICKY = 64` など）はコンテナ内のアイテム全体で共有する。入れ子は既存の枠の
  深さ上限（8）の範囲。`inline-grid`・サブグリッド・`grid-template-areas`（段6bjで対応）・`@layer`・動的疑似クラス・JS/Wasm 有効化・
  サブリソース取得・Cookie は対象外で、上限（全体10秒、転送5回、本文64 KiB、配置2秒、メモリ128 MiB）と信頼境界は
  変えていない。

### 実ページの確認（段6bi）

この実装環境（クラウド実装セッション）は外部への直接接続ができないため、`fetch.fetch` による実ページの
取得は行っていない。固定の試験ページ（`test_stage6bi.py` 35件）で、トラック（長さ・`%`・`fr`・`auto`・`repeat()`）・
`gap`・自動配置と明示配置（行・列・`span`・`order`）・`justify`/`align` の各値・カスケードと `@supports`/
`@container style()` の真偽・既存の配置（flex・float・`position`）との共存・非表示とリンク・拡大率100%・200%・
アイテム数の上限を確認した。従来「grid は無視」と確かめていた `test_stage6at`・`test_stage6bb`・`test_stage6be`・
`test_stage6bh` の期待値は本段に合わせて `inline-grid` へ更新した。関連試験（`test_stage6t`・`test_stage6bc`・
`test_stage6bd`・`test_stage6bf`・`test_stage6bg`・`test_stage6bh`・`test_viewer`）も実行した。
この環境の Tk は文字を1文字ずつ別の Canvas 項目で描くため、変更前の main でも通らない
`test_stage6be.ViewerCanvasTests.test_fixed_and_sticky_scroll_tab_history_resize_zoom` が1件失敗する
（変更前後で同じ失敗）。全量試験は CI に任せる。

## 段6bj　grid 残り補完（`minmax`・`auto-fill`/`auto-fit`・`grid-template-areas`・`justify`/`align-content`）

段6bi の `display: grid` を拡張し、実ページで頻出するレスポンシブ格子・名前付き領域配置・トラック全体の位置揃えを
限定範囲で補完する。

- 対応するプロパティと値（追加・拡張分）:
  - `minmax(<min>, <max>)` トラック（`grid-template-columns` / `grid-template-rows`、`repeat()` 内でも利用可）:
    - `<min>` は長さ（`px`・`em`・`rem`、単位なしの `0`）・`%`・`auto`（`fr` や負の値は不可）。
    - `<max>` は長さ・`%`・`fr`・`auto`（負の値は不可）。`<max>` が `<min>` を下回るときは `<min>` が優先する。
    - 列幅の決定: 固定上限（長さ・`%`）を持つ `minmax` は空きがあれば上限まで均等に伸ばし、次に `fr` 上限のトラックへ
      残りを比で分配する（各トラックの `<min>` を下限に固定して再配分。`minmax(0, 1fr)` は最小内容幅で押し広げない）。
      `fr` がなく空きがあるときは `auto` 上限のトラックが `justify-content: normal` / `stretch` で伸び、溢れるときは
      下限まで縮小する。
    - 行高の決定: 確定した `height` があるときは固定上限・`fr` 上限・`auto` 上限へ配分し、未確定のときは `%` / `fr` 上限を
      `auto` として中身と下限から決める。
  - `repeat(auto-fill, <固定トラック>+)` / `repeat(auto-fit, <固定トラック>+)`:
    - 1つのトラック列に最大1つまで。繰り返し内および同じトラック列の他トラックは固定寸法（長さ・`%`、または少なくとも片側が
      長さ・`%` の `minmax()`）に限定する。`auto`・`fr`・`minmax(auto, 1fr)` だけを含む指定や複数の自動繰り返し、入れ子の
      `repeat()` は不正として宣言を無視する。
    - 繰り返し回数は利用可能幅（行では確定 `height`、未確定なら 1 回）と `gap` から算出する。算出されたトラック数が
      `MAX_GRID_TRACKS = 32` を超える場合は宣言全体を無視せず、32 本以内で切り詰める。
    - `auto-fill` は空のトラックをそのまま残す。`auto-fit` はアイテムが1つも置かれなかった繰り返しトラックを幅 0
      （隣接する `gap` も畳む）として畳み、残りのトラックへ余りを配分・整列する。
  - `grid-template-areas` と `grid-area`:
    - `grid-template-areas`: `none` または引用符で囲んだ行文字列の並び。空白区切りの領域名（大文字小文字を区別する識別子）と
      空セル（`.` または `...` などの連続ドット）を受け付ける。列数不一致・空行・不正文字・非矩形（L字や分離した同名領域）・
      行または列が `MAX_GRID_TRACKS = 32` を超える定義は不正として宣言を無視する。`grid-template-columns` が省略または
      列数不足のときは `grid-template-areas` の列数まで `auto` 列を補う（最大 32 列）。
    - `grid-area`: `auto`、領域名（コンテナの `grid-template-areas` に一致する矩形へ配置。未定義の領域名は自動配置に
      フォールバック）、または `/` 区切りの 2〜4 値短縮形（`<行> / <列> [/ <行終端> [/ <列終端>]]`）を `grid-row`・
      `grid-column` に展開する。後続の `grid-column` / `grid-row` による片側の上書きもカスケードどおり効く。
  - `justify-content` / `align-content`:
    - `justify-content`: `start`・`flex-start`・`left`・`normal`・`end`・`flex-end`・`right`・`center`・
      `space-between`・`space-around`・`space-evenly`・`stretch`（flex では `normal` / `stretch` は従来どおり `start` 扱い）。
    - `align-content`: `start`・`flex-start`・`normal`・`end`・`flex-end`・`center`・`space-between`・
      `space-around`・`space-evenly`・`stretch`（縦軸のため `left` / `right` は不正値として無視し、`@supports` も偽）。
    - grid で余りがあるとき、`normal` / `stretch` は `auto` トラックを伸ばし、`start` / `end` / `center` /
      `space-between` / `space-around` / `space-evenly` はトラックを伸ばさずトラック全体を配置する（`align-content` は
      コンテナの `height` が確定しているとき）。複数トラックにまたがるアイテムは、配分後の隙間も含めたセル幅・セル高に合わせる。
- 未対応（本段でも宣言を無視、`@supports` も偽）:
  - `display: inline-grid`、`grid-auto-flow`、`grid-auto-columns` / `grid-auto-rows`、個別指定（`grid-column-start` 等）、
    負の行番号・行名（`[name]`）・サブグリッド（`subgrid`）・`calc()` トラック・`min-content` / `max-content` / `fit-content()`。
- `@supports`・`@container style()`・カスケード・上限・信頼境界:
  - 対応したプロパティと値（`minmax()`・`repeat(auto-fill/auto-fit)`・`grid-template-areas`・`grid-area`・
    `justify-content: stretch`・`align-content`）は `@supports` で真、`@container style()` で比較可能。未対応・不正値は偽。
  - `grid-template-areas`・`grid-area`・`align-content` は継承しない。`var()`・`@media`・詳細度・`!important` と一貫する。
  - 既存の上限（`MAX_GRID_ITEMS = 64`、`MAX_GRID_TRACKS = 32`、`MAX_STICKY = 64`、`MAX_FLEX_ITEMS = 64`、
    全体10秒、転送5回、本文64 KiB、配置2秒、メモリ128 MiB）と信頼境界は変えていない。

### 実ページの確認（段6bj）

この実装環境（Antigravity Remote Agents）は外部への直接接続ができないため、`fetch.fetch` による実ページの取得は
行っていない。固定の試験ページ（`test_stage6bj.py` 19件）で、`minmax()` の組み合わせ、`repeat(auto-fill/auto-fit)` の
トラック数決定・空列畳み・上限32本での切り詰め、`grid-template-areas` / `grid-area`（`.` 空セル・非矩形等の不正定義無視）、
`justify-content` / `align-content` の各値、カスケードと `@supports` / `@container style()` の真偽一致、段6bi・flex・float・
`position` との共存、非表示と検索・コピー・リンク一覧の一致、拡大率100%・200%、既存上限の維持を確認した。
従来「`minmax`・`auto-fill`・`grid-template-areas`・`grid-area` は未対応」を確かめていた `test_stage6bi.py` の不正値・
`@supports` 試験は、本段でも不正／未対応の形へ更新した。関連試験（`test_stage6bi.py`・`test_stage6bh.py`）も実行し、
全量試験は CI に任せる。

## 段6bk　grid 残り補完2（`inline-grid`・`grid-auto-flow`・`grid-auto-columns`/`rows`・個別指定と負行番号）

段6bi・6bj の `display: grid` をさらに拡張し、実ページで頻出する行内格子・自動配置の方向と密詰め・暗黙トラック寸法・
個別行指定と負の行番号を限定範囲で補完する。

- 対応するプロパティと値（追加・拡張分）:
  - `display: inline-grid`（二語指定 `inline grid` を含む）:
    - 行内に置かれる格子として配置する。`display: grid`（`block grid`）が親の利用可能幅いっぱいに広がり前後に改行が入るのに対し、
      `inline-grid` は `width` 指定がなければ内容・トラック幅に応じた自然幅（shrink-to-fit、行の残り幅を上限）に収縮し、
      前後の行内要素と同じ行に並ぶ。
    - 同じ行の残り幅に収まらない場合は通常の行内要素と同様に次行へ折り返す。行の高さは `max(同一行の文字行高, inline-grid の高さ)` に
      広がり、後続のブロック要素はその下に配置される。`inline-grid` の上端を行の上端（`above` を考慮）に揃え、`text-align` による
      行全体の揃えにも追従する。
    - `flex` / `grid` コンテナの直接の子や、`float` / `position: absolute|fixed` の要素上の `inline-grid` はブロック化して通常の
      格子コンテナとして配置する。`grid` / `inline-grid` の直接の子が `span` 等の非ブロック要素であっても独立した格子アイテムとして扱う。
  - `grid-auto-flow`:
    - `row`・`column`・`dense`・`row dense`・`dense row`・`column dense`・`dense column` に対応（既定は `row` の疎配置）。
    - `order` 昇順でアイテムを処理し、両軸明示のアイテムを先に配置し、次に主軸の反対側のみ明示（`row` は行明示、`column` は列明示）を
      配置、最後に残りを主軸方向へ自動配置する。`dense` 指定時は各アイテムごとに先頭から空きセルを探して手前の隙間を埋める。
    - `column` フローでは1列の行数を `max(1, 明示行数, 既配置最大行数)`（上限 `MAX_GRID_TRACKS = 32`）とし、列方向へ増やして配置する。
  - `grid-auto-columns` / `grid-auto-rows`:
    - 暗黙トラックの寸法として `<トラック>+`（長さ `px`・`em`・`rem`・単位なしの `0`、`%`、`fr`、`auto`、`minmax()`、
      最大 `MAX_GRID_TRACKS = 32` 個）を受け付け、暗黙トラックへ周期的に適用する。`repeat()`・`calc()`・`min-content` /
      `max-content` / `fit-content()`・負の長さ・`minmax(1fr, ...)` 等は不正値として宣言を無視する。
    - `grid-auto-flow: column` または `grid-auto-columns` 指定時は暗黙列を `MAX_GRID_TRACKS = 32` 本まで生成し、上限を超える場合は
      宣言全体を無視せず 32 本で切り詰める（`row` フローかつ `grid-auto-columns` 未指定時は段6bi・6bj 互換として明示列数内にクランプ）。
      暗黙行も最大 32 本で切り詰める。
  - 個別行指定と負の行番号:
    - `grid-column-start`・`grid-column-end`・`grid-row-start`・`grid-row-end` に対応。値として `auto`・非ゼロ整数
      （`-MAX_GRID_LINE..-1` および `1..MAX_GRID_LINE`、`MAX_GRID_LINE = 65`）・`span <正の整数>` を受理する。
    - `grid-column`・`grid-row`・`grid-area` 短縮形も上記 4 つの個別指定へ展開するため、短縮形や `grid-area` の後ろから
      個別指定で片側だけ上書きするカスケードも一貫する。
    - 負の行番号 `-k` は明示グリッドのトラック数 `E`（明示トラック数と領域数の大きい方、0 のときは 1）に対して `E + 2 - k` に解決する。
      解決後が 1 未満（範囲外）のときは線 1 へクランプし、負方向への暗黙トラック追加は行わない。`start`・`end` 両方が数値で
      `end < start` のときは入れ替え、`end == start` のときはスパン 1 とする。`span k / <終端>` は終端から逆算し、`auto / <終端>` は
      直前の 1 トラックへ配置する。上限 32 本を超える指定は 32 本内に切り詰める。
- 未対応（本段でも宣言を無視、`@supports` も偽）:
  - 行名（`[name]`）・サブグリッド（`subgrid`）・`calc()` トラック・`min-content` / `max-content` / `fit-content()`・`display: inline-flex`。
- `@supports`・`@container style()`・カスケード・上限・信頼境界:
  - 対応したプロパティと値（`display: inline-grid` / `inline grid` / `block grid`、`grid-auto-flow`、`grid-auto-columns` /
    `grid-auto-rows`、`grid-column-start`/`end`・`grid-row-start`/`end`、負の行番号を含む短縮形）は `@supports` で真、
    `@container style()` で比較可能。未対応・不正値は偽。
  - `grid-auto-flow`・`grid-auto-columns`・`grid-auto-rows`・個別行指定は継承しない。`var()`・`@media`・詳細度・`!important` と一貫する。
  - 既存の上限（`MAX_GRID_ITEMS = 64`、`MAX_GRID_TRACKS = 32`、`MAX_STICKY = 64`、`MAX_FLEX_ITEMS = 64`、
    全体10秒、転送5回、本文64 KiB、配置2秒、メモリ128 MiB）と信頼境界は変えていない。

### 実ページの確認（段6bk）

この実装環境（Antigravity Remote Agents）は外部への直接接続ができないため、`fetch.fetch` による実ページの取得は
行っていない。固定の試験ページ（`test_stage6bk.py` 12件）で、`inline-grid` の行内配置・収縮幅・折り返し・行の高さと後続要素・
`text-align`、`grid-auto-flow` の `row`/`column`/`dense` と `order`/明示配置の組み合わせ、`grid-auto-columns`/`rows` の各トラック型と
周期適用、個別指定・負行番号・範囲外クランプ・`span` 組み合わせ・短縮形上書き、カスケードと `@supports` / `@container style()` の
真偽一致、段6bi・6bj・flex・float・`position` との共存、非表示と検索・コピー・見出し一覧・リンク一覧の一致、拡大率100%・200%、
既存上限と 32 本切り詰めを確認した。従来 `inline-grid` 等を未対応代表値として検証していた `test_stage6at.py`・`test_stage6ax.py`・
`test_stage6be.py`・`test_stage6bh.py`・`test_stage6bi.py`・`test_stage6bj.py` は本段でも未対応の値へ差し替え、関連試験
（計121件）の通過を確認した。全量試験は CI に任せる。


## 段6bl　grid 残り補完3（行名・`calc()` トラック・`min-content` / `max-content` / `fit-content()`）

段6bi〜6bk の `display: grid` / `inline-grid` に、実ページで頻出する行名・`calc()` によるトラック寸法・内在寸法キーワードを
限定範囲で補完する。`subgrid` は本段でも未対応。

- 対応するプロパティと値（追加分）:
  - 行名（`grid-template-columns` / `grid-template-rows`）:
    - トラックの前後に `[名前]`・`[名前1 名前2]`（複数名）を置ける。`[a] 1fr [b]` のように並べ、同じ線に
      続けて書いた `[a] [b]` はまとめて 1 つの線の名前になる（重複は 1 つに数え、まとめた後の名前が 1 本の線で 16 個を超える宣言は無視する）。名前は大文字小文字を区別する識別子で、`auto`・`span`・`none` などの
      予約語・数字始まり・閉じない括弧は不正（宣言を無視）。
    - `repeat(<整数>, ...)` の中の行名は回数ぶん展開し、継ぎ目の名前は同じ線にまとめる。`repeat(auto-fill|auto-fit, ...)` の中の行名と、
      自動繰り返しを含む宣言の行名は対応外（宣言を無視）。自動繰り返しの 1 回ぶんと他のトラックの合計が `MAX_GRID_TRACKS = 32` を超える宣言も、
      従来どおり無視する（切り詰めない）。
    - 配置側（`grid-column(-start/-end)`・`grid-row(-start/-end)`・`grid-area`）で次の形を使える: `<名前>`、`<整数> <名前>`（同名の線の
      n 番目。負は後ろから）、`span <名前>`、`span <整数> <名前>`（`<名前> <整数>` の順も可）。`grid-column: <名前>` のように終端を省くと
      始端が名前のとき終端も同じ名前になる（`grid-area: a / b` の省略も同様）。
    - 整数なしの `<名前>` は、まず領域名から作る暗黙の線 `<名前>-start`（終端側は `<名前>-end`）を探し、なければ同名の線の最初を使う。
      `grid-template-areas` の領域 `x` は `x-start`・`x-end` の線を暗黙に持つ。
    - `grid-area: <名前>` は領域名が先、同名の線は後（領域と同名の行名があっても領域へ置く）。領域がなければ同名の線で 4 辺を決める。
    - 存在しない名前、序数が同名の線の数を超える指定は `auto`（自動配置）とみなす。`span <名前>` は、もう一方の端が線で、その先（始端側なら手前）に
      同名の線が必要数あればその線までのスパン、なければ `span <整数>`（整数がなければ 1）。もう一方が `auto` のときも同様。
  - `calc()` トラック:
    - `grid-template-columns`/`rows`・`grid-auto-columns`/`rows`・`minmax()` の引数・`fit-content()` の上限・`repeat(auto-fill|auto-fit, ...)` の
      中で使える。長さ（`px`・`em`・`rem`）と `%` の加減算、数との乗除算（`*`・`/`）、括弧、入れ子の `calc()` に対応（括弧 8 段・64 語まで）。
      `+`・`-` の前後には空白が要る。
    - 次は不正で、宣言だけを無視する: ゼロ除算、長さ同士の乗算、長さと数の加減算、`fr` を含む式、空の式、`+`/`-` の前後に空白がない式、
      長さだけ（`%` を含まない）で結果が負になる式、桁あふれで有限でなくなる式（`inf`・`nan` になるもの）。
    - `%` を含む式は、列では格子コンテナの内容幅、行では高さが確定しているときの高さを基準に、配置時に長さへ直す。結果が負なら 0 に切り上げる。
      行で高さが確定しないときの `%` を含む式は `auto` 扱い。
  - 内在寸法キーワード:
    - `min-content`・`max-content`・`fit-content(<長さ|%|calc()>)` を、トラック寸法と `minmax()` の引数（`fit-content()` を除く）に使える。
      `grid-auto-columns`/`rows` でも使える。`repeat(auto-fill|auto-fit, ...)` の中は、`minmax()` の引数を含めて不可（宣言を無視）。
    - 列: `min-content` は中身の最小幅（折り返せる限り縮めた幅）、`max-content` は 1 行に並べた幅、`fit-content(L)` は
      `min(max-content, max(min-content, L))`。いずれも `auto` と違い余りで伸びない。幅が足りないときは最小幅まで縮む。
      `minmax(min-content, X)` などは `auto` と同じく中身の幅から上限 X まで広がる。幅の計測は既存のテキスト計測（`natural_width`）を使う。
    - 行: `min-content`・`max-content` は中身の高さ（折り返し後）、`fit-content(L)` は `min(中身の高さ, L)`（`%` は高さが確定したときだけ）。
    - 中身の計測に使うのは、そのトラックだけを占める（スパン 1 の）アイテムだけ。複数トラックにまたがるアイテムは従来の `auto` と同じく計測に含めない。
- 上限: 行名・`calc()`・内在寸法を含む宣言で生成するトラックが `MAX_GRID_TRACKS = 32` を超えるときは、宣言全体を無視せず 32 本で切り詰める
  （名前は 33 本の線まで）。切り詰めたあとに続く語も検査し、不正な語があれば宣言を無視する。これらを含まない従来の宣言（`1fr 1fr ...` の 33 本以上、`repeat(33, ...)`）は従来どおり宣言ごと無視する。
  `MAX_GRID_ITEMS = 64`・`MAX_STICKY = 64`・`MAX_FLEX_ITEMS = 64`・全体10秒・転送5回・本文64 KiB・配置2秒・メモリ128 MiB は変えていない。
- 未対応（宣言を無視し、`@supports` も偽）: `subgrid`、`repeat(auto-fill|auto-fit, ...)` の中の行名・内在寸法、`grid-template` 短縮形、
  `fit-content()` を `minmax()` の引数にすること。（`fit-content()` を `minmax()` の引数にすること以外は段6bn で対応した。）
- `@supports`・`@container style()`・カスケード:
  - 上記の行名・`calc()`・内在寸法・名前つきの配置指定は `@supports` で真、`@container style()` で比較できる。不正値・未対応は偽。
  - 宣言の扱い（詳細度・出現順序・`!important`・`@media`・継承しない）は段6bi〜6bk と同じ。行名と配置側の名前は大文字小文字を保つ
    （それ以外のキーワードは大文字小文字を区別しない）。
  - 段6bi〜6bk の配置（固定・`%`・`fr`・`auto`・`minmax()`・`auto-fill`/`auto-fit`・領域・自動/明示配置・`span`・`order`・`justify`/`align`・
    `inline-grid`・`grid-auto-flow`・個別指定・負行番号）、float・`position`・flex・表・リスト・行内要素・リンク・非表示、
    検索・コピー・見出し・リンク一覧、拡大率100%・200%は変えていない。信頼境界（HTTPS のみ、プライベート／ループバック／リンクローカル拒否、
    HTTP 転送拒否、サブリソース・Cookie なし、JS 既定無効、隔離、WebMCP 読み取り専用）は変えていない。

### 実ページの確認（段6bl）

この実装環境（クラウド実装セッション）は外部へ直接接続できないため、`fetch.fetch` による実ページの取得は行っていない。固定の試験ページ
（`test_stage6bl.py` 27件）で、行名の定義・名前参照・序数（負を含む）・複数名・存在しない名前と範囲外の auto 扱い・`span <名前>`・
領域名と同名の線の優先順位・暗黙の `-start`/`-end`・行方向の名前・大文字小文字の区別、`calc()` の演算と不正式の無視・負値の 0 切り上げ・
拡大率追従・`minmax()`/`grid-auto-*`/`repeat(auto-fill, ...)` 内の `calc()`・行（高さ確定／未確定）、`min-content`/`max-content`/`fit-content()` の
列幅・行高・`minmax()` 内・`grid-auto-*`、32 本での切り詰めと従来宣言の上限超過、6bi〜6bk の配置・`inline-grid`・flex・float・`position` との共存、
`@supports` / `@container style()` の真偽一致、カスケード、非表示と検索・コピー・見出し一覧・リンク一覧の一致、拡大率100%・200%を確認した。
従来 `min-content`・`max-content`・`fit-content()` を未対応代表値として検証していた `test_stage6bj.py`・`test_stage6bk.py` の期待は、
未対応の値（`subgrid`・`fit-content(1fr)`・閉じない `[main` など）へ差し替えた。全量試験は CI に任せる。

