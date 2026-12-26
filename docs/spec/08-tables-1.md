# 表の表示（1）

> この文書は、以前README.mdにあった段ごとの対応範囲と未対応事項の記録を、内容を変えずに移したものです。入口は[README.md](../../README.md)、段番号からの索引は[docs/spec/README.md](README.md)を参照してください。関係する節だけを検索して読んでください。

## 段6br　`vertical-align` 残り補完（行内要素・`inline-block` 等のベースライン揃え・表セル内 `vertical-align`）

これまで無視していた `vertical-align` を、実ページで頻出する行内配置・行内の箱のベースライン揃え・表セルの上下揃えに限って補完する。`vertical-align` を使わない既存ページの表示は変えない。

- 対応する値:
  - キーワード: `baseline`・`top`・`middle`・`bottom`・`text-top`・`text-bottom`・`sub`・`super`（大文字小文字を区別しない）。
  - 長さ・`%`・計算式: `px`・`em`・`rem`（1em/1rem = 16px）・単位なしの `0`・`%`（要素自身の `line-height` に対する割合）・`cq*`・`calc()` / `min()` / `max()` / `clamp()`（正はベースラインより上、負は下へ移動）。
  - 不正な値（`center`・`auto`・`normal`・単位なしの非ゼロ・`10fr`・複数語・長さを返さない `calc(10)` 等）はその宣言だけを無視し、同じ規則の後続宣言・後続要素を壊さない。
- 行内要素と行内の箱（`inline-block`・`inline-table`・`inline-flex`・`inline-grid`）:
  - 行内に `vertical-align` 指定（`baseline` の明示を含む）がある行では、文字サイズ `s` の下端をベースライン（行送り `lh` のうち上側 `s`、下側 `lh - s`）とするモデルで行高と上下位置を計算する。`top` / `bottom` は他要素で行高を決めた後に 2 パスで行ボックスの上端・下端に揃える。
  - `inline-block`・`inline-flex`・`inline-grid` のベースラインは最後のテキスト行のベースライン、`inline-table` は最初のテキスト行のベースラインとする。`overflow: hidden` / `clip` またはテキスト行がない箱は箱のマージン下端をベースラインとする。
  - `vertical-align` は非継承。ブロック要素への指定は無視し、行内の箱や表セルの指定も中身へ引き継がない（行内要素の入れ子では親の行内要素と一緒に移動する）。`<sub>` / `<sup>` に `vertical-align` を明示すると既定の上下付きシフトを上書きする。
  - 行の高さ・後続行・後続ブロックへの影響を一貫させ、拡大率 100%・200% の両方で比例追従する。`line-height`・`text-align` との組み合わせを保つ。
  - 既存互換のため、`vertical-align` を 1 つも指定しない行は従来の配置（箱の上端揃え等）を維持する。
- 表セル（`td` / `th`）内の `vertical-align`:
  - `top`・`middle`・`bottom`・`baseline` に対応する（表セルに `sub` や長さ等を指定した場合は `baseline` 扱い）。
  - `middle` は行高とセル高の差の半分、`bottom` は差の全量だけ描画位置を下げる。`baseline` は同じ行の `baseline` 対象セル（未指定セルを含む）の 1 行目ベースラインの最大値に揃え、はみ出しがあれば行高を広げて次行と重ならないようにする。
  - 論理行頭（`y`）は維持するため、コピー・検索・罫線の整合を壊さない。
- 未対応:
  - `vertical-align` を指定しない行での `inline-block` / `inline-table` 等の暗黙ベースライン揃え（既存ページ互換のため未指定行は従来表示を維持）、`line-height` のフォント固有メトリクス（x-height・ascent/descent）による厳密計算、`rowspan` をまたぐ複数行セル全体の中央・下揃え、`vertical-align: first` / `last` 等の拡張構文。
- `@supports`・`@container style()`・カスケード・上限・信頼境界:
  - 対応するキーワード・長さ・`%`・`calc()`・`var()` は `@supports` で真、`@container style()` で比較できる（省略時は既定値 `baseline` として比較）。未対応・不正値は偽。
  - 詳細度・出現順序・`!important`・CSS 変数 `var()`・`@layer`・`@media` は他のプロパティと同じ。
  - 非表示（`display: none`・`visibility: hidden`・`hidden`）は表示対象にせず、検索・コピー・見出し一覧・リンク一覧・リンク（`a`）の動作を壊さない。
  - 既存上限（`MAX_GRID_ITEMS = 64`・`MAX_GRID_TRACKS = 32`・`MAX_FLEX_ITEMS = 64`・`MAX_STICKY = 64`・`MAX_LAYERS = 64`・全体 10 秒・転送 5 回・本文 64 KiB・配置 2 秒・メモリ 128 MiB）と信頼境界（HTTPS のみ・プライベート／ループバック／リンクローカル IP 拒否・HTTP 転送拒否・サブリソースなし・Cookie なし・JS 既定無効・隔離維持・WebMCP 読み取り専用維持）は変えていない。

### 実ページの確認（段6br）

この実装環境（Antigravity Remote Agents）は外部への直接接続ができないため、`fetch.fetch` による実ページの取得は行っていない。固定の試験ページ（`test_stage6br.py` 19 件）で、行内要素の `baseline` / `top` / `middle` / `bottom` / `text-top` / `text-bottom` / `sub` / `super`・長さ・`%`・`calc()`・`line-height` 組み合わせ・入れ子・ブロック非適用、`inline-block` / `inline-table` / `inline-flex` / `inline-grid` のベースライン揃え（枠線・複数行・空箱・`overflow: hidden`）・上下揃え、表セル（`td` / `th`）の `top` / `middle` / `bottom` / `baseline` と行高拡張、カスケード（`var()`・`!important`・`@layer`）・`@supports`・`@container style()` の真偽一致・不正値無視、`vertical-align` 未使用ページの互換性、非表示・リンク・検索・コピー・拡大率 100%/200%・既存上限と配置時間を確認した。関連試験（`test_stage6bo`・`test_stage6bp`・`test_stage6bq`・`test_stage6bk`・`test_stage6bm`・`test_tables`・`test_stage6z`・`test_stage6aa`）も実行し、全量試験は CI に任せる。

## 段6bs　表の部品 `display` 残り補完（`table-row`・`table-cell`・行グループ・`table-caption` の限定対応）

段6bp で未対応としていた表の部品の `display` を、実ページで使われる範囲に限って補完する。表の部品 `display` を使わない既存ページの表示は変えない。

- 対応する値（6 種）:
  - `table-row-group`（`tbody` 相当）・`table-header-group`（`thead` 相当）・`table-footer-group`（`tfoot` 相当）・`table-row`（`tr` 相当）・`table-cell`（`td` 相当）・`table-caption`（`caption` 相当）。
- 動作:
  - `div`・`span` 等の非表要素に指定した場合、既存の表配置（`<table>` 要素の配置）へ接続し、行・セル・区切り線・行グループの並び替え（`table-header-group` → `table-row-group` → `table-footer-group`）・キャプション（先頭に太字）として配置する。
  - `display: table`（`block table` を含む）の中に表の部品があるときは、表全体の収縮幅・`width`・`margin: auto`・枠線（セル内への二重描画なし）を保ったまま表配置へ接続する。表の部品を含まない `display: table` は段6bp と同じく収縮幅ブロックのまま。`display: inline-table`（`inline table` を含む）内の表の部品も行内の箱の中で表配置する。
  - 匿名表オブジェクトの限定生成: 親に `display: table` がない連続する `table-cell` や `table-row` 等は暗黙の表（および暗黙の行）にまとめて配置し、表部品間の空白・改行では分断しない。同じ親レベルに通常要素や非空白テキストが現れたら暗黙の表を閉じる。`table-row` や行グループ直下の非表部品要素・非空白テキストは暗黙のセルに包む。
  - セルの寸法・折り返し・拡大率・`vertical-align`: 既存の表と同じ文字幅ベースの列幅配分・折り返しを行い、拡大率 100%・200% の両方で追従する。`table-cell` の `padding` / `border` / `background-color` / `height` は反映し、`margin` は無視する。段6br の表セル内 `vertical-align`（`top` / `middle` / `bottom` / `baseline`）も同様に動作し、子要素へ漏れない。
  - 適用外（ブロック化・既存優先）: `flex` / `grid` コンテナの直接の子、`float`、`position: absolute` / `fixed`、`html`・`body`、既存の HTML 表要素（`table`・`thead`・`tbody`・`tfoot`・`tr`・`td`・`th`・`caption`）。
- 未対応:
  - `table-column`・`table-column-group`（段6bs 時点では宣言を無視。段6bt で対応）。
  - CSS 仕様の厳密な匿名表オブジェクト生成規則全般（中間ラッパーを跨ぐ結合等）、列幅の明示指定（`table-layout: fixed`・`<col>` 相当の幅指定・`border-collapse` / `border-spacing`。段6bt で限定対応）、`colspan` / `rowspan` 相当のセル結合、HTML 表要素（`td`・`tr` 等）への `display` 上書き。
- `@supports`・`@container style()`・カスケード・上限・信頼境界:
  - `@supports` と `@container style()` は対応 6 種で真、`table-column`・`table-column-group`・不正値（`table-bogus`・`block table-cell` 等）は偽。不正値はその宣言だけを無視し、同じ規則の後続宣言・後続要素を壊さない。
  - 詳細度・出現順序・継承・`!important`・CSS 変数 `var()`・`@layer`・`@media` は他のプロパティと同じ。
  - 非表示（`display: none`・`visibility: hidden`・`hidden`）の要素は表示対象にせず、検索・コピー・見出し一覧・リンク一覧・リンク（`a`）の整合を保つ。
  - 既存の上限（`MAX_TABLE_DEPTH = 8`・`MAX_SPAN = 1000`・`MAX_GRID_ITEMS = 64`・`MAX_GRID_TRACKS = 32`・`MAX_FLEX_ITEMS = 64`・`MAX_STICKY = 64`・`MAX_LAYERS = 64`・全体 10 秒・転送 5 回・本文 64 KiB・配置 2 秒・メモリ 128 MiB）を適用・維持し、信頼境界（HTTPS のみ・プライベート／ループバック／リンクローカル IP 拒否・HTTP 転送拒否・サブリソースなし・Cookie なし・JS 既定無効・隔離維持・WebMCP 読み取り専用維持）も変えていない。HTML `<table>` と CSS 表の混在入れ子でも `MAX_TABLE_DEPTH = 8` を超えない。

### 実ページの確認（段6bs）

この実装環境（Antigravity Remote Agents）は外部への直接接続ができないため、`fetch.fetch` による実ページの取得は行っていない。固定の試験ページ（`test_stage6bs.py` 16 件）で、`div`・`span` への `table-row` / `table-cell` / `table-row-group` / `table-header-group` / `table-footer-group` / `table-caption`、`display: table`（`margin: auto`・枠線非重複）および `display: inline-table` との組み合わせ、匿名表・匿名行・匿名セル、折り返しと拡大率 100%/200%、段6br 表セル内 `vertical-align` との組み合わせ、`table-column` / `table-column-group` と不正値の無視、`@supports`・`@container style()` の真偽一致、カスケード（`var()`・`!important`・`@layer`）、flex/grid/float/position でのブロック化、非表示・リンク・見出し・検索・コピー、入れ子上限 `MAX_TABLE_DEPTH = 8` と処理時間を確認した。従来 `table-cell`・`table-row` を未対応の代表値として検証していた `test_stage6at.py`・`test_stage6ax.py`・`test_stage6be.py`・`test_stage6bh.py`・`test_stage6bi.py`・`test_stage6bj.py`・`test_stage6bk.py`・`test_stage6bm.py`・`test_stage6bo.py`・`test_stage6bp.py` の期待は `table-column`・`table-column-group` へ差し替え、関連試験の通過を確認した。全量試験は CI に任せる。



## 段6bt　表残り補完2（列要素・`table-layout`・`border-collapse` / `border-spacing` の限定対応）

表の列幅と罫線まわりの指定を、実ページで使われる範囲に限って解釈します。これらを使わない表の表示は変わりません。表は文字の升目で並べるため、幅は 1 字（本文の 1 文字分）単位へ丸めます。

- 列幅の指定（`<col>`・`<colgroup>`）:
  - `<col>` の `width`（CSS の `width` が優先。属性は `100`（px）と `30%`）と `span`、`<colgroup>` の `span` と `width`（子の `<col>` があれば、子だけが列の指定になる）。長さは `px`・`em`・`rem`・`%`・`calc()`。不正な値（負・不正な文字列など）は幅の指定なしとして扱い、他の列を壊さない。
  - 既定（`table-layout: auto`）では、列要素の幅は列の最小幅（内容がそれより広ければ内容が優先）。割合は表の使える幅に対する比。表より多い列要素は無視。`display: none` の `<col>` は数えない。
- `display: table-column` / `table-column-group`:
  - `div`・`span` 等に指定すると、段6bs の CSS 表（`display: table` 等）の列・列グループとして、`<col>` / `<colgroup>` と同じ列幅の指定になる（グループは、子の列が無ければ 1 列分）。内容（テキスト・列以外の子要素・`::before` / `::after`）は表示しない（表の外に置いても表示しない）。`display: none` の列グループ内の列は数えない。
- `table-layout`: `auto`（既定）と `fixed`。
  - `fixed` では、列要素の幅、なければ先頭行のセルの `width`（CSS または `width` 属性。`colspan` 付きのセルは対象外）から列幅を決め、指定のない列は残りの幅を等しく分ける（内容の広さで決めない）。指定が 1 つもなければ `auto` と同じ。合計が表の幅を超えるときは既存の縮小規則に従う。`auto` ではセルの `width` は使わない。
- `border-collapse` / `border-spacing`:
  - `border-spacing` は 1 値（縦横共通）または 2 値（横 縦）で、`px`・`em`・`rem` の非負の長さ（4096px で打ち切る）。横は列の間隔（字数。最小 1 字。各列に最低 1 字は残るよう、列が多いときは間隔を縮める）、縦は行の間の高さ（行の高さ単位に丸める。行のない表では効かない）に反映する。`border-collapse` と `border-spacing` は継承する。
  - `border-collapse: collapse` のときは `border-spacing` を無効にする（隣り合うセルの罫線の重ね合わせ描画は行わない）。`separate`（既定）では `border-spacing` を使う。
  - 不正な値（負・`%`・3 値以上・単位なしの 0 以外・未対応の単位）はその宣言だけを無視する。
- 上限（本段で追加）: 列要素による列の指定は表ごとに 64 列まで（`MAX_COLS`。超える分は無視）。既存の上限（`MAX_TABLE_DEPTH = 8`・`MAX_SPAN = 1000`・`MAX_GRID_ITEMS`・`MAX_GRID_TRACKS`・`MAX_FLEX_ITEMS`・`MAX_STICKY`・`MAX_LAYERS` など）と、全体 10 秒・転送 5 回・本文 64 KiB・配置 2 秒・メモリ 128 MiB は変えていません。
- 未対応: 列要素への背景・罫線の描画、隣り合うセルの罫線の重ね合わせ（`border-collapse: collapse` の罫線の統合）、`table-layout: fixed` での表自身の `width` に基づく配分（段6bv で対応）、行・行グループ・セルの `height` による固定配置（段6bv で `px` の `height` に対応。段6bu で `empty-cells`・`caption-side`・行・列の `visibility: collapse` に対応）。内容の自然な幅（`display: table` の収縮幅など）は、`<col>` の `px` 指定を反映し、`%` は 0 として扱う。
- `@supports` と `@container style()`: 対応した書き方（`table-layout: auto|fixed`、`border-collapse: collapse|separate`、`border-spacing` の 1〜2 値、`display: table-column` / `table-column-group`）は真、未対応・不正な値は偽。段6br・段6bs の表セル内 `vertical-align`・表の部品 `display`、`colspan` / `rowspan`・キャプション・行グループの並べ替え、`@layer`・カスケード（`var()`・`!important`）とも組み合わせられる。
- 信頼境界は変えていません（HTTPS のみ・サブリソースなし・Cookie なし・JS 既定無効・WebMCP 読み取り専用）。

### 実ページの確認（段6bt）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6bt.py` 72 件）で確認しました。`<col>`・`<colgroup>`・CSS の列、`table-layout`、`border-spacing` / `border-collapse`、不正値の無視、`@supports`・`@container style()` の真偽、`var()`・`@layer`・`!important`、拡大率 100%・200%、既存の表（`colspan`・`rowspan`・キャプション・行グループ・セル内 `vertical-align`・入れ子・flex・`inline-table`）、非表示の表が検索とリンクに出ないことを扱います。従来、未対応の代表値として `table-column` / `table-column-group` を使っていた既存の試験（6at・6ax・6be・6bh・6bi・6bj・6bk・6bm・6bo・6bp・6bs）は、`ruby-base-container` / `ruby-text-container` へ差し替えました。

## 段6bu　表残り補完3（`empty-cells`・`caption-side`・`visibility: collapse` の限定対応）

段6bt の未対応だった `empty-cells`・`caption-side`・`visibility: collapse`（行・行グループ・列・列グループ）を限定的に対応します（`test_stage6bu.py`）。

- `empty-cells: show`（既定）/ `hide`:
  - 継承する。表・行グループ・行・セルのどこに指定してもよく、セル自身の指定が最優先。`border-collapse: collapse` の表では無視する（`separate` のときだけ有効）。
  - 文字セルの描画の近似として、`hide` の空セルでは、そのセルの左の区切り（`│`）を描かない。背景色・個別の罫線はこのビューアではセル単位で描かないため、対象は区切りだけ。
  - 「内容のないセル」: 内容が無い、空白だけ、子要素があっても文字・画像・罫線・入れ子の表・開閉部分・行内の箱が無いもの。`&nbsp;` は本ビューアでは他の空白と同じく畳まれるため空として扱う（CSS の仕様とは異なる近似）。画像（`alt` 文字）・`<hr>`・入れ子の表を含むセルは空ではない。
- `caption-side: top`（既定）/ `bottom`:
  - 継承する。表（または `display: table`）かキャプション（`<caption>`・`display: table-caption`）に指定する。キャプションが複数あるときは最後のキャプションの指定を使う。`bottom` では行の後ろに置く（列が収まらず縦並びに切り替わる表でも後ろに置く）。
  - 論理値（`block-start`・`block-end`・`inline-start`・`inline-end`）・`left`・`right` と不正な値は対応せず、その宣言だけを無視する。
- `visibility: collapse`:
  - 行（`<tr>`・`display: table-row`）・行グループ（`<thead>`・`<tbody>`・`<tfoot>`・`display: table-*-group`）に自身で指定すると、その行を詰めて表示しない（`display: none` と同じく、中のテキスト・リンクは検索・コピー・見出し一覧・リンク一覧に出さない）。行グループに指定すると中の行をすべて詰める。詰めた行・行グループの子孫に `visibility: visible` があっても表示しない。
  - 列（`<col>`・`display: table-column`）・列グループ（`<colgroup>`・`display: table-column-group`）に指定すると、その列を詰める（幅を取らず、列の区切りも置かない）。列グループの指定は子の列にも及ぶ。詰めた列にだけあるセルは表示しない。詰めた列をまたぐ `colspan` のセルは、残った列だけにまたがる。詰めた列の `width` は幅に数えない。
  - 表（`<table>`・`display: table`）自身や、行・列以外（セル・ブロック・行内要素）への指定は、従来どおり `hidden` 相当（場所を保つ。子孫の `visibility: visible` で再表示できる）のまま。親が `collapse` のとき、子の `collapse` の指定は `hidden` 相当。
  - 詰めた行をまたぐ `rowspan` のセルは、書かれた行数のまま次の行へ伸びる（詰めた行の分は縮めない）。列の詰め込みは、列が収まらず縦並びに切り替わった表では行わない。幅の再配分は既存の列幅の規則（自然な幅・`table-layout`）に従い、ブラウザと完全には一致しない。
- `@supports` と `@container style()`: `empty-cells: show|hide`・`caption-side: top|bottom`・`visibility: collapse` は真、論理値・不正な値は偽。不正な値はその宣言だけを無視し、後続の規則・要素を壊さない。`var()`・`@layer`・`!important` とも組み合わせられる。`@container style(visibility: collapse)` は `collapse` 指定の要素にだけ一致する（`hidden` とは区別する）。
- 既存の表示（`colspan`・`rowspan`・キャプション・行グループの並べ替え・セル内 `vertical-align`・段6btの列要素・`table-layout`・`border-collapse` / `border-spacing`・`inline-table`・flex・grid）は、これらの指定を使わないページでは変わらない。拡大率 100%・200% の両方で追従する。
- 範囲外で気づいた点（修正せず報告）: `display: table` の収縮幅はキャプションの幅を数えないため、狭い表に長いキャプションを置くと 1 字ずつ折り返す（`caption-side` に関係なく従来から。段6bv で対応）。
- 上限は変えていません（`MAX_TABLE_DEPTH = 8`・`MAX_SPAN = 1000`・`MAX_COLS = 64`・`MAX_GRID_ITEMS`・`MAX_GRID_TRACKS`・`MAX_FLEX_ITEMS`・`MAX_STICKY`・`MAX_LAYERS` など。全体 10 秒・転送 5 回・本文 64 KiB・配置 2 秒・メモリ 128 MiB）。信頼境界も変えていません（HTTPS のみ・サブリソースなし・Cookie なし・JS 既定無効・WebMCP 読み取り専用）。

### 実ページの確認（段6bu）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6bu.py` 45 件）で確認しました。空セルの区切り、キャプションの上下、行・行グループ・列・列グループの詰め込み、`colspan` / `rowspan` との組み合わせ、不正値の無視、`@supports`・`@container style()` の真偽、`var()`、拡大率 100%・200%、詰めた行のテキスト・リンクが検索・リンク一覧に出ないこと、既存の表の配置が変わらないことを扱います。段6bt の未対応の代表値の試験（`empty-cells:hide`・`caption-side:bottom`）は、対応済みでない値（`empty-cells:weird`・`caption-side:inline-start`）へ差し替えました。

## 段6bv　表残り補完4（段6bu の指摘修正・キャプション幅・`table-layout: fixed` の表 `width`・行/セルの `height`）

段6bu のレビュー（軽微な指摘 3 件）の修正と、段6bt・段6bu で残した表まわりの未対応を限定的に補います（`test_stage6bv.py`）。

- 段6bu の指摘の修正:
  - 縦並びに切り替える判定は、`visibility: collapse` で詰めた列のうち、セルの列の範囲内にある分だけを引いて数える（セルの列より後ろにある詰めた列で上限が膨らまない）。
  - CSS 表の匿名セル（`display: table-row` の中の、表のセルではない要素を包む暗黙のセル）にも `empty-cells` を設定し、`hide` の空セルでは区切りを描かない。
  - 列グループを `visibility: collapse` にしたときは、子の列が `visibility: visible` でも列グループの指定を優先して詰める。`<col>`（HTML）と `display: table-column`（CSS）で同じ扱いにそろえた。
- `display: table` / `inline-table` の収縮幅にキャプションの幅を数える。狭い表に長いキャプションを置いても 1 字ずつ折り返さない（`caption-side: top` / `bottom` のどちらも）。内容の幅よりキャプションが広いときは、表の幅がキャプションに合う（列は従来どおり内容の幅）。
- `table-layout: fixed` の表自身の `width`:
  - `<table>` に `width`（`px`・`%`・`calc()` など既存の幅指定の対応範囲）が指定されているとき、その幅を使い、列要素・先頭行のセルの `width` がない列で等分する（列に幅の指定があれば、残りを指定のない列で等分する。従来と同じ）。`width` が `auto`・未指定のときは従来どおり、使える幅が基準で、幅の指定が 1 つもなければ `auto` と同じ。`table-layout: auto` では表の `width` で列を配分しない。
  - 未対応: `min-width` / `max-width` との組み合わせによる配分、列幅の合計が表の幅に満たないときの余りの配分、`display: table`（CSS 表）の表自身の `width` による配分（段6bw で限定的に対応）。
- 行・行グループ・セルの `height`（`px`・`calc()` など確定する値）:
  - HTML の `<tr>`・`<thead>` 等・`<td>` と、CSS の `display: table-row` / 行グループ / `table-cell` の `height` で行の高さを決める。行の高さは、行・行グループ・セルの `height` と中身の高さのうち最も高いもの（中身が指定の高さを超えるときは切り捨てず、行を伸ばす）。`%` の `height` は従来どおり、基準の高さが決まらないため無視する。拡大率 100%・200% の両方で追従する。
  - `vertical-align`（`top` / `middle` / `bottom`）は、`height` を指定した行・セルでは、指定した高さではなく中身の高さで揃える（指定した高さの中で下・中央に寄る）。`height` を指定していないセルは従来どおり。
  - `visibility: collapse` で詰めた行の `height` は数えない。
  - 未対応: `table` 自身の `height` による行への配分、`rowspan` を跨ぐ行の高さの按分、`height` 属性（`<td height="60">`）（段6bw で限定的に対応）。
- `@supports` と `@container style()`: 本段で新しく解釈する値はない。`height`・`width`・`table-layout` の既存の対応した書き方は真、未対応・不正な値は偽で、不正な値はその宣言だけを無視し後続の規則を壊さない。
- 既存の表示（`colspan`・`rowspan`・キャプション・行グループの並べ替え・セル内 `vertical-align`・段6btの列要素・`border-collapse` / `border-spacing`・段6buの `empty-cells` / `caption-side` / `visibility: collapse`・`inline-table`・flex・grid）は、これらの指定を使わないページでは変わらない。上限（`MAX_TABLE_DEPTH = 8`・`MAX_SPAN = 1000`・`MAX_COLS = 64`・`MAX_GRID_ITEMS`・`MAX_GRID_TRACKS`・`MAX_FLEX_ITEMS`・`MAX_STICKY`・`MAX_LAYERS` など。全体 10 秒・転送 5 回・本文 64 KiB・配置 2 秒・メモリ 128 MiB）と信頼境界（HTTPS のみ・サブリソースなし・Cookie なし・JS 既定無効・WebMCP 読み取り専用）は変えていない。

### 実ページの確認（段6bv）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6bv.py` 28 件）で確認しました。指摘 3 件の修正、キャプション幅（`display: table`・`inline-table`・上下・拡大率）、固定配置の表 `width`（`px`・`%`・`calc()`・列要素との併用・未指定）、行・行グループ・セルの `height`（HTML・CSS・`vertical-align`・`%`・拡大率・詰めた行）、不正値の無視、`@supports`・`@container style()` の真偽、既存の表の配置が変わらないこと、詰めた行・非表示の行が検索に出ないことを扱います。

