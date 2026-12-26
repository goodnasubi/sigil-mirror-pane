# aspect-ratioと内在寸法（2）

> この文書は、以前README.mdにあった段ごとの対応範囲と未対応事項の記録を、内容を変えずに移したものです。入口は[README.md](../../README.md)、段番号からの索引は[docs/spec/README.md](README.md)を参照してください。関係する節だけを検索して読んでください。

## 段6cv　aspect-ratio・内在寸法残り補完8

### 対応範囲

- `min-width` / `max-width` の `min-content` / `max-content` / `fit-content`（ブロック）: `max-width` は幅の上限、`min-width` は下限として内容の幅（`min-content` は最長の語、`max-content` は折り返さない最長行、`fit-content` は min(max-content, max(min-content, 利用できる幅））を使う。`min-width` が `max-width` に勝つ。代表例: `max-width:max-content` のブロックは内容の幅より広がらず、`width:20px; min-width:min-content` は最長の語の幅になる。幅が auto のブロックに `min-width` だけを書いても、利用できる幅を満たす（CSS と同じ）。内容幅が利用できる幅を超えるときは、従来どおり利用できる幅が上限。値そのものにキーワードの印を持たせるため、`var()`・後から書いた長さ・`none`・`0` の勝つ宣言に追随する。`display:flow-root` / ブロックの `flex` / `grid` コンテナも同じ。
- `fit-content(<長さ>)`（`width`・`min-width`・`max-width`、ブロック）: min(max-content, max(min-content, 長さ)) の幅。長さは `px`・`em`・`rem`・`%`（利用できる幅が基準）の非負の値。`auto`・`fr`・単位なしの数・負の値・`calc()`・引数なし・複数の値は不正で、その宣言だけを無視する。長さは content-box の幅として扱う（`box-sizing: border-box` の換算はしない）。

### 現行維持（試験で固定）

- flex・grid アイテム、`inline-block`、表・表のセル・表の部品、絶対配置（`position:absolute` / `fixed`）のブロックの内在寸法（`width` の3キーワード・`fit-content(<長さ>)`・`min-width` / `max-width`）は、従来どおり auto と同じに扱う（宣言を無視）。アイテム自身の幅と次のアイテムの位置が割れないことを、座標まで試験で固定した。理由: アイテムの幅は flex・grid の配置側（段6ck〜6cu）が決めており、内在寸法を渡すとアイテムの幅の計算と内側の配置が別々になる恐れがあるため。行方向の flex アイテムと `inline-block` の auto は元から内容の幅（max-content）。
- 段6cu までの未対応のうち、`height:inherit/initial/unset`、`@container style(width: …)` の判定、grid アイテムの `flex-basis` 相当、zoom 時の margin 換算、幅キーワードを使うコンテナの `@container` 寸法測定（auto として測る）は本段でも変えていない。

### `@supports` と `@container style()`

`(min-width: min-content)`・`(min-width: max-content)`・`(min-width: fit-content)`・`(max-width: …)` の同3キーワード・`(width: fit-content(100px))`・`(max-width: fit-content(50%))` は偽から真へ。`(width: fit-content(auto))`・`(width: fit-content(1fr))`・`(width: fit-content())`・`(min-width: content)`・`(min-height: fit-content(10px))` など不正な書き方は偽のまま（不正な宣言だけを無視し、後続の規則は壊さない）。

### 既存試験の期待値の差し替え

- `test_stage6cu.py::test_min_and_max_width_keywords_are_still_ignored` は削除（`test_stage6cv.py` へ移して置き換え）。`SupportsTests.test_supports` の `(min-width: min-content)`・`(max-width: max-content)` の偽を、不正値（`bogus`）の偽に差し替えた。

### 影響するページ・未対応

- 影響するのは、ブロックの `min-width` / `max-width` に内在寸法キーワードを書いたページと、`width` に `fit-content(<長さ>)` を書いたページだけ（従来は宣言を無視していた）。使わないページは変えない。
- 未対応: 上記「現行維持」の各項目、`calc()` を引数にした `fit-content()`、`box-sizing: border-box` での `fit-content(<長さ>)` の換算、高さの `fit-content(<長さ>)`。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。

### 実ページの確認（段6cv）

この環境では実ページの取得をしていないため、固定の試験ページ（`test_stage6cv.py`）で確認しました。

## 段6cw　`<col>` の cq 単位（既存問題の修正）

`<col style="min-width:50cqw">`（`max-width`・`width` も同じ）で ViewerError になっていた。`<col>` は様式の組み立てを通らず、`cq` 単位の値にコンテナの寸法が付かないまま列幅の計算へ渡っていたため。`<col>` の置かれたコンテナの寸法（コンテナがなければ従来の既定）で解決するようにした。数値・%・キーワードの列寸法は変えていない。上限と信頼境界は変えていない。試験は `test_stage6cw.py`。

## 段6cx　列まわりの cq 単位残り（既存問題の修正）

段6cw の範囲外として残っていた2件の ViewerError を直した。

- `<col style="border:1cqw solid">`（`border-width` なども同じ）: `<col>` の枠線の計算へコンテナの寸法を渡していなかった。`<col>` の置かれたコンテナの寸法で解決する。
- `<colgroup style="width:50cqw">` と `display:table-column` の `width:50cqw`: 様式の列幅（`cwid`）へコンテナの寸法を付けていなかった（`min-width` / `max-width` は解決されていた）。`cwid` を様式の組み立てでコンテナの寸法に付け替えるようにした。表のセル・行など、`cwid` を使う他の消費者も同じ解決になる。

### 現行維持

数値・%・キーワードの列寸法、段6cw の `<col>` 自身の cq 単位の解決は変えていない。コンテナの外の cq は他の要素と同じ既定の解決。

### 未対応

この Issue の範囲外の cq 単位の経路は確認していない。上限と信頼境界は変えていない。試験は `test_stage6cx.py`。

## 段6cy　grid トラックの cq 単位

幅 200px のコンテナ内で `grid-template-columns:50cqw 50cqw` が宣言ごと無視され、トラック指定なしと同じ 1 列になっていた既存問題を直した。

### 対応範囲

- `grid-template-columns` / `grid-template-rows` の cq 単位（`cqw` / `cqi` / `cqh` / `cqb` / `cqmin` / `cqmax`）を、置かれたコンテナの寸法で解決する（幅 200px・高さ 100px のコンテナでは `50cqw` は 100px、`50cqh` は 50px）。`repeat()`・`minmax()`・`calc()` の中の cq 単位、`grid-auto-columns` / `grid-auto-rows` の cq 単位、`inline-grid` も同じ。コンテナの外では他の要素と同じ既定（表示幅）で解決する。
- 実現方法: 構文の検査は cq を 0px と大きい値（幅・高さを 0・10000・1000000 で振った 9 通り）に置き換えて行い、どれかで解釈できれば有効とし、cq 単位を含む指定は枠の組み立てで、コンテナの寸法で px に置き換えてからトラックとして解釈する。`cqh` / `cqb` は高さを持つコンテナ（`container-type: size`）でだけ値を持つ（`inline-size` のコンテナでは従来どおり 0）。
- `@supports (grid-template-columns: 50cqw)` などは偽から真へ。不正な単位（`50cqx`）は偽のまま。

### 現行維持（試験で固定）

- `grid-template` / `grid` の省略形の中の cq 単位は解釈せず、宣言ごと無視する（未対応）。
- 行名（`[x-50cqw]` など `[...]` の中）は置き換えない（識別子の一部）。
- 解決後に負になる `calc()` は、cq を使わない負の `calc()` と同じく無効（トラック指定なしと同じ）。
- 数値・%・fr・キーワード・`calc()` の非 cq 部分、`gap` など解決済みの cq 経路は変えていない。

### 上限と信頼境界

上限（`MAX_*` など）と信頼境界は変えていない（画像・動画・サブリソースの取得は始めない）。試験は `test_stage6cy.py`。

## 段6cz　grid-template / grid 省略形の cq 単位

### 対応範囲

- 幅 200px・高さ 100px の `container-type:size` の子で、`grid-template:50cqh / 50cqw 50cqw` と `grid:50cqh / 50cqw 50cqw` は行 50px・各列 100px になる。
- 行・列を長手ごとに展開し、`cqw` / `cqi` / `cqh` / `cqb` / `cqmin` / `cqmax` を配置時に解決する。行名・領域文字列つきの形、`repeat()`・`minmax()`・`calc()` 内、`grid` の `auto-flow` で指定した暗黙トラックにも対応する。
- `@supports` も同じ構文検査を使う。不正な単位や書き方は偽のまま。試験は `test_stage6cz.py`。段6cy の「省略形は無視」の期待値 1 件を、`grid-template:50cqw / 50cqw` が `100px / 100px` と等価になる確認に差し替えた。

### 現行維持

- 行名と領域名は置き換えない。コンテナなしでは段6cy と同じく幅は表示幅、高さは 0。解決後に負になる `calc()` は該当する軸のトラック指定を無効にする。
- 非 cq の省略形、非省略形、`gap` 等の解決済み経路、上限（`MAX_*`）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

### 未対応

省略形の `subgrid` など従来対象外の構文は引き続き扱わない。段6cy の 9 通りの仮寸法でどれも成立しない式は、実寸で正になり得ても構文検査を通らない。

## 段6da　aspect-ratio・内在寸法残り補完9

### 対応範囲

- ブロックの `width`・`min-width`・`max-width` で `fit-content(calc(...))` を解釈する。% は包含幅、em・rem は既存の calc と同じ 16px 基準。例えば `fit-content(calc(50px + 50px))` は `fit-content(100px)` と同じ幅になる。
- `box-sizing: border-box` では引数の外寸から左右の枠線と padding を引き、内容幅を min-content 以上、max-content 以下に収める。margin は引かない。内容幅が 0 でも枠線と padding は残る。
- `height`・`min-height`・`max-height` の `fit-content(<長さ>)`（calc を含む）は、ブロック方向の最小・最大内容寸法が一致するため、内容の高さをそれぞれ高さ・下限・上限に使う。`height` では aspect-ratio による高さを使わない。高さの % は包含高さが確定した場合だけ解決する。
- `@supports` も同じ構文を受け付ける。段6cv の試験では不正例の `calc(10px + 5px)` を `calc(10px + )` に差し替え、`(min-height: fit-content(10px))` の期待値を偽から真に変更した。

### 現行維持

負の長さと解決後に負になる calc は、CSS のように 0 にクランプせず、その宣言だけを無効にする。既存の内在寸法キーワード、content-box の長さ指定、cq 単位の解決経路、上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

### 未対応

flex・grid アイテム、inline-block、表の内在幅は段6cv と同じく対象外。calc を介さない cq 単位の長さ引数は扱わない。配置時に負と判明した式について、別規則にさかのぼってカスケードを再計算する処理はない。

## 段6db　aspect-ratio・内在寸法残り補完10

### 対応範囲

- inline-block と絶対配置（absolute・fixed）のブロックで、width・min-width・max-width に min-content（最長の語）、max-content（折り返さない最長行）、fit-content（利用できる幅を両者の間に収める）を使える。fit-content(<長さ>) は calc を含め、引数を同じ範囲に収める。上下限が競合すると min-width が優先される。
- 通常のブロックを含む上記の幅指定で、fit-content() に cqw・cqi・cqh・cqb・cqmin・cqmax を直接書ける。例えば幅 300px のコンテナで fit-content(50cqw) は fit-content(150px) と同じになる。@supports も同じ構文を判定する。
- 段6cu・6cv の試験で inline-block を auto と同じとする期待を段6cu・6db の実寸比較に置き換えた。段6cv の絶対配置の max-width:min-content も auto との比較から、試験文の最長語に対応する 96px 指定との比較に変更した。

### 現行維持

border-box の長さは外寸として枠線と padding を引く。負の長さや解決後に負になる calc はその宣言だけを無効にする。配置位置、包含ブロック、既存の cq 基準（コンテナがなければ表示幅と高さ 0）、描画幅の上限、MAX_* と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

### 未対応

flex・grid アイテム、表・セル・表の部品の内在幅は対象外。高さの fit-content() への cq 単位の直接指定と、配置時に無効になった式について別規則まで遡る再計算には対応しない。

## 段6dc　aspect-ratio・内在寸法残り補完11

### 対応範囲

- flex アイテム（行方向・列方向・折り返し）と grid アイテムで、width・min-width・max-width に min-content（最長の語）、max-content（折り返さない最長行）、fit-content（利用できる幅を両者の間に収める）を使える。fit-content(<長さ>) は calc・cq 引数を含め、引数を同じ範囲に収める。上下限が競合すると min-width が優先される。border-box は段6da・6db と同じく外寸として換算する。
- fit-content の利用できる幅は、flex は行方向・列方向ともコンテナの内容幅、grid はアイテムが占めるセルの幅（トラックまたは領域）。内在寸法は配置の直前に内容幅へ変換し、flex の伸縮・折り返し・flex-basis、grid の配置が使う幅と、アイテム内部の配置幅を一致させる。
- 列方向 flex の交差軸と grid で、アイテムが stretch するときも、内在寸法の min-width・max-width は上下限として効く。
- inline-flex・inline-grid・浮動・絶対配置のコンテナが子の幅を測る経路でも、同じ内在寸法を数える。
- ブロック・inline-block・絶対配置・flex・grid アイテムの height・min-height・max-height で、calc を介さない cq 単位（cqw・cqh・cqi・cqb・cqmin・cqmax）の fit-content() 引数を解決する。基準は既存の cq 解決と同じで、コンテナがなければ幅系は表示幅の 1%、高さ系は 0。結果は対応する px 指定と同じ（内容の高さ）。
- @supports は上記の書き方に追随する。不正な宣言はその宣言だけを無視し、前の指定が残る。
- 既存試験の期待値の差し替え: 段6cu の `test_other_contexts_treat_the_keyword_as_auto` と段6cv の `test_flex_grid_items_treat_the_keywords_as_auto`（flex・grid アイテムを auto と同じとする期待）を、内在幅に従う期待へ変更した（表は従来どおり）。段6db の `test_excluded_boxes` から flex・grid の部分を外した。

### 現行維持

負の長さと解決後に負になる calc は、その宣言だけを無効にする。表・セル・表の部品の内在幅は auto と同じ。ブロック・inline-block・絶対配置の内在寸法、既存の cq 基準、上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

### 未対応

- 列方向 flex と grid で、内在寸法でない px の min-width・max-width が効かない現行の挙動は変えない（内在寸法を持つアイテムだけ、stretch の上下限が効く）。
- grid のトラック寸法（auto・fr）の算出には、アイテムの内在幅指定を使わない（px の width と同じく、内容の自然な幅で決まる）。
- aspect-ratio と内在幅を持つ列方向 flex アイテムの併用、表・セル・表の部品の内在幅、配置時に無効になった式について別規則まで遡るカスケードの再計算は対象外。

## 段6dd　aspect-ratio・内在寸法残り補完12

### 対応範囲

- 列方向 flex（折り返しを含む）と grid で、アイテムが stretch するとき、内在寸法でない通常の長さの `min-width` / `max-width`（px・%・em・rem・calc・cq 単位）が上下限として効く。`max-width` は stretch した幅を抑え、`min-width` は下限まで広げる（コンテナやセルの幅を超えるときは CSS と同じくはみ出す）。`min-width` が `max-width` に勝つ。`box-sizing: border-box` は外寸として換算する。`align-self: stretch` / `justify-self: stretch` の個別指定でも同じ。
- 内在寸法の上下限（段6dc）と通常の長さの上下限は同じ経路を通り、結果が割れない（例: `max-width:96px` と `max-width:min-content`）。
- 列方向 flex で `aspect-ratio` と内在幅（`width: min-content` / `max-content` / `fit-content` / `fit-content(<長さ>)`）を併用するアイテムは、幅が内在幅で決まり、高さは「内在幅 ÷ 比率」と内容の高さの大きい方になる。`flex-basis`（列方向の高さ）を併用しても、対応する px 幅の指定と同じ結果になる（内在幅を持つアイテムでは比率の高さを flex-basis から決める経路に入らない）。`height` の明示、stretch、`flex-grow` も同様。
- `@supports` は追随（対応する書き方は真、不正な書き方は偽）。不正な宣言はその宣言だけを無視し、前の指定が残る。

### 現行維持

行方向 flex、stretch でない揃え（`align-items: flex-start` 等の列 flex、`justify-items: start` 等の grid）、ブロックの上下限の扱いは変えない。交差軸の `margin:auto` は stretch を無効にし、内容幅に対して上下限が効く現行の扱いのまま。grid は従来から `margin:auto` を解釈せず 0 と同じなので、stretch の上下限はそのまま効く（例: grid で `margin:0 auto;max-width:100px` は左寄せの 104px になり、以前の 300px から変わる）。grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅、配置時に無効になった式について別規則まで遡るカスケードの再計算は対象外のまま。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

### 未対応

- 内在寸法の `min-width`（`min-width:max-content` など）で `width` が px のとき、aspect-ratio の高さは下限で広がる前の幅から求める（px の `min-width` では広がった幅で求まる）。
- grid の stretch でない揃えでは、通常の長さの上下限は従来どおり効かない（内在寸法を持つアイテムだけ効く）。

## 段6de　aspect-ratio・内在寸法残り補完13

### 対応範囲

- `width` が px などの指定で、内在寸法の `min-width`（`min-content` / `max-content` / `fit-content` / `fit-content(<長さ>)`）により幅が広がる箱の `aspect-ratio` の高さを、広がった後の幅から求める。px の `min-width` で同じ下限幅を与えた場合と同じ結果になる（ブロック・flex・grid・inline-block）。内在寸法の `max-width` で幅が縮む場合も同じ結果になる。内容の高さが比率の高さより高いときは内容の高さになる従来の規則と、`border-box`（外寸に比率を掛ける）も px 等価。実装は、内在寸法の上下限があるときに style の時点で高さを決める経路へ入らず、配置で決まった幅から閉じるときに高さを求める経路を使う。
- grid の stretch でない揃え（`justify-items` の start・center・end と、`justify-self` の個別指定）で、通常の長さの `min-width` / `max-width`（px・%・em・rem・calc・cq）が上下限として効く。`max-width` は内容幅（または `width`）を抑え、`min-width` は下限まで広げる（セル幅を超えるときは CSS と同じくはみ出す）。`min-width` が `max-width` に勝つ。`border-box` は外寸として換算する。揃えの位置は上下限を適用した後の幅で決まる。解決後に負になる calc の `max-width` は 0 として扱う（段6dd と同じ）。内在寸法の上下限と通常の長さの上下限は同じ経路を通り、結果が割れない。
- `@supports` は追随する（対応する書き方は真、不正な書き方は偽）。不正な宣言はその宣言だけを無視し、前の指定が残る。

### 現行維持

既存試験の期待値の差し替え: 段6dd の `test_not_stretching_keeps_the_current_results` のうち、grid の `justify-items:start` で `max-width:100px` を無視する期待（244px）を、上限で抑える期待（104px）へ変更した。段6dd「未対応」の「grid の stretch でない揃えでは通常の長さの上下限が効かない」は本段で解消した。

grid の stretch（段6dd）、列方向 flex、行方向 flex、ブロックの上下限の扱いは変えない。grid の `margin:auto` は従来どおり 0 と同じ。grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅、配置時に無効になった式について別規則まで遡るカスケードの再計算は対象外のまま。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

### 未対応

- grid で `justify-items` の start・center・end に `min-width` がセル幅を超える箱を置くと、はみ出した幅で位置を決めるため、center・end では左側へはみ出す（CSS の既定の unsafe 揃えと同じ）。はみ出しを避ける safe 揃えは扱わない。

## 段6df　aspect-ratio・内在寸法残り補完14

### 対応範囲

- grid の stretch でない揃え（`justify-items` の start・center・end と `justify-self` の個別指定）で、指定幅（px・%・em・rem・calc・cq、`width:max-content` などの内在寸法指定を含む）がセル幅を超えるとき、アイテムは上下限（`min-width` / `max-width`）適用後の幅のままはみ出す。従来はセル幅で切り詰めていた（`min-width` がはみ出す場合だけ救われていた）。位置はその幅で決まり、center・end では左側へはみ出す（CSS の既定の unsafe 揃えと同じ）。`border-box` は外寸として一致し、複数トラックにまたがるセルではそのセル幅が基準になる。幅が auto の内容幅は従来どおりセル幅で抑える。幅を指定した stretch の箱も指定幅のままになる（`stretch` は幅が auto のときだけ働く）。
- 行方向 flex（列方向も同じ経路）で、`flex-grow` / `flex-shrink` により配置後の幅が style 時点の幅と変わるとき、`aspect-ratio` の高さは配置後の幅から求める。px の上下限（`max-width:240px`）・上下限なし・内在寸法の上下限（`max-width:max-content`）のいずれでも、同じ配置後幅なら高さが一致する（px 等価）。実装は、flex アイテムを flex-basis の有無によらず、配置後の幅から閉じるときに高さを求める経路（`Frame.ratio`）へ回す。内容の高さが比率より高いときは内容の高さ、`min-height` / `max-height`、`border-box`（外寸に比率を掛ける）の規則は変えない。
- `@supports` は追随する（対応する書き方は真、不正な書き方は偽）。不正な宣言はその宣言だけを無視し、前の指定が残る。

### 現行維持

grid の stretch（段6dd）、grid 非 stretch の上下限（段6de）、grow / shrink のない flex・ブロック・inline-block・絶対配置、grid の `margin:auto`（0 と同じ）は変えない。safe 揃え、grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅、配置時に無効になった式について別規則まで遡るカスケードの再計算は対象外のまま（試験で固定）。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。既存試験の期待値の差し替え: 段6dc の `test_grid_tracks` のうち、幅 60px のトラックに置いた `width:max-content` の箱を 60px に切り詰める期待を、内容幅（244px）のままはみ出す期待へ変更した（本段の「指定幅がセル幅を超える箱の切り詰め解消」による）。引数なしの `width:fit-content` は従来どおり利用できる幅（セル幅）で抑える。

### 未対応

- 負の位置（center・end でセルの左へはみ出す箱）にある文字行は、描画範囲が左端（0）で切られるため、折り返しの位置が正の位置の箱と異なる。箱の外形（配置幅）は指定どおりに決まる。これは段6de の `min-width` のはみ出しからの既存の挙動で、本段では扱わない。

## 段6dg　aspect-ratio・内在寸法残り補完15

### 対応範囲

- 行方向 flex で、`flex-shrink` により縮む場合でも、配置後の幅は `min-width`（通常の長さ・%・em・rem・calc・cq、内在寸法指定を含む）を下回らない。基準の大きさがコンテナ幅を超えていても、`min-width` がコンテナ幅を超えるアイテムは下限までしか縮まず、はみ出す（`width:400px; min-width:350px`、コンテナ 300px は外寸 354px）。`flex-basis` 指定、複数アイテム（下限に当たったアイテムを固定して残りへ再配分）、`border-box` の外寸、`min-width` が `max-width` に勝つ規則も同じ。下限がなければ従来どおりコンテナ幅まで縮む。
- 列方向 flex は主軸（縦）を `flex-shrink` で縮めない（高さは内容か `height`）ので、`min-height` は従来どおり下限として働き、結果は変わらない。そのため列方向には新しい規則を足していない（試験で現行を固定）。
- grid の引数なし `width:fit-content` は、利用できる幅（セル幅）で抑えつつ min-content を下回らない。セル幅が min-content より狭いときは min-content 幅ではみ出し、min-content 以上 max-content 以下ならセル幅、max-content 以上なら max-content 幅になる。`min-width` / `max-width`（min が勝つ）、`border-box`、揃え位置（上下限適用後の幅で決まる）も同じ。
- `@supports` は追随する（対応する書き方は真、不正な書き方は偽）。不正な宣言はその宣言だけを無視し、前の指定が残る。

### 現行維持

grid の指定幅のはみ出し（段6df）、非 stretch の上下限（段6de）、stretch（段6dd）、grow / shrink 時の aspect-ratio の高さ（段6df）、`fit-content(<長さ>)`・`max-content`・`min-content` 指定の結果、交差軸の `margin:auto`（grid では 0 と同じ）は変えない。負の位置の折り返し、safe 揃え、grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅、配置時に無効になった式について別規則まで遡るカスケードの再計算は対象外のまま（試験で固定）。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。既存試験の期待値の差し替え: 段6dd の `test_blocks_and_rows_are_unchanged` のうち、コンテナ幅 300px の行方向 flex に置いた `min-width:400px` のアイテムをコンテナ幅（300px）に抑える期待を、下限どおりの 404px（枠線込み）ではみ出す期待へ変更した（本段の「shrink で min-width を下回らない」による）。

### 未対応

- 行方向 flex で `flex-shrink:0` のアイテムは、基準の大きさがコンテナ幅を超えても従来どおりコンテナ幅で抑える（基準の大きさの切り詰めは段6bm 以来の挙動で、本段は `min-width` が超える場合だけを扱う）。

## 段6dh　aspect-ratio・内在寸法残り補完16

### 対応範囲

- 行方向 flex は、上下限を適用した基準の外寸をコンテナ幅で切り詰めずに不足分を計算する。段6dg の未対応項目を解消した。対象は既存の `width`・`flex-basis` で解決できる長さ（%・em・rem・calc・cq 単位を含む）と `width` の内在寸法指定。
- コンテナ幅 300px、アイテムの幅 400px、左右の枠線各 2px なら、不足分は 104px。`flex-shrink:0`（`flex:none` を含む）は外寸 404px のまま、`flex-shrink:0.5` は 52px 縮んで 352px、既定の縮小では下限がなければ 300px になる。後続の位置と `aspect-ratio` による高さには配分後の幅を使う。

### 現行維持

`min-width` が `max-width` に優先し、縮小時も下限を守る。`border-box` の外寸、折り返し、列間隔、拡大時の上限と再配分、列方向 flex、宣言と `@supports` の受理範囲は変えない。既存試験の期待値の変更はない。

### 未対応

負の位置の折り返し、safe 揃え、grid の auto・fr トラック寸法への内在幅・上下限の反映、表・セル・表の部品の内在幅、配置時に無効になった式のために別規則まで遡るカスケードの再計算は対象外。上限（`MAX_*`）と信頼境界は変更せず、画像・動画・サブリソースの取得は始めない。

## 段6di　aspect-ratio・内在寸法残り補完17（負の位置の文字行の折り返し）

### 対応範囲

- 負の位置（grid の center・end 揃えでセルの左へはみ出す箱など）にある箱の文字行は、同じ幅・同じ本文の箱を正の位置に置いた場合と同じ位置で折り返し、同じ高さになる。従来は、行頭が左端（0）より左にある箱で、最初の行だけが左端までの距離の分だけ字下げされて狭まり、折り返しの区切りと高さが位置の符号で変わっていた（例: 幅 60px のトラックの `min-width:200px` で center・end の高さ 104px・5 行 → start と同じ 84px・4 行）。原因は、先頭の文字へ `text-indent` を反映する処理が、負の `text-indent` で行頭が左端より左へ出ないようにする下限を、行頭が元から左端より左のときにも字下げとして足していたことで、下限を左端（0）基準に改めた。
- 文字の表示位置は箱の位置に追随する（左端より左の部分が描画範囲外で見えないこと自体は従来のまま）。箱の外形（配置幅・位置）は変えない。後続要素の位置は高さの是正に追随する。
- px 等価: 同じはみ出し幅を `min-width`・`width`・`max-width` との組み合わせ・`border-box`・`width:max-content` で作った場合に、折り返しと高さが一致する。短い本文・1 文字・空の本文でも、位置の符号で高さが変わらない。grid 以外の負の位置（負の `margin-left` のブロック）も同じ。
- `@supports` は追随する（対応する書き方は真、不正な書き方は偽）。不正な宣言はその宣言だけを無視し、前の指定が残る。

### 現行維持

箱の外形（段6de・6df・6dg のはみ出し、段6dd の stretch）、`aspect-ratio` の高さの規則（段6df）、正の位置の文字行、`text-indent`（負の値でも行頭が左端を越えない）は変えない。safe 揃え、grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅、配置時に無効になった式について別規則まで遡るカスケードの再計算は対象外のまま（試験で固定）。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。既存試験の期待値の差し替え: 段6dg の `test_out_of_scope_stays_out` と段6dh の `test_grid` のうち、負の位置（center 揃え）の `width:max-content` の箱の文字行が複数行に割れる期待を、正の位置と同じ 1 行になる期待へ変更した（本段の是正による）。

### 未対応

- 左端より左にはみ出した部分の文字は描画範囲外で見えない（箱の位置どおり左端で切れる）。見えるようにする（スクロール範囲を負の側へ広げるなど）ことは扱わない。

## 段6dj　aspect-ratio・内在寸法残り補完18（safe / unsafe 揃え）

### 対応範囲

- `safe` / `unsafe` を前置した揃え宣言を受理する。対象は grid の `justify-items` / `justify-self`、flex・grid の `justify-content`、交差軸の `align-items` / `align-self`（`align-content` の safe / unsafe は段6co で受理済みのまま）。受理する値は各プロパティの既存の揃え値のうち位置を表すもの（`start` / `end` / `center` / `flex-start` / `flex-end` / `self-start` / `self-end` / `left` / `right`）。従来は宣言ごと無視され、収まる場合でも既定の start 位置になっていた。
- 収まる場合は修飾なしと同じ位置になる（幅 300px のトラックの外寸 104px の箱は `safe center` が左 98、`safe end` が左 196。flex の `justify-content` も同じ）。`unsafe` は常に修飾なしと同じ。start 系への safe は修飾なしの start と同じ。
- はみ出す場合、grid の `justify-items` / `justify-self` の `safe center` / `safe end` は始端（左）へ寄せ、始端へのはみ出しを避ける（幅 60px のトラックの外寸 204px の箱は左 0〜204）。`unsafe` と修飾なしは従来どおり center が左 -72、end が左 -144。文字行の折り返しと高さは段6di の規則どおり、位置によらず一致する。同じはみ出し幅を `min-width`・`width`・`width:max-content`＋`max-width` で作っても safe の位置は一致する。`justify-self` の個別指定は `justify-items` に優先する（`auto` は `justify-items` に従う）。
- flex の `justify-content`、grid の `justify-content`、交差軸（`align-items` / `align-self`・grid の縦方向）は、もともと余りがない・負のときは始端から詰める配置で始端へはみ出さないため、safe はその挙動のまま修飾なしと同じ結果になる。
- `@supports` は追随する（`(justify-items: safe center)` などは真、`(justify-items: safe)`・`safe stretch`・`center safe`・`safe baseline`・`safe space-between` は偽）。不正な宣言はその宣言だけを無視し、前の指定が残る。

### 現行維持

修飾なしの center / end のはみ出し（段6de〜6di）、stretch（段6dd）、aspect-ratio・内在寸法・上下限、`align-content` の safe / unsafe（段6co）は変えない。RTL・writing-mode での始端の扱いは既存の揃え規則に従い、新たに変えない。grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅、配置時に無効になった式について別規則まで遡るカスケードの再計算、左端より左の描画・スクロール範囲は対象外のまま（試験で固定）。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。既存試験の期待値の差し替え: 段6dh の `test_grid` のうち、`@supports (justify-items: safe center)` を偽とする期待を、真とする期待へ変更した（本段で safe / unsafe 揃えを受理するため。`(justify-items: safe)` など不正な形は偽のまま）。

### 未対応

- flex の逆向き（`row-reverse` など）の `justify-content: safe center` などは、既存の逆向きの詰め方に従い、safe 固有の始端への寄せは行わない（収まる場合は修飾なしと同じ）。

## 段6dk　aspect-ratio・内在寸法残り補完19（flex justify-content のはみ出し配置）

### 対応範囲

- flex の `justify-content` が、アイテム合計（`gap` を含む）がコンテナの主軸寸法を超えるとき、宣言どおりの位置になる。従来は行・列・逆向きのいずれでも全値が始端詰めと同じで、宣言の区別が実物に現れなかった。
- 幅 300px の行方向コンテナに外寸 404px のアイテム（`min-width:400px;flex-shrink:0`、枠線 2px）の場合: `flex-start` / `start` / `safe center` / `safe flex-end` / `space-between` は左 0、`center` / `unsafe center` / `space-around` / `space-evenly` は左 -52（両側へはみ出す）、`flex-end` / `end` / `unsafe flex-end` は左 -104（終端側へ寄る）。`space-between` は始端詰め、`space-around` / `space-evenly` は中央揃え相当へ落ちる（Flexbox のフォールバック）。
- `row-reverse` は主軸始端（右）を基準にした鏡像: `flex-start` / `safe center` / `safe flex-end` / `space-between` は左 -104（右端 300 に一致）、`center` 系は左 -52、`flex-end` 系は左 0。
- 列方向でも同じ規則が縦に効く（高さ 300px・外寸 404px で `center` が上 -52、`flex-end` が上 -104、`safe center` が上 0）。`column-reverse` は主軸始端（下）基準で、`flex-start` / `safe center` が上 -104、`center` が上 -52、`flex-end` が上 0。
- 複数アイテムのはみ出しでも、アイテム間隔（`gap` を含む）は宣言どおりに保たれ、全体が上記の規則で動く。
- 収まる場合（外寸 104px で `center` が左 98、`flex-end` が左 196、逆向き・列方向も既存の位置）とちょうど収まる場合は変わらず、修飾なし・safe・unsafe は一致する。`min-width`・`width`＋`flex-shrink:0`・`width:max-content`＋下限・`width:25em`＋`max-width` のどの書き方でも位置は一致し、文字行の折り返しと高さは段6di の規則どおり位置によらず一致する。
- `start` / `end` の向きは収まる場合の既存の対応（逆向きでは `flex-start` / `flex-end` と一致）のまま変えない。
- `@supports` は段6dj の受理範囲のまま（`(justify-content: safe center)` は真、`(justify-content: safe)`・`(justify-content: center safe)` は偽）。不正な宣言はその宣言だけを無視し、前の指定が残る。

### 現行維持

grid の `justify-content`（トラック合計がコンテナ幅を超えても従来どおり左 0。`safe` 付きも修飾なしと同じ）、交差軸（`align-items` / `align-self`）、grid の `justify-items` / `justify-self` の safe（段6dj）、段6de〜6di のはみ出し配置、aspect-ratio・内在寸法・上下限は変えない。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。既存試験の期待値の差し替えはない。

### 未対応

- grid の `justify-content` のはみ出し配置、grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅は対象外のまま（試験で固定）。
- flex の `justify-content: safe left` / `safe right`（物理方向）は、safe 固有の始端への寄せを行わず修飾なしと同じ。
- 折り返す列方向 flex（`flex-wrap` 付き・高さ確定）の列ごとの `justify-content`、左端より左の描画・スクロール範囲は扱わない。

## 段6dl　aspect-ratio・内在寸法残り補完20（grid justify-content / align-content のはみ出し配置）

### 対応範囲

- grid の `justify-content` が、トラック合計（`gap` を含む）がコンテナ幅を超えるとき、宣言どおりの位置になる。従来は全値が左 0 で、宣言の区別が実物に現れなかった。
- 幅 300px のコンテナにトラック 400px（枠線 2px のアイテム）の場合: `start` / `flex-start` / `left` / `safe center` / `safe end` / `safe right` / `space-between` は左 0、`center` / `unsafe center` / `space-around` / `space-evenly` は左 -50（両側へはみ出す）、`end` / `flex-end` / `right` / `unsafe end` / `unsafe right` は左 -100（終端側へ寄る）。`space-between` は始端詰め、`space-around` / `space-evenly` は中央揃え相当へ落ちる。
- `align-content` も縦に同じ規則（高さ 300px・行 400px で `center` が上 -50、`end` が上 -100、`safe center` / `safe end` / `space-between` が上 0、`space-around` / `space-evenly` が上 -50）。
- 複数トラック・複数行（`200px 200px` ＋ gap 20px、合計 420px）でも、トラック間隔を保ったまま全体が動く（`center` で 1 件目左 -60・2 件目左 160、`end` で左 -120・100、`start` / `space-between` は現行位置）。
- 収まる場合（100px トラックで `center` 左 100、`end` 左 200）とちょうど収まる場合は変わらず、修飾なし・safe・unsafe は一致する。固定 px・`minmax()` のどの書き方でも位置は一致し、文字行の折り返しと高さは位置によらず一致する。
- `@supports` は段6dj の受理範囲のまま。不正な宣言はその宣言だけを無視する。

### 現行維持

flex の `justify-content` / `align-content`（flex の `safe right` は従来どおり修飾なしの `right` と同じ）、アイテム自体の揃え（`justify-items` / `justify-self` / `align-items` / `align-self`）、段6de〜6dk のはみ出し配置、aspect-ratio・内在寸法・上下限は変えない。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

**既存試験の期待値の差し替え**: `test_stage6dk.py` の grid `justify-content` の試験（旧 `test_grid_justify_content_is_unchanged`：全値で左 0）を、段6dl の期待値（`center` -50、`end` -100、`safe center` 0 など）へ差し替えた（`test_grid_justify_content_overflow_follows_stage_6dl`）。

### 未対応

- grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅は対象外のまま（試験で固定）。
- flex の `justify-content: safe left` / `safe right`（物理方向）の safe 固有の始端寄せ、折り返す列方向 flex の列ごとの `justify-content`、左端より左の描画・スクロール範囲は扱わない。

## 段6dm　aspect-ratio・内在寸法残り補完21（flex align-content のはみ出し配置）

### 対応範囲

- 折り返す flex（行方向・`flex-wrap` 付き・高さ確定）の `align-content` が、行合計（`row-gap` を含む）がコンテナ高さを超えるとき、宣言どおりの位置になる。従来は全値で 1 行目上 2・2 行目上 86 だった。
- 幅 300px・高さ 100px のコンテナに外寸 204×84px のアイテム 2 件（行合計 168px、68px はみ出し）の場合（文字位置）: `flex-start` / `start` / `safe center` / `safe flex-end`（`safe end`）/ `space-between` は上 2・86、`center` / `unsafe center` / `space-around` / `space-evenly` は上 -32・52（両側へはみ出す）、`flex-end` / `end` / `unsafe flex-end` は上 -66・18（終端側へ寄る）。行間隔は保たれる。`space-between` は始端詰め、`space-around` / `space-evenly` は中央揃え相当へ落ちる。
- 列方向（`flex-direction:column;flex-wrap:wrap`、幅 100px・列合計 168px）でも同じ規則が横に効く（`center` が左 -32・52、`flex-end` が左 -66・18、`safe center` / `space-between` が左 2・86）。
- 1 行だけがはみ出す場合（高さ 100px・高さ 160px のアイテム 1 件）も `center` は外寸の上端が -32、`flex-end` は -64、`safe center` は 0。
- 収まる場合とちょうど収まる場合は変わらず、修飾なし・safe・unsafe は一致する。`gap` 込みでも行・列の間隔は保たれ、同じ行合計を margin で作った場合と位置が一致する。
- `@supports` は段6dj の受理範囲のまま。不正な宣言はその宣言だけを無視する。

### 現行維持

grid の `justify-content` / `align-content`（段6dl）、flex の `justify-content`（段6dk）、アイテム自体の揃え（`align-items` / `align-self`）、`row-reverse` / `column-reverse` / `wrap-reverse` の始端の扱い、折り返さない flex の `align-content`（効かない）、aspect-ratio・内在寸法・上下限は変えない。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

**既存試験の期待値の差し替え**: なし。

### 未対応

- grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅は対象外のまま。
- flex の `justify-content: safe left` / `safe right`（物理方向）の safe 固有の始端寄せ（試験で修飾なしと同じであることを固定）。
- 折り返す列方向 flex の列ごとの `justify-content`、左端より左の描画・スクロール範囲は扱わない。

## 段6dn　aspect-ratio・内在寸法残り補完22（flex justify-content: safe left / safe right の始端寄せ）

### 対応範囲

- 行方向 flex の `justify-content: safe right` が、アイテム合計がコンテナ幅を超えるとき始端（左）へ寄る。従来は `right` / `unsafe right` と同じ位置で、safe と unsafe の区別が実物に現れなかった。
- 幅 300px のコンテナに外寸 404px（`min-width:400px`・枠線 2px）のアイテムの場合: `safe right` は左 0、`right` / `unsafe right` は左 -104（終端側へはみ出す）、`safe left` / `left` / `unsafe left` は左 0。
- `flex-direction: row-reverse` では始端が右のため、`safe left` が始端（右寄せ）相当の左 -104 になり、`left` / `unsafe left` は左 0 のまま、`safe right` / `right` は左 -104 のまま。
- 複数アイテム・`gap` 込みのはみ出しでも、アイテム間隔を保ったまま全体が safe の規則で動く。同じ合計幅を固定 px・`min-width`・em のどの書き方で作っても位置は一致し、文字行の折り返しと高さは位置によらず一致する。
- 収まる場合（幅 100px で `safe left` 左 0・`safe right` 左 196）とちょうど収まる場合は変わらず、修飾なし・unsafe と一致する。
- `@supports` は既存の受理範囲のまま。不正な宣言はその宣言だけを無視する。

### 現行維持

列方向（主軸が縦）の `justify-content: left` / `right` / `safe left` / `safe right`（効かない）、grid の `justify-content` / `align-content`（段6dl）、flex の `align-content`（段6dm）、アイテム自体の揃え（`align-items` / `align-self`）、aspect-ratio・内在寸法・上下限は変えない。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

**既存試験の期待値の差し替え**: `test_stage6dm.py` の範囲外固定試験（旧 `test_flex_justify_safe_left_unchanged`：flex の `safe left` / `safe right` が修飾なしと同じ）を、段6dn の期待値（`safe right` は左 2（文字位置）で `right` と異なる）へ差し替えた（`test_flex_justify_safe_left_right_follows_stage_6dn`）。あわせて `test_stage6dl.py` の `test_flex_unchanged` の `safe right` 期待値（-104）も段6dn の 0 へ差し替え、試験名を `test_flex_follows_stage_6dn` にした。

### 未対応

- grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅は対象外のまま。
- 折り返す列方向 flex の列ごとの `justify-content`、左端より左の描画・スクロール範囲は扱わない。

## 段6do　aspect-ratio・内在寸法残り補完23（flex/grid align-items・align-self の交差軸はみ出し配置）

### 対応範囲

- 交差軸の `align-items` / `align-self` で、アイテム外寸がコンテナ高さ（行方向 flex）／セル高さ（grid）を超えるとき、修飾なし・`unsafe` は宣言どおり終端・中央へはみ出し、`safe` 付きは始端（上）へ寄る。従来はすべて始端寄せで、safe と unsafe の区別が実物に現れなかった。
- 高さ 50px のコンテナ／セルに外寸 104px（`height:100px`・枠線 2px）のアイテムの場合: `flex-end` / `end` / `self-end` / `unsafe flex-end` は上 -54、`center` / `unsafe center` は上 -27、`safe flex-end` / `safe center` / `flex-start` / `start` は上 0。flex・grid、`align-items`・`align-self` のいずれでも同じ。
- 高さの異なる複数アイテムが混在しても、各アイテムが自分の高さで規則どおりに動く。同じ外寸を固定 px・`min-height`・em のどの書き方で作っても位置は一致し、文字行の折り返しと幅は位置によらず一致する。
- 収まる場合（高さ 20px・外寸 24pxで `flex-end` 上 26・`center` 上 13）とちょうど収まる場合は変わらず、修飾なし・unsafe・safe と一致する。
- `@supports` は既存の受理範囲のまま。不正な宣言はその宣言だけを無視する。

### 現行維持

折り返す flex の行内配置（行の高さが最大アイテム高になるため行内でははみ出さない）、列方向 flex の交差軸（横。アイテム幅がコンテナ幅で抑えられる現行のまま）、`stretch`・`baseline`、主軸・行列の分布（段6dk〜6dn）、grid の `justify-items` / `justify-self`（段6dj）、aspect-ratio・内在寸法・上下限は変えない。後続の流れの高さも変えない。上限（MAX_*）と信頼境界は変更しない。画像・動画・サブリソースの取得は始めない。

**既存試験の期待値の差し替え**: `test_stage6dj.py` の範囲外固定試験（旧 `test_cross_axis_overflow_keeps_the_start_position`：交差軸のはみ出しは修飾なし・safe・unsafe とも始端のまま）を、段6do の期待値（`center` 上 -27・`end` 上 -54・safe は上 0）へ差し替えた（`test_cross_axis_overflow_follows_stage_6do`）。あわせて `test_stage6dk.py` の `test_cross_axis_unchanged`（`align-items:center` の上 0）も段6do の -52 へ差し替え、試験名を `test_cross_axis_follows_stage_6do` にした。

### 未対応

- grid のトラック寸法（auto・fr）の算出、表・セル・表の部品の内在幅は対象外のまま。
- 折り返す列方向 flex の列ごとの `justify-content`、左端より左の描画・スクロール範囲は扱わない。

