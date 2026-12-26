# 表の表示（4）

> この文書は、以前README.mdにあった段ごとの対応範囲と未対応事項の記録を、内容を変えずに移したものです。入口は[README.md](../../README.md)、段番号からの索引は[docs/spec/README.md](README.md)を参照してください。関係する節だけを検索して読んでください。

## 段6ej　幅不足時の縦並び表示での表自身と列・列グループの罫線の競合

### 対応範囲

- 幅不足で縦並びになった `border-collapse:collapse` の表でも、表の外周に当たる辺（左右は全てのセル、上は表の最初のセルの列の最初のセル、下は最後のセルの列の最後のセル）で、通常グリッド（段6eh）と同じ判定で表自身と列・列グループの罫線の勝敗を決める。表自身のほうが強い（太い、同じ太さで線種が実線・破線・点線の順で上）辺と、表自身の `hidden` の辺には列・列グループの罫線を描かない。同順位なら列が勝ち（従来どおり表自身の罫線を省く。段6ci）、表自身の `none` は線を作らない。
- 着手前の実測（12列を縦並びにした表と、同じ指定の2列の通常グリッド。列は最初・最後の1列に罫線）: 表 6px 実線に列 2px 実線、表 2px 実線に列 2px 破線、表の `hidden` の辺に列の罫線、のいずれも、通常グリッドでは列の罫線が描かれないのに、縦並びでは列の罫線が表自身の罫線と重ねて描かれていた（左右は全セル分、上下は1本）。列のほうが強い・同順位・表自身が `none` は、元から通常グリッドと一致していた。`separate` は列の罫線を描かず、変更なし。ViewerError は出ない。
- 試験は `test_stage6ej.py`（7件）。表の4辺 × 勝敗9通り、自動・固定、`table` / `inline-table` / 入れ子、列と列グループ、表自身の `margin`・`padding`、caption、セルの罫線を、縦並びと通常グリッドの結果の一致で固定した。

### 現行維持

- 通常グリッドの判定（段6eg・6eh）、列のほうが強いときに表自身の罫線を省く扱い（段6ci）、縦並びの hidden（段6ch）、セル・行・行グループ・caption・表自身の罫線と余白、段6efの margin 無視、段6eiの collapse で表自身の `padding` を適用しない扱い、`separate` で列の罫線を描かない扱い。外周以外の辺の判定は変えない。`MAX_*`・信頼境界は変更せず、画像・動画・サブリソースは取得しない。

### 仕様の差分

- 縦並び表示で表自身の罫線のほうが強い辺・表自身の `hidden` の辺に、列・列グループの罫線が重ねて描かれていた近似の解消。既存試験の期待値の差し替えはない。

### 未対応

- `display:inline-table` は表自身の罫線を包みの箱が持つため、通常グリッドでも表自身の罫線の優先を判定できない（段6eh からの近似。縦並びでも同じ結果で、通常グリッドとの一致のみ試験で固定）。rowspan の行罫線区間分割、列間の文字区切り描画、高さ側の内在寸法キーワード、複数列同時の `fit-content` の循環解決、colspan の上下限換算、固定配置の `width` キーワード、`fit-content(<割合>)`、caption・表の部品の内在幅も扱わない。

## 段6ek　inline-table の表自身と列・列グループの罫線の競合

### 対応範囲

- `display:inline-table`（`<table style="display:inline-table">`）で、`border-collapse:collapse` の表自身の罫線と列・列グループの罫線が重なる外周の辺の勝敗を、`display:table` と同じ判定にした。表自身のほうが強い（太い、同じ太さで線種が実線・破線・点線の順で上）辺と、表自身の `hidden` の辺には列・列グループの罫線を描かない。同順位なら列が勝ち、表自身の `none` は線を作らない。通常グリッド（段6eh）と幅不足の縦並び表示（段6ej）の両方に効く。
- 原因: inline-table は表自身の罫線を行内の箱（包み）の枠が持ち、中身の配置では包みの枠が中和された枠に置き換わるため、表を配置する側から表自身の罫線が見えなかった。置き換える前の枠を表に残し（`wrapper_frame`）、表自身の罫線を調べるところ（通常グリッドの外縁判定・縦並びの判定）で使う。
- 着手前の実測（`display:table` と `inline-table`、同じ指定の2列の通常グリッドと12列の縦並び、最初・最後の1列に罫線）: `display:table` は表 6px 実線に列 2px 実線（左・上・右）、表 2px 実線に列 2px 破線、表の `hidden` の辺に列の罫線のいずれも列の罫線が描かれないのに、`inline-table` は通常グリッドも縦並びも列の罫線が残っていた。列のほうが強い・同順位・表自身が `none` は元から一致。ViewerError は出ない。`separate` は列の罫線を描かず変更なし。
- 試験は `test_stage6ek.py`（7件）。4辺 × 勝敗9通り、自動・固定、列と列グループ、表自身の `margin`・`padding`、caption、セルの罫線、入れ子（inline-table の中の表・表の中の inline-table）を、`display:table` と `inline-table` の一致で固定した。段6ej の試験にあった「inline-table は表自身の優先を判定できない」例外は解消した。

### 現行維持

- `display:table` の判定（段6eg・6eh・6ej）、列のほうが強いときに表自身の罫線を省く扱い（段6ci）、縦並びの hidden（段6ch）、セル・行・行グループ・caption・表自身の罫線と余白、段6efの margin 無視、段6eiの collapse で表自身の `padding` を適用しない扱い、`separate` で列の罫線を描かない扱い。`MAX_*`・信頼境界は変更しない。

### 仕様の差分

- inline-table で表自身のほうが強い辺・表自身の `hidden` の辺に、列・列グループの罫線が重ねて描かれていた近似の解消。既存試験の期待値の差し替えはない（段6ej の試験の例外分岐の削除のみ）。

### 未対応

- inline-table で列のほうが強い（または同順位）辺では、`display:table` は表自身の罫線のその区間を省くが、inline-table は包みの箱が表自身の罫線を一続きで描くため、列の罫線と表自身の罫線が重ねて描かれる（列の罫線は描かれる。表自身の罫線を区間で省く経路が包みの箱にない）。rowspan の行罫線区間分割、列間の文字区切り描画、高さ側の内在寸法キーワード、複数列同時の `fit-content` の循環解決、colspan の上下限換算、固定配置の `width` キーワード、`fit-content(<割合>)`、caption・表の部品の内在幅も扱わない。

## 段6el　inline-table で列・列グループが勝つ辺の表自身の罫線の区間省略

### 対応範囲

- `display:inline-table` で、列・列グループが表自身に勝つ（太い、同じ太さで線種が上、同順位で色だけが違う）外周の辺では、`display:table` と同じく表自身の罫線のその区間を描かない。通常グリッドと幅不足の縦並びの両方に効く。表自身が勝つ辺・`hidden` の辺の抑止（段6ek）、`separate` で列・列グループの罫線を描かない扱いは変えない。
- 実装: 段6ekで残した包みの枠（`wrapper_frame`）を、表自身の罫線を調べる `merge_borders`（通常グリッドの辺の統合）でも使う。表の配置が求める「省く区間」（`table.omit`。表の内容の原点からの相対位置）を、包みの箱（`place_inline_grid`）が描く罫線にも渡す。`display:table` では配置領域が枠に渡していた経路を、inline-table でも同じ値で通す。
- 着手前の実測（`width:300px` を揃えた2列の通常グリッドと12列の縦並び、表自身の罫線は赤・列は青）: 列が勝つ辺（左・上・右・下、太い・同じ太さで色だけ違う）で、`display:table` は表自身の罫線の該当区間を省く（左右の辺は全体、上下は列の幅の区間、縦並びの左辺はその列のセルの区間）のに、`inline-table` は表自身の罫線を一続きで描いていた（本数も長さも不一致）。表の枠の4辺とも描かれ、列の罫線と重なる。ViewerError は出ない。
- 付随: `merge_borders` の表自身の枠を取る箇所を共通にしたため、inline-table でも、セルの辺が表自身に勝つ区間の表自身の罫線を `display:table` と同じく省く（従来は inline-table だけ重ねて描いていた）。
- 試験は `test_stage6el.py`（11件）。4辺 × 勝敗3通り × 自動・固定 × 列と列グループ × 通常グリッド・縦並びで、`display:table` と `inline-table` の表自身の罫線を表の原点からの相対座標で比べて一致を固定。列が勝つ区間と表自身が勝つ区間が隣接する例（上辺の列ごとの勝敗、縦並びの左辺のセルごとの勝敗）、色だけが違う場合、`margin`・`padding`・caption・セルの罫線・`box-sizing`・`height` の併用、入れ子、`separate`、`hidden`、セルが勝つ辺も含む。

### 現行維持

- `display:table` の判定（段6eg・6eh・6ej・6ci）、段6ekの inline-table 抑止、縦並びの hidden（段6ch）、セル・行・行グループ・caption・表自身の罫線と余白、段6efの margin 無視、段6eiの collapse で表自身の `padding` を適用しない扱い。`MAX_*`・信頼境界は変更しない。

### 仕様の差分

- inline-table で列・セルが勝つ辺でも、包みの箱が表自身の罫線を一続きで描いていた近似の解消。既存試験の期待値の差し替えはない。

### 未対応

- `float`・`position` で包みを持たない inline-table は未検証。縦並びの表の `height` は `display:table` と `inline-table` で扱いが異なる（本段の範囲外、通常グリッドのみ比較）。入れ子の表は、外側の配置による幅の差のため辺ごとの線の本数で比べた。rowspan の行罫線区間分割、列間の文字区切り描画、高さ側の内在寸法キーワード、複数列同時の `fit-content` の循環解決、colspan の上下限換算、固定配置の `width` キーワード、`fit-content(<割合>)`、caption・表の部品の内在幅も扱わない。

## 段6em　float・position で包みを持たない inline-table の罫線競合（実測と固定）

### 対応範囲

- `float:left` / `right`、`position:absolute` / `fixed` を指定した `display:inline-table` は、CSS と同じくブロック化され、行内の箱（包み）を持たない（段6bo。`is_inline_block` かつ浮動・絶対・固定配置でない場合だけ包む）。この表は `display:table` と同じ経路（表自身の枠、`wrapper_frame` なし）で配置・描画される。
- 実測（同じ指定の `display:table` と、`float:left` / `right`・`position:absolute` / `fixed` の `inline-table`、対照として包みを持つ `position:relative`。通常グリッドは幅 300px を揃えた 2 列、幅不足の縦並びは 12 列。表自身は赤、列は青）で、表自身が強い辺・`hidden` の辺での列の罫線の抑止、列・列グループ・セルが勝つ辺での表自身の罫線の区間省略、同順位で色だけが違う場合、隣接する勝敗の区間、`separate` で列の罫線を描かない扱いのいずれも、表の原点を基準とした相対座標で `display:table` と一致していた。差異はなく、`kagami.py` の変更は不要と判断した。
- 試験は `test_stage6em.py`。上の一致を、4 辺 × 5 つの指定 × 通常グリッド・縦並び、太さ・線種・色・自動／固定・列と列グループ、`margin`・`padding`・caption・セルの罫線、入れ子、`none`・`hidden`・`separate` で固定する（抑止される辺で列の罫線 0 本、列が勝つ区間で表自身の罫線 0 本、相対座標が一致）。

### 現行維持

- 包みを持つ `inline-table`（段6ek・6el）、`display:table` の通常グリッド（段6eg・6eh）と縦並び（段6ej）、セル・行・行グループ・caption・表自身の罫線と余白、段6ef の margin 無視、段6ei の collapse で表自身の `padding` を適用しない扱い。`MAX_*`・信頼境界は変更しない。

### 未対応

- 入れ子の表は、外側の配置による幅の差のため辺ごとの線の本数で比べた。縦並びの表の `height` の扱い差、rowspan の行罫線区間分割、列間の文字区切り描画、高さ側の内在寸法キーワード、複数列同時の `fit-content`、colspan、fixed の `width` キーワード、`fit-content(<割合>)`、caption・表の部品の内在幅は引き続き対象外。`position:sticky` や `float` と `display:flex` の子など、他の配置との組み合わせは未検証。

## 段6en　sticky・flex / grid の子の inline-table の罫線競合（実測と固定）

### 対応範囲

- `position:sticky` の `display:inline-table` は、ブロック化されず行内の箱（包み）を持つ（段6ek・6el の経路。段6bo の `is_inline_block` 判定は sticky を除外しない）。`display:flex` / `grid` の子になった `display:inline-table`（`float` の有無を問わない）は、CSS と同じくブロック化され（`not parent.flexc` の条件）、包みを持たず `display:table` と同じ経路で描かれる（段6em と同じ）。
- 実測（同じコンテナ・同じ配置指定の `display:table` と `inline-table`。sticky、flex の子、flex の子＋`float:left`、grid の子、grid の子＋`float:left` の 5 配置 × 罫線の組み合わせ 5 通り（列が勝つ、表が強い、`hidden`、列ごとに勝敗が分かれる隣接区間、同太さで色だけが違う）× `collapse` / `separate` × 自動 / 固定 × 通常グリッド（幅 300px の 2 列）・幅不足の縦並び（12 列）の 200 通り）で、表自身（赤）と列（青）の罫線が、表の原点を基準とした相対座標でいずれも `display:table` と一致した。差異はなく、`kagami.py` の変更は不要と判断した。ViewerError は出ない。
- 試験は `test_stage6en.py`（11 件）。4 辺 × 5 配置 × 通常グリッド・縦並びで、表自身が強い辺・`hidden` の辺では列の罫線が実際に 0 本（上辺・左辺とも描画結果を検査。列が表より強い対照では同じ辺に列の罫線が描かれることも確認し、断言が空振りしないようにする）、列が勝つ区間では表自身の罫線が 0 本、同じ外周辺で列が勝つ区間と表が勝つ区間が隣接する例（上辺、縦並びの左辺）、相対座標の一致、`separate` で列の罫線 0 本、太さ・線種・色・自動 / 固定・列と列グループ、`margin`・`padding`・caption・セルの罫線、入れ子（辺ごとの線の本数）を固定する。

### 現行維持

- 包みを持つ `inline-table`（段6ek・6el）、包みを持たない `inline-table`（段6em）、`display:table` の通常グリッド（段6eg・6eh）と縦並び（段6ej）、セル・行・行グループ・caption・表自身の罫線と余白、段6ef の margin 無視、段6ei の collapse で表自身の `padding` を適用しない扱い。`MAX_*`・信頼境界は変更しない。

### 未対応

- 比べる相手は「同じコンテナ・同じ配置指定の `display:table`」とした。flex / grid のコンテナ内の表は、ブロック配置の表より幅が数 px 異なる（縦並びで 324px 対 320px）。これは flex / grid の配置そのもので、罫線の差ではなく本段の範囲外。`position:sticky` 自体のスクロール追従、flex・grid の配置そのものの仕様適合、縦並びの表の `height` の扱い差、rowspan の行罫線区間分割、列間の文字区切り描画、高さ側の内在寸法キーワード、colspan、fixed の `width` キーワード、複数列同時の `fit-content`、`fit-content(<割合>)`、caption・表の部品の内在幅は引き続き対象外。入れ子の表は辺ごとの線の本数で比べた。`position:absolute` / `fixed` の flex / grid の子は別経路のため未検証。

## 段6eo　position:absolute / fixed の flex・grid の子の inline-table の罫線競合（実測と固定）

### 対応範囲

- `display:flex` / `grid` コンテナ直下で、表自身に `position:absolute` / `fixed` を指定した `display:inline-table` は、絶対・固定配置としてブロック化され（段6bo の `is_inline_block` 判定は絶対・固定配置を除外し、親が flex・grid でも同じ）、行内の箱（包み）を持たず `display:table` と同じ経路（表自身の枠）で描かれる（段6em と同じ。flex・grid の配置からは外れ、包含ブロック基準で置かれる）。
- 実測（同じコンテナ・同じ配置指定の `display:table` と `inline-table`。flex／grid × absolute／fixed の 4 組 × 罫線の組み合わせ 5 通り（列が勝つ、表が強い、`hidden`、列ごとに勝敗が分かれる隣接区間、同太さで色だけが違う）× `collapse` / `separate` × 自動 / 固定 × 通常グリッド（幅 300px の 2 列）・幅不足の縦並び（12 列）の 160 通り）で、表自身（赤）と列（青）の罫線が、表の原点を基準とした相対座標でいずれも `display:table` と一致した。表の位置・大きさ（通常グリッド 304×44、縦並び 324×484。罫線の本数も一致）も一致し、差異はなく、`kagami.py` の変更は不要と判断した。ViewerError は出ない。
- 試験は `test_stage6eo.py`（11 件）。4 辺 × 4 配置 × 通常グリッド・縦並びで、表自身が強い辺・`hidden` の辺では列の罫線が実際に 0 本（上辺・左辺とも描画結果を検査。列が表より強い対照では同じ辺に列の罫線が描かれることも確認し、断言が空振りしないようにする）、列が勝つ区間では表自身の罫線が 0 本、同じ外周辺で列が勝つ区間と表が勝つ区間が隣接する例（上辺、縦並びの左辺）、相対座標の一致、`separate` で列の罫線 0 本、太さ・線種・色・自動 / 固定・列と列グループ、`margin`・`padding`・caption・セルの罫線、入れ子（辺ごとの線の本数）を固定する。

### 現行維持

- 包みを持つ `inline-table`（段6ek・6el）、包みを持たない `inline-table`（段6em）、sticky・flex・grid の子の `inline-table`（段6en）、`display:table` の通常グリッド（段6eg・6eh）と縦並び（段6ej）、セル・行・行グループ・caption・表自身の罫線と余白、段6ef の margin 無視、段6ei の collapse で表自身の `padding` を適用しない扱い。`MAX_*`・信頼境界は変更しない。

### 未対応

- 比べる相手は「同じコンテナ・同じ配置指定の `display:table`」とした。flex / grid のコンテナ内の表は、ブロック配置の表より幅が数 px 異なる（縦並びで 324px 対 320px。絶対・固定配置でも同じ）。これは flex / grid の配置そのもので、罫線の差ではなく本段の範囲外。絶対・固定配置そのものの位置決め、flex・grid の配置そのものの仕様適合、`position:sticky` 自体のスクロール追従、縦並びの表の `height` の扱い差、rowspan の行罫線区間分割、列間の文字区切り描画、高さ側の内在寸法キーワード、colspan、fixed の `width` キーワード、複数列同時の `fit-content`、`fit-content(<割合>)`、caption・表の部品の内在幅は引き続き対象外。入れ子の表は辺ごとの線の本数で比べた。

## 段6ep　flex・grid 直下の表の幅

- 段6en・6eo で記録した幅の差を修正した。直接の子が表のとき、flex の主軸の縮小と grid の自動トラックの下限では、最小内容幅に左右の margin・罫線・padding を足した外寸を利用幅で抑える。従来は内容幅だけを抑えてから左右の分を足していた。縦並びは Kagami 独自の幅不足時の表示で、CSS が縦並びを要求するわけではない。
- 幅 320px、12 列、左右の罫線各 2px では、表の幅が 324px からブロック配置と同じ 320px（内側 316px）になる。separate でさらに左右に padding 各 5px・margin 各 6px を付けると、罫線まで 308px、内側 294px。入れ子の表を含む場合も外側で同じ扱いになる。
- 通常グリッド・縦並びで、同じコンテナの表と inline-table のセル、折り返し、後続の位置を比較した。自動・固定レイアウト、caption、セルの罫線・余白、内部要素の margin 無視、collapse での表自身の padding 無視、罫線競合の扱いは維持する。
- 幅に余裕があり内容が短いとき、既定の行方向 flex は自然幅のまま（試験の 2 列で 84px）、grid は自動幅を stretch する（320px）。逆に content-box で幅 320px・罫線各 2px を明示すると、flex は縮小して 320px、grid は段6df の指定幅を保って 324px になる。

### 未対応

- 段6eo の説明を補足すると、HTML の `<table>` は段6bc 以来の制限で float・position 指定を無視するため、absolute・fixed を指定しても通常フローで上記の差が出ていた。実際にフローを外れる `div` の CSS 表では absolute・fixed とも修正前からブロック配置と同幅。位置決めや sticky の追従、配置全般、ブロック配置での自動幅の近似、縦並びの高さや段6eo に挙げた他の未対応は変更していない。

## 段6eq　表の height の扱いを display:table と display:inline-table で揃える

### 対応範囲

- 表の `height` と `min-height` は下限で、内容（行・セル）が高いときは内容に合わせる（CSS Tables 3 / CSS 2.1 の表の高さ。`max-height` は表では効かない）。`display:table` は従来からこの扱いだった（縦並びで `height:300px` を指定しても内容の高さの 484px）。`display:inline-table` は、行内の箱（包み）の `place_inline_grid` が、指定の高さ（`height`・`max-height`）で枠を打ち切っていたため、内容が枠の外へはみ出して後続の要素と重なっていた。表（`ig.is_table`）では、内容の高さと指定の `height`・`min-height` の大きいほうにし、`max-height` では打ち切らない。`inline-block`・`inline-flex`・`inline-grid` は従来どおり指定の高さで決める。
- 着手前の実測（幅不足で縦並びになる 12 列、枠 2px・`border-collapse:collapse`）: 枠の高さは、`display:table` が `height:300px` / `100px`・`max-height:100px`・`calc(100px + 100px)`・`box-sizing:border-box` の `300px` のいずれでも 484px（内容の高さ）、`inline-table` は 304px / 104px / 104px / 204px / 300px で、最後のセル（c11、y=482）が枠の外にはみ出し、後続の要素が 324px・124px・220px に来て内容と重なっていた。`height:700px`・`min-height:700px`（内容より高い）、`height:50%`（包含ブロックの高さが未確定のため auto）は一致していた。通常グリッドでも、内容が指定より高いとき（8 行で `height:50px`）は `display:table` 164px・`inline-table` 54px の差が出ていた。
- 修正後は、縦並び・通常グリッドの両方で、枠の上端と高さ、後続の要素、各セルの y が一致する（縦並びは幅も同じなので x も一致）。通常グリッドの横幅は、行内の箱が収縮幅になる仕様上の差として比べない。
- 試験は `test_stage6eq.py`（8 件）。`height`・`min-height`・`max-height` の長さ・`calc()`・`box-sizing`、内容が高い・低い場合、`padding`・`margin`・caption・セルの罫線と余白、`separate` / `collapse`、自動 / 固定、%（包含ブロックの高さが確定・未確定の両方）、入れ子を、縦並びと通常グリッドで固定する。

### 現行維持

- 段6ek〜6eo の inline-table の罫線競合、段6ep の flex・grid 直下の表の幅、段6ef の内部表要素の `margin` 無視、段6eg・6eh の行・列の罫線、段6ei の collapse で表自身の `padding` を適用しない扱い、通常グリッドの高さ決定、`inline-block` などの行内の箱の高さ。`MAX_*`・信頼境界は変更しない。

### 仕様の差分

- `display:inline-table` の `height` / `max-height` が表の内容を打ち切っていた近似を、`display:table` と同じ「`height`・`min-height` は下限、`max-height` は効かない」に変更した。既存試験の期待値の差し替えはなし（関連 25 モジュールの既存試験は無修正で成功）。

### 未対応

- `max-height` を表に効かせる実装（CSS 2.1 は表の `min-height` / `max-height` の効果を未定義とし、`display:table` は従来から効かせていない）。行の高さの配分（指定の高さが内容より高いときの行への配分）は `display:table` と共通の既存の扱い。rowspan の行罫線区間分割、列間の文字区切り描画、高さ側の内在寸法キーワード、colspan、fixed の `width` キーワード、複数列同時の `fit-content`、`fit-content(<割合>)`、caption・表の部品の内在幅、HTML の `<table>` への float・position 指定の無視、sticky のスクロール追従は引き続き対象外。

## 段6er　表の max-height と、指定の height が内容より高いときの行高配分

### 対応範囲

- 着手前の実測: 同じ指定・同じ内容の `display:table` と `inline-table` を、通常グリッド（2 列）・縦並び（12 列）、行の内容が等しい・異なる（1・3・1 行分）、`height`・`min-height`・`max-height` の長さ・%・`calc()`、`box-sizing`、caption、`rowspan`、separate / collapse、自動 / 固定で比べた（約 100 通り）。差が出たのは **通常グリッドの `max-height` が `height` に掛かる場合だけ**: `height:100px;max-height:60px`（内容 64px）は `display:table` が 64px、`inline-table` が 104px。`max-height` を `height`（下限として使う目標）に掛ける段6bx の規則が、段6eq の `inline-table` では抜けていた。縦並びは内容が指定より常に高いので、`max-height` の有無にかかわらず両者一致していた。
- 修正: `place_inline_grid`（表のとき）で、目標 = `height`（`%` が確定するときはその値）、なければ `min-height` とし、`max-height` で抑え、`min-height` を優先し（段6bx の `display:table` と同じ規則）、内容の高さと目標の大きいほうを枠の高さにする。内容の高さは `max-height` でも切らない。`inline-block` などは従来どおり（`max-height` で切る）。
- 仕様の整理（この環境ではネットワーク制限で仕様本文を直接参照できず、README 段6bw・6bx・6eq の記録と CSS 2.1 §17.5.3 の記憶に依拠）: 表の `height` は最小の高さで、内容が高ければ内容に合わせる（定義あり。段6eq で両方に適用済み）。表の `min-height` / `max-height` の効果と、余った高さを各行へどう配るかは CSS 2.1 が未定義。現行の扱い（`height` を `max-height` で抑え、`min-height` を優先し、余りを各行へ等しく配って端数は最後の行）は、未定義の範囲で一貫しており、`display:table` と `inline-table` で一致させた。実ブラウザの挙動は確認できていないため、変更しない。
- 行高配分の実測（`[1, 3, 1]` 行、`height:300px`、セルの上端）: 行の上端 22・108・234、各行に同じ 64px を足す（内容 22・62 に対し 86・126）。`height:301px` は端数 1px が最後の行の下に入る。`display:table` と `inline-table`、通常グリッドで一致。内容以下の `height` は配分なし。
- 試験は `test_stage6er.py`（18 件）。`max-height` が `height` を抑える・内容は切らない・`min-height` が優先・`%` / `calc()`・`box-sizing`・caption・`rowspan`・縦並び、行高配分（等分・端数・内容以下・border-box・`min-height`・caption・セル余白・collapse・固定・入れ子）を `display:table` との一致で固定する。

### 現行維持

- 段6eq の `height`・`min-height` 下限の扱い、段6bw・6bx の `display:table` の配分、段6ek〜6eo の罫線競合、段6ep の flex・grid 直下の表の幅、段6ef・6eg・6eh・6ei。`MAX_*`・信頼境界は変更しない。

### 仕様の差分

- `display:inline-table` の `max-height` を、段6bx の `display:table` と同じく `height` を抑える目標として扱うようにした。既存試験の期待値の差し替えはなし。

### 未対応（範囲外として記録）

- 行内のセルの枠・背景は行の高さまで伸びない（余りは行の間隔として配り、文字は行の上端、区切りの縦線は元の行の高さまで。段6bw の方針）。行の高さに比例した配分（CSS Tables 3 の配り方）や `rowspan` を跨ぐ行の按分も、現行の配分を変える仕様判断になるため、本段では変更していない。
- 表の `max-height` を内容の切り詰めに効かせる扱い（CSS 2.1 は未定義で、`display:table` も従来から切らない）。

## 段6es　指定の height が内容より高いとき、セルの枠・区切りの縦線を行の高さまで伸ばす

### 対応範囲

- 着手前の実測（`border-spacing:0`、セルに 1px の枠、2 行×2 列、行の内容は 1 行分と 3 行分、`height:300px`）: 余りは各行へ等しく配られ（行は 22〜152 と 152〜322）、文字は行の上端、後続要素は枠の外（324）。ところがセル自身の枠の矩形は内容の高さのまま（1 行目 22〜44、2 行目 152〜214）で、行の下に隙間があき、区切りの縦線（`│`）も元の行の内容の行にしか描かれていなかった（1 行目は y=22 の 1 本、2 行目は 152・173・193）。`display:table` と `inline-table`、`separate` / `collapse`、通常グリッド、`rowspan`（跨ぐ行の範囲も同様）で同じ。縦並び（幅不足）でも、内容が指定より低いときは同様に各セルの枠が元の高さのままだった。
- 修正: 表の高さの余り（段6bw・6bx・6er の配分）が生じるとき、
  - セル自身の枠の矩形（`place_table_rows` が返すセルの枠の参照）の下端を、そのセルが載る行（`rowspan` なら跨ぐ最後の行）の下端まで伸ばす。上端・左右・線の種類は変えない。`border-collapse: collapse` の表は対象外（後述）。
  - 区切りの縦線は、各行にすでにある区切りの続きから、行の下端まで同じ間隔で足す。足す区切りは `decoration`（検索・コピーの対象外の装飾。文字は空）にし、コピーされる文字列・行の順序は変えない。縦並びには区切りがないので足さない。
- 変えないもの: 行の高さの配分（等分・端数は最後の行。段6er）、表の外寸、後続要素の位置、文字の位置（行の上端。`vertical-align` は現行維持）、列要素の背景・罫線（段6bz から行の高さまで描かれる）、`border-spacing` による行の間隔（伸ばさない）。余りが生じない（指定なし・内容以下の `height`）ときは何も変わらない。
- 実測では `td` の `background-color` はこのビューアが描かない（段6bw の記録どおり、列要素の背景だけ描く）ため、本段の対象は枠と区切りの縦線で、セルの背景は対象外（未対応のまま）。
- 仕様の整理（この環境ではネットワーク制限で仕様本文を直接参照できず、README 段6bw・6bx・6er の記録と CSS 2.1 §17.5.3 の記憶に依拠）: CSS Tables 3 / CSS 2.1 は、セルの箱が行の高さいっぱいに広がり、枠・背景も行の高さまで描かれるとする（定義あり）。余りの行への配り方は CSS 2.1 が未定義（現行維持）。
- 試験は `test_stage6es.py`（19 件）。通常グリッドと縦並び、`display:table` と `inline-table` の一致、`height`・`min-height`（単独）・`calc()`・`box-sizing`・`max-height`、%（包含ブロックの高さが確定・未確定）、padding・margin・`border-spacing`、caption（上下）、固定レイアウト・セルの余白・枠、`separate` / `collapse`、`rowspan`、入れ子の表、内容が指定より高い・低い・等しい場合の対照を固定する。

### 現行維持

- 段6erの `max-height` の扱いと行高配分、段6eqの `height`・`min-height` 下限、段6ek〜6eoの `inline-table` 罫線競合、段6epの flex・grid 直下の表の幅、段6efの内部表要素の `margin` 無視、段6eg・6ehの行・列の罫線、段6eiの collapse で表自身の `padding` を適用しない扱い。`MAX_*`・信頼境界・取得範囲は変更しない。

### 仕様の差分

- 表の高さに余りがあるとき、セル自身の枠と区切りの縦線を行の高さまで描く（従来は元の内容の高さまで）。既存試験の期待値の差し替えはなし。

- 伸ばした枠は、`vertical-align: middle` / `bottom` の行を跨ぐセルでも跨ぐ最後の行の下端に収める（縦位置揃えで動いた後で伸ばす）。
- 足す区切りの縦線は、その行に置いた区切りだけを数えて続ける（下のキャプションや入れ子の表の `│` は数えない）。描画だけの装飾なので、入れ子の表の中にあっても外側の表の区切り位置・検索・コピーの文字を増やさない。背の高い表を並べても実行数が膨らまないよう、足す区切りの総数に文書全体の上限（`MAX_STRETCH_SEPARATORS` = 4096）を設け、超える行は足さない（元の行にある区切りだけを描く、現行どおり）。
- `border-collapse: collapse` の表では、セルの枠は伸ばさない（現行の内容の高さのまま。区切りの縦線は伸ばす）。罫線の競合解決（勝つ辺・`hidden`・枠が分かれた断片）は元の高さで行うため、伸ばすと隣のセルの辺と重なる区間や、`hidden` が隠すはずの区間まで描いてしまう。伸ばした後の高さでの競合解決のやり直しは、別の段で扱う。

### 未対応

- セルの背景色（`td` の `background-color`）の描画、`vertical-align: middle` / `bottom` のセルの枠が文字と一緒に動く扱い（段6br 以来の現行）、行の高さに比例した配分や `rowspan` を跨ぐ行の按分（行高配分を変えるため対象外）。

## 段6et　表のセル（td・th）の背景色

- 段6es まで、セルの色は文字の背後にしか出ず、列の色もそのセルでは省かれていた。セルの `background-color` を、padding と枠の下を含むセル全体に描く。枠・文字はその上に載る。色名、`#rgb`、`#rrggbb`、`transparent` と既存の `opacity` を使える（`test_stage6et.py`）。
- 下から表、列グループ、列、行グループ、行、セルの順。透明なセルでは下の色が見える。Tk の紙面は不透明なので、半透明のセルは下地と合成した色を描く。表自身の背景を描く枠がない場合も、透明なセルの範囲には表の色を反映する。
- `table` と `inline-table`、自動・固定配置とも、通常は `colspan`・`rowspan` で跨ぐ内側の間隔を含め、外の `border-spacing` や caption には広げない。幅不足の縦並びでは、従来どおり各セルを独立した一行として扱い、跨ぐ列の下地は段6cb の選び方に従う。
- `separate`・`collapse` とも段6er の高さ配分後の行全体を塗る。`vertical-align: middle` / `bottom` で文字と枠が動いても背景は行の上端から描く。文字・枠・区切り、表の外寸、後続要素の位置、段6es の枠の伸長条件は変えない。

### 未対応

- 背景画像、`rgba()` などの色構文の追加、半透明の複数の祖先を含む厳密なグループ合成。枠の縦位置、`collapse` の枠の伸長と競合の再計算、行高に比例した配分、`rowspan` を跨ぐ行への按分は引き続き対象外。

## 段6eu　vertical-align: middle / bottom で、枠・背景はセル箱全体に固定し、内容だけを揃える

- 着手前の実測（`border-spacing:0`、セルに 1px の枠と `background-color`、1 行目は 1 行分と 3 行分の 2 セル）: 行は 60、`vertical-align:middle` / `bottom` のセルの枠は文字と一緒に動き（枠の矩形 19〜41 / 38〜60、文字 y=20 / 39）、背景（段6et）は行全体（0〜60）。`top` は枠 0〜22（内容の高さ）・文字 y=1、`baseline` は枠 0〜22・行 61。`display:table` と `inline-table`（単独・文中）、`separate` と `collapse` で同じ。幅不足の縦並びは各セルが自分の区画の高さなので、`vertical-align` で動くものがない。
- 仕様の整理: CSS 2.1 §17.5.3・CSS Tables 3 では、セルの箱は行の高さいっぱいで、枠・背景はその箱に描かれ、`vertical-align` が決めるのは箱の中での内容の位置だけ（定義あり）。ネットワーク制限で仕様本文を直接参照できないため、README 段6br・6bx・6es・6et の記録と記憶に依拠した。
- 対応範囲:
  - `middle` / `bottom` のセル自身の枠を、そのセルが占める行の高さ全体（`rowspan` なら跨ぐ行全体）に固定し、動かすのは内容（文字）だけにした。段6et の背景（行全体）と同じ箱になる。
  - 表の `height` / `min-height` の余りで行が高くなったとき（`separate`）は、`middle` / `bottom` の文字も伸びた行（セル箱）の中で揃える。これまでは元の行の中で揃えていた（`rowspan` は段6bx から跨ぐ範囲全体で揃えていた）。枠・背景は段6es・6et のとおり伸びた行まで。
  - `display:table` / `inline-table`、`padding`・枠の太さ・`border-spacing`・`colspan` / `rowspan`・caption・自動 / 固定配置・入れ子の表で同じ。外側のセルの枠はセル箱に固定され、中の入れ子の表の枠は内容として一緒に揃う。
  - `collapse` で余りがなく、行を跨がないセルは、枠の矩形が行の高さ全体になる（隣のセルの枠と同じ高さで、競合解決の規則そのものは変えない）。`collapse` の `rowspan` セルは、競合解決（`hidden` など）が済んだ範囲を超えて伸ばさないため、枠は従来どおり文字と一緒に動く（未対応）。
- 現行維持（既存回帰試験名を含む）: `top` / `baseline` の枠（内容の高さ）と文字の位置、表の外寸・行の高さ・後続要素の位置、段6er の行高配分、段6es の枠・区切りの伸長（`collapse` の枠は余りでは伸ばさない）、段6et の背景の範囲・重なり順、段6bx の `rowspan` の揃え。`MAX_*`・信頼境界・取得範囲は変更しない。
- 仕様の差分・差し替えた既存試験の期待値: `test_stage6et.py` の `test_vertical_alignment_moves_border_only` を `test_vertical_alignment_moves_content_not_border` に改め、`middle` / `bottom` の枠の期待値を `[0, 19, 32, 41]` / `[0, 38, 32, 60]` から `[0, 0, 32, 60]` に差し替えた（背景の期待値は変わらない）。
- 試験は `test_stage6eu.py`（14 件）。

### 未対応

- `top` / `baseline` の枠は、仕様上はセル箱全体だが、現行（内容の高さ）のまま。`collapse` で余りがあるときの枠の伸長と、そのときの `middle` / `bottom` の文字の揃え直し（枠の競合の再計算を伴う）、`collapse` の `rowspan` セルの枠の固定（競合の再計算を伴う）、`rowspan` の按分、背景画像、`rgba()` などの新しい色構文、半透明の複数の祖先を含む厳密なグループ合成。

## 段6ev　vertical-align: top / baseline のセル枠

- `display:table` と `inline-table` の通常配置で、`top` / `baseline` を指定したセル自身の枠を、背景と同じく行の上端から最終行の下端まで描く。`rowspan` は跨ぐ行全体を使う。幅不足の縦並びでは従来どおり各セルの区画を使う。
- `baseline` で文字が下がっても枠の上端は動かない。文字位置、行高、表の外寸、後続要素、段6er〜6eu の余り配分・区切り・背景の重なり順・`middle` / `bottom` の揃えは維持する。
- `separate` は余りの配分後の行まで枠を伸ばす。`collapse` で余りがない場合はセル箱の矩形を既存の枠競合処理に渡し、`hidden` で隠れる区間を除く。余りがある場合の枠伸長と揃え直し、枠競合規則の変更、`rowspan` の按分、背景画像、`rgba()` 等の新構文、半透明祖先のグループ合成は対象外。
- 回帰試験は `test_stage6ev.py`。段6eu の `top` / `baseline` の枠の期待値も行高に合わせた。

## 段6ew　border-collapse: collapse で余りがあるとき、枠をセル箱全体に描き、middle / bottom を揃え直す

- 着手前の実測（`border-collapse:collapse;border-spacing:0`、セル A に `border:1px solid` と `background-color`、隣の B は 3 行、`height:300px`。`display:table` と `inline-table` は同一）: 枠は `top` / `baseline` が 0〜22、`middle` / `bottom` が 0〜60 で、文字は元の行の中（`top` / `baseline` が y=1、`middle` が 20、`bottom` が 39）、背景は 0〜300、後続要素は 300。余りがないときは枠が行の高さ 60 で、`separate` は余りがあっても 0〜300（段6es〜6ev）。幅不足の縦並びは従来から各セルが自区画の高さ（枠・背景が一致）で、`vertical-align` の値で動かない。
- 仕様の整理: CSS 2.1 §17.5.3・CSS Tables 3 では、セルの箱は行の高さいっぱいで、枠・背景はその箱に描かれ、`vertical-align` は箱の中の内容の位置だけを決める。`collapse` の枠の競合は隣り合う辺どうしで太さ・線種・左上優先の順に解決し、`hidden` が最優先（定義あり）。余りを行へどう配るかは CSS 2.1 では未定義で、段6er の等分・端数は最後の行は変えない。ネットワーク制限で仕様本文を直接参照できないため、README 段6es・6eu・6ev の記録と記憶に依拠した。
- 対応範囲:
  - `collapse` で余りがあるとき、セル自身の枠を余りを配った行（`rowspan` は跨ぐ行全体）のセル箱へ描く。`top` / `baseline` / `middle` / `bottom` のすべてで同じ。
  - 罫線の競合解決（太さ・線種・左上優先・`hidden`・列・行・表自身の罫線との競合、枠が分かれる断片）を、余りを配って内容を揃えたあとの最終の行の位置で行う。`hidden` が隠す区間や競合で負けた区間は、伸ばした後の高さで省かれる。表自身の罫線を省く区間と行の罫線も最終の位置で描く。
  - `middle` / `bottom` の文字は、`separate` と同じく伸びたセル箱の中で揃える（`rowspan` は跨ぐ行全体）。
  - `collapse` の `rowspan` セルの枠も、競合解決を最終のセル箱で行うので、余りの有無にかかわらずセル箱に固定される。段6eu の未対応だった「文字と一緒に動く従来の位置」は解消した。
  - `display:table` / `inline-table`、`padding`・枠の太さ・`colspan` / `rowspan`・caption（上下）・自動 / 固定配置・`min-height`・入れ子の表・セル背景色で同じ結果。
- 現行維持（既存回帰試験名を含む）: 表の外寸・行の高さ・後続要素の位置、段6er の行高配分（`test_stage6er`）、段6es の区切りの伸長・`separate` の枠の伸長（`test_stage6es`）、段6et の背景（`test_stage6et`）、段6eu・6ev の `separate` と余りのない `collapse` の枠・揃え（`test_stage6eu`・`test_stage6ev`）、幅不足の縦並び、余りのない `collapse` の枠・文字の位置（`vertical-align` を指定しないセルの枠は、余りがなければ従来どおり内容の高さのまま。余りがあれば `separate`（段6es）と同じく、指定の有無にかかわらずセル箱まで描く）。`MAX_*`・信頼境界・取得範囲は変更しない。
- 仕様の差分・差し替えた既存試験の期待値: `test_stage6es.py` の `test_collapse_keeps_cell_frames_but_extends_separators` を `test_collapse_extends_cell_frames_and_separators` に改め、枠の期待値を `[(22, 44), (152, 214)]` から `[(22, 152), (152, 322)]` に差し替えた。同じ `test_stage6es.py` の `test_collapse_cells_of_unequal_height_never_overlap_their_neighbours_edges` は、内容の高さまでの断片を期待していたのを、セル箱（300）まで伸び弱い右辺は残らない期待に差し替えた。`test_stage6ev.py` の `test_collapse` の余りあり（`height:300px`）の枠の下端を 22 から 300 に差し替えた。`test_stage6eu.py` の `test_collapse_with_extra_is_unchanged` は `test_collapse_with_extra_frames_the_whole_cell_box`（枠 0〜300、文字 y=140）に、`test_collapse_rowspan_is_not_stretched_past_resolved_conflicts` は `test_collapse_rowspan_frame_is_resolved_at_the_final_cell_box`（余りの有無の両方で、`hidden` 区間に線を出さず右辺は上段の下端で止まる）に差し替えた。
- 試験は `test_stage6ew.py`（14 件）。

### 未対応

- 競合規則そのものの変更（太さ・線種・優先順）、`rowspan` の按分、背景画像、`rgba()` などの新しい色構文、半透明の複数の祖先を含む厳密なグループ合成。幅不足の縦並びで `rowspan` の `vertical-align` を揃えること（従来から未対応）。

## 段6ex　vertical-align 未指定セルの枠をセル箱全体に描く

### 対応範囲

- HTML の表と CSS の表（`display:table` / `inline-table`）で、`vertical-align` 未指定のセルも、背景と同じく行の上端から下端まで枠を描く。`rowspan` は跨ぐ最後の行の下端まで。段6ew まで内容の高さに留まっていた、表の高さに余りのない通常グリッドの `separate` / `collapse` が対象。
- `collapse` はセル箱に枠を置いてから既存の競合規則を適用し、`hidden` や隣の強い辺に負けた区間を描かない。

### 現行維持

- 未指定時の文字位置と指定4値の揃え、背景の範囲と重なり順、表の外寸、行高と余りの配分、区切り線、後続要素の位置。余りがある表と幅不足時の縦並びでは既に各区画いっぱいに描いていた枠を維持する。回帰試験は `test_stage6ex.py`。

### 未対応

- `rowspan` の高さの按分、縦並びでの `rowspan` の縦位置揃え、背景画像、`rgba()` 等の新しい色構文、半透明の祖先のグループ合成、枠の競合規則自体の変更。

