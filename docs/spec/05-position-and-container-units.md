# 配置（float・position）とコンテナ相対単位

> この文書は、以前README.mdにあった段ごとの対応範囲と未対応事項の記録を、内容を変えずに移したものです。入口は[README.md](../../README.md)、段番号からの索引は[docs/spec/README.md](README.md)を参照してください。関係する節だけを検索して読んでください。

## 段6ba　CSS のコンテナ相対単位（`cqw` / `cqh` / `cqi` / `cqb` / `cqmin` / `cqmax`）

- 長さ単位 `cqw`・`cqh`・`cqi`・`cqb`・`cqmin`・`cqmax`（英字大小を区別しない）に対応する。
  要素にとって最も近い祖先クエリコンテナ（`container-type: inline-size` / `size`）の
  配置確定後の寸法の1%として解決する。書字方向は横書き固定のため `cqi` は `cqw`、
  `cqb` は `cqh` と一致し、`cqmin`・`cqmax` はインライン・ブロック両寸法の小さい方・大きい方となる。
  `::before`・`::after` は対象要素自身もコンテナとして参照できる。
- 範囲の限定とフォールバック: 該当する祖先コンテナがない場合（`inline-size` のみの祖先しかなく
  `cqh` / `cqb` を使う場合や、行内・表内等でコンテナ寸法が定まらない場合を含む）、
  `cqw`・`cqi` はビューポート幅（`layout` の `width`）の1%へフォールバックする。
  配置関数がビューポート高さを持たないため、`cqh`・`cqb` の該当コンテナなしは 0 として解決し、
  `cqmin`・`cqmax` はそれぞれの小さい方・大きい方とする。
- 要素自身の宣言（`width: 50cqw` 等）は祖先コンテナで解決し、その要素のコンテナ寸法を1回だけ
  確定して子孫へ渡すため、単位の解決結果が自身の寸法へ戻って振動することはない。
- 既存の長さを受け付ける全プロパティ（`width` / `min-width` / `max-width`・`height` / `min-height` /
  `max-height`・`margin`・`padding`・`border-width` の各辺・`font-size`・`line-height`・
  `text-indent`・`letter-spacing`・`word-spacing`）に適用し、CSS変数（`var()`）・数式
  （`calc()` / `min()` / `max()` / `clamp()`、`%` との混在を含む）・カスケード・`!important`・
  インライン指定・`@media` / `@supports` / `@container` 内でも一貫して解決する。
  親の高さが未指定（`auto`）でも `height: 50cqh` 等は祖先 `size` コンテナの高さから解決する。
- `@supports` の宣言判定でも同じ範囲で真偽を一致させる（`opacity`・`font-weight` や未知の単位は偽）。
  不正な記法（未知の単位、非負制約違反、不正な数式、`@container` 条件内の `cqw` 等）はその宣言・
  規則だけを無視する。
- 拡大率100%・200%の両方で追従し、非表示（`display:none` / `visibility:hidden` / `hidden`）と
  検索・コピー・見出し一覧・リンク一覧の対象の一致、上限・信頼境界は変えていない。

### 実ページの確認（段6ba、agy）

`fetch.fetch` で `https://example.com/` へ直接接続して本文を取得し、`kagami.layout`（幅320px）で
8行の配置を確認した（`example.com` 自体はコンテナ相対単位未使用）。コンテナ相対単位の動作と
100%・200%表示・一覧・コピーは `xvfb-run` 下の `test_stage6ba.py`・`test_stage6az.py`・
`test_stage6at.py`・`test_stage6as.py` で通過を確認し、全量試験は CI に任せる。

## 段6bb　CSS の `style()` スタイルクエリ（`@container style(...)`）

- `@container style(<条件>)` に対応する。カスタムプロパティの値一致（`style(--x: y)`）、
  値なしの真偽（`style(--x)`）、および通常プロパティの値一致（`style(color: red)` 等、
  既存の対応プロパティの範囲で判定できるもの）を受け付ける。
- 判定対象は、要素にとって最も近い祖先クエリコンテナ（段6az の `container-type: inline-size` /
  `size` の要素。名前付き `@container <名前> style(...)` はその名前を持つ最も近い祖先）の
  計算済み値とする。該当する祖先コンテナがない場合は一致しない。`::before`・`::after` は
  対象要素自身もコンテナとして参照できる。
- 範囲の限定:
  - 値なしの真偽 `style(--x)` は、カスタムプロパティ `--x` が循環や未解決 `var()` ではなく
    解決済みで、前後の空白を除いて空でない場合に真とする（未定義・空値は偽）。
  - カスタムプロパティの値の比較は、引用符・エスケープの外側にある連続空白を単一空白へ
    正規化し、前後の空白を除いて比較する。
  - 通常プロパティの値は既存の `parse_value` / `VARIABLE_PROPERTIES` / `BOX_PROPERTY` の
    範囲（`display` は `none` / `block` / `inline` のみ、`content` は対象外）で判定する。
    `!important` や `;` を含む条件、未知のプロパティ、不正な値、および単独の `var()` や
    数式関数以外の `var()` 混在値は「不明」として扱い、`not` でも一致しない。
- 寸法条件との `and` / `or` / `not` と括弧の組み合わせ、`style()` 内部での `not` / `and` / `or` と
  括弧の組み合わせに対応する（括弧上限32組、入れ子8段を維持）。
- 継承・カスケード・`!important`・インライン指定・`var()`（コンテナ側・クエリ側の双方）の
  既存規則で解決した値と一貫して比較する。コンテナ自身の様式を変える規則は祖先コンテナで
  1回だけ判定するため振動しない。コンテナのスタイル状態が異なれば判定キャッシュを共有しない。
- 非表示（`display:none` / `visibility:hidden` / `hidden`）と検索・コピー・見出し一覧・
  リンク一覧の対象の一致を壊さず、拡大率100%・200%の両方で追従する。上限（全体10秒、
  転送5回、本文64 KiB、配置2秒、メモリ128 MiB）と信頼境界は変えていない。

### 実ページの確認（段6bb、agy）

`fetch.fetch` で `https://example.com/` へ直接接続して本文を取得し、`kagami.layout`（幅320px）で
8行の配置を確認した（`example.com` 自体は `@container style()` 未使用）。`style()` の各条件・
組み合わせ・100%・200%表示・一覧・コピーは `test_stage6bb.py` と変更範囲の関連テスト
（`test_stage6az.py`・`test_stage6ba.py`）で通過を確認し、全量試験は CI に任せる。


## 段6bc　`float`・`clear` と `position: static` / `relative` の配置

- `float: left` / `right` / `none` に対応する。ブロック要素（`display:block` の `::before`・
  `::after` 生成文字を含む）を指定側へ寄せて置く。幅は既存の `width`・`min-width`・`max-width`
  の規則に従い、幅指定がなければ内容の自然な幅（折り返さない最長行の幅に、内側の余白・枠線・
  引用の字下げを加えたもの）を使う。内容の幅は配置可能な幅を上限とし、超える分は折り返す。
- 後続の本文は行ごとに、行の上端が浮動要素の上端から下端までの範囲にあれば浮動要素の外側へ
  利用可能な幅を縮めて回り込み、下端を過ぎた行から通常の幅へ戻る。残る幅に字下げ（`dd` 等）・
  `summary` の印と一字分が収まらない行は、重なっている浮動要素の最も浅い下端まで下げる。浮動要素は通常の流れを進めないため、後続は
  浮動要素を置く前の位置から始まる。親の枠の外へはみ出した浮動要素も後続の本文を回り込ませ、
  文書と表のセルの高さは浮動要素の下端までを含む。
- 同じ側の浮動要素が複数ある場合は先の浮動要素の隣へ重ならずに並べ、収まらなければ収まる高さ
  （重なる浮動要素の下端）まで下へ回す。先に置いた浮動要素の上端より上には置かない。並べる位置は
  置く高さ（上端）で判定する。
- `clear: left` / `right` / `both` / `none` に対応し、該当側の浮動要素の下端より後ろから配置を
  再開する。浮動要素自身の `clear` はその浮動要素だけを下げ、後続の流れは変えない。
  本文のない要素（`<div style="clear:both"></div>`）と、`content:""` の `display:block` 生成文字
  （`::after` による clearfix）の `clear` も効く。子ブロック（空白だけの本文と空の表を除く）を持たずに閉じた
  浮動でない要素に限って印を置き、節間の隙間を作らない。中身のある要素の `clear` は最初のブロックの
  枠を開くときに適用し、節間の隙間は枠の外に置く。
- `position: static`（既定）と `position: relative` に対応する。`relative` では `top`・`right`・
  `bottom`・`left`（`auto`、正負の px・em・rem・%、`calc()` 等の数式、`cqw` 等の既存の長さの
  規則の範囲）で描画位置だけをずらし、通常フロー上の位置（行の y）と後続の配置は変えない。
  `left` と `right` の両方があれば `left`、`top` と `bottom` の両方があれば `top` を使う。
  左右の % は包含ブロックの幅に対する割合で、上下の % は包含ブロックの高さが定まらないため
  `auto` として扱う。`cqw` 等のコンテナ相対単位は上下左右とも祖先コンテナの寸法で解決する。ずらし量は表示幅の上限（16384px）で止める。背景・枠線・引用線も一緒にずらす。
  回り込みの範囲は浮動要素のずらす前の位置で決まる。
- `position: absolute` / `fixed` / `sticky` はカスケードでは通常どおり競合するが、配置では
  従来どおり無視して通常の流れに置く（ずらし量も適用しない）。`inline-grid` は未対応のまま（flex は段6bh、grid は段6bi）。
  `@supports` では `float`・`clear`・`top` 等の宣言と `position: static` / `relative` を真、
  `position: absolute` / `fixed` / `sticky` を偽とする。
- 範囲の限定:
  - 表の要素（`table`・行・セル等）、`html`・`body`、行内要素の `float`・`clear`・`position` は
    無視する。セル内のブロックの浮動要素はそのセルの中だけで回り込む。
  - 表と水平線は、開始位置で浮動要素を避けた幅にまとめて置く（行ごとには回り込まない）。
    背景（高さ指定のある枠の塗り）や枠線を持つ枠も、浮動要素の下に描かないよう開始位置で横へ避ける。
    それ以外の枠は浮動要素の下へ広がり、中の行だけが回り込む。
  - 枠の入れ子は従来どおり8段まで。同時に回り込み対象とする浮動要素は配置領域（文書・表のセル）
    ごとに64個までとし、超えた分は通常の流れで置く。下端を通り過ぎた浮動要素は数から外す。
  - 幅指定のない浮動要素をクエリコンテナにした場合、`@container` の判定に使う幅は従来どおり
    配置可能な幅で、内容の自然な幅ではない。`float: inherit` 等の全体キーワードは未対応で宣言を無視する。
  - 見出し一覧・リンク一覧・アンカーの位置は通常フロー上の位置のままとする。浮動要素の行は
    同じ高さの本文と別の行として全文・範囲コピーし、検索も浮動要素と本文をまたいで一致させない。
- カスケード・詳細度・出現順序・インライン指定・`!important`・CSS変数（`var()`）・`@media`・
  `@supports`・`@container`（`style()` を含む）内の指定と一貫する。`float`・`clear`・`position`・
  ずらし量は継承しない。不正な値・未知の値は宣言だけを無視し、後続の規則・要素は壊さない。
- 非表示（`display:none` / `visibility:hidden` / `hidden`）の要素は浮動・回り込みの対象にせず、
  検索・コピー・見出し一覧・リンク一覧の対象の一致を保つ。拡大率100%・200%の両方で追従する。
- 上限（全体10秒、転送5回、本文64 KiB、配置2秒、メモリ128 MiB）と信頼境界は変えていない。

### 実ページの確認（段6bc、Claude Duet）

`fetch.fetch` で `https://example.com/` への直接接続を試みたが「HTTPS取得に失敗しました」となり、
実ページの表示は未確認（この実行環境は外部へ直接接続できない）。この環境には Tk がないため、
`test_stage6bc.py` の画面試験（100%・200%での配置と検索・全文コピー・見出し一覧・リンク一覧の一致）は
Tk を模擬に置き換えた状態でだけ通過を確認し、実際の Tk での確認は CI に任せる。配置関数の固定試験と
変更範囲の関連試験は手元で通過した。全量試験は CI に任せる。


## 段6bd　`position: absolute` 配置の一部対応

- `position: absolute` に対応する。対象要素は通常フローから外し、後続要素の配置・行の高さ・
  親ボックスや表のセルの高さを押し広げない。`position: absolute` 要素に指定された `float`・
  `clear` は無効として無視する。
- 包含ブロック:
  - 最も近い `position: relative` または `position: absolute` の祖先要素のパディングボックス
    （マージンと枠線の内側、パディングを含む範囲）を包含ブロックとする。`position: relative`
    の祖先は `top`・`right`・`bottom`・`left` がすべて `auto` でも包含ブロックになり、祖先自身
    がずらされている場合は絶対配置の子要素も一緒に追従する。
  - 該当する祖先が無い場合は、配置領域全体（文書全体、または表のセル内であればそのセルの配置領域）
    を包含ブロックとする。文書全体が包含ブロックの場合の高さ基準は通常フローの文書高さ（浮動要素
    の下端を含む）とする。
  - `position: fixed` / `sticky` は未対応のため包含ブロックにしない。
- オフセット（`top`・`right`・`bottom`・`left`）と寸法:
  - 既存の長さ・%・`calc()` 等の数式・コンテナ相対単位（`cqw`/`cqh` 等）・負の値に対応する。
    左右の % は包含ブロックの幅、上下の % は包含ブロックの高さに対する割合で解決する。
    最終座標は表示幅の上限（16384px × 拡大率）で止める。
  - 両方向指定: `left` と `right` の両方が指定され `width` が未指定（`auto`）の場合は左右の
    オフセット間に幅を引き伸ばし（`min-width`・`max-width` を適用）、`width` 指定がある場合は
    `left` を優先する。`top` と `bottom` の両方が指定され `height` が未指定（`auto`）の場合は
    上下のオフセット間に高さを引き伸ばし（`min-height`・`max-height` および `overflow: hidden/clip`
    による切り捨てを適用。空の背景・枠線要素も含む）、`height` 指定がある場合は `top` を優先する。
  - 全 `auto`（未指定）: 左右とも `auto` の場合は通常フロー上の静的水平位置（親の内側左端）、
    上下とも `auto` の場合は通常フロー上の静的垂直位置（開いた時点の `y`）に置く。
  - 幅・高さは既存の `width`・`min-width`・`max-width`・`height`・`min-height`・`max-height` の
    規則に従い、幅未指定かつ左右両指定でない場合は内容の自然な幅（包含ブロック幅を上限として折り返し）
    を使う。背景（`background-color`）・枠線・引用線も要素と一緒に配置する。
- 重なり順・未対応範囲:
  - 描画順は背景・枠線を文書順で先に描き、その上に文字をまとめて描く（絶対配置要素の背景も後続の通常要素の背景の下になり、文字は常に背景より上に出る）。`z-index` は未対応（宣言を無視する）。
  - `position: fixed` / `sticky`、grid 配置は本段でも未対応で、配置では従来どおり無視する
    （カスケードでは競合する）。`@supports` では `position: absolute` を真、`fixed` / `sticky` を
    偽とする。`@container style()` でも同じ値で判定する。
- 範囲の限定:
  - 表の要素（`table`・行・セル等）、`html`・`body`、行内要素の `position: absolute` は無視し、
    既存の表・行内配置を壊さない。セル内のブロック要素の絶対配置はそのセルの中で配置し、セルの
    高さを押し広げない。`display: block` の `::before`・`::after` 生成文字は対象に含める。
  - 枠の入れ子は従来どおり8段まで。配置領域（文書・表のセル）ごとに絶対配置とする要素は
    最大64個までとし、超えた分は通常の流れで置く。
  - 検索・コピー・一覧: 絶対配置要素の行は同じ高さの本文や別の絶対配置要素の行とつなげず、
    全文・範囲コピーでは別の行とし、検索も本文とまたいで一致させない（段6bcの浮動要素と一貫）。
    見出し一覧・リンク一覧・アンカーの位置は絶対配置後の位置に追従する。
  - 文書の高さ・スクロール範囲: 絶対配置要素は親ボックスや表のセルの高さを押し広げないが、
    文書全体の高さ・スクロール範囲には絶対配置要素の下端（`overflow: hidden/clip` で切り捨てられた
    場合はその境界まで。祖先の `relative` による描画位置のずらしは含まない）を含める。
- カスケード・詳細度・出現順序・インライン指定・`!important`・CSS変数（`var()`）・`@media`・
  `@supports`・`@container`（`style()` を含む）内の指定と一貫する。`position` とオフセットは
  継承しない。不正な値・未知の値は宣言だけを無視し、後続の規則・要素は壊さない。
- 非表示（`display:none` / `visibility:hidden` / `hidden`）の要素は絶対配置の対象にせず、
  検索・コピー・見出し一覧・リンク一覧の対象の一致を保つ。拡大率100%・200%の両方で追従する。
- 上限（全体10秒、転送5回、本文64 KiB、配置2秒、メモリ128 MiB）と信頼境界は変えていない。

### 実ページの確認（段6bd、agy）

`fetch.fetch("https://example.com/")` で実ページを取得し、拡大率100%・200%（幅640px/1280px）で
`kagami.layout` と `viewer.document_text` を実行して6行・高さ120/240・タイトル `Example Domain`・
本文161文字が正常に配置されることを確認した。また、CPython 3.12・実 Tk（`xvfb-run`）環境で
`test_stage6bd.py`（`ViewerTests` を含む25件）および関連試験（`test_stage6bc.py` 24件・
`test_stage6bb.py` 9件・`test_kagami.py` 10件）の通過を確認した（`test_tables.py` は15件通過、
`test_large_table_within_limits` は本環境で `origin/main` と同等の約1.95秒で2秒境界付近のため
全量試験と合わせて CI に任せる）。


## 段6be　`position: fixed` / `sticky` の一部と `z-index` 対応

- `z-index` に対応する。`position` が `relative` / `absolute` / `fixed` / `sticky` の要素（および
  `display: block` の `::before`・`::after` 生成文字）に整数値（`calc()` を含む。32ビット符号付き
  整数範囲に丸め）が指定された場合、描画順（背景・枠線・引用線・文字・水平線）を `z-index` の昇順、
  同値・`auto`（`0` 扱い）の場合は文書順で決める。負の値も扱い、配置済みでない（`static`）要素の
  `z-index` は無視する。
  - 重なり文脈（stacking context）の入れ子: 親の整数 `z-index` は `z-index: auto` の子孫へ層を
    引き継ぐが、重なり文脈の入れ子による遮断（親の `z-index` の内側に子の整数 `z-index` を閉じ込める
    扱い）は行わず、配置済みの子孫が独自の整数 `z-index` を持つ場合はその数値の層で描く。
  - 描画は `z` の層ごとに背景・枠線・引用線を先に描き、その上に文字・水平線を描く。検索・コピー・
    見出し一覧・リンク一覧の対象と順序は描画順の変更で変えない。
- `position: fixed` に対応する。対象要素は通常フローから外し（段6bdの `absolute` と同様、後続要素の
  配置・行の高さ・親ボックスや表のセルの高さを押し広げない。`float`・`clear` は無視する）、包含ブロック
  は表示領域（ビューポート相当。`kagami.layout(..., viewport_height=...)` で渡し、省略時は既定
  `600px × 拡大率`）とする。
  - `top`・`right`・`bottom`・`left` のオフセット・両方向指定による引き伸ばし・全 `auto`（静的開始位置）・
    幅/高さ制約・`overflow: hidden/clip` の扱いは段6bdの規則と一貫させる。祖先の `position: relative`
    によるずらしや `overflow: hidden` による切り捨ては受けない。
  - 文書の高さ・スクロール範囲: 固定要素は原則として文書全体の高さ・スクロール範囲に含めない。
- `position: sticky` に対応する。対象要素は通常フロー上の位置を基本とし、後続要素の配置・親ボックスの
  高さは通常フローどおりとする。
  - 粘着の方向: `top` 指定のみ対応する（`bottom` / `left` / `right` の粘着は本段では未対応で、段6bgで対応した。`top: auto`
    の場合はスクロール時に粘着しないが、`absolute` の包含ブロックと `z-index` の対象にはなる）。
  - 留まる範囲: 直近の囲む枠（寸法・余白・枠線・背景・配置等を持つ親ボックス）のコンテンツ領域下端まで
    とし、囲む枠がない場合は文書全体の高さまでとする。
  - スクロール位置に依存する描画の契機: 閲覧器（`viewer.py`）では初回描画時、および Tk Canvas の
    スクロール通知（`yscrollcommand`）や `yview_moveto`（スクロールバー・ホイール・キー操作・アンカー
    移動・検索・タブ切り替え・履歴移動）のたびに固定・粘着要素の Canvas 項目を差分移動して追従させる。
    ウィンドウ高さ変更時に固定・粘着要素がある場合は再配置する。
- 包含ブロック・`@supports`・`@container style()`・未対応範囲:
  - `position: fixed` / `sticky` 要素のパディングボックスを `position: absolute` 子孫の包含ブロックとし、
    スクロール時も一緒に追従する（段6bdの除外扱いを更新）。
  - `@supports` と `@container style()` で `position: fixed` / `sticky` と `z-index` を真とする。
  - `inline-grid` は本段でも未対応で、従来どおり無視する（flex は段6bh、grid は段6bi）。
- 範囲の限定・個数上限:
  - 表の要素（`table`・行・セル等）、`html`・`body`、行内要素の `position: fixed` / `sticky` と
    `z-index` は無視し、既存の表・行内配置を壊さない（段6bdと一貫）。セル内のブロック要素の
    `position: fixed` は表示領域基準で配置し、セル高さや表罫線 `│` に影響させない。
  - 枠の入れ子は従来どおり8段まで。固定配置（`position: fixed`）は文書ごとに最大64個（`MAX_FIXED = 64`）、
    粘着配置（`position: sticky`）は配置領域（文書・表のセル）ごとに最大64個（`MAX_STICKY = 64`）までとし、
    超えた分は通常の流れで置く。
- カスケード・詳細度・出現順序・インライン指定・`!important`・CSS変数（`var()`）・`@media`・
  `@supports`・`@container`（`style()` を含む）内の指定と一貫する。`position`・オフセット・`z-index` は
  継承しない。不正な値・未知の値は宣言だけを無視し、後続の規則・要素を壊さない。
- 非表示（`display:none` / `visibility:hidden` / `hidden`）の要素は固定・粘着・重なり順の対象にせず、
  検索・コピー・見出し一覧・リンク一覧の対象の一致を保つ。拡大率100%・200%の両方で追従する。
- 上限（全体10秒、転送5回、本文64 KiB、配置2秒、メモリ128 MiB）と信頼境界は変えていない。

### 実ページの確認（段6be、agy）

`fetch.fetch("https://example.com/")` で実ページを取得し、拡大率100%・200%（幅640px/1280px）で
`kagami.layout` と `viewer.document_text` を実行して6行・高さ120/240・タイトル `Example Domain`・
本文161文字が正常に配置されることを確認した。また、CPython 3.12・実 Tk（`xvfb-run`）環境で
`test_stage6be.py`（実 Tk の `ViewerCanvasTests` を含む19件）および関連試験（`test_stage6bc.py` 24件・
`test_stage6bd.py` 26件・`test_viewer.py` 14件）の通過を確認した。全量試験は CI に任せる。


## 段6bf　行内要素へのクラス指定適用の不具合解消と残り行内要素の整備

- 行内要素への CSS 適用の一貫化:
  - `<i>`・`<b>` などの未登録行内要素で計算済みスタイルが親のスタイルで上書きされていた不具合を解消した。
  - 既存の行内要素・今回追加した行内要素・未知のカスタム行内要素のいずれでも、クラス指定・id指定・
    インライン指定・`!important`・CSS変数（`var()`）による文字まわりの指定（`color`・`font-weight`・
    `font-style`・`text-decoration`・`background-color`・`font-size`・`font-family`・`opacity`・
    行内余白／枠線等）が一貫して効く（`frameset`・`noframes` の非表示扱いは維持）。
- 対象行内要素の一覧と扱い:
  - 今回整備・追加したテキスト修飾系行内要素:
    - `b`: 既定で太字（`font-weight: normal` 等で解除可能）。
    - `i`・`dfn`: 既定で斜体（`font-style: normal` 等で解除可能）。
    - `tt`: 既定で等幅（`code`・`samp` と一貫）。
    - `strike`: 既定で打ち消し線（`del`・`s` と一貫、`text-decoration` 指定で上書き可能）。
    - `acronym`: `title` 属性があれば本文の後に全角括弧で添え書き（`abbr` と一貫。検索・コピー・一覧には本文のみ）。
    - `big`: `font-size` 未指定時に基準サイズの 5/4 倍で大きめ表示（上限 48px × 拡大率、`small` の 3/4 倍と対称）。
    - `font`・`nobr`・`rb`・`rtc`: 通常の行内要素として表示し、CSS 指定を一貫して適用（`font` の非標準プレゼンテーション属性は解釈しない）。
  - 既存対応の行内要素（すべてクラス・id・インライン・`!important`・`var()` が一貫して適用される）:
    - `span`・`strong`・`em`: 標準字体の行内表示（段6a からの既存扱いを維持）。
    - `a`: リンク（実線下線・リンク一覧・CSS による色や下線の上書きを維持）。
    - `code`・`samp`（等幅）、`kbd`（等幅＋太字）、`var`（等幅＋斜体）、`cite`（斜体）、`mark`（黄色背景＋太字）。
    - `small`（小さめ 3/4 倍）、`sub`・`sup`（小さめ＋下付き／上付き）。
    - `del`・`s`（打ち消し線）、`ins`・`u`（点線下線）、`q`（`「…」`）、`abbr`・`time`（全角括弧の添え書き）。
    - `ruby`・`rt`（`（…）`）・`rp`（非表示）・`bdi`・`bdo`・`data`・`meter`・`progress`、`br`・`wbr`、
      フォーム系行内要素、メディア・埋め込み要素（代替テキスト等の既存扱いを維持し、取得・再生は対象外）。
- カスケード・詳細度・出現順序・継承・`@media`・`@supports`・`@container`（`style()` を含む）内の指定と一貫する。
  不正な値・未知の値は宣言だけを無視し、後続の規則・要素を壊さない。
- 非表示（`display:none` / `visibility:hidden` / `hidden`）の要素は表示対象にせず、検索・コピー・
  見出し一覧・リンク一覧の対象の一致を保つ。行内要素の `float`・`clear`・`position`・`z-index` は
  引き続き無視し、段6be までの配置・表・リストの表示を壊さない。拡大率100%・200%の両方で追従する。
- 上限（全体10秒、転送5回、本文64 KiB、配置2秒、メモリ128 MiB）と信頼境界は変えていない。

### 実ページの確認（段6bf、agy）

`fetch.fetch("https://example.com/")` で実ページを取得し、拡大率100%・200%（幅640px/1280px）で
`kagami.layout` と `viewer.document_text` を実行して6行・高さ120/240・タイトル `Example Domain`・
本文161文字が正常に配置されることを確認した。`python3 -B -m unittest -v test_stage6bf`（11件）および
変更範囲の関連試験（`test_stage6aa`・`test_stage6ad`・`test_stage6aj`・`test_stage6ba`・
`test_stage6bc`・`test_stage6bd`・`test_stage6be`・`test_stage6f`・`test_stage6t`・`test_stage6z`・
`test_tables`・`test_viewer` 計149件）の通過を確認した。全量試験は CI に任せる。




## 段6bg　`position: sticky` の `bottom` / `left` / `right` 方向への拡張

- 段6beで `top` のみだった粘着配置を、`bottom`・`left`・`right` の指定にも広げる。対象は段6beと同じ
  ブロック要素（`position: sticky`）で、配置領域は親ブロックの内側とし、要素は親の枠の外へは出ない。
  - `bottom`: 表示領域の下端から `bottom` だけ内側に要素の下端を揃える。要素の通常位置より下へは動かず、
    親ブロックの上端（パディングの内側）より上へも動かない。
  - `left`: 表示領域の左端から `left` だけ内側に要素の左端を揃える（左端がそれより左にあれば押し込む）。
    親ブロックの右端より右へは動かない。
  - `right`: 表示領域の右端から `right` だけ内側に要素の右端を揃える（右端がそれより右にあれば押し戻す）。
    親ブロックの左端より左へは動かない。
  - 指定できる値は `top` と同じ（`px`・`em`・`rem`・`%`・`calc()`・負の値）。`%` は `top`・`bottom` が
    表示領域の高さ、`left`・`right` が配置幅を基準にする。`auto`・不正な値・未知の値は宣言だけを無視し、
    その方向では粘着させない。`position: sticky` でない要素の指定も無視する。
- 対向する方向を同時に指定した場合の扱い: `top` と `bottom` を同時に指定したときは `top` を使い
  `bottom` は無視する。`left` と `right` を同時に指定したときは `left` を使い `right` は無視する。
  縦方向（`top`/`bottom`）と横方向（`left`/`right`）は独立で、`top` と `left` のように同時に効く。
- 内部表現: 行は段6beの `sticky`（`top`）に加えて `sticky_b`（`bottom`）・`sticky_x`（`left`/`right`）を持つ。
  親の `position: relative` のずれ・`position: absolute` の解決・`position: absolute` 子孫の追従・
  拡大率（100%・200%）は `top` と同じ仕組みで追従する。
- ビューア: 縦のスクロールに `bottom` の押し上げを、`left`/`right` の位置寄せを加えて Canvas 項目を
  差分移動する。リンクのフォーカス枠・選択範囲・検索一致の強調は移動後の位置に合わせる。ビューアに
  横スクロールは無いので、`left` は左端が `left` より左なら `left` へ押し込み、`right` は右端が
  `幅 - right` より右なら押し戻す。ウィンドウ高さが変わると `bottom` の基準が変わるため再配置する。
- `@supports (bottom: …)`・`(left: …)`・`(right: …)` と `@container style(bottom: …)` などは、
  `top` と同じ規則で値の真偽が実際の配置と一致する。カスケード・詳細度・`!important`・`var()`・
  `@media` との関係も `top` と同じ。
- 範囲の限定・個数上限: 粘着配置は方向をまたいで配置領域ごとに最大64個（`MAX_STICKY = 64`、
  `top`/`bottom`/`left`/`right` で共有）で、超えた分は通常の流れで置く。非表示（`display:none` /
  `visibility:hidden` / `hidden`）の要素は対象にせず、検索・コピー・見出し一覧・リンク一覧の対象の
  一致を保つ。`inline-grid`、`@layer` などの at 規則、JS/Wasm 有効化、サブリソース取得、Cookie は
  本段でも対象外で、上限（全体10秒、転送5回、本文64 KiB、配置2秒、メモリ128 MiB）と信頼境界は変えていない。

### 実ページの確認（段6bg）

この実装環境（クラウド実装セッション）は外部への直接接続ができないため、`fetch.fetch` による実ページの
取得は行っていない。固定の試験ページ（`test_stage6bg.py` 18件、実 Tk の `ViewerCanvasTests` を含む）で、
拡大率100%・200%の追従・上限・非表示・`@supports`/`@container style()` の真偽一致を確認した。
関連試験（`test_stage6bc`・`test_stage6bd`・`test_stage6be`・`test_stage6bf`・`test_viewer`）も実行した。
この環境の Tk は文字を1文字ずつ別の Canvas 項目で描くため、変更前の main でも通らない
`test_stage6be.ViewerCanvasTests.test_fixed_and_sticky_scroll_tab_history_resize_zoom` が1件失敗する
（変更前後で同じ失敗で、段6bgの変更による回帰ではない）。全量試験は CI に任せる。

