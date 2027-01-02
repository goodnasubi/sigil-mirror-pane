# 段ごとの対応範囲と未対応事項（索引）

以前README.mdに積み上げていた段ごとの記録を、分野ごとに分けて `docs/spec/` へ移しました。本文は移転前と原則同じで、対応範囲と未対応事項の記述を落としていません。

**読み方**: 全文を読まず、関係する段番号やキーワード（例: `段6fr`、`oklch`、`border-collapse`）で検索し、該当する節だけを読んでください。

## 分野ごとの文書

| 文書 | 内容 |
| --- | --- |
| [01-foundation.md](01-foundation.md) | 段1〜段5とCI。閲覧画面、配置計算、HTTPS取得、隔離したJS実行、Wasm起動、WebMCP。 |
| [02-fetch-html-viewer.md](02-fetch-html-viewer.md) | 段6b〜段6r。外部の静的ページ、gzip、HTML要素、文字コード、ページ内移動・検索、フォーム、メディア、履歴。 |
| [03-css-and-html-elements.md](03-css-and-html-elements.md) | 段6s〜段6al。クラスとインラインstyle、非表示、タブ、details、定義リスト、文字・余白・枠・書体、セレクター、HTMLの復元。 |
| [04-css-rules.md](04-css-rules.md) | 段6am〜段6az。表内部の表示順、属性マージ、構造・論理疑似クラス、CSS変数、@media、@supports、calc()系、疑似要素、:has()、@container。 |
| [05-position-and-container-units.md](05-position-and-container-units.md) | 段6ba〜段6bg。コンテナ相対単位、style()クエリ、float・clear、position（static/relative/absolute/fixed/sticky）、z-index。 |
| [06-flex-grid.md](06-flex-grid.md) | 段6bh〜段6bl。display:flex / grid、minmax、auto-fill/auto-fit、grid-template-areas、行名、内在寸法トラック。 |
| [07-flex-grid-block.md](07-flex-grid-block.md) | 段6bm〜段6bq。inline-flex、subgrid、inline-block、flow-root、table/inline-table表示、@layer。 |
| [08-tables-1.md](08-tables-1.md) | 段6br〜段6bv。vertical-align、表の部品display、列要素、border-collapse/border-spacing、empty-cells、caption、table-layout。 |
| [09-tables-2.md](09-tables-2.md) | 段6bw〜段6cb。table-layout:fixedの配分、box-sizing、collapseの罫線競合、hiddenの罫線、列要素の優先。 |
| [10-text-and-tables.md](10-text-and-tables.md) | 段6cc〜段6ch。white-space、折り返し、text-overflow、list-style、::marker、表のhiddenと罫線競合。 |
| [11-aspect-ratio-1.md](11-aspect-ratio-1.md) | 段6ci〜段6cu。aspect-ratio、object-fit/object-position、grid/flexとの組み合わせ、cq単位。 |
| [12-aspect-ratio-2.md](12-aspect-ratio-2.md) | 段6cv〜段6do。aspect-ratio・内在寸法の残り補完、flex/gridの揃えとはみ出し配置。 |
| [13-aspect-and-tables.md](13-aspect-and-tables.md) | 段6dp〜段6ei。grid列の内在寸法、表セルの指定幅、自動レイアウトの表の寸法、セル・行・列の余白と枠。 |
| [14-tables-3.md](14-tables-3.md) | 段6ej〜段6ex。inline-tableの罫線競合、表の幅・高さ、セルの背景色、vertical-alignとセル枠。 |
| [15-color-1.md](15-color-1.md) | 段6ey〜段6fb。rgb()/rgba()、16進アルファ、hsl()/hsla()、hwb()。 |
| [16-color-2.md](16-color-2.md) | 段6fc〜段6ki。版5のICCプロファイルのrendering intentの代替と順変換の経路が無い場合の無効色、版4以下で指定intentの表が無いICCプロファイルの行列型・GRAYへの代替と無効色、順変換LUTの内部が読めないICCプロファイルを無効色にする扱い、版4以下の変換経路タグの欠落・型違い・長さ不足・チャンネル数違いを無効色にする扱い、分光PCSの波長範囲が不整合なICCプロファイルを参照する無効色、版5分光PCS署名の正否を参照する色の使用値、PCSが不正なICCプロファイルを参照する無効色、未対応のデータ色空間を参照する色の使用値、外部URL・復号失敗・安全上限超過時のICC参照色、未知クラス署名のICCプロファイルを参照する無効色、構造的に壊れたICCプロファイルを参照する無効色、components記述子の成分名alphaの束縛、有効な定義への相対色での alpha の宣言無効、未定義名・禁止クラスへの相対色での alpha の宣言無効、成分名を含む相対色の禁止クラスの使用値の黒化、相対色の出力色空間にした無効なカスタム色空間の使用値の黒化、未定義カスタム色空間名、無効色（invalid color）の使用値の不透明な黒化、abstract と devicePccTag の適用範囲、Lab PCSのLab⇔XYZ変換の基準白色、absolute倍率の分母のPCS照明化、媒体白色点がD50でない版5プロファイルのD2B3・B2D3の実行、対応intentでのD2B0・D2B1・D2B3・B2D0・B2D1・B2D3の実行、saturationでのD2B2・B2D2の実行、g=2・3曲線を含むc2sp・s2cp恒等判定の多項式証明による限定拡張、c2sp・s2cp恒等判定と未使用D2B2・B2D2検証の混在mpetへの拡張、mpet内のxclt要素とclut・行列・曲線要素の混在、mpet内のclut要素と行列・曲線要素の混在、mpet内の曲線集合cvstと行列matfの混在、c2sp・s2cp恒等判定と未使用D2B2・B2D2のmatf連鎖検証、mpet内のmatf複数個の連鎖を持つICC、mpet内のmatf1個のA2B・B2Aを持つICC.2プロファイル、使用しないD2B2・B2D2を持つICC.2 LUT、恒等変換のc2sp・s2cpを持つICC.2 LUT、標準接続条件のsvcnを持つLMS・nc、ICC.2 ncのNチャンネル装置色空間、LMS装置色空間のLUT型ICC、nCLR（多色・可変成分数）の LUT 型 ICC、その他の3成分装置色空間の LUT 型 ICC、Lab・XYZ 装置色空間の LUT 型 ICC、absolute-colorimetricの媒体白色点補正、rendering-intentによるICCタグ選択、mBA（lutBToAType）逆変換ICC、mAB（lutAToBType）順方向ICC、GRAYのLUT型ICC、B2AによるLUT型カスタム色の逆変換、GRAY ICCのカスタム色空間、行列型カスタム色の成分数（不足は0・余りは無視）、LUT型（RGB・CMYK）ICCのカスタム色空間、相対色の結果へのカスタム色空間指定、color-mix(in --名前, …) のカスタム補間色空間指定、カスタム色の color-mix()・相対色・light-dark() 接続、埋め込み行列型 ICC のカスタム色空間、JS許可状態のscriptingメディアクエリ反映、round()・mod()・rem()、hypot()・log()・exp()、pow()・sqrt()、scriptingメディアクエリ、数学定数 pi・e、abs()・sign()、8ビット直列化の.5丸めの是正、百分率どうしの除算、三角関数（sin()・cos()・tan()・asin()・acos()・atan()・atan2()）、inverted-colors・prefers-reduced-data・prefers-reduced-transparency・prefers-reduced-motion・prefers-contrast・forced-colors・prefers-color-schemeのメディアクエリ、light-dark()とcolor-scheme、min()・max()・clamp()、color-mix()の割合のcalc()、色成分の数値と百分率の加減算・非有限値、絶対rgb()・rgba()・hsl()・hsla()・hwb()・lab()・lch()・oklab()・oklch()・color()のcalc()、lch()、oklab()、oklch()、color()各色空間、rec2020ガンマ2.4是正、none成分、color-mix()、相対色rgb()・hsl()・hwb()・lab()・lch()・oklab()・oklch()・color()。 |

## 段番号からの索引

| 見出し | 文書 |
| --- | --- |
| 段 1 の閲覧画面 | [01-foundation.md](01-foundation.md) |
| 段 1a の配置計算 | [01-foundation.md](01-foundation.md) |
| 名前の由来 | [01-foundation.md](01-foundation.md) |
| 段 2a の HTTPS 取得 | [01-foundation.md](01-foundation.md) |
| 段 2b の HTTPS 閲覧 | [01-foundation.md](01-foundation.md) |
| 段3a　隔離した JS 実行の核 | [01-foundation.md](01-foundation.md) |
| 段3b　閲覧画面でのカウンター操作 | [01-foundation.md](01-foundation.md) |
| 段4a　隔離した Wasm 起動の核 | [01-foundation.md](01-foundation.md) |
| 段4b　閲覧画面からの Wasm 起動 | [01-foundation.md](01-foundation.md) |
| 段5a　WebMCPの列挙と一回許可の核 | [01-foundation.md](01-foundation.md) |
| 段5b　閲覧画面でのWebMCP許可 | [01-foundation.md](01-foundation.md) |
| CI | [01-foundation.md](01-foundation.md) |
| 段6b　外部の静的ページ | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6c　gzip 本文の展開 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6d　表要素 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6e　画像の代替テキストと本文要素 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6f　区切り・区分要素・連絡先・行内意味要素 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6g　日本語の文字コード | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6h　ページ内フラグメント移動 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6i　ページ内検索 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6j　見出し・リンク一覧からの移動 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6k　ふりがな・計測値・進捗などの表示 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6l　フォーム部品の読み取り表示 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6m　メディア・埋め込み要素の読み取り表示 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6n　表の rowspan | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6o　本文テキストのコピー | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6p　進む・履歴一覧 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6q　現在のページ情報 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6r　本文のキーボード操作 | [02-fetch-html-viewer.md](02-fetch-html-viewer.md) |
| 段6s　クラスとインライン style | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6t　非表示要素 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6u　リンク先の表示とリンクURLのコピー | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6v　本文の範囲選択コピー | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6w　タブ表示（複数文書の保持と切替） | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6x　引用・整形済みテキスト・コードの表示 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6y　details と summary の折りたたみ表示 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6z　定義リストと強調・注記・連絡先 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6aa　訂正・下線と行内の意味要素 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6ab　図・表題・区切り線 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6ac　セクション間の余白 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6ad　文字の強調・行揃え・行間 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6ae　余白・枠・書体 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6af　CSS 配置と書体の補正 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6ag　CSS の書体継承と非表示要素の背景 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6ah　CSS セレクターと詳細度 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6ai　CSS セレクターの補完 | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6aj　head 終了後の要素と暗黙の body | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6ak　body 直下の裸テキスト | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6al　表直下の本文と frameset | [03-css-and-html-elements.md](03-css-and-html-elements.md) |
| 段6am　表内部の本文と入れ子表の表示順 | [04-css-rules.md](04-css-rules.md) |
| 段6an　明示 html・body の属性マージ | [04-css-rules.md](04-css-rules.md) |
| 段6ao　CSS 構造疑似クラス | [04-css-rules.md](04-css-rules.md) |
| 段6ap　CSS 変数 | [04-css-rules.md](04-css-rules.md) |
| 段6aq　論理疑似クラス | [04-css-rules.md](04-css-rules.md) |
| 段6ar　画面幅に応じた @media 規則 | [04-css-rules.md](04-css-rules.md) |
| 段6as　要素の幅、字下げ、文字間隔、透明度と大文字・小文字 | [04-css-rules.md](04-css-rules.md) |
| 段6at　CSS の `@supports` 規則 | [04-css-rules.md](04-css-rules.md) |
| 段6au　CSS の `calc()`・`min()`・`max()`・`clamp()` | [04-css-rules.md](04-css-rules.md) |
| 段6av　疑似要素 `::before`・`::after` の生成文字 | [04-css-rules.md](04-css-rules.md) |
| 段6aw　ブロックの高さと内容のはみ出し | [04-css-rules.md](04-css-rules.md) |
| 段6ax　CSS の `!important` | [04-css-rules.md](04-css-rules.md) |
| 段6ay　CSS の `:has()` | [04-css-rules.md](04-css-rules.md) |
| 段6az　CSS の `@container` 規則（コンテナクエリ） | [04-css-rules.md](04-css-rules.md) |
| 段6ba　CSS のコンテナ相対単位（`cqw` / `cqh` / `cqi` / `cqb` / `cqmin` / `cqmax`） | [05-position-and-container-units.md](05-position-and-container-units.md) |
| 段6bb　CSS の `style()` スタイルクエリ（`@container style(...)`） | [05-position-and-container-units.md](05-position-and-container-units.md) |
| 段6bc　`float`・`clear` と `position: static` / `relative` の配置 | [05-position-and-container-units.md](05-position-and-container-units.md) |
| 段6bd　`position: absolute` 配置の一部対応 | [05-position-and-container-units.md](05-position-and-container-units.md) |
| 段6be　`position: fixed` / `sticky` の一部と `z-index` 対応 | [05-position-and-container-units.md](05-position-and-container-units.md) |
| 段6bf　行内要素へのクラス指定適用の不具合解消と残り行内要素の整備 | [05-position-and-container-units.md](05-position-and-container-units.md) |
| 段6bg　`position: sticky` の `bottom` / `left` / `right` 方向への拡張 | [05-position-and-container-units.md](05-position-and-container-units.md) |
| 段6bh　`display: flex` の限定範囲に対応 | [06-flex-grid.md](06-flex-grid.md) |
| 段6bi　`display: grid` の限定範囲に対応 | [06-flex-grid.md](06-flex-grid.md) |
| 段6bj　grid 残り補完（`minmax`・`auto-fill`/`auto-fit`・`grid-template-areas`・`justify`/`align-content`） | [06-flex-grid.md](06-flex-grid.md) |
| 段6bk　grid 残り補完2（`inline-grid`・`grid-auto-flow`・`grid-auto-columns`/`rows`・個別指定と負行番号） | [06-flex-grid.md](06-flex-grid.md) |
| 段6bl　grid 残り補完3（行名・`calc()` トラック・`min-content` / `max-content` / `fit-content()`） | [06-flex-grid.md](06-flex-grid.md) |
| 段6bm　flex 残り補完（`inline-flex`・`align-content`・`wrap-reverse`・`margin: auto` の余り吸収） | [07-flex-grid-block.md](07-flex-grid-block.md) |
| 段6bn　grid 残り補完4（`subgrid`・`grid-template` 短縮形・`repeat(auto-fill\|auto-fit)` の中の行名と内在寸法） | [07-flex-grid-block.md](07-flex-grid-block.md) |
| 段6bo　ブロック残り補完（`display: inline-block`・ブロックの `margin: auto` 左右中央寄せ） | [07-flex-grid-block.md](07-flex-grid-block.md) |
| 段6bp　表示形式残り補完（`display: flow-root`・`table` / `inline-table`・表の `margin: auto` 左右中央寄せ） | [07-flex-grid-block.md](07-flex-grid-block.md) |
| 段6bq　CSS `@layer`（カスケードレイヤー）の限定対応 | [07-flex-grid-block.md](07-flex-grid-block.md) |
| 段6br　`vertical-align` 残り補完（行内要素・`inline-block` 等のベースライン揃え・表セル内 `vertical-align`） | [08-tables-1.md](08-tables-1.md) |
| 段6bs　表の部品 `display` 残り補完（`table-row`・`table-cell`・行グループ・`table-caption` の限定対応） | [08-tables-1.md](08-tables-1.md) |
| 段6bt　表残り補完2（列要素・`table-layout`・`border-collapse` / `border-spacing` の限定対応） | [08-tables-1.md](08-tables-1.md) |
| 段6bu　表残り補完3（`empty-cells`・`caption-side`・`visibility: collapse` の限定対応） | [08-tables-1.md](08-tables-1.md) |
| 段6bv　表残り補完4（段6bu の指摘修正・キャプション幅・`table-layout: fixed` の表 `width`・行/セルの `height`） | [08-tables-1.md](08-tables-1.md) |
| 段6bw　表残り補完5（CSS表の `table-layout: fixed` 配分・列幅の余り・表の `height`・`height` 属性・段6bv の軽微所見） | [09-tables-2.md](09-tables-2.md) |
| 段6bx　表残り補完6（inline-table等の配分・キャプション高さ/min-height・min/max-width配分） | [09-tables-2.md](09-tables-2.md) |
| 段6by　box-sizing（content-box / border-box）対応 | [09-tables-2.md](09-tables-2.md) |
| 段6bz　表残り補完7（縦並び切替表の高さ配分・余り再配分・列要素の背景罫線・`border-collapse` の統合） | [09-tables-2.md](09-tables-2.md) |
| 段6ca　表残り補完8（`border-collapse: collapse` の優先規則・辺ずれの統合・縦並びの列要素・`table-layout: auto` の余り・列グループの枠） | [09-tables-2.md](09-tables-2.md) |
| 段6cb　表残り補完9（`hidden` の罫線・縦並びで複数列を跨ぐ列要素・列要素が強いときの隣のセルの辺・表罫線の優先） | [09-tables-2.md](09-tables-2.md) |
| 段6cc　リスト・テキスト残り補完（`white-space`・`overflow-wrap` / `word-break`・`text-overflow: ellipsis`・`list-style` 系） | [10-text-and-tables.md](10-text-and-tables.md) |
| 段6cd　リスト・テキスト残り補完2（`break-spaces`・禁則とハイフンの折り返し・インラインの箱を含む行・`type` 属性・`::marker`・`outside` のぶら下げ） | [10-text-and-tables.md](10-text-and-tables.md) |
| 段6ce　表残り補完10（列要素・行・行グループの `hidden`・`hidden` のセルと表罫線・上下辺の列要素優先・同順位色違い・表罫線の省略） | [10-text-and-tables.md](10-text-and-tables.md) |
| 段6cf　表残り補完11（CSS 行・行グループの `hidden`・列要素と表罫線の優先・縦並びの列要素 `hidden`・同順位の色違い） | [10-text-and-tables.md](10-text-and-tables.md) |
| 段6cg　表残り補完12（入れ子表の左右罫線・列の太い罫線による置き換え・縦並びで跨ぐセルの列 `hidden`・色違い） | [10-text-and-tables.md](10-text-and-tables.md) |
| 段6ch　表残り補完13（縦並びでの表自身の罫線の省略・暗黙の CSS 表の内側罫線） | [10-text-and-tables.md](10-text-and-tables.md) |
| 段6ci　表残り補完14（縦並びでの強い列の罫線による表罫線の省略） | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cj　表残り補完15（キャプション内の暗黙の CSS 表・縦並びで跨ぐセルの内側の列罫線） | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6ck　aspect-ratio・object-fit・object-position（限定対応） | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cl　aspect-ratio 残り補完（min-height / max-height の幅への移し・flex / grid アイテム・inline-block の % / calc() 幅） | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cm　aspect-ratio 残り補完2 | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cn　aspect-ratio 残り補完3 | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6co　grid/flex 残り補完 | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cp　aspect-ratio 残り補完4 | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cq　grid/flex 残り補完2 | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cr　aspect-ratio 残り補完5 | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cs　grid/flex 残り補完3 | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6ct　aspect-ratio 残り補完6 | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cu　aspect-ratio・内在寸法残り補完7 | [11-aspect-ratio-1.md](11-aspect-ratio-1.md) |
| 段6cv　aspect-ratio・内在寸法残り補完8 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6cw　`<col>` の cq 単位（既存問題の修正） | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6cx　列まわりの cq 単位残り（既存問題の修正） | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6cy　grid トラックの cq 単位 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6cz　grid-template / grid 省略形の cq 単位 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6da　aspect-ratio・内在寸法残り補完9 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6db　aspect-ratio・内在寸法残り補完10 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dc　aspect-ratio・内在寸法残り補完11 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dd　aspect-ratio・内在寸法残り補完12 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6de　aspect-ratio・内在寸法残り補完13 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6df　aspect-ratio・内在寸法残り補完14 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dg　aspect-ratio・内在寸法残り補完15 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dh　aspect-ratio・内在寸法残り補完16 | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6di　aspect-ratio・内在寸法残り補完17（負の位置の文字行の折り返し） | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dj　aspect-ratio・内在寸法残り補完18（safe / unsafe 揃え） | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dk　aspect-ratio・内在寸法残り補完19（flex justify-content のはみ出し配置） | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dl　aspect-ratio・内在寸法残り補完20（grid justify-content / align-content のはみ出し配置） | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dm　aspect-ratio・内在寸法残り補完21（flex align-content のはみ出し配置） | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dn　aspect-ratio・内在寸法残り補完22（flex justify-content: safe left / safe right の始端寄せ） | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6do　aspect-ratio・内在寸法残り補完23（flex/grid align-items・align-self の交差軸はみ出し配置） | [12-aspect-ratio-2.md](12-aspect-ratio-2.md) |
| 段6dp　aspect-ratio・内在寸法残り補完24（grid 列の内在寸法トラックとアイテムの指定幅） | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6dq　aspect-ratio・内在寸法残り補完25（grid fr 列の自動最小値と指定幅） | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6dr　aspect-ratio・内在寸法残り補完26（表セルの指定幅と自動レイアウトの列幅） | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6ds　自動レイアウトの表の colspan セルの指定幅 | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6dt　表幅確定時の自動レイアウトの表セルの width:% | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6du　表要素自体の width: min-content / max-content / fit-content | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6dv　自動レイアウトの表の上下限と width:fit-content(<長さ>) | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6dw　自動レイアウトの表自身の min-width / max-width: fit-content(<長さ>) | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6dx　自動レイアウトの表のセルの width: min-content / max-content / fit-content / fit-content(<長さ>) | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6dy　自動レイアウトの表のセルの min-width / max-width: min-content / max-content / fit-content / fit-content(<長さ>) | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6dz　自動レイアウトの表のセルの fit-content（引数なし）の利用できる幅 | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6ea　自動レイアウトの表のセルの長さの min-width と内在寸法キーワードの max-width の競合 | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6eb　自動レイアウトの表のセルの内在寸法キーワードの min-width と長さの max-width の競合（現行維持の固定） | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6ec　table-layout:fixed の表の先頭行のセルの内在寸法キーワード（min-width / max-width） | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6ed　セルの fit-content(<長さ>) の余白・枠線換算（仕様確認と現行維持の固定） | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6ee　セルの長さの min-width / max-width の content-box 換算 | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6ef　表のセル・行・行グループの margin を仕様どおり無視する | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6eg　行・行グループの padding と border | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6eh　列・列グループの border | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6ei　collapse の表自身の padding | [13-aspect-and-tables.md](13-aspect-and-tables.md) |
| 段6ej　幅不足時の縦並び表示での表自身と列・列グループの罫線の競合 | [14-tables-3.md](14-tables-3.md) |
| 段6ek　inline-table の表自身と列・列グループの罫線の競合 | [14-tables-3.md](14-tables-3.md) |
| 段6el　inline-table で列・列グループが勝つ辺の表自身の罫線の区間省略 | [14-tables-3.md](14-tables-3.md) |
| 段6em　float・position で包みを持たない inline-table の罫線競合（実測と固定） | [14-tables-3.md](14-tables-3.md) |
| 段6en　sticky・flex / grid の子の inline-table の罫線競合（実測と固定） | [14-tables-3.md](14-tables-3.md) |
| 段6eo　position:absolute / fixed の flex・grid の子の inline-table の罫線競合（実測と固定） | [14-tables-3.md](14-tables-3.md) |
| 段6ep　flex・grid 直下の表の幅 | [14-tables-3.md](14-tables-3.md) |
| 段6eq　表の height の扱いを display:table と display:inline-table で揃える | [14-tables-3.md](14-tables-3.md) |
| 段6er　表の max-height と、指定の height が内容より高いときの行高配分 | [14-tables-3.md](14-tables-3.md) |
| 段6es　指定の height が内容より高いとき、セルの枠・区切りの縦線を行の高さまで伸ばす | [14-tables-3.md](14-tables-3.md) |
| 段6et　表のセル（td・th）の背景色 | [14-tables-3.md](14-tables-3.md) |
| 段6eu　vertical-align: middle / bottom で、枠・背景はセル箱全体に固定し、内容だけを揃える | [14-tables-3.md](14-tables-3.md) |
| 段6ev　vertical-align: top / baseline のセル枠 | [14-tables-3.md](14-tables-3.md) |
| 段6ew　border-collapse: collapse で余りがあるとき、枠をセル箱全体に描き、middle / bottom を揃え直す | [14-tables-3.md](14-tables-3.md) |
| 段6ex　vertical-align 未指定セルの枠をセル箱全体に描く | [14-tables-3.md](14-tables-3.md) |
| 段6ey　rgb() / rgba() 色構文と既存合成経路への接続 | [15-color-1.md](15-color-1.md) |
| 段6ez　#rgba / #rrggbbaa 16進アルファ表記と既存合成経路への接続 | [15-color-1.md](15-color-1.md) |
| 段6fa　hsl() / hsla() 色構文と既存合成経路への接続 | [15-color-1.md](15-color-1.md) |
| 段6fb　hwb() 色構文と既存合成経路への接続 | [15-color-1.md](15-color-1.md) |
| 段6fc　lab() 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fd　lch() 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fe　oklab() 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6ff　oklch() 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fg　color(srgb …) 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fh　color(srgb-linear …) 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fi　color(display-p3 …) 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fj　color(a98-rgb …) 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fk　color(prophoto-rgb …) 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fl　color(rec2020 …) 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fm　color(xyz …) 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fn　color(xyz-d50 …) 色構文と既存合成経路への接続 | [16-color-2.md](16-color-2.md) |
| 段6fo　color(xyz-d65 …) | [16-color-2.md](16-color-2.md) |
| 段6fp　`lab()` の `none` 成分 | [16-color-2.md](16-color-2.md) |
| 段6fq　`lch()` の `none` 成分 | [16-color-2.md](16-color-2.md) |
| 段6fr　`oklab()` の `none` 成分 | [16-color-2.md](16-color-2.md) |
| 段6fs　`oklch()` の `none` 成分 | [16-color-2.md](16-color-2.md) |
| 段6ft　`rgb()` / `rgba()` の `none` 成分 | [16-color-2.md](16-color-2.md) |
| 段6fu　`hsl()` / `hsla()` の `none` 成分 | [16-color-2.md](16-color-2.md) |
| 段6fv　`hwb()` の `none` 成分 | [16-color-2.md](16-color-2.md) |
| 段6fw　`color()` の `none` 成分 | [16-color-2.md](16-color-2.md) |
| 段6fx　`color-mix()`（`srgb` 補間） | [16-color-2.md](16-color-2.md) |
| 段6fy　`color-mix()`（`srgb-linear` 補間） | [16-color-2.md](16-color-2.md) |
| 段6fz　`color-mix()`（`oklab` 補間） | [16-color-2.md](16-color-2.md) |
| 段6ga　`color-mix()`（`lab` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gb　`color-mix()`（`xyz` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gc　`color-mix()`（`display-p3` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gd　`color-mix()`（`a98-rgb` 補間） | [16-color-2.md](16-color-2.md) |
| 段6ge　`color-mix()`（`prophoto-rgb` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gf　`color-mix()`（`rec2020` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gg　`color-mix()`（`display-p3-linear` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gh　`color-mix()`（`xyz-d50` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gi　`color-mix()`（`xyz-d65` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gj　`color-mix()`（補間色空間省略・既定 `oklab`） | [16-color-2.md](16-color-2.md) |
| 段6gk　`color-mix()`（`oklch` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gl　`color-mix()`（`lch` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gm　`color-mix()`（`hsl` 補間） | [16-color-2.md](16-color-2.md) |
| 段6gn　`color-mix()`（`hwb` 補間） | [16-color-2.md](16-color-2.md) |
| 段6go　`color-mix()`（色相補間法の明示指定） | [16-color-2.md](16-color-2.md) |
| 段6gp　`color-mix()`（入れ子の `color-mix()`） | [16-color-2.md](16-color-2.md) |
| 段6gq　`color-mix()`（`currentcolor` との混合） | [16-color-2.md](16-color-2.md) |
| 段6gr　`color(display-p3-linear …)` 入力 | [16-color-2.md](16-color-2.md) |
| 段6gs　`color-mix()` に1色・3色以上（多色混合）を追加 | [16-color-2.md](16-color-2.md) |
| 段6gt　`rgb()` / `rgba()` に相対色構文（`from …`）を追加 | [16-color-2.md](16-color-2.md) |
| 段6gu　`hsl()` / `hsla()` に相対色構文（`from …`）を追加 | [16-color-2.md](16-color-2.md) |
| 段6gv　`hwb()` に相対色構文（`from …`）を追加 | [16-color-2.md](16-color-2.md) |
| 段6gw　`lab()` に相対色構文（`from …`）を追加 | [16-color-2.md](16-color-2.md) |
| 段6gx　`lch()` に相対色構文（`from …`）を追加 | [16-color-2.md](16-color-2.md) |
| 段6gy　`oklab()` に相対色構文（`from …`）を追加 | [16-color-2.md](16-color-2.md) |
| 段6gz　`oklch()` に相対色構文（`from …`）を追加 | [16-color-2.md](16-color-2.md) |
| 段6ha　`color()` に相対色構文（`from …`）を追加 | [16-color-2.md](16-color-2.md) |
| 段6hb　絶対 `rgb()` / `rgba()` の成分・アルファに `calc()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6hc　絶対 `hsl()` / `hsla()` の色相・彩度・明度・アルファに `calc()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6hd　絶対 `hwb()` の色相・白み・黒み・アルファに `calc()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6he　絶対 `lab()` の明度・a・b・アルファに `calc()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6hf　絶対 `lch()` の明度・彩度・色相・アルファに `calc()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6hg　絶対 `oklab()` の明度・a・b・アルファに `calc()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6hh　絶対 `oklch()` の明度・彩度・色相・アルファに `calc()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6hi　絶対 `color()` の各定義済み空間の成分・アルファに `calc()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6hj　`rec2020` の伝達関数をガンマ 2.4（BT.1886）へ是正 | [16-color-2.md](16-color-2.md) |
| 段6hk　色成分の `calc()` での数値と百分率の加減算・非有限値 | [16-color-2.md](16-color-2.md) |
| 段6hl　`color-mix()` の割合に `calc()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6hm　色成分・アルファ・`color-mix()` 割合に `min()`・`max()`・`clamp()` を追加 | [16-color-2.md](16-color-2.md) |
| 段6hn　`light-dark()` と `color-scheme` | [16-color-2.md](16-color-2.md) |
| 段6ho　`prefers-color-scheme` を `@media` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6hp　`forced-colors` を `@media` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6hq　`prefers-contrast` を `@media` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6hr　`prefers-reduced-motion` を `@media` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6hs　`prefers-reduced-transparency` を `@media` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6ht　`prefers-reduced-data` を `@media` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6hu　`inverted-colors` を `@media` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6hv　色成分・アルファ・`color-mix()` 割合への三角関数の接続 | [16-color-2.md](16-color-2.md) |
| 段6hw　百分率どうしの除算と色相の型照合 | [16-color-2.md](16-color-2.md) |
| 段6hx　8ビット直列化の .5 丸めを +∞ 方向へ統一 | [16-color-2.md](16-color-2.md) |
| 段6hy　色成分・アルファ・`color-mix()` 割合への `abs()`・`sign()` の接続 | [16-color-2.md](16-color-2.md) |
| 段6hz　色の計算での数学定数 `pi`・`e` | [16-color-2.md](16-color-2.md) |
| 段6ia　`scripting` を `@media` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6ib　色成分・アルファ・`color-mix()` 割合への `pow()`・`sqrt()` の接続 | [16-color-2.md](16-color-2.md) |
| 段6ic　色成分・アルファ・`color-mix()` 割合への `hypot()`・`log()`・`exp()` の接続 | [16-color-2.md](16-color-2.md) |
| 段6id　色成分・アルファ・`color-mix()` 割合への `round()`・`mod()`・`rem()` の接続 | [16-color-2.md](16-color-2.md) |
| 段6ie　JS 許可状態を `scripting` メディアクエリへ反映 | [16-color-2.md](16-color-2.md) |
| 段6if　`@color-profile` と `color(--* …)`（埋め込み行列型 RGB ICC） | [16-color-2.md](16-color-2.md) |
| 段6ig　カスタム色を `color-mix()`・相対色構文・`light-dark()` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6ih　`color-mix(in --名前, …)` 補間色空間指定へのカスタム色空間接続 | [16-color-2.md](16-color-2.md) |
| 段6ii　`components` と相対色の結果色空間 `color(from 色 --名前 …)` | [16-color-2.md](16-color-2.md) |
| 段6ij　LUT 型（RGB・CMYK）の ICC プロファイルを `color(--* …)` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6ik　行列型カスタム色の成分数を不足 0・余り無視にする | [16-color-2.md](16-color-2.md) |
| 段6il　GRAY の ICC プロファイルを `color(--* …)` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6im　B2A0 で LUT 型カスタム色の補間と相対色を有効にする | [16-color-2.md](16-color-2.md) |
| 段6in　GRAY の LUT 型プロファイルを順方向・逆変換へ接続 | [16-color-2.md](16-color-2.md) |
| 段6io　`mAB`（`lutAToBType`）順方向 ICC プロファイルを `color(--* …)` へ接続 | [16-color-2.md](16-color-2.md) |
| 段6ip　`mBA`（`lutBToAType`）逆変換 ICC プロファイルをカスタム色へ接続 | [16-color-2.md](16-color-2.md) |
| 段6iq　`rendering-intent` による ICC タグ選択 | [16-color-2.md](16-color-2.md) |
| 段6ir　absolute-colorimetric の媒体白色点補正 | [16-color-2.md](16-color-2.md) |
| 段6is　v4 未満の表示用（`mntr`）プロファイルの媒体白色点は D50 とみなす | [16-color-2.md](16-color-2.md) |
| 段6it　`mab-mba` 逆方向の媒体白色点補正検査を Y も異なる `wtpt` で強化 | [16-color-2.md](16-color-2.md) |
| 段6iu　Lab・XYZ 装置色空間の LUT 型 ICC | [16-color-2.md](16-color-2.md) |
| 段6iv　その他の3成分装置色空間の LUT 型 ICC | [16-color-2.md](16-color-2.md) |
| 段6iw　nCLR（多色・可変成分数）の LUT 型 ICC | [16-color-2.md](16-color-2.md) |
| 段6ix　LMS 装置色空間の LUT 型 ICC | [16-color-2.md](16-color-2.md) |
| 段6iy　ICC.2 `nc` N チャンネル装置色空間の LUT 型 ICC | [16-color-2.md](16-color-2.md) |
| 段6iz　標準接続条件の `svcn` を持つ ICC.2 LUT | [16-color-2.md](16-color-2.md) |
| 段6ja　恒等変換の `c2sp`・`s2cp` を持つ ICC.2 LUT を登録 | [16-color-2.md](16-color-2.md) |
| 段6jb　使用しない `D2B2`・`B2D2` を持つ ICC.2 LUT を登録 | [16-color-2.md](16-color-2.md) |
| 段6jc　`mpet` 内の `matf` 1 個の `A2B*`・`B2A*` を持つ ICC.2 プロファイルを登録 | [16-color-2.md](16-color-2.md) |
| 段6jd　`mpet` 内の `matf` 複数個の連鎖を持つ A2B・B2A をカスタム色へ接続 | [16-color-2.md](16-color-2.md) |
| 段6je　`c2sp`・`s2cp` の恒等判定と未使用の `D2B2`・`B2D2` の検証を複数の `matf` に拡張 | [16-color-2.md](16-color-2.md) |
| 段6jf　mpet 内の曲線集合 `cvst` と行列 `matf` の混在 | [16-color-2.md](16-color-2.md) |
| 段6jg　mpet 内の `clut` 要素と `matf`・曲線要素の混在 | [16-color-2.md](16-color-2.md) |
| 段6jh　mpet 内の `xclt` 要素と `clut`・`matf`・曲線要素の混在 | [16-color-2.md](16-color-2.md) |
| 段6ji　MCS 署名の装置色空間への指定は未対応 | [16-color-2.md](16-color-2.md) |
| 段6jj　`c2sp`・`s2cp` の恒等判定と未使用 `D2B2`・`B2D2` の検証を混在 `mpet` に拡張 | [16-color-2.md](16-color-2.md) |
| 段6jk　g=2・3 曲線を含む `c2sp`・`s2cp` 恒等判定の限定拡張 | [16-color-2.md](16-color-2.md) |
| 段6jl　saturation で `D2B2`・`B2D2` を実行して接続 | [16-color-2.md](16-color-2.md) |
| 段6jm　対応する intent で `D2B0`・`D2B1`・`D2B3`・`B2D0`・`B2D1`・`B2D3` を実行して接続 | [16-color-2.md](16-color-2.md) |
| 段6jn　媒体白色点が D50 でない版5プロファイルの `D2B3`・`B2D3` を実行して接続 | [16-color-2.md](16-color-2.md) |
| 段6jo　absolute 倍率の分母を PCS 照明にする | [16-color-2.md](16-color-2.md) |
| 段6jp　Lab PCS の Lab⇔XYZ 変換の白色を PCS 照明にする | [16-color-2.md](16-color-2.md) |
| 段6jq　abstract と devicePccTag の適用範囲 | [16-color-2.md](16-color-2.md) |
| 段6jr　無効色（invalid color）の使用値を不透明な黒にする | [16-color-2.md](16-color-2.md) |
| 段6js　未定義カスタム色空間名を参照する色の使用値 | [16-color-2.md](16-color-2.md) |
| 段6jt　相対色の出力色空間にした禁止クラス・未定義名の使用値 | [16-color-2.md](16-color-2.md) |
| 段6ju　成分名を含む相対色の禁止クラス・未定義名の使用値 | [16-color-2.md](16-color-2.md) |
| 段6jv　未定義名・禁止クラスへの相対色での alpha の扱い | [16-color-2.md](16-color-2.md) |
| 段6jw　有効な定義への相対色での alpha の扱い | [16-color-2.md](16-color-2.md) |
| 段6jx　components記述子で alpha を成分名とする場合の扱い | [16-color-2.md](16-color-2.md) |
| 段6jy　構造的に壊れた ICC プロファイルを参照する無効色 | [16-color-2.md](16-color-2.md) |
| 段6jz　未知のクラス署名を持つ ICC プロファイルを参照する無効色 | [16-color-2.md](16-color-2.md) |
| 段6ka　外部 URL・復号失敗・安全上限超過時の ICC 参照色 | [16-color-2.md](16-color-2.md) |
| 段6kb　未対応のデータ色空間を参照する色の使用値 | [16-color-2.md](16-color-2.md) |
| 段6kc　PCS 側が未対応・不正のプロファイルを参照する色の使用値 | [16-color-2.md](16-color-2.md) |
| 段6kd　版5分光 PCS 署名の正否を参照する色の使用値 | [16-color-2.md](16-color-2.md) |
| 段6ke　分光 PCS の波長範囲欄と、PCS 非ゼロ時の分光 PCS 欄 | [16-color-2.md](16-color-2.md) |
| 段6kf　変換経路タグの内部失敗 | [16-color-2.md](16-color-2.md) |
| 段6kg　順変換 LUT の内部と値の異常 | [16-color-2.md](16-color-2.md) |
| 段6kh　rendering intent の代替 | [16-color-2.md](16-color-2.md) |
| 段6ki　版5の rendering intent の代替 | [16-color-2.md](16-color-2.md) |
