# aspect-ratio・内在寸法と表の寸法

> この文書は、以前README.mdにあった段ごとの対応範囲と未対応事項の記録を、内容を変えずに移したものです。入口は[README.md](../../README.md)、段番号からの索引は[docs/spec/README.md](README.md)を参照してください。関係する節だけを検索して読んでください。

## 段6dp　aspect-ratio・内在寸法残り補完24（grid 列の内在寸法トラックとアイテムの指定幅）

### 対応範囲

- grid の列トラック `auto` / `min-content` / `max-content` / `fit-content(<長さ>)`（`minmax()` の内在寸法側・`fr` の下限を含む）が、アイテムの `width`・`min-width`・`max-width`（通常の長さ・em など）を数えるようにした。従来は文字の内在幅だけで決まり、指定幅のアイテムが隣の列へはみ出して重なっていた（幅 300px の `auto 1fr` に `width:50px`・枠線 2px のアイテムを置くと、隣のアイテムが左 20 から始まっていた）。
- アイテムが列へ寄与する外寸は、`width` があれば内容の幅の代わりに `width` ＋枠線・padding、`max-width` があればそれで抑え、`min-width` が `max-width` に勝つ（CSS と同じ）。最小例では auto 列が 54px（`min-width:80px` では 84px）になり、隣のアイテムは左 54（84）から始まる。`min-content` / `max-content` / `fit-content(100px)` 列も同様で、fit-content は上限と最小寸法のうち大きい方になる既存規則どおり。
- 同じ列に複数のアイテムがあるときは最大の外寸で決まる。`justify-content: start` では固定列が auto 列の直後に置かれる（既定の `normal` で auto 列が余りを吸収する現行の分布は変えない）。同じ外寸を `width`・`min-width`・`em` 等で与えても列幅・文字行の折り返しが一致する。

### 現行維持

`fr` 列（`minmax(<長さ>, <fr>)` を含む）の下限はアイテムの指定幅を数えず、従来どおり内容の最小幅だけで決める。文字だけ・padding だけのアイテムの列幅（半角 10 文字で 164px、padding:20px で 60px）、行方向の auto トラック、fr の配分、gap、`minmax()` の基本形、`@supports` の受理範囲は変えない。`%` の寸法と内在寸法キーワード（`max-content` など）の `width` は、トラック寸法の算出時に基準がないため従来どおり数えない。aspect-ratio・上下限の基準、段6dj〜6do のはみ出し配置、表・セルの挙動は変えない。上限（MAX_*）と信頼境界は変更しない。既存試験の期待値の差し替え: 段6dd〜6dl の「grid のトラック寸法は対象外」を固定していた試験で、`auto auto` 列の `width:96px` の列が 266 → 184 になる箇所（段6dd・6de・6df・6dg・6di・6dj・6dl の `second_column`、段6dd の `width:240px` は 266 → 256）と、段6dh `test_grid` の `auto auto` 列の `min-width:400px`（B が 150 → 400）を差し替えた。段6de・6df の grid 補助関数は、暗黙の auto 列が指定幅に合わせて広がるため、セル（300px）からのはみ出しを調べる試験では列幅を `300px` に固定した（試験の意図は変えていない）。

### 未対応

- `%` の `width` や内在寸法キーワードの `width` を列トラックへ反映すること（基準が配置後に決まるため）。
- 表・セル・表の部品の内在幅、折り返す列方向 flex、左端より左の描画は対象外のまま。

## 段6dq　aspect-ratio・内在寸法残り補完25（grid fr 列の自動最小値と指定幅）

### 対応範囲

- grid の `fr` 列（`1fr`、`minmax(auto, 1fr)`、`minmax(min-content, 1fr)`、`minmax(max-content, 1fr)`）の自動最小値が、アイテムの `width`・`min-width`・`max-width`（通常の長さ・em など）を数えるようにした。段6dp では `fr` 列の下限は指定幅を数えない従来のままにしていたため、指定幅のアイテムが隣の列へはみ出して重なっていた（幅 300px の `1fr 1fr` に `width:200px`・枠線 2px のアイテムを置くと、隣のアイテムが左 150 から始まっていた）。
- 列の最小値はアイテムの外寸（段6dp と同じ数え方: `width` があれば内容の幅の代わり、`max-width` で抑え、`min-width` が `max-width` に勝つ）。最小例では `1fr 1fr` の隣のアイテムが左 204 から始まる（`min-width:200px`、`minmax(auto, 1fr)` でも同じ。残りの列が縮む）。外寸が fr 配分以下なら配分どおり（`width:100px` で左 150）。`1fr 2fr` で最小値が配分を超えるときは、最小値を確保した列を除いた残りを fr で配分する。
- 同じ列に複数行のアイテムがあるときは最大の外寸で最小値が決まる。同じ外寸を `width`・`min-width`・`em` 等で与えても列幅が一致する。

### 現行維持

明示した下限の `minmax(50px, 1fr)` は指定幅で広がらない（従来どおり）。通常の `1fr 2fr` 配分、gap、内容の最小幅（長い文字で左 304）、段6dp の内在寸法列、行方向トラック、`@supports` の受理範囲は変えない。`%` の `width` と内在寸法キーワードの `width` は従来どおり数えない。表・セル、左端より左の描画は変えない。上限（MAX_*）と信頼境界は変更しない。

既存試験の期待値の差し替え: 段6dh `test_grid` の `1fr 1fr` 列の `min-width:400px`（B が 150 → 400。`auto auto` 列は段6dp で 400 に差し替え済み）。

### 未対応

- `%` の `width` や内在寸法キーワードの `width` を列トラックへ反映すること。
- 表・セル・表の部品の内在幅、折り返す列方向 flex、左端より左の描画は対象外のまま。

## 段6dr　aspect-ratio・内在寸法残り補完26（表セルの指定幅と自動レイアウトの列幅）

### 対応範囲

- 自動レイアウト（既定の `table-layout:auto`）の表で、セルの指定幅 `width`（通常の長さ・em・calc() 等、`width` 属性を含む）が列の優先幅になるようにした。従来は `min-width` や `col` 要素の `width` は列幅を決めるのに、セルの `width` だけ取りこぼしていた（枠線 2px・`width:200px` のセルの次のセルが左 48 から始まっていた）。最小例では次のセルが左 208 から始まり、`min-width:200px` の場合と一致する（`width:100px` では左 112、`th`・`display:table-cell` でも同じ）。
- 同じ指定幅を `width:200px`・`width:12.5em`・`min-width:200px` で与えても列幅は一致する。指定幅は `max-width` で抑えられ、`min-width` が `max-width` に勝つ。指定幅より内容が広い場合は内容が勝ち、指定幅が内容より小さい場合に列が内容の幅より縮むことはない。同じ列に複数行のセルがある場合は最大の指定幅で列幅が決まる。収縮幅（inline-table 等）でも指定幅を数える。

### 現行維持

`table-layout:fixed`、`col` 要素の幅、`%` の `width`（表幅 300px・`width:50%` で次のセル左 208 のまま）、colspan セルの配分、caption は従来どおり。内在寸法キーワードの `width` は数えない。不正な宣言だけを無視し、後続の規則は壊さない。grid・flex・aspect-ratio・内在寸法キーワードの挙動は変えない。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

既存試験の期待値の差し替え: 段6bt `test_auto_ignores_cell_width`（自動配置でセルの `width:64px` を無視する期待値）を `test_auto_uses_cell_width` へ差し替え（次のセル左 32 → 80）、同段 `test_css_table_cell_width_in_fixed_layout` の自動配置側の期待値も同じく差し替えた（左 32 → 80）。

### 未対応

- `%` の `width` や内在寸法キーワードの `width` を自動レイアウトの列幅へ反映すること（基準が循環するため）。
- 表・セル・表の部品全体の内在幅、折り返す列方向 flex、左端より左の描画は対象外のまま。

## 段6ds　自動レイアウトの表の colspan セルの指定幅

### 対応範囲

- 自動レイアウト（既定の `table-layout:auto`）の表で、`colspan` セルの指定幅 `width`（通常の長さ・em・calc()・cq 単位・`width` 属性）と `min-width` を、またがる列へ配分する。段6dr では単一列セルの指定幅だけが列幅を決め、`colspan` セルは取りこぼされていた（指定しても内容幅まで縮んでいた）。
- 配分は「またがる列の幅の合計（列間隔を含む）が指定幅に足りない分だけ」を、またがる列へ均等に足す（余りは左の列から 1 字ずつ多く）。列幅は 1 字（16px）単位なので、最小例（`colspan="2"` に `width:200px`）の次の行の 2 つ目のセルは左 112（列 6 字・列間隔 1 字・列 5 字を足すと指定幅の 12 字）になる。`colspan="3"` の `width:300px` では 3 つ目・4 つ目が左 112・224。
- `max-width` で抑え、`min-width` が `max-width` に勝つ規則は段6dr と同じ。`width` がなく `min-width` だけの指定も数える。px 等価（`width`・`min-width`・em・`width` 属性）で列幅が一致する。
- またがる列がすでに指定幅以上（内容や単一列セルの指定幅が広い）ならそちらが勝ち、列は縮まない。同じ列に複数の `colspan` セルがあるときは、足りない分を順に足すため最も大きい要求で決まる。収縮幅（flex・入れ子の表の幅の見積もり）でも同じ規則で数える。

追補（レビュー指摘）: 同じ区間（同じ列・同じ span）の要求は最大値に集約してから配る（小さい要求や行順で端数が左の列へ累積しない）。列の `max-width` に達した列には配らず、不足分は余地のある他の列へ回す。`width` を数えられない（0・`%`・キーワード）ときも、絶対値の `min-width` は数える。

### 現行維持

`table-layout:fixed`、`col` 要素の幅、`%` の `width`、内在寸法キーワードの `width`、caption、単一列セルの指定幅（段6dr）、またがるセルの内容による列の決め方は従来どおり。grid・flex は変えない。上限（MAX_*）と信頼境界は変更しない。

既存試験の期待値の差し替え: 段6dr `test_colspan_and_caption_are_unchanged` の `colspan` セル（`width:200px`）の行の期待値 (64, 32, 64) → (208, 112, 208)。

### 未対応

- `%` の `width`・内在寸法キーワードの `width` の列幅への反映、表・セル・表の部品全体の内在幅、`table-layout:fixed` の `colspan` セルの配分（従来どおり）。
- 折り返す列方向 flex、左端より左の描画は対象外のまま。

## 段6dt　表幅確定時の自動レイアウトの表セルの width:%

### 対応範囲

- 自動レイアウト（既定の `table-layout:auto`）の表で、表の幅が確定している場合（表の `width` が長さ、または `%` で祖先から確定する場合）、セルの `width` の `%` を表の内寸から換算して列幅へ反映する。単一列セルと `colspan` セルの両方。段6dr（通常の長さ）・段6ds（`colspan`）で取りこぼしていた `%` の続き。
- 幅 300px の表で `width:50%` のセルの次のセルは左 272（等価な `width:150px`・`min-width:50%` と一致）、`width:25%` は左 256（`width:75px` と一致）。`colspan` セルの `width:50%` も等価な `width:150px` と同じ位置になる。表の `width:80%` の中や入れ子の表（祖先で確定する幅）でも、表の内寸の `%` として換算される。
- `max-width` で抑え、`min-width` が `max-width` に勝つ規則、指定幅より広い内容・単一列セルの指定幅が勝つこと、同じ列の最大の要求で決まること、`colspan` の配分（段6ds）は、長さの指定と同じ。

### 現行維持

表の幅が確定していない（`auto`・未指定）ときは基準が循環するため、`%` は従来どおり数えない。`table-layout:fixed`、`col` 要素の幅、`min-width` / `max-width` の `%`（段6bx）、内在寸法キーワードの `width`、caption、grid・flex は変えない。上限（MAX_*）と信頼境界は変更しない。

既存試験の期待値の差し替え: 段6dr `test_percent_and_keyword_widths_are_not_counted` の、表の幅 300px・セルの `width:50%` の次のセル（208 → 272）。

### 未対応

- 表の幅が `auto` のときの `%`、内在寸法キーワードの `width` の列幅への反映、表・セル・表の部品全体の内在幅。
- grid の `%`、折り返す列方向 flex、左端より左の描画は対象外のまま。

## 段6du　表要素自体の width: min-content / max-content / fit-content

### 対応範囲

- 自動レイアウト（既定の `table-layout:auto`）の表要素自体（`<table>` と `display:table` / `inline-table`）の `width:min-content` / `max-content` / `fit-content`（引数なし）を、`div` などのブロックと同じ仕組みで、表の幅（列幅の合計）へ反映する。段6cu では表の `width` の内在寸法キーワードを `auto` と同じに丸めていた（無指定・`min-content`・`max-content`・`fit-content` が全て同じ配置）。
- `min-content`: 表の幅は、各列の最小内容幅（空白と全角文字で折り返せる最長の語。`div` の `min-content` と同じく語の直後の空白を含む）の合計と列間隔になる。等価な長さ指定（最小例では `width:176px`）と同じ配置で、2 列目は無指定より左から始まり、各列は最長語まで縮んで折り返す。
- `max-content`: 折り返さず各セルが 1 行になる幅（各列の最大内容幅の合計）。利用できる幅を超えるときは、`div` の `max-content` と同じく利用できる幅で抑える。
- `fit-content`: `min(max-content, 利用できる幅)`。ただし最小内容幅（`min-content`）より狭くならない。
- `display:table` / `inline-table` の表と、左右 `margin:auto` の表（表の収縮幅の箱）も同じく解決する。`table-layout:fixed` の表は `min-content` でもキーワードを使わず、従来どおり（auto と同じ）。
- 表を縮める再配分でも、折り返せない内容（`white-space:nowrap`・`word-break:keep-all` の日本語・行内の箱）を持つ列は、その最小内容幅を下限に保つ（均等に縮めると隣の列と重なるため）。通常の文字の途中で折り返せる内容は従来どおり。
- 最小内容幅の計測のため、`measure()` に最小内容幅の計測（`least`）を加え、`natural_width()` の表の測定（flex アイテムの縮小の下限など）にも使う。`colspan` セル・`width` 指定のあるセル（段6dr〜6dt）・入れ子の表・caption も同じ規則で数える。

### 現行維持

セルの `width` の内在寸法キーワード、caption・表の部品（thead 等）の内在幅、`fit-content(<長さ>)`、`min-width` / `max-width` の内在寸法キーワード、`table-layout:fixed`、`width:auto`・長さ・`%` の表幅は変えない。grid・flex・左端より左の描画も変えない。上限（MAX_*）と信頼境界は変更しない。

既存試験の期待値の差し替え: 段6cu `test_other_contexts_treat_the_keyword_as_auto` の表（`width:min-content` は auto と同じ → 最小内容幅まで縮む [1, 1, 113, 43]。`max-content` / `fit-content` は収まるので auto と同じ）、段6db `test_excluded_boxes`・段6dc `test_table_parts_stay_auto`・段6dd〜6dl（6dd・6de・6df・6dg・6di・6dj・6dl）の「表・セルは対象外」の試験・段6dh `test_table_parts` の表要素自体の `width:min-content`（auto と同じ → 縮む）。表の `min-width` / `max-width` の内在寸法キーワードとセルのキーワードは従来どおり。

### 未対応

- セル・caption・表の部品の内在幅、`fit-content(<長さ>)`、`min-width` / `max-width` の内在寸法キーワード、`table-layout:fixed` への反映。
- 表のセルは文字単位で折り返すため、`min-content` の表の折り返しは長さ指定（`width:<合計>`）と同じ位置になる（語単位の折り返しは未対応）。

## 段6dv　自動レイアウトの表の上下限と width:fit-content(<長さ>)

### 対応範囲

- 自動レイアウトの表自身（`<table>`、`display:table`、`display:inline-table`）の `min-width` / `max-width` に `min-content`、`max-content`、`fit-content` を指定できる。段6du で測る列幅の合計と列間隔から最小・最大内容幅を求め、下限と上限が競合した場合は下限を優先する。
- `fit-content` の上下限は利用できる幅を、`width:fit-content(<長さ>)` は引数を、最小内容幅から最大内容幅の範囲に収める。引数の長さ・割合と `@supports` の判定は段6cv と共通。`auto`、`fr`、負の長さ、空の括弧などはその宣言だけを無視する。
- `test_stage6dv.py` に試験を追加。既存の `test_stage6cv.py` は表の上下限を対応するキーワード幅と比較し、`test_stage6du.py` は表の `width:fit-content(100px)` の期待値を無指定から最小内容幅へ変更した。

### 現行維持・未対応

- 表の無指定・`auto`・長さ・割合・引数なしキーワードの幅、長さ・割合の上下限、列幅の配分規則は従来どおり。セル・caption・表の部品、`table-layout:fixed` への反映、表の上下限の引数付き `fit-content()`、高さ側の拡張は対象外。
- `MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。

## 段6dw　自動レイアウトの表自身の min-width / max-width: fit-content(<長さ>)

### 対応範囲

- 自動レイアウトの表自身（`<table>`、`display:table`、`display:inline-table`）の `min-width:fit-content(<長さ>)` と `max-width:fit-content(<長さ>)` を、段6dv の `width:fit-content(<長さ>)` と同じ解決（引数の長さ・割合を、段6du で測る最小内容幅から最大内容幅の範囲に収める）で、表の列幅の合計の下限・上限へ反映する。`min-width` と `max-width` が競合したら `min-width` が勝つ。引数なしキーワード・長さ・割合の上下限と組み合わせても、等価な長さ指定と同じ配置になる。
- 引数の構文と `@supports` の判定は段6cv・段6dv と共通。`auto`、`fr`、負の長さ、単位なしの数、空の括弧、複数の値などはその宣言だけを無視する。
- `colspan` セル、セルの `width`、`col`、入れ子の表、左右 `margin:auto`、`display:table` / `inline-table` も段6dr〜6dv の規則と矛盾しない。
- 既存試験の期待値の差し替え: 段6dv `test_unchanged` の表の `max-width:fit-content(220px)`（無指定と同じ → `width:400px` との併用で 220px 相当に抑える）、段6db `test_excluded_boxes`・段6dc `test_table_parts_stay_auto`・段6dd・6de の表自身の `max-width:fit-content(<長さ>)`（無指定と同じ → 上限が効く。セルの指定は従来どおり）。`test_stage6dw.py` で固定。
- 表自身では、数値の `min-width` を `max-width` の内在寸法（`fit-content(<長さ>)`・引数なしキーワード）による上限より優先する（`min-width` が勝つ）。

### 現行維持・未対応

- 表の無指定・`auto`・長さ・割合・引数なしキーワード・`width:fit-content(<長さ>)` の幅、長さ・割合・引数なしキーワードの上下限、`table-layout:fixed`、caption、セルの幅は変えない。
- 未対応: セル・caption・表の部品の内在幅、`table-layout:fixed` への反映、高さ側の拡張。
- `MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。

## 段6dx　自動レイアウトの表のセルの width: min-content / max-content / fit-content / fit-content(<長さ>)

### 対応範囲

- 自動レイアウト（既定の `table-layout:auto`）の表のセル（`td`・`th`・`display:table-cell`）自身の `width:min-content` / `max-content` / `fit-content`（引数なし）/ `fit-content(<長さ>)` を、`div` などのブロックと同じ仕組み（段6cu・6cv）で解決する。従来は auto と同じに丸めていた（実測: 最小例の `aaaa bbbb` のセルで、4 種類とも無指定と同じ 1 行・次のセル左 178）。
- 解決した幅は、セルの `width` に等価な長さを与えた場合（段6dr）と同じ配置になる。`min-content` は最長語（区切りの空白を含む）、`max-content`・`fit-content` は折り返さない幅、`fit-content(<長さ>)` は `min(最大内容幅, max(最小内容幅, 引数))`。最小例では `min-content` が `width:80px`（`aaaa` と `bbbb` の 2 行）、`max-content` が `width:148px`、`fit-content(100px)` が `width:104px`（`aaaa b`・`bbb`）と一致する（枠線 2px の分だけ外寸が広い）。
- 引数の構文・不正値（`auto`・`fr`・負の値・単位なしの数・空の括弧・複数の値）と `@supports` の判定は段6cv と共通。不正な宣言だけを無視し、後続の規則を壊さない。
- `colspan` セル、`th`、`col` 要素・他のセルの `width`、セルの長さの `min-width` / `max-width`、入れ子の表、表幅が確定している表、左右 `margin:auto`、`display:table` / `inline-table` でも、等価な長さ指定と同じ配置になる。列の幅は段6dr〜6du と同じく内容の幅より縮まない。

### 現行維持

- セルの `width:auto`・無指定・長さ・`%`、セルの `min-width` / `max-width` の内在寸法キーワード、表自身のキーワードと上下限（段6du〜6dw）、`table-layout:fixed`（キーワードを数えない）、caption、表の部品（行・行グループ・列）は従来どおり。
- 既存試験の期待値の差し替え（セルの `width` の内在寸法キーワードを auto と同じとしていた期待）: 段6cu `test_table_cells_and_parts_treat_the_keyword_as_auto`（等価な長さ指定と一致へ）、段6du `test_cell_keywords_caption_and_min_max_keywords_are_unchanged`、段6dc `test_table_parts_stay_auto`、段6dh `test_table_parts`（セルの `width:min-content` は変わるようになった。行・行グループ・caption・上下限キーワードは従来どおり）。`test_stage6dx.py` で固定。
- `MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。

### 未対応

- セルの `min-width` / `max-width` の内在寸法キーワード、caption・表の部品の内在幅、`table-layout:fixed` への反映、高さ側の拡張。
- 利用できる幅から他列の優先幅と列間隔を引いた残りを `fit-content`（引数なし）の基準にすること。現状はセルの置かれる列幅（ブロックと同じ定義）を基準にする。

## 段6dy　自動レイアウトの表のセルの min-width / max-width: min-content / max-content / fit-content / fit-content(<長さ>)

### 対応範囲

- 自動レイアウト（既定の `table-layout:auto`）の表のセル（`td`・`th`・`display:table-cell`）自身の `min-width` / `max-width` の `min-content` / `max-content` / `fit-content`（引数なし）/ `fit-content(<長さ>)` を、セルの内容の最小・最大内容幅（段6du・6dx の計測と同じ定義）から長さへ換算し、段6bx・6dr〜6ds の長さの `min-width` / `max-width` と同じ仕組みで列幅の下限・上限へ反映する。従来は auto と同じに丸めていた（実測: 最小例の `aaaa bbbb` のセルで `max-width:min-content` / `max-content` / `fit-content` / `fit-content(100px)` が全て無指定と同じ 1 行・次のセル左 178）。
- セルの中身の折り返し幅は、段6cv のブロックと同じ仕組み（枠の内在寸法）で解決する。`min-content` は最長語（区切りの空白を含む）、`max-content` は折り返さない幅、`fit-content(<長さ>)` は `min(最大内容幅, max(最小内容幅, 引数))`、`fit-content`（引数なし）はセルを置く列の幅を基準にする。最小例では `max-width:min-content` が `max-width:88px`、`max-width:max-content` が `max-width:160px`、`fit-content(100px)` が `100px` と一致する。
- `min-width` と `max-width` が競合したら `min-width` が勝つ。`colspan` セルの `min-width`（段6ds の配分）、`width`（長さ・キーワード）の指定がある他のセル・`col` 要素、入れ子の表、表幅が確定している表、左右 `margin:auto`、`display:table` / `inline-table` も、等価な長さの上下限と同じ配置になる。引数の構文・不正値と `@supports` の判定は段6cv と共通（不正な宣言だけを無視）。

### 現行維持

- セルの `width`（`auto`・無指定・長さ・`%`・キーワード。段6dx）、セルの長さ・`%` の `min-width` / `max-width`、表自身のキーワードと上下限（段6du〜6dw）、`table-layout:fixed`（キーワードを数えない）、caption、表の部品（行・行グループ・列）は従来どおり。
- 既存試験の期待値の差し替え（セルの上下限の内在寸法キーワードを auto と同じとしていた期待）: 段6dv `test_unchanged`（セルの `max-width:min-content`）、段6dw `test_fixed_cells_captions`（セルの `max-width:fit-content(100px)`）、段6dx `test_other_widths_and_bounds`（セルの `max-width:min-content`）、段6dc `test_table_parts_stay_auto`（セルの `max-width:fit-content(40px)`）。`test_stage6dy.py` で固定。広げるだけで効かない `min-width`（内容の最大幅以下のキーワード）は従来と同じ配置のまま。
- `MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。

### 未対応

- caption・表の部品の内在幅、`table-layout:fixed` への反映、高さ側の拡張。
- `fit-content`（引数なし）の基準を「表の利用可能幅から他列の優先幅と列間隔を引いた残り」とすること（現状はセルを置く列の幅）。
- 列そのものを最小内容幅へ縮めること（段6dr の規則: 指定幅は列を広げるだけ）。

## 段6dz　自動レイアウトの表のセルの fit-content（引数なし）の利用できる幅

### 対応範囲

- 自動レイアウト（既定の `table-layout:auto`）の表のセル（`td`・`th`・`display:table-cell`）自身の `width` / `min-width` / `max-width` の `fit-content`（引数なし）の「利用できる幅」を、従来の「セルを置く列の幅」（`width`）・「表の幅」（`min-width` / `max-width` の列の上下限）から、**表の幅（列間隔を除く）から対象列以外の列の優先幅を引いた残り**へ直した。解決値は従来どおり `min(最大内容幅, max(最小内容幅, 利用できる幅))`。
- 着手前の実測（幅320の包含ブロック、41字の長い列と12字の短い列の2列）: `width:fit-content` は無指定と同じ（列の縮小配分の取り分で折り返す）。段6dz では短い列が優先幅を保ち、対象のセルが残り幅で折り返す。等価な長さ（`width:<長さ>`・`max-width:<長さ>`・`min-width:<長さ>`）を与えた対照例と、折り返し・列幅・次のセルの位置が一致する。
- 「他の列の優先幅」は、各列の最大内容幅に、セルの `width`・`min-width` / `max-width`・`col` 要素の指定を段6dr〜6dy の規則で反映したもの（`%` は表の幅が確定しているときだけ段6dt と同じに換算）。内容は枠線・余白を含む外寸で数え、列間隔は列ごとに 1 回だけ引く（表の幅から先に除いてある）。`box-sizing:border-box` のセルは等価な長さ指定（段6dy の換算）と同じ。
- 実装: 列の幅を求める一連の処理（`arrange`）を、対象のセルを除いた従来の基準で 1 回、続いて利用できる幅（`Cell.fit`）を設定してもう 1 回行う。内在寸法の解決（`intrinsic_resolver`）は、配置の間だけ設定する `IntrinsicWidth.fit` を包含幅の代わりに使う。

### 現行維持

- 基準が循環する配置: 複数の列に同時に `fit-content`（引数なし）のセルがあるとき、`colspan` のセルの `fit-content`（引数なし）、表自身の `width`・`min-width`・`max-width` が内在寸法キーワードのとき、`table-layout:fixed`。従来どおり（無指定と同じ）。
- 入れ子の表を収縮幅で測る間（親セルの内容幅が未確定）は、従来どおり最大内容幅を基準にする（配置のときに初めて本段の基準になる）。
- `fit-content(<長さ>)`・`min-content`・`max-content`、セルの長さ・`%` の指定、表自身のキーワード・上下限（段6du〜6dw）、caption は変えない。表が幅に収まるときも従来どおり。
- `MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。

### 未対応

- caption・表の部品の内在幅、`table-layout:fixed` への反映、高さ側の拡張。
- 長さの `min-width` と内在寸法キーワードの `max-width` が競合するとき、セルの中身の折り返しはキーワードの上限が勝つ（段6cv・6dy からの既存の挙動で、CSS では `min-width` が勝つ。表自身は段6dw で直し済み）。
- 複数の列に同時に `fit-content`（引数なし）があるときの、互いの優先幅を使った循環の解決。

## 段6ea　自動レイアウトの表のセルの長さの min-width と内在寸法キーワードの max-width の競合

### 対応範囲

- 自動レイアウト（既定の `table-layout:auto`）の表のセル（`td`・`th`・`display:table-cell`）で、長さ・`%`・`calc()` の `min-width` と、内在寸法キーワードの `max-width`（`min-content` / `max-content` / `fit-content` / `fit-content(<長さ>)`）が競合するとき、CSS どおり `min-width` が勝つ（上限が下限より小さいときは、上限を下限と同じ値として扱う）。セルの中身の折り返しと列幅・次のセルの位置が、等価な長さ指定（`min-width:<長さ>; max-width:<同じ長さ>`）と一致する。
- 着手前の実測（幅320の包含ブロック、41字の長い列と12字の短い列の2列、枠線2px）: `min-width:160px; max-width:fit-content`（キーワードの解決値は96px）は、列幅・次のセルの位置は下限に従い（x=178。等価な長さ指定と同じ）、セルの中身だけがキーワードの上限の幅（9行）で折り返していた（等価な長さ指定は5行）。`min-content` / `fit-content(40px)` は14行、`max-content`（解決値が下限未満になる短い内容）も同様に中身が上限で折り返していた。ViewerError にはならない。
- 実装: ブロックの配置で、セル自身の内在寸法の上限（`max-width`）を適用した後に、長さの `min-width` を再び適用する（段6dw が表自身に行っているのと同じ規則をセルへ）。`box-sizing:border-box`・padding・入れ子の表・`display:table` / `inline-table` も同じ経路で一致する。

### 現行維持

- キーワードの解決値が下限以上のときは、従来どおりキーワードの上限が効く（下限と等しい例・下回らない例を、解決した上限値の長さ対照例と一致で固定）。
- 逆向きの競合（キーワードの `min-width` と長さの `max-width`）、長さ同士・キーワード同士の競合、表自身の上下限（段6dw）、`width` が長さの `min-width` と競合する場合の `width` 側の扱い、`table-layout:fixed`、caption、高さ側、複数の列に同時に `fit-content`（引数なし）があるときの循環は変えない。
- 既存試験の期待値の差し替えはない（セルの長さの `min-width` と内在寸法キーワードの `max-width` の競合を固定した既存試験はなかった）。
- `MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。

### 未対応

- caption・表の部品の内在幅、`table-layout:fixed` への反映、高さ側の拡張。
- 複数の列に同時に `fit-content`（引数なし）があるときの、互いの優先幅を使った循環の解決。

## 段6eb　自動レイアウトの表のセルの内在寸法キーワードの min-width と長さの max-width の競合（現行維持の固定）

### 対応範囲

- 自動レイアウト（既定の `table-layout:auto`）の表のセル（`td`・`th`・`display:table-cell`）で、内在寸法キーワードの `min-width`（`min-content` / `max-content` / `fit-content` / `fit-content(<長さ>)`）と、長さ・`%`・`calc()` の `max-width` が競合するとき、すでに CSS どおり `min-width` が勝つ（キーワードの解決値が上限より大きいとき、上限は下限と同じ値として扱う）ことを、実測のうえ試験（`test_stage6eb.py`）で固定した。実装（`kagami.py`）は変更していない。
- 着手前の実測（幅320の包含ブロック、41字の長い列と12字の短い列の2列、枠線2px。値は「長い列の行数 / 次のセルの x」）: `min-width:fit-content; max-width:40px` は 9 行 / 114、等価な長さ指定 `min-width:96px; max-width:40px` も 9 行 / 114（一致）。`min-width:min-content; max-width:40px` は 14 行 / 82。`min-width:fit-content(120px); max-width:60px` は 6 行 / 146 で、`min-width:120px; max-width:60px` と一致。`min-width:max-content; max-width:80px` は全文が1行（次のセルは x=688）で、`max-width` は効かない。上限だけの `max-width:80px` は 11 行 / 98。ViewerError にはならない。
- 対照例との一致: `min-content` / `fit-content` を解決値（px。雛形ごとに実測）に置き換えた `min-width:<解決値>; max-width:<同じ上限>` と、列幅・折り返し・次のセルの位置が一致する（上限が解決値より小さい例・等しい例・大きい例、上限が長さ・`calc()`・`%` の例、`max-content` は `min-width:max-content` だけの場合と一致）。`td`・`th`・`display:table-cell`、表の `width:100%`・`margin:auto`、`display:inline-table`、入れ子の表、`box-sizing:border-box`、padding、`width` が加わる場合、宣言順が逆の場合で確認。
- 原因（なぜ既に一致しているか）: 中身の幅は、長さの `min-width` と `max-width` を先に適用し、その後にセル自身のキーワードの `min-width` を適用するため、キーワードの下限が常に上限に勝つ。列幅も段6dy の上下限（下限を優先）で同じ。

### 現行維持

- 段6ea の向き（長さの `min-width` とキーワードの `max-width`）、長さ同士・キーワード同士の競合、表自身の上下限（段6dw）、`width` と上下限の関係、`table-layout:fixed`、caption、高さ側、複数列同時 `fit-content`（引数なし）の循環は変えない（実装を変えていないので、上下限の組み合わせと7種類の雛形の着手前後の比較は同一）。
- `MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。既存試験の期待値の差し替えはない。

### 未対応

- caption・表の部品の内在幅、`table-layout:fixed` へのキーワードの反映（`table-layout:fixed` では、セルのキーワードの `min-width` と長さの `min-width` で配置が異なる）、高さ側の拡張。
- 複数の列に同時に `fit-content`（引数なし）があるときの、互いの優先幅を使った循環の解決。

## 段6ec　table-layout:fixed の表の先頭行のセルの内在寸法キーワード（min-width / max-width）

### 対応範囲

- `table-layout:fixed` の表（`display:table` を含む）の先頭行のセル（`td`・`th`・`display:table-cell`）の `min-width` / `max-width` の内在寸法キーワード（`min-content` / `max-content` / `fit-content` / `fit-content(<長さ>)`）を、長さの `min-width` / `max-width`（段6bx）と同じく、列幅とセルの中身の折り返しへ反映する。等価な長さ指定（キーワードの解決値）の対照例と、列幅・折り返し・次のセルの位置が一致する。段6ea・6ebの競合規則（`min-width` が勝つ）も固定配置で同じ。
- 着手前の実測（幅320の包含ブロック、`table-layout:fixed; width:300px`、41字の長い列と12字の短い列の2列、枠線2px。値は「結果の行数 / 次のセルの x」）: `min-width:fit-content; max-width:40px` は 42 行 / x48（キーワードの下限が無視され、上限だけが効いていた）、`min-width:max-content` は 7 行 / x160（無指定と同じ）、`max-width:min-content` も 7 行 / x160（無指定と同じ）。等価な長さ指定 `min-width:96px; max-width:40px` は 10 行 / x112、`max-width:56px` は列幅・折り返しが狭まる。ViewerError にはならない。
- 実装: 固定配置のセルから外していた内在寸法のうち、`width` のキーワードだけを外し（従来どおり auto と同じ）、`min-width` / `max-width` のキーワードは残す（`cell_style`）。`fit-content`（引数なし）の「利用できる幅」は、段6dz の規則（表の幅から他の列の幅を引いた残り）を先頭行のセルに適用する。固定配置では、対象の列が広がると他の列が押し縮められるので、対象のセル自身の上下限（内在寸法・長さ）を外した固定配置の列幅から他の列の幅を求める。結果として、`fit-content` は固定配置の列幅（雛形によらず、幅320の例で 137px 相当）になり、`min-width:fit-content` だけでは配置が変わらず、`min-width:fit-content; max-width:40px` は `min-width:137px; max-width:40px` と一致する。
- `table-layout:fixed` で表の `width` が auto のときは自動配置と同じ扱い（従来から）で、キーワードも自動配置と同じ配置になる。

### 現行維持

- `width` の内在寸法キーワード（段6dx）は、固定配置では従来どおり auto と同じ。2 行目以降のセルのキーワードは、列幅を決めず（長さと同じく）セルの中身の幅だけに効く。表自身の上下限、caption、高さ側、複数の列に同時に `fit-content`（引数なし）がある循環は変えない。
- 自動レイアウトは変えない。上下限・`width` の組み合わせ（29種）と、自動配置・固定配置それぞれ7種類の雛形を着手前後で総当たり比較し（667通り）、変わったのは固定配置のキーワードの `min-width` / `max-width` を含む 49 通り（7雛形 × 7指定）だけだった。
- `MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。

### 仕様の差分・既存試験の期待値の差し替え

- 固定配置のセルの `min-width` / `max-width` の内在寸法キーワードが反映される（従来は無視）。差し替えた既存試験: 段6dy `test_fixed_layout_ignores_the_keywords`（`min-width:fit-content` 以外は配置が変わる）、段6dz `test_fixed_layout_and_caption`（表の `width` が auto の固定配置は自動配置と同じ配置）、段6eb `test_fixed_layout_own_table_and_caption`（`min-width:fit-content; max-width:40px` が 42 行 / x48 から 7 行 / x160 へ。`min-width:137px; max-width:40px` と一致）。

### 未対応

- caption・表の部品の内在幅、`width` の内在寸法キーワードの固定配置への反映（列幅の決め方の定義が要る）、高さ側の拡張。
- 2 行目以降のセルのキーワードを列幅へ反映すること（固定配置では先頭行だけが列幅を決める）。
- 複数の列に同時に `fit-content`（引数なし）があるときの、互いの優先幅を使った循環の解決。

## 段6ed　セルの fit-content(<長さ>) の余白・枠線換算（仕様確認と現行維持の固定）

### 対応範囲

- 表のセル（`td`・`th`・`display:table-cell`）の `min-width` / `max-width: fit-content(<長さ>)` の余白（padding）・枠線（border）換算を仕様で確認し、現行が仕様どおりであることを試験（`test_stage6ed.py`）で固定した。実装（`kagami.py`）は変更していない。
- 仕様根拠: CSS Sizing 4 §3.2 で `fit-content(<length-percentage>)` は `min(max-content, max(min-content, stretch(<length-percentage>)))`。CSS Box Sizing 3 §3.3 で、`box-sizing` の影響を受ける値には素の `<length-percentage>` だけでなく `fit-content()` のような関数記法の中の値も含まれ、`content-box` では内容寸法、`border-box` では外寸になる。CSS Tables 3 §3.8.2 でも、セルの `width` / `min-width` / `max-width` は `box-sizing` に応じて余白・枠線を差し引いた値で列の内在幅へ入り、外寸は余白・枠線を加えたものになる。
- 着手時の実測（41字の長い列と12字の短い列の2列、`padding:8px` のセル。値は「結果の行数 / 次のセルの x」）: 自動配置で `max-width:fit-content(64px)` は 12 行 / x=96、`max-width:64px` は 15 行 / x=80、`max-width:80px`（余白16px分だけ大きい長さ）は対象セルの折り返しと次のセルの位置が `fit-content(64px)` と一致する。固定配置（`table-layout:fixed; width:320px`）でも同じ。`min-width:fit-content(128px); max-width:64px` は 8 行 / x=160 で、`min-width:144px; max-width:64px` と一致する。ViewerError にはならない。
- `box-sizing:border-box` では引数が外寸なので、同じ数値の長さ指定と一致する。余白・枠線がないセルでも同じ数値の長さ指定と一致する。引数が最小内容幅より小さいときは式どおり最小内容幅で止まる（`max-width:fit-content(32px)` は `max-width:min-content` と一致し、`max-width:32px` のような切り詰めはしない）。`calc()` の引数も同じ換算になる。
- `width` 側の `fit-content(<長さ>)` は段6dx で長さ指定と一致済みであることを切り分けて確認した（固定配置では従来どおり無視される）。セル以外の箱（`div` 等）も仕様どおりで、引数と長さ指定が同じ基準になる。

### 現行維持

- 同じ数値の長さ指定との外寸のずれ自体は残る。原因は `fit-content` 側ではなく、段6by 以来セルの長さの `min-width` / `max-width` を列幅そのもの（padding・border を含む外寸）として扱う近似の側にある。長さ指定側を仕様どおり内容寸法へ換算すると、枠線のあるセルの上下限全般の列幅が変わり影響範囲が大きいため、本段では変えず範囲外として報告する（次段候補）。
- caption・colspan・固定配置の2行目以降のセル・高さ側・複数列同時 `fit-content`（引数なし）の循環は従来どおり。`MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。

### 未対応

- セルの長さの `min-width` / `max-width` を `content-box` の内容寸法として換算すること（段6by の近似の解消。影響範囲の切り分けが要る）。
- caption・表の部品の内在幅、高さ側の拡張、複数の列に同時に `fit-content`（引数なし）があるときの循環の解決。

## 段6ee　セルの長さの min-width / max-width の content-box 換算

### 対応範囲

- 表のセル（`td`・`th`・`display:table-cell`）の長さ・%・`calc()` の `min-width` / `max-width` を、`content-box` の内容寸法として余白（padding）・枠線（border）を加えて列幅へ換算するようにした（`test_stage6ee.py`）。段6by 以来の「列幅そのもの（外寸）として扱う」近似を解消し、同じ数値の `fit-content(<長さ>)`（段6ed で仕様どおりと確認済み）と列幅・折り返し・次のセルの位置が一致する。自動レイアウト・`table-layout:fixed`、`display:table` / `inline-table`、入れ子の表で対照例と比較して固定した。
- 仕様根拠: CSS Tables 3 §3.8.2 で、セルの `width` / `min-width` / `max-width` は `box-sizing` に応じて余白・枠線を差し引いた値（offsets-adjusted）で列の内在幅へ入り、外寸は余白・枠線を加えたものになる。CSS Box Sizing 3 §3.3 で `content-box` では内容寸法、`border-box` では外寸になる。
- `border-collapse: collapse` では、各辺の競合解決後の枠線幅の半分を加える（競合相手は隣のセル・列要素・表自身。`hidden` の辺は 0）。`fit-content(<長さ>)` 側も同じ半分の換算にそろえた（従来は枠線の全幅を加えていた）。`border-collapse: separate` では枠線の全幅を加える。
- 着手時の実測（41字の長い列と12字の短い列の2列、`padding:8px` のセル。値は「結果の行数 / 次のセルの x」）: 換算前は自動・固定配置とも `max-width:64px` が 15 / 80、`max-width:fit-content(64px)` が 12 / 96、`min-width:128px; max-width:64px` が 8 / 144 で、余白分だけずれていることを確認した。換算後は長さ指定も 12 / 96 と 8 / 160 になり、`fit-content(<同じ長さ>)` と一致する。`width` 側は長さ指定と `fit-content(<長さ>)` が一致済み（段6dx）で現行維持、`box-sizing:border-box` も外寸のまま現行維持であることを切り分けて確認した。ViewerError にはならない。
- 最小内容幅の床は従来どおり: `fit-content(<長さ>)` は式どおり最小内容幅で止まり、長さ指定は内容幅の上限として切り詰めるため、この場合は両者が一致しない。

### 現行維持・既存試験の期待値の差し替え

- `box-sizing:border-box`（外寸）、余白・枠線のないセル、`width` 側、caption・colspan・固定配置の2行目以降のセル・高さ側・複数列同時 `fit-content`（引数なし）の循環・固定配置の `width` キーワード・`fit-content(<割合>)` は従来どおり。列要素（`col` / `colgroup`）の `min-width` / `max-width` も列幅として従来どおり。`MAX_*` と信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。
- 既存試験の期待値の差し替えは、仕様の差分（段6by の外寸近似の解消）によるものだけである。段6ed の試験は、余白・枠線分だけ大きい長さ指定（80px / 144px）との一致から、同じ数値の長さ指定（64px / 128px）との一致へ差し替えた。その他の差し替えは PR 本文に列挙する。

### 未対応

- caption・表の部品の内在幅、fixed の `width` キーワード反映、高さ側の拡張、複数列同時 `fit-content`（引数なし）の循環解決、colspan セルの上下限の換算、`fit-content(<割合>)` の % 引数。
- `border-collapse: collapse` の競合解決で、行・行グループの罫線は `hidden` だけを数える（描画側と同じ範囲）。セルの `margin` は仕様では無視されるが、既存の配置が inset として数えるため、長さ指定と `fit-content(<長さ>)` の対照がずれないよう同じく数える（従来の近似のまま）。

## 段6ef　表のセル・行・行グループの margin を仕様どおり無視する

### 対応範囲

- CSS Tables 3 では、表の内部要素（セル・行・行グループ・列・列グループ）の `margin` は適用されない。`td`・`th`（`display` を指定しないもの）の `margin` を inset として数えていた近似を解消し、`display:table-cell` と同じく無視する。列幅・中身の折り返し・次のセルの位置・行の高さが、margin なしの対照例と一致する。
- 着手前の実測（`border:2px solid` の先頭セルに 41 字の長い文、隣に短い文のセル。値は「結果の行数 / 次のセルの x / 最後の行の y」）: 自動配置・固定配置・`border-collapse:collapse` のいずれも、`margin:8px` で先頭セルの左端が x2 から x10 へ、行の高さが 42 から 50 へずれ、`margin:0 20px` では x22 になった。`max-width:80px`・`max-width:fit-content(80px)`・`width:100px` と組み合わせると、次のセルの位置が x96 から x112 へ動いた（長さ指定と `fit-content(<同じ長さ>)` は同じ向きにずれていて、対照どおり揃っていた）。`display:table-cell` のセルは従来から margin を無視していた。`margin:5%`・`margin:-4px` は従来から影響がなかった。ViewerError にはならない。
- 同じ処理に起因する行・行グループ（HTML の `tr`・`thead`・`tbody`・`tfoot`）の `margin`（`margin:12px` で幅が 304 から 280、先頭が x12 へずれていた）も、本段で無視にそろえた。`display:table-row` 系・列（`col`・`colgroup`）は従来から無視されていた。
- `margin` の上下左右・`%`・`calc()`・`auto`・負値、`padding`・`border` との併用、`box-sizing:border-box`、`border-collapse:separate` / `collapse`、`table-layout:fixed`、`display:table` / `inline-table`、入れ子の表、`width` / `min-width` / `max-width` の長さ指定・`fit-content(<長さ>)`・`min-content` との組み合わせを、margin なしの対照例と全て一致することで試験に固定した（`test_stage6ef.py`）。

### 現行維持

- caption の `margin`・表自身の `margin` は、通常のブロック・箱として従来どおり効く。`display` を指定したセル（`display:block` の `td` など）は表のセルではなく、ブロックの `margin` が従来どおり効く。
- 高さ側の内在寸法キーワード、colspan、固定配置の `width` キーワード、複数列同時 `fit-content`（引数なし）の循環、`fit-content(<割合>)` は変更しない。`MAX_*`・信頼境界は変更せず、画像・動画・サブリソースの取得は行わない。

### 仕様の差分

- `td`・`th`・`tr`・`thead`・`tbody`・`tfoot` の `margin` が、列幅・折り返し・位置・高さへ影響しなくなった（margin の inset 近似の解消）。既存試験の期待値は差し替えていない（margin を指定した表の既存試験は全て通る）。

### 未対応

- 行・行グループの `padding`・`border` の扱い（HTML の `tr`・`tbody` には従来どおり枠が付く。本段の対象外）。

## 段6eg　行・行グループの padding と border

### 対応範囲

- HTML の `tr`・`thead`・`tbody`・`tfoot` と CSS の `table-row`・`table-header-group`・`table-row-group`・`table-footer-group` に `padding` は適用しない。自動配置・固定配置とも、行の余白がセルごとに加算されて列幅・折り返し・位置・行高が変わる近似を解消した。
- `border-collapse:separate`（既定）では行・行グループの罫線を無視する。`collapse` では通常の表グリッドの行・行グループの外周を競合解決に含める。`hidden` は重なる辺を抑止し、`none` は線を作らない。太さ、線種（実線、破線、点線の順）、同順位ならセル、行、行グループ、列、列グループ、表の順で選ぶ。単一列セルの左右の寸法換算にも、外縁で勝った罫線の半幅を使う。

### 現行維持

- セル自身の余白・罫線、caption・表自身の余白・罫線・margin、段6ef の内部表要素の margin 無視を維持する。`MAX_*`・信頼境界は変更せず、画像・動画・サブリソースは取得しない。

### 未対応

- 幅不足時の縦並び表示、複数行をまたぐセルの途中で変わる行罫線の区間分割、列間の文字区切り部分の描画は従来の近似が残る。別経路で描く列・列グループの罫線が separate でも見える場合と、collapse で表自身の padding が効く挙動も維持した。
- 高さ側の内在寸法キーワードの拡張、複数列同時の `fit-content` の循環解決、colspan の上下限換算、固定配置の `width` キーワード、`fit-content(<割合>)` の拡張、caption・表の部品の内在幅は扱わない。

## 段6eh　列・列グループの border

### 対応範囲

- 仕様（CSS Tables 3・CSS 2.1 の表モデル）では、`border-collapse:separate` で枠が付くのはセル・表自身・caption だけで、列・列グループの枠は無視される。HTML の `col`・`colgroup` と CSS の `table-column`・`table-column-group` の `border` を、`separate` では描かない（背景は従来どおり描く）。自動配置・固定配置、`display:table` / `inline-table`、入れ子の表のいずれも、枠なしの対照例と罫線・配置が一致する。
- `collapse` では列・列グループの罫線も競合解決に参加する。太いほうが勝ち、同じ太さでは線種（実線、破線、点線の順）、同順位ならセル > 行 > 行グループ > 列 > 列グループ > 表の順。`hidden` はその辺のすべての罫線に勝ち、`none` は線を作らない。着手前から合っていた箇所（列の罫線が描かれること、列が列グループ・表・セル・行・行グループとの優先順位、列の罫線の幅が列幅へ反映されること）は試験で固定した。
- 着手前の実測で仕様とずれていた 3 点を直した。(1) `separate` でも列・列グループの罫線（`col` 4 本、`colgroup` 6 本）が描かれていた。(2) `collapse` で、同じ太さの列（点線）と列グループ（実線）が競合すると、常に列が勝っていた（仕様では線種の順が先）。(3) `collapse` で、列・列グループの罫線より太い表自身の罫線がある外縁で、列の罫線も重ねて描かれていた（セル・行は消えていた）。列グループの `hidden` が、列自身の罫線を消さなかった点も直した。
- 列・列グループの `padding` は、従来から適用されていない（配置が枠なしの対照例と一致）。試験で固定した。

### 現行維持

- セル・行・行グループの罫線・余白、caption・表自身の罫線・余白・margin、段6ef の内部表要素の margin 無視、段6eg の行・行グループの扱いは変更しない。`MAX_*`・信頼境界は変更せず、画像・動画・サブリソースは取得しない。

### 仕様の差分・既存試験の期待値の差し替え

- `separate` の列・列グループの罫線が描かれなくなる。段6bz・6ca・6cb の試験のうち、既定の `separate` の表で列・列グループの罫線を前提にしていたもの（段6bz 3 件、段6ca 7 件、段6cb 4 件）は、`border-collapse:collapse` の表へ差し替えた（罫線を検証する試験の意図は保つ）。段6cb `test_separate_and_plain_tables_are_unchanged` は、`separate` では列の罫線を描かず、セル自身の罫線だけになる期待値へ差し替えた。

### 未対応

- 幅不足時の縦並び表示での、表自身の罫線と列の罫線の競合（従来の近似のまま）。複数行をまたぐセルの途中で変わる行罫線の区間分割、collapse で表自身の padding、列間の文字区切り部分の描画も扱わない。

## 段6ei　collapse の表自身の padding

### 対応範囲

- 仕様（CSS Tables 3・CSS 2.1 の表モデル）では、`border-collapse:collapse` の表の枠はセルの外縁の罫線と一致し、表自身の `padding` は適用されない。HTML の `table`、`display:table` / `inline-table`、入れ子の表のいずれも、`collapse` では表自身の `padding`（上下左右・`%`・`calc()`・負値）を無視する。`padding` なしの対照例と、セルの位置・表の大きさ・罫線の位置・折り返しが一致する（`width`・`height`・`box-sizing:border-box`・表自身の `border`・`margin` との併用を含む）。`border-collapse` は継承するので、継承で `collapse` になった入れ子の表も同じ。
- 着手前の実測（幅320の包含ブロック、`border:2px solid` のセル2つ、`table-layout` は auto・fixed、`display:table` / `inline-table` / HTML の table）: `padding:10px` を指定すると、`collapse` でも表の中の先頭のセルが左へ 10px、上へ 10px 内側に入り（x が 2 から 12 へ、最後の行の y が 124 から 144 へ）、`separate` と同じ配置になっていた。罫線の本数・種類は対照と同じ。ViewerError にはならない。`separate` は仕様どおり余白が入っていた。
- `separate` の表自身の `padding`、表自身の `border`・`margin`、caption の `padding`・`border`・`margin`、セル自身の `padding`・`border` は従来どおり。

### 現行維持

- 段6efの内部表要素の margin 無視、段6egの行・行グループの扱い、段6ehの列・列グループの `border` は変更しない。`MAX_*`・信頼境界は変更せず、画像・動画・サブリソースは取得しない。

### 仕様の差分

- `collapse` の表自身の `padding` が配置へ影響しなくなる（表自身の padding が効く近似の解消）。既存試験の期待値は `test_stage6eg.RowEdgesTests.test_preserved_limits_and_boxes` の1件だけ差し替えた（collapse の表自身の padding 6px が内側へ入っていた期待値 10 を、枠線 4px だけの 4 へ）。

### 未対応

- 幅不足時の縦並び表示での、表自身の罫線と列の罫線の競合。複数行をまたぐセルの途中で変わる行罫線の区間分割、列間の文字区切り部分の描画も扱わない。高さ側の内在寸法キーワードの拡張、複数列同時の `fit-content` の循環解決、colspan の上下限換算、固定配置の `width` キーワード、`fit-content(<割合>)`、caption・表の部品の内在幅も扱わない。

