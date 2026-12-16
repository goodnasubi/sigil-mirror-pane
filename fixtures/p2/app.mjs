// host から線形メモリへ所有値を作る間の割り当てを記録する。
// 変換途中の値は型付きの破棄に渡せないため、まだ Wasm に渡していないブロックを一つずつ返す。
class WasmBoundaryExhausted extends Error {}

function wasmBoundaryStop(func) {
  return { kind: "ResourceExhausted", func, line: null, during: null };
}

function wasmBoundaryAlloc(free) {
  const blocks = [];
  return {
    alloc(f, size) {
      // JS のサイズが Wasm の i32 引数で折り返さないようにする。
      if (size > 0xffffffff) throw new WasmBoundaryExhausted();
      const ptr = f(size);
      if (ptr === 0) throw new WasmBoundaryExhausted();
      blocks.push(ptr);
      return ptr;
    },
    transfer() {
      blocks.length = 0;
    },
    release() {
      while (blocks.length > 0) free(blocks.pop());
    },
  };
}

// ---- std.ui の共有部分（DOM アダプター・木の検査・URL 規則・イベントの取り込みと世代管理）。JS 出力と Wasm の host 層が同じ実装を使う（ADR 0042 決定 5）。
// 呼び出し側（`ui_runtime.js` の JS 出力用の接着部、または `wasm_host.js` の Wasm 用の接着部）が、次を与える:
//   S（実行中の Sigil の状態。null なら実行中でない）、InternalError、wellFormed、uiDropTree、uiDropValues、uiStep。

// ---- std.ui（ADR 0040 決定 2・3・4・6。Issue #889 段 3: 初期描画・cleanup、Issue #892 段 4: イベント配送・再描画、Issue #894 段 5: 入力取り込み・focus・IME、Issue #896 段 6: origin 基準の URL 解決）----
const UI_TAGS = ["div", "span", "p", "h1", "h2", "ul", "ol", "li", "button", "label", "input", "textarea", "form", "a"];
const UI_KINDS = ["text", "password", "checkbox", "submit", "button"];
const UI_ERRORS = ["InvalidTree", "InvalidUrl", "LimitExceeded", "HostFailure"];
const UI_LIM = { depth: 256, nodes: 10000, attrs: 32, str: 1048576, total: 8388608, url: 4096 };
const UI_SET_ATTRS = ["id", "class", "title", "for", "name", "placeholder", "href", "type", "required", "disabled"];
const UI_ACTIVE = new WeakSet();

function utf8Len(s) {
  let n = 0;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c < 0x80) n += 1;
    else if (c < 0x800) n += 2;
    else if (c >= 0xd800 && c <= 0xdbff && i + 1 < s.length && s.charCodeAt(i + 1) >= 0xdc00 && s.charCodeAt(i + 1) <= 0xdfff) { n += 4; i++; }
    else n += 3;
  }
  return n;
}

function utf8Bytes(s) {
  const out = [];
  for (const ch of s) {
    const c = ch.codePointAt(0);
    if (c < 0x80) out.push(c);
    else if (c < 0x800) out.push(0xc0 | (c >> 6), 0x80 | (c & 63));
    else if (c < 0x10000) out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63));
    else out.push(0xf0 | (c >> 18), 0x80 | ((c >> 12) & 63), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63));
  }
  return out;
}

// 厳密な UTF-8 の復号（不正なら null）。Rust の `str::from_utf8` と同じ受理集合。
function utf8Cps(b) {
  const cps = [];
  for (let i = 0; i < b.length; ) {
    const c = b[i];
    if (c < 0x80) { cps.push(c); i++; continue; }
    let n, cp, min;
    if (c >= 0xc2 && c <= 0xdf) { n = 1; cp = c & 0x1f; min = 0x80; }
    else if (c >= 0xe0 && c <= 0xef) { n = 2; cp = c & 0x0f; min = 0x800; }
    else if (c >= 0xf0 && c <= 0xf4) { n = 3; cp = c & 0x07; min = 0x10000; }
    else return null;
    if (i + n >= b.length) return null;
    for (let k = 1; k <= n; k++) {
      const x = b[i + k];
      if ((x & 0xc0) !== 0x80) return null;
      cp = (cp << 6) | (x & 0x3f);
    }
    if (cp < min || cp > 0x10ffff || (cp >= 0xd800 && cp <= 0xdfff)) return null;
    cps.push(cp);
    i += n + 1;
  }
  return cps;
}

// 制御文字・空白（Unicode の White_Space）・バックスラッシュ。
function uiBadCp(c) {
  return c <= 0x20 || (c >= 0x7f && c <= 0xa0) || c === 0x5c || c === 0x1680 || (c >= 0x2000 && c <= 0x200a) ||
    c === 0x2028 || c === 0x2029 || c === 0x202f || c === 0x205f || c === 0x3000;
}

function uiHex(b) {
  if (b >= 0x30 && b <= 0x39) return b - 0x30;
  if (b >= 0x61 && b <= 0x66) return b - 0x61 + 10;
  if (b >= 0x41 && b <= 0x46) return b - 0x41 + 10;
  return -1;
}

// `ui.url` の許可規則（`src/ui_check.rs` の `check_url` と同じ。ADR 0040 決定 4）。戻りは UiError の腕番号、合格なら null。
function uiUrlErr(v) {
  if (utf8Len(v) > UI_LIM.url) return 2;
  for (const ch of v) if (uiBadCp(ch.codePointAt(0))) return 1;
  const path = v.charCodeAt(0) === 0x2f;
  if (!(path || v.charCodeAt(0) === 0x23) || v.startsWith("//")) return 1;
  const b = utf8Bytes(v);
  const dec = [];
  for (let i = 0; i < b.length; ) {
    if (b[i] === 0x25) {
      const h = i + 1 < b.length ? uiHex(b[i + 1]) : -1;
      const lo = i + 2 < b.length ? uiHex(b[i + 2]) : -1;
      if (h < 0 || lo < 0) return 1;
      dec.push(h * 16 + lo);
      i += 3;
    } else {
      dec.push(b[i]);
      i++;
    }
  }
  const cps = utf8Cps(dec);
  if (cps !== null) {
    if (cps.some(uiBadCp) || (path && cps[0] === 0x2f && cps[1] === 0x2f)) return 1;
  } else if (dec.some((c) => c < 0x20 || c === 0x7f || c === 0x20 || c === 0x5c) || (path && dec[0] === 0x2f && dec[1] === 0x2f)) {
    return 1;
  }
  return null;
}

function uiUrl(v) {
  const e = uiUrlErr(v);
  return e === null ? { a: 0, f: [v] } : { a: 1, f: [{ a: e, f: [] }] };
}

// 要素 `tag`（Input は種類 `kind`）に属性 `a` が適合するか（`src/ui_check.rs` の `attr_allowed` と同じ）。
function uiAttrAllowed(tag, kind, a) {
  const input = tag === 10;
  const area = tag === 11;
  const textLike = input && (kind === 0 || kind === 1);
  switch (a.k) {
    case "id": case "class": case "title": return true;
    case "for": return tag === 9;
    case "name": return tag === 10 || tag === 11 || tag === 8 || tag === 12;
    case "placeholder": return textLike || area;
    case "required": return textLike || (input && kind === 2) || area;
    case "disabled": return tag === 10 || tag === 11 || tag === 8;
    case "kind": return input;
    case "value": return input || area;
    case "checked": return input && kind === 2;
    case "href": return tag === 13;
    case "click": return tag === 8;
    case "submit": return tag === 12;
    case "input": return textLike || area;
    case "check": return input && kind === 2;
    default: return false;
  }
}

// 検査の文脈（ADR 0040 決定 4）: host が渡す document の location の origin と URL。`<base href>` には依存しない。
// 取れない・http／https でない（opaque origin 等）なら null（href は全て InvalidUrl になる）。
function uiUrlCtx(doc) {
  try {
    const loc = doc.location;
    const win = doc.defaultView;
    const URLc = win && typeof win.URL === "function" ? win.URL : URL;
    const origin = loc.origin;
    const href = loc.href;
    if (typeof origin !== "string" || typeof href !== "string" || !/^https?:\/\//.test(origin)) return null;
    if (new URLc(href).origin !== origin) return null;
    return { URLc, origin, href };
  } catch (e) {
    return null;
  }
}

// `ui.url` の許可文字列を document の URL を基準に解決し、同一 origin の http／https のときだけ絶対 URL を返す。
function uiResolve(ctx, v) {
  if (ctx === null) return null;
  try {
    const u = new ctx.URLc(v, ctx.href);
    if (u.origin !== ctx.origin || (u.protocol !== "http:" && u.protocol !== "https:")) return null;
    return u.href;
  } catch (e) {
    return null;
  }
}

// 木の検査（`src/ui_check.rs` の `check_tree` と同じ明示スタック。加えて href の解決）。
// InvalidTree(0)、InvalidUrl(1)、LimitExceeded(2) の順に優先する。
function uiValidate(root, ctx) {
  let invalid = false;
  let badUrl = false;
  let exceeded = false;
  let nodes = 0;
  let total = 0;
  const ids = new Set();
  const st = [[root, 1]];
  while (st.length > 0) {
    const t = st.pop();
    const node = t[0];
    const depth = t[1];
    nodes++;
    if (nodes > UI_LIM.nodes || depth > UI_LIM.depth) exceeded = true;
    if (node.t === "text") {
      const n = utf8Len(node.v);
      if (n > UI_LIM.str) exceeded = true;
      total += n;
    } else if (node.t === "frag") {
      for (let i = node.ch.length - 1; i >= 0; i--) st.push([node.ch[i], depth + 1]);
    } else {
      const attrs = node.at;
      if (attrs.length > UI_LIM.attrs) exceeded = true;
      let kind = 0;
      for (const a of attrs) if (a.k === "kind") { kind = a.v; break; }
      const seen = new Set();
      for (const a of attrs) {
        if (seen.has(a.k) || !uiAttrAllowed(node.tag, kind, a)) invalid = true;
        seen.add(a.k);
        // イベント属性の値は保存する E・変換関数で、文字列の上限には数えない（`src/ui_check.rs` の `attr_string` と同じ）。
        if (typeof a.v === "string" && a.k !== "click" && a.k !== "submit") {
          const n = utf8Len(a.v);
          if (n > UI_LIM.str) exceeded = true;
          total += n;
        }
        // href は document の origin を基準に解決し、同一 origin（http／https）であることを描画前に再確認する。
        if (a.k === "href" && uiResolve(ctx, a.v) === null) badUrl = true;
        if (a.k === "id") {
          if (ids.has(a.v)) invalid = true;
          else ids.add(a.v);
        }
      }
      if ((node.tag === 10 || node.tag === 11) && node.ch.length > 0) invalid = true;
      for (let i = node.ch.length - 1; i >= 0; i--) st.push([node.ch[i], depth + 1]);
    }
    if (total > UI_LIM.total) exceeded = true;
  }
  return invalid ? 0 : badUrl ? 1 : exceeded ? 2 : null;
}

// ---- 閉じた DOM アダプター（ADR 0040 決定 3・4）----
// DOM への呼び出しは createElement・createTextNode・setAttribute（許可一覧のみ）・value/checked の設定・replaceChildren だけ。
function uiSet(el, name, v) {
  if (!UI_SET_ATTRS.includes(name)) throw new InternalError("許可一覧にない属性 " + name);
  el.setAttribute(name, v);
}

// `addEventListener`／`removeEventListener` も閉じたアダプターの一部。DOM Event・target は Sigil に渡さない。
// 登録 `h` は要素・世代・保存値（属性 `a`）と、実際に付けた (種類, 関数) の組 `ls` を持つ。
function uiNewReg(m, el, a, kind, regs) {
  const h = { gen: m.nextGen, kind, a, el, id: null, ls: [], composing: false, start: null, cancel: null };
  regs.push(h); // 付ける途中で例外になっても、付けた分は teardown が外す
  return h;
}

function uiAdd(h, type, fn) {
  h.el.addEventListener(type, fn);
  h.ls.push([type, fn]);
}

function uiListen(m, el, a, kind, regs) {
  const h = uiNewReg(m, el, a, kind, regs);
  uiAdd(h, kind, (domEv) => uiEvent(m, h, domEv, false));
}

// 入力の取り込み。text 系は `input`（IME の composition 中は配送せず、`compositionend` の確定値を一回だけ配送）、
// checkbox は `change`。
function uiListenInput(m, el, a, kind, regs, id) {
  const h = uiNewReg(m, el, a, kind, regs);
  h.id = id;
  if (kind === "check") {
    uiAdd(h, "change", (domEv) => uiEvent(m, h, domEv, false));
    return;
  }
  uiAdd(h, "input", (domEv) => uiEvent(m, h, domEv, false));
  uiAdd(h, "compositionstart", () => {
    // 古い世代（再描画で置き換わった要素）の通知は model 側の状態（`m.commit`）に触れず捨てる（`compositionend` と同じ不変条件）。
    if (m.state !== "running" || h.gen !== m.gen) return;
    h.composing = true; m.commit = null; h.cancel = null; h.start = uiPeek(h.el);
  });
  uiAdd(h, "compositionend", (domEv) => {
    h.composing = false;
    // 取り消し（Esc 等）と値を変えない composition は、要素の値が `compositionstart` 時点のままなので配送しない
    // （`compositionend.data` はブラウザごとの差があるので使わない。ADR 0040 段 7 のメモ）。続く同じ値の `input` も無視する。
    const start = h.start;
    h.start = null;
    // 古い世代（再描画で置き換わった要素）の通知は何も立てずに捨てる（`uiEvent` の世代検査と同じ不変条件）。
    if (m.state !== "running" || h.gen !== m.gen) return;
    if (start !== null && start !== undefined && uiPeek(h.el) === start) {
      // 取り消しは再描画を伴わないので、直後の同じ値の `input` は同じ登録へ届く。id の有無によらず登録単位で見張る。
      h.cancel = start;
      return;
    }
    const before = m.gen;
    uiEvent(m, h, domEv, true);
    // 確定値の配送で再描画されたら、直後に届く同じ値の `input` を一回だけ無視する。Safari 系は確定の後の `input` が
    // focus 復元先の新しい要素へ届き得るので、旧世代の通知として落ちるだけに頼らず、新しい要素の値で見張る。
    if (m.state === "running" && h.gen === before && m.gen !== before && h.id !== null) {
      const n = m.ids.get(h.id);
      m.commit = n === undefined ? null : { id: h.id, value: uiPeek(n.el) };
    }
  });
}

// 確定値の二重配送の判定用に値を読む（読めなければ null。失敗の扱いは配送の側が行う）。
function uiPeek(el) {
  try { const v = el.value; return typeof v === "string" ? v : null; } catch (e) { return null; }
}

function uiIdOf(node) {
  for (const a of node.at) if (a.k === "id") return a.v;
  return null;
}

function uiBuild(m, node, out, regs) {
  const doc = m.doc;
  if (node.t === "text") {
    out.push(doc.createTextNode(node.v));
  } else if (node.t === "frag") {
    for (const c of node.ch) uiBuild(m, c, out, regs);
  } else {
    const el = doc.createElement(UI_TAGS[node.tag]);
    let kind = 0;
    for (const a of node.at) if (a.k === "kind") kind = a.v;
    // Button は常に type=button（form の暗黙の送信にしない）。Input は種類を type に出す。
    if (node.tag === 8) uiSet(el, "type", "button");
    else if (node.tag === 10) uiSet(el, "type", UI_KINDS[kind]);
    for (const a of node.at) {
      switch (a.k) {
        case "id": case "class": case "title": case "for": case "name": case "placeholder":
          uiSet(el, a.k, a.v);
          break;
        case "href": {
          const u = uiResolve(m.ctx, a.v);
          if (u === null) throw new InternalError("検査済みの href が解決できない");
          uiSet(el, "href", u);
          break;
        }
        case "required": case "disabled":
          if (a.v) uiSet(el, a.k, "");
          break;
        case "value": el.value = a.v; break;
        case "checked": el.checked = a.v; break;
        case "click": uiListen(m, el, a, "click", regs); break;
        case "submit": uiListen(m, el, a, "submit", regs); break;
        case "input": uiListenInput(m, el, a, "input", regs, uiIdOf(node)); break;
        case "check": uiListenInput(m, el, a, "check", regs, uiIdOf(node)); break;
        default: break;
      }
    }
    // focus の復元のために、入力要素の id → (要素, タグ, 種類) を控える（id の一意は木の検査済み）。
    if (node.tag === 10 || node.tag === 11) {
      for (const a of node.at) if (a.k === "id") m.buildIds.set(a.v, { el, tag: node.tag, kind });
    }
    const kids = [];
    for (const c of node.ch) uiBuild(m, c, kids, regs);
    if (kids.length > 0) el.replaceChildren(...kids);
    out.push(el);
  }
}

// 登録の解除（DOM の `removeEventListener`）。一件の失敗で残りを止めず、最初の例外を返す。
function uiUnregister(regs) {
  let err = null;
  for (const h of regs) {
    const ls = h.ls;
    h.ls = [];
    for (const [type, fn] of ls) {
      try { h.el.removeEventListener(type, fn); } catch (e) { if (err === null) err = e; }
    }
  }
  return err;
}

// ---- マウントの寿命 ----
// 描画: 新しい DOM 部品を作ってから root の子を置換する。作る途中の例外は呼び出し側が停止として扱う。
function uiRender(m, node) {
  const top = [];
  const regs = [];
  m.nextGen = m.gen + 1;
  m.pendingRegs = regs;
  const ids = new Map();
  m.buildIds = ids;
  uiBuild(m, node, top, regs);
  m.buildIds = null;
  return { top, regs, ids };
}

// 現行の登録・木・値をすべて片付ける（一度だけ）: 登録解除 → DOM の切り離し → 木のイベント値・捕捉値・model の破棄 →
// root の権利の解放。戻りは最初の DOM 例外の有無。
function uiTeardown(m) {
  if (m.cleaned) return false;
  m.cleaned = true;
  m.gen = -1;
  let threw = uiUnregister(m.regs) !== null;
  if (m.pendingRegs !== null) {
    if (uiUnregister(m.pendingRegs) !== null) threw = true;
    m.pendingRegs = null;
  }
  m.regs = [];
  try {
    m.el.replaceChildren();
  } catch (e) {
    threw = true;
  }
  const tree = m.tree;
  const pending = m.pendingTree;
  m.tree = null;
  m.pendingTree = null;
  uiDropTree(m, tree);
  uiDropTree(m, pending);
  uiDropValues(m);
  UI_ACTIVE.delete(m.el);
  return threw;
}

// cleanup（dispose・unmount・Sigil の破棄）。冪等。
function mountCleanup(m) {
  if (m.state === "disposed") return;
  const failed = m.state === "failed";
  m.state = "disposed";
  if (failed) return;
  // 最初の失敗を cleanup の二次失敗で上書きしない。
  if (uiTeardown(m) && S !== null && S.hostFail === null) S.hostFail = "DOM の切り離しで例外";
}

function uiUnmount(m) {
  mountCleanup(m);
}

// 停止: 最初の失敗を記録し、登録解除・root の空化・所有値の破棄を一度だけ行って、以後のイベントを拒否する。
function uiFail(m, failure) {
  if (m.failure === null) m.failure = failure;
  if (m.state === "running") m.state = "failed";
  uiTeardown(m);
}

function uiScrub(el) {
  try { el.replaceChildren(); } catch (e) { /* 失敗の通知は済んでいる */ }
  UI_ACTIVE.delete(el);
}

// 登録 `h` の発火。DOM Event は読まない（submit の `preventDefault` だけ）。戻りは無し。
// `commit` は IME の `compositionend` からの配送（確定値を一回だけ配送する）。
function uiEvent(m, h, domEv, commit) {
  if (h.kind === "submit") {
    try { domEv.preventDefault(); } catch (e) { /* 失敗しても Sigil には渡さない */ }
  }
  // 解除済み・古い世代・停止後・dispose 後のイベントは model に届かない。
  if (m.state !== "running" || h.gen !== m.gen) return;
  if (h.kind === "input" && !commit) {
    // composition 中の中間の input は配送しない。直前の compositionend で配送済みの確定値と同じ input も配送しない。
    let composing = h.composing;
    try { if (domEv.isComposing === true) composing = true; } catch (e) { /* 読めなければ composition とは見なさない */ }
    if (composing) return;
    // 取り消し直後の同じ値の `input` は一回だけ配送しない（次の入力は配送する）。
    const cv = h.cancel;
    h.cancel = null;
    if (cv !== null && uiPeek(h.el) === cv) return;
    const c = m.commit;
    m.commit = null;
    if (c !== null && c.id === h.id && c.value !== null && uiPeek(h.el) === c.value) return;
  } else {
    m.commit = null;
  }
  if (m.busy) {
    // 処理中の同期的な再入は host failure として、実行中の処理の終わりに停止する。
    if (m.pending === null) m.pending = "同じマウントへのイベントの再入";
    return;
  }
  if (S !== null) {
    // 別の Sigil の実行の最中に届いた（ホストの同期的な再入）。このマウントは host failure として停止する。
    uiFail(m, { kind: "host", message: "実行中の Sigil からの同期的な再入" });
    return;
  }
  m.busy = true;
  S = { host: m.prep.host, log: m.prep.log, traceDrop: m.prep.traceDrop, traceDead: false, hostFail: null, stop: -1, used: 0 };
  try {
    const fail = uiStep(m, h);
    if (fail !== null) uiFail(m, fail);
  } catch (e) {
    uiFail(m, { kind: "internal", message: e instanceof InternalError ? e.message : String(e) });
  } finally {
    S = null;
    m.busy = false;
  }
}

// 入力値の取り込み（ADR 0040 決定 3・5）。text 系は妥当な UTF-16 の String（孤立サロゲートは置換せず境界失敗、
// 上限超過は割り当てる前に拒否）、checkbox は Bool にコピーする。検証（parse_int・篩型等）は update 側の責務。
function uiReadInput(h) {
  let v;
  try {
    v = h.kind === "check" ? h.el.checked : h.el.value;
  } catch (e) {
    return { fail: { kind: "host", message: "入力値の読み取りで例外" } };
  }
  if (h.kind === "check") {
    // checkbox の値は Bool だけ（真偽値でない値を黙って false に丸めない）。
    if (typeof v !== "boolean") return { fail: { kind: "host", message: "チェック状態が真偽値でない" } };
    return { v };
  }
  if (typeof v !== "string") return { fail: { kind: "host", message: "入力値が文字列でない" } };
  // UTF-16 の単位数が上限を超えれば UTF-8 でも超える（1 単位は 1 バイト以上）。数える前に拒否する。
  if (v.length > UI_LIM.str || utf8Len(v) > UI_LIM.str) {
    return { fail: { kind: "stop", error: "LimitExceeded", message: "UiError.LimitExceeded" } };
  }
  if (!wellFormed(v)) return { fail: { kind: "host", message: "入力値が妥当な UTF-16 でない" } };
  return { v };
}

// focus と選択範囲（ADR 0040 決定 3）。再描画の前に、root 内の木が持つ入力要素のうち focus 中のものと選択範囲を読む。
// 選択範囲の添字は DOM の UTF-16 の値のまま不透明に扱い、Sigil の String.len／Int とは混ぜない。
function uiReadFocus(m) {
  const act = m.doc.activeElement;
  if (act === null || act === undefined) return null;
  for (const [id, e] of m.ids) {
    if (e.el !== act) continue;
    const text = e.tag === 11 || e.kind === 0 || e.kind === 1;
    if (!text) return { id, tag: e.tag, kind: e.kind, sel: null };
    return { id, tag: e.tag, kind: e.kind, sel: { start: act.selectionStart, end: act.selectionEnd, dir: act.selectionDirection } };
  }
  return null; // マウント外・木の外の focus は変えない
}

// 新しい木に、同じ id で同じ要素・入力型のものがあるときだけ focus と選択範囲を戻す。
function uiRestoreFocus(f, ids) {
  if (f === null) return;
  const n = ids.get(f.id);
  if (n === undefined || n.tag !== f.tag || n.kind !== f.kind) return;
  n.el.focus({ preventScroll: true });
  if (f.sel !== null && typeof f.sel.start === "number" && typeof f.sel.end === "number") {
    n.el.setSelectionRange(f.sel.start, f.sel.end, typeof f.sel.dir === "string" ? f.sel.dir : "none");
  }
}

// `mount` の root の検査（JS 出力と Wasm の host 層で共通）。合格なら `{ doc }`、不合格なら `{ fail }`（`mount` の戻りそのもの）。
function uiRootCheck(rootElement) {
  let doc;
  try {
    if (rootElement === null || typeof rootElement !== "object") return { fail: entryFail("rootElement が Element でない") };
    doc = rootElement.ownerDocument;
    const win = doc ? doc.defaultView : null;
    const El = win ? win.Element : undefined;
    if (typeof El !== "function" || !(rootElement instanceof El)) return { fail: entryFail("rootElement が同じ realm の Element でない") };
    const ln = String(rootElement.localName).toLowerCase();
    if (ln === "html" || ln === "head" || ln === "body") return { fail: entryFail("html・head・body は root にできない") };
    if (rootElement.isConnected !== true) return { fail: entryFail("rootElement が文書に接続されていない") };
    if (rootElement.firstChild !== null) return { fail: entryFail("rootElement が空でない") };
    if (UI_ACTIVE.has(rootElement)) return { fail: entryFail("同じ rootElement が既にマウントされている") };
  } catch (e) {
    return { fail: { ok: false, failure: { kind: "host", message: "rootElement の読み取りで例外" } } };
  }
  return { doc };
}

// ---- クライアント通信（ADR 0041 決定 2・5）----
// ワイヤ形式: Int は JSON の数（絶対値が 2^53-1 以下。超える値は表せない）、Float は有限な数、Bool、String は妥当な UTF-16、
// Unit は null、List・組は配列、構造体は欄名の object（欄の過不足を拒否）、列挙型は腕の名前の文字列（欄なし）または
// `{ "腕": [欄...] }`（`Option`・`Result` も同じ）。受け取る本文は 1 MiB まで、ネストは 128 まで。
const CLIENT_MAX_BODY = 1048576;
const CLIENT_MAX_DEPTH = 128;
const CLIENT_ERR = { network: 0, status: 1, decode: 2, token: 3 };

class JsonFail extends Error {}

function jsonEncode(di, v, depth) {
  if (depth > CLIENT_MAX_DEPTH) throw new JsonFail("深さの上限");
  const d = TYS[di];
  switch (d.k) {
    case "int":
      if (v > 9007199254740991n || v < -9007199254740991n) throw new JsonFail("Int が 2^53-1 を超える");
      return Number(v);
    case "float":
      if (!Number.isFinite(v)) throw new JsonFail("有限でない Float");
      return v;
    case "bool": return v;
    case "unit": return null;
    case "str":
      if (!wellFormed(v)) throw new JsonFail("孤立サロゲート");
      return v;
    case "list": return v.map((x) => jsonEncode(d.e, x, depth + 1));
    case "tuple": return v.map((x, i) => jsonEncode(d.e[i], x, depth + 1));
    case "struct": {
      // 欄名が `__proto__` でも欄になるよう、プロトタイプを持たない object にする。
      const o = Object.create(null);
      for (let i = 0; i < d.e.length; i++) o[d.fn[i]] = jsonEncode(d.e[i], v[i], depth + 1);
      return o;
    }
    case "enum": {
      const arm = d.v[v.a];
      if (arm.e.length === 0) return arm.n;
      return { [arm.n]: v.f.map((x, i) => jsonEncode(arm.e[i], x, depth + 1)) };
    }
    default:
      throw new JsonFail("表現のない型");
  }
}

function jsonDecode(di, j, depth) {
  if (depth > CLIENT_MAX_DEPTH) throw new JsonFail("深さの上限");
  const d = TYS[di];
  switch (d.k) {
    case "int":
      if (typeof j !== "number" || !Number.isSafeInteger(j)) throw new JsonFail("Int でない");
      return BigInt(j);
    case "float":
      if (typeof j !== "number" || !Number.isFinite(j)) throw new JsonFail("有限な Float でない");
      return j;
    case "bool":
      if (typeof j !== "boolean") throw new JsonFail("Bool でない");
      return j;
    case "unit":
      if (j !== null) throw new JsonFail("Unit でない");
      return null;
    case "str":
      if (typeof j !== "string" || !wellFormed(j)) throw new JsonFail("String でない");
      return j;
    case "list":
      if (!Array.isArray(j)) throw new JsonFail("List でない");
      return j.map((x) => jsonDecode(d.e, x, depth + 1));
    case "tuple":
      if (!Array.isArray(j) || j.length !== d.e.length) throw new JsonFail("組でない");
      return j.map((x, i) => jsonDecode(d.e[i], x, depth + 1));
    case "struct": {
      if (j === null || typeof j !== "object" || Array.isArray(j)) throw new JsonFail("構造体でない");
      const keys = Object.keys(j);
      if (keys.length !== d.e.length) throw new JsonFail("欄の過不足");
      const out = new Array(d.e.length);
      for (let i = 0; i < d.e.length; i++) {
        if (!Object.prototype.hasOwnProperty.call(j, d.fn[i])) throw new JsonFail("欄がない");
        out[i] = jsonDecode(d.e[i], j[d.fn[i]], depth + 1);
      }
      return out;
    }
    case "enum": {
      if (typeof j === "string") {
        const a = d.v.findIndex((x) => x.n === j && x.e.length === 0);
        if (a < 0) throw new JsonFail("未知の腕");
        return { a, f: [] };
      }
      if (j === null || typeof j !== "object" || Array.isArray(j)) throw new JsonFail("列挙型でない");
      const keys = Object.keys(j);
      if (keys.length !== 1) throw new JsonFail("腕が 1 つでない");
      const a = d.v.findIndex((x) => x.n === keys[0] && x.e.length > 0);
      if (a < 0) throw new JsonFail("未知の腕");
      const fs = j[keys[0]];
      if (!Array.isArray(fs) || fs.length !== d.v[a].e.length) throw new JsonFail("腕の欄の数");
      return { a, f: fs.map((x, i) => jsonDecode(d.v[a].e[i], x, depth + 1)) };
    }
    default:
      throw new JsonFail("表現のない型");
  }
}

// `Authorization: Bearer` に載せられる形（RFC 6750 の b64token）。空・不正形式は通信前に拒否する。
function clientTokenOk(t) {
  return typeof t === "string" && t.length > 0 && t.length <= 4096 && /^[A-Za-z0-9._~+\/-]+=*$/.test(t);
}

// 同一オリジンの絶対パスだけ（スキーム・ホスト・`//`・`\`・制御文字は拒否する）。
function clientPathOk(p) {
  return typeof p === "string" && p.length > 0 && p.length <= 2048 && p[0] === "/" && p[1] !== "/" && !/[\\\u0000-\u001f\u007f?#]/.test(p) && wellFormed(p);
}

// 通信の発行（共有: JS 出力と Wasm の host が同じ実装）。検査の順序・要求の組み立て・応答の復号・中止の管理をここに置き、
// 値の表現に依存する部分（要求の直列化・破棄・完了の投入）は `io` で受ける。
//   io.dropReq()   : 要求の値を破棄する（一度だけ）
//   io.encode()    : 要求の JSON 値（`JsonFail` を投げうる）
//   io.respDi      : 応答の記述子の番号（`TYS` の添字）
//   io.finish(res) : 通信前の失敗の完了（マイクロタスクで投入）
//   io.done(res)   : 通信後の完了
function clientErr(code, status) {
  return { a: 1, f: [code === CLIENT_ERR.status ? { a: code, f: [BigInt(status)] } : { a: code, f: [] }] };
}

function clientIssue(m, path, post, tok, io) {
  const err = clientErr;
  const finish = io.finish;
  // 通信前の検査（この順）: トークン → 要求の直列化 → パス。
  if (tok !== null && !clientTokenOk(tok)) {
    io.dropReq();
    finish(err(CLIENT_ERR.token));
    return;
  }
  let body = null;
  try {
    body = io.encode();
  } catch (e) {
    if (!(e instanceof JsonFail)) throw e;
    io.dropReq();
    finish(err(CLIENT_ERR.decode));
    return;
  }
  io.dropReq();
  if (!clientPathOk(path)) {
    finish(err(CLIENT_ERR.network));
    return;
  }
  let text = null;
  if (body !== null) {
    text = JSON.stringify(body);
    if (utf8Len(text) > CLIENT_MAX_BODY) {
      finish(err(CLIENT_ERR.decode));
      return;
    }
  }
  // 同一オリジンの保証は `<base href>` に依存させず、文書の origin を基準にした絶対 URL で発行する（`ui.url` と同じ）。
  const ctx = m.ctx;
  if (ctx === null || ctx === undefined) {
    finish(err(CLIENT_ERR.network));
    return;
  }
  let url = ctx.origin + path;
  const init = { method: post ? "POST" : "GET", credentials: "same-origin", redirect: "error", cache: "no-store", headers: { "Accept": "application/json" } };
  if (tok !== null) init.headers["Authorization"] = "Bearer " + tok;
  if (post) {
    init.headers["Content-Type"] = "application/json";
    init.body = text === null ? "null" : text;
  } else if (text !== null) {
    url = url + "?req=" + encodeURIComponent(text);
  }
  let doFetch = null;
  try {
    const h = m.prep ? m.prep.host : null;
    if (h !== null && typeof h === "object" && typeof h.fetch === "function") doFetch = (u, i) => h.fetch(u, i);
    else if (m.doc && m.doc.defaultView && typeof m.doc.defaultView.fetch === "function") doFetch = (u, i) => m.doc.defaultView.fetch(u, i);
  } catch (e) {
    doFetch = null;
  }
  if (doFetch === null) {
    finish(err(CLIENT_ERR.network));
    return;
  }
  let ac = null;
  try {
    if (typeof AbortController === "function") { ac = new AbortController(); init.signal = ac.signal; m.inflight.add(ac); }
  } catch (e) {
    ac = null;
  }
  const done = (res) => {
    if (ac !== null) m.inflight.delete(ac);
    io.done(res);
  };
  let p;
  try {
    p = Promise.resolve(doFetch(url, init));
  } catch (e) {
    p = Promise.reject(e);
  }
  p.then((resp) => {
    if (resp === null || typeof resp !== "object") return done(err(CLIENT_ERR.network));
    const status = resp.status;
    if (typeof status !== "number" || !Number.isInteger(status)) return done(err(CLIENT_ERR.network));
    if (status !== 200) return done(err(CLIENT_ERR.status, status));
    return Promise.resolve(resp.text()).then((raw) => {
      if (typeof raw !== "string" || raw.length > CLIENT_MAX_BODY || utf8Len(raw) > CLIENT_MAX_BODY) return done(err(CLIENT_ERR.decode));
      let v;
      try {
        if (io.enter) io.enter();
        v = jsonDecode(io.respDi, JSON.parse(raw), 0);
      } catch (e) {
        return done(err(CLIENT_ERR.decode));
      }
      done({ a: 0, f: [v] });
    });
  }).catch(() => done(err(CLIENT_ERR.network)));
}


// ---- std.ui の Wasm 用の host 層（P2-4 段 3、ADR 0042 決定 5）。----
// 共有部分（`ui_dom.js`: DOM アダプター・木の検査・URL 規則・イベントの取り込みと世代管理・teardown）は JS 出力と同じ実装で、
// ここには Wasm の値（線形メモリの番地）を扱う接着部だけを置く。Wasm でコンパイルできない処理を JS で代わりに実行することはしない。
//
// ハンドル: DOM の宣言木のノード・属性・描画領域・マウントは、この表の添字と世代（i32）だけを Wasm に渡す。
// 解放は Sigil の破棄に合わせて明示的に行い、GC・`FinalizationRegistry`・`WeakRef` には任せない。古い世代の使用は host failure。
// host が持つ Sigil の値（イベント値・変換関数・model・view・update）は不透明な整数（Wasm のブロックの番地）で、
// 破棄は待ち行列に積み、Wasm 側の `drain`（Wasm の中）か `flush`（host からの操作の後）が `ui_drop` で行う。

class InternalError extends Error {}
class HostFailure extends Error {}

let S = null;

function wellFormed(s) {
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff) {
      const d = i + 1 < s.length ? s.charCodeAt(i + 1) : 0;
      if (d < 0xdc00 || d > 0xdfff) return false;
      i++;
    } else if (c >= 0xdc00 && c <= 0xdfff) {
      return false;
    }
  }
  return true;
}

function entryFail(message) {
  return { ok: false, failure: { kind: "entry", message } };
}

const UI_STR_KEYS = ["id", "class", "title", "for", "name", "placeholder", "value", "href"];
const UI_BOOL_KEYS = ["disabled", "checked", "required"];

// 現在の Wasm 実行（1 つの `mountWasm` が作る host の状態）。イベントの処理中は 1 つだけ。
let H = null;
// 通信の型記述子（`sigil.client` の `tys`）。共有の `jsonEncode`／`jsonDecode` が読む。現在の mount の表に切り替えて使う。
let TYS = [];

class Handles {
  constructor() {
    this.val = [null];
    this.kind = [""];
    this.gen = [0];
    this.free = [];
  }
  add(kind, v) {
    let i;
    if (this.free.length > 0) {
      i = this.free.pop();
    } else {
      i = this.val.length;
      if (i > 0xffff) throw new HostFailure("ハンドル表が満杯");
      this.val.push(null);
      this.kind.push("");
      this.gen.push(0);
    }
    this.gen[i] = (this.gen[i] % 0x7fff) + 1;
    this.val[i] = v;
    this.kind[i] = kind;
    return (this.gen[i] << 16) | i;
  }
  slot(h, kind) {
    const i = h & 0xffff;
    if (!(h > 0) || i === 0 || i >= this.val.length || this.gen[i] !== (h >>> 16) || this.val[i] === null || this.kind[i] !== kind) {
      throw new HostFailure("古い世代または不正なハンドル");
    }
    return i;
  }
  get(h, kind) {
    return this.val[this.slot(h, kind)];
  }
  take(h, kind) {
    const i = this.slot(h, kind);
    const v = this.val[i];
    this.val[i] = null;
    this.kind[i] = "";
    this.free.push(i);
    return v;
  }
  live() {
    let n = 0;
    for (let i = 1; i < this.val.length; i++) if (this.val[i] !== null) n++;
    return n;
  }
}

// ---- Wasm の値の破棄（待ち行列）----
// `hh` は host の状態（`m.H`）。イベントの取り消し（`uiFail`）のように、現在の `H` が別の mount を指す場面でも正しい待ち行列に積む。
function dropVal(hh, tid, ptr) {
  if (ptr !== 0 && ptr !== undefined) hh.q.push([tid, ptr]);
}

function flush(hh = H) {
  hh.busy++;
  try {
    while (hh.q.length > 0) {
      const [tid, ptr] = hh.q.shift();
      hh.ex.ui_drop(tid, ptr);
    }
  } finally {
    hh.busy--;
  }
}

// Wasm の実行の外（host からの操作の途中）なら、待ち行列の破棄を今行う。Wasm の中なら、Wasm 側の `drain` が行う。
function flushIfIdle(hh = H) {
  if (hh.busy === 0) flush(hh);
}

// Wasm の export を呼ぶ間は busy（この間に積まれた破棄は Wasm 側の `drain` に任せる）。
function inWasm(f) {
  H.busy++;
  try {
    return f();
  } finally {
    H.busy--;
  }
}

// 木が持つ保存済みのイベント値・変換関数を一度だけ破棄する（前順）。
function uiDropTree(m, root) {
  if (root === null || root === undefined) return;
  const hh = m ? m.H : H;
  const st = [root];
  while (st.length > 0) {
    const n = st.pop();
    if (n.t === "text") continue;
    if (n.t === "el") uiDropAttrs(n.at, hh);
    for (let i = n.ch.length - 1; i >= 0; i--) st.push(n.ch[i]);
  }
}

function uiDropAttrs(attrs, hh) {
  for (const a of attrs) {
    if (a.k === "click" || a.k === "submit" || a.k === "input" || a.k === "check") {
      const v = a.v;
      a.v = 0;
      dropVal(hh, a.tid, v);
    }
  }
}

// 捕捉値（view・update の環境）→ model（入れ物ごと）の順に、一度だけ破棄する。
function uiDropValues(m) {
  const { view, update, slot, effect } = m;
  m.view = 0;
  m.update = 0;
  m.slot = 0;
  m.effect = 0;
  // 発行済みで未完了の要求は中止する（完了しても配送されない）。完了を待つ `to_event` の関数値はここで破棄する。
  for (const ac of m.inflight) { try { ac.abort(); } catch (e) { /* 中止の失敗は無視する */ } }
  m.inflight.clear();
  for (const f of m.fetches.values()) dropVal(m.H, f.tid, f.ptr);
  m.fetches.clear();
  dropVal(m.H, m.vtid, view);
  dropVal(m.H, m.utid, update);
  if (effect !== 0) dropVal(m.H, m.eftid, effect);
  dropVal(m.H, m.stid, slot);
  flushIfIdle(m.H);
}

// ---- Wasm の呼び出し ----
function stopFailure(st) {
  const site = H.stops.find((x) => x.id === st - 1);
  if (!site) return { kind: "internal", message: "未知の停止地点 " + st };
  return {
    kind: "stop",
    message: site.kind + "（" + site.func + "）",
    stop: { kind: site.kind, func: site.func, line: site.line, during: site.during },
  };
}

// 関数値（型番号 tid、ブロック clos）を呼ぶ。停止は fail、エンジンの trap と host の例外は呼び出し側へ投げる。
function wcall(tid, clos, a, b) {
  H.stopG.value = 0;
  const v = inWasm(() => H.ex.ui_call(tid, clos, a, b));
  const st = H.stopG.value;
  if (st !== 0) {
    H.stopG.value = 0;
    return { fail: stopFailure(st) };
  }
  return { value: v };
}

function uiBuildValue(write) {
  const allocation = wasmBoundaryAlloc((ptr) => inWasm(() => H.ex.ui_free(ptr)));
  try {
    const ptr = write(allocation);
    allocation.transfer();
    return ptr;
  } finally {
    allocation.release();
  }
}

function strNew(s, allocation) {
  const bytes = new TextEncoder().encode(s);
  const blk = allocation.alloc((size) => inWasm(() => H.ex.ui_str_alloc(size)), bytes.length);
  const addr = H.ex.ui_str_data(blk);
  new Uint8Array(H.mem.buffer, addr, bytes.length).set(bytes);
  return blk;
}

function readStr(addr, len) {
  return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(new Uint8Array(H.mem.buffer, addr, len));
}

function failOf(e) {
  if (e instanceof WasmBoundaryExhausted) {
    return { kind: "stop", message: "ResourceExhausted（<ui>）", stop: wasmBoundaryStop("<ui>") };
  }
  if (e instanceof HostFailure) return { kind: "host", message: e.message };
  return { kind: "internal", message: e instanceof InternalError ? e.message : String(e) };
}

// 一件の処理: （入力値の変換 or 複製）→ update → view → 木の検査 → 描画。失敗は failure で返す（成功は null）。
function uiStep(m, h) {
  const save = H;
  H = m.H;
  try {
    let ev;
    if (h.kind === "input" || h.kind === "check") {
      const got = uiReadInput(h);
      if (got.fail) return got.fail;
      const arg = h.kind === "check" ? (got.v ? 1 : 0) : uiBuildValue((a) => strNew(got.v, a));
      const r = wcall(h.a.tid, h.a.v, arg, 0);
      if (r.fail) return r.fail;
      ev = r.value;
    } else {
      ev = inWasm(() => H.ex.ui_clone(h.a.tid, h.a.v));
    }
    const r = uiStepEvent(m, ev);
    flushIfIdle();
    return r;
  } catch (e) {
    try { flush(); } catch (e2) { /* 最初の失敗を優先する */ }
    return failOf(e);
  } finally {
    H = save;
  }
}

// イベント `ev` の 1 サイクル（更新 → 描画 → 効果）。`client.mount` の効果フックには、`update` が消費する前の `E` の複製を渡す。
function uiStepEvent(m, ev) {
  const evc = m.effect !== 0 ? inWasm(() => H.ex.ui_clone(m.etid, ev)) : 0;
  const fail = uiStepCore(m, ev);
  if (fail !== null || m.effect === 0) {
    if (evc !== 0) dropVal(m.H, m.etid, evc);
    return fail;
  }
  // 効果段階: 更新後の最新状態と発生イベントで `effect` を呼ぶ（`net.client`）。
  S.cm = m;
  let r;
  try {
    r = wcall(m.eftid, m.effect, m.slot + 8, evc);
  } finally {
    S.cm = null;
  }
  if (r.fail) return r.fail;
  if (S.hostFail !== null) return { kind: "host", message: S.hostFail };
  if (m.pending !== null) return { kind: "host", message: m.pending };
  return null;
}

function uiStepCore(m, ev) {
  let r = wcall(m.utid, m.update, m.slot + 8, ev);
  if (r.fail) return r.fail;
  if (S.hostFail !== null) return { kind: "host", message: S.hostFail };
  if (m.pending !== null) return { kind: "host", message: m.pending };
  r = wcall(m.vtid, m.view, m.slot + 8, 0);
  if (r.fail) return r.fail;
  const node = H.hs.take(r.value, "node");
  m.pendingTree = node;
  if (m.pending !== null) return { kind: "host", message: m.pending };
  const code = uiValidate(node, m.ctx);
  if (code !== null) {
    const name = UI_ERRORS[code];
    return { kind: "stop", error: name, message: "UiError." + name };
  }
  let built;
  try {
    built = uiRender(m, node);
    if (m.pending !== null) return { kind: "host", message: m.pending };
    const focus = uiReadFocus(m);
    const err = uiUnregister(m.regs);
    if (err !== null) throw err;
    m.el.replaceChildren(...built.top);
    uiRestoreFocus(focus, built.ids);
  } catch (e) {
    return { kind: "host", message: "DOM の操作で例外" };
  }
  const old = m.tree;
  m.regs = built.regs;
  m.ids = built.ids;
  m.pendingRegs = null;
  m.gen = m.nextGen;
  m.tree = node;
  m.pendingTree = null;
  uiDropTree(m, old);
  if (S.hostFail !== null) return { kind: "host", message: S.hostFail };
  if (m.pending !== null) return { kind: "host", message: m.pending };
  return null;
}

// マウントの作成（`mount`／`client_mount` の共通部）。
function mkMount(rootH, nodeH, slot, view, update, effect, vtid, utid, eftid, etid, stid) {
  const hs = H.hs;
  const root = hs.take(rootH, "root");
  const node = hs.take(nodeH, "node");
  const m = {
    el: root.el, doc: root.doc, state: "running", slot, view, update, vtid, utid, stid, failure: null,
    // `client.mount` の効果フック（`ui.mount` では 0）・発行した要求の中止用の集合・完了待ちの `to_event`（ADR 0041 決定 5）。
    effect, eftid, etid, inflight: new Set(), fetches: new Map(), fseq: 0,
    gen: 0, nextGen: 1, regs: [], pendingRegs: null, tree: null, pendingTree: node,
    busy: false, pending: null, cleaned: false, prep: H.prep, ids: new Map(), buildIds: null,
    ctx: uiUrlCtx(root.doc), commit: null, handle: 0, H,
  };
  let code = uiValidate(node, m.ctx);
  if (code === null) {
    try {
      const r = uiRender(m, node);
      m.el.replaceChildren(...r.top);
      m.regs = r.regs;
      m.ids = r.ids;
      m.pendingRegs = null;
      m.gen = m.nextGen;
      m.tree = node;
      m.pendingTree = null;
    } catch (e) {
      code = 3;
    }
  }
  if (code !== null) {
    m.state = "disposed";
    uiTeardown(m);
    return -(code + 1);
  }
  m.handle = hs.add("mount", m);
  return m.handle;
}

// ---- 通信: 線形メモリの値 ⇔ 共有の JSON 規則が読む値（JS 出力の値の表現と同じ）----
function mview() {
  return new DataView(H.mem.buffer);
}

// 型記述子 `di` の値を、番地 `addr` の欄（slot）から読む。深さの上限は JSON の上限（128）と同じ。
function slotRead(di, addr, depth) {
  if (depth > CLIENT_MAX_DEPTH) throw new JsonFail("深さの上限");
  const d = TYS[di];
  const v = mview();
  switch (d.k) {
    case "int": return v.getBigInt64(addr, true);
    case "float": return v.getFloat64(addr, true);
    case "bool": return v.getInt32(addr, true) !== 0;
    case "unit": return null;
    default: return blockRead(di, v.getInt32(addr, true), depth);
  }
}

function blockRead(di, p, depth) {
  const d = TYS[di];
  const v = mview();
  switch (d.k) {
    case "str": return readStr(p + 8, v.getUint32(p, true));
    case "list": {
      const n = v.getUint32(p, true);
      const buf = v.getInt32(p + 8, true);
      const out = [];
      for (let i = 0; i < n; i++) out.push(slotRead(d.e, buf + 8 * i, depth + 1));
      return out;
    }
    case "tuple":
    case "struct":
      return d.e.map((e, i) => slotRead(e, p + 8 + 8 * i, depth + 1));
    case "enum": {
      const a = v.getInt32(p, true);
      return { a, f: d.v[a].e.map((e, i) => slotRead(e, p + 8 + 8 * i, depth + 1)) };
    }
    default:
      throw new JsonFail("表現のない型");
  }
}

function walloc(n, allocation) {
  return allocation.alloc((size) => inWasm(() => H.ex.ui_alloc(size)), n);
}

// 値 `x` を番地 `addr` の欄へ書く（所有ブロックは新しく作る）。
function slotWrite(di, addr, x, allocation) {
  const d = TYS[di];
  switch (d.k) {
    case "int": mview().setBigInt64(addr, x, true); return;
    case "float": mview().setFloat64(addr, x, true); return;
    case "bool": mview().setInt32(addr, x ? 1 : 0, true); return;
    case "unit": return;
    default: {
      const p = blockWrite(di, x, allocation);
      mview().setInt32(addr, p, true);
    }
  }
}

function blockWrite(di, x, allocation) {
  const d = TYS[di];
  switch (d.k) {
    case "str": return strNew(x, allocation);
    case "list": {
      const n = x.length;
      const hdr = walloc(16, allocation);
      const buf = n > 0 ? walloc(8 * n, allocation) : 0;
      const v = mview();
      v.setInt32(hdr, n, true);
      v.setInt32(hdr + 4, n, true);
      v.setInt32(hdr + 8, buf, true);
      for (let i = 0; i < n; i++) slotWrite(d.e, buf + 8 * i, x[i], allocation);
      return hdr;
    }
    case "tuple":
    case "struct": {
      const p = walloc(8 + 8 * d.e.length, allocation);
      mview().setInt32(p, 0, true);
      d.e.forEach((e, i) => slotWrite(e, p + 8 + 8 * i, x[i], allocation));
      return p;
    }
    case "enum": {
      const arm = d.v[x.a];
      const p = walloc(8 + 8 * arm.e.length, allocation);
      mview().setInt32(p, x.a, true);
      arm.e.forEach((e, i) => slotWrite(e, p + 8 + 8 * i, x.f[i], allocation));
      return p;
    }
    default:
      throw new InternalError("表現のない型");
  }
}

// 応答 `v0` の篩型条件を、検査の関数（`ui_check_N`）で検査する（JS 出力の `clientRefine` と同じ順序・同じ記述子の形）。値は検査の関数ごとに
// 線形メモリへ新しく作って渡す（検査の関数は値を消費する）。戻りは 0（合格）・1（違反）、または停止の失敗 `{ fail }`。
function clientRefineW(hh, ci, v0) {
  const chk = hh.chk;
  const st = [[ci, v0, 0]];
  while (st.length > 0) {
    const t = st.pop();
    const d = chk.tys[t[0]];
    const v = t[1];
    if (t[2] === 1) {
      const bd = TYS[d.d];
      let arg;
      switch (bd.k) {
        case "int": arg = v; break;
        case "float": arg = v; break;
        case "bool": arg = v ? 1 : 0; break;
        case "unit": arg = 0; break; // 検査の関数は `Unit` の引数を持たない（値は使われない）
        default: arg = uiBuildValue((a) => blockWrite(d.d, v, a));
      }
      H.stopG.value = 0;
      const p = inWasm(() => hh.ex[d.f](arg));
      const stp = H.stopG.value;
      if (stp !== 0) {
        H.stopG.value = 0;
        return { fail: stopFailure(stp) };
      }
      const arm = new DataView(H.mem.buffer).getInt32(p, true);
      // 戻り値のブロックは検査の直後に破棄する（JS 出力は検査のコピーを `to_event` の前に破棄する。破棄の記録の順序を揃える）。
      dropVal(hh, d.rt, p);
      flushIfIdle(hh);
      if (arm !== 0) return 1;
      continue;
    }
    switch (d.k) {
      case "refined":
        st.push([t[0], v, 1]);
        if (d.e >= 0) st.push([d.e, v, 0]);
        break;
      case "list":
        if (d.e >= 0) for (let i = v.length - 1; i >= 0; i--) st.push([d.e, v[i], 0]);
        break;
      case "tuple":
      case "struct":
        for (let i = d.e.length - 1; i >= 0; i--) if (d.e[i] >= 0) st.push([d.e[i], v[i], 0]);
        break;
      case "enum": {
        const es = d.v[v.a];
        for (let i = es.length - 1; i >= 0; i--) if (es[i] >= 0) st.push([es[i], v.f[i], 0]);
        break;
      }
      default:
        break;
    }
  }
  return 0;
}

// `Result<Resp, ClientError>` のブロック（`Ok` は腕 0、`Err` は腕 1。`ClientError` の腕は共有の `CLIENT_ERR`）。
function resultBlock(site, res, allocation) {
  const p = walloc(16, allocation);
  mview().setInt32(p, res.a, true);
  if (res.a === 0) {
    slotWrite(site.resp, p + 8, res.f[0], allocation);
  } else {
    const e = res.f[0];
    const q = walloc(e.f.length > 0 ? 16 : 8, allocation);
    const v = mview();
    v.setInt32(q, e.a, true);
    if (e.f.length > 0) v.setBigInt64(q + 8, e.f[0], true);
    v.setInt32(p + 8, q, true);
  }
  return p;
}

// 完了（Ok／Err の Result）をマウントへ非同期に投入する。呼び出しは常にマイクロタスク以降で、Sigil の実行中には届かない。
function clientCompleteW(m, fid, site, res) {
  const f = m.fetches.get(fid);
  // 取り消し済み（dispose・停止で関数値は破棄済み）の完了は配送しない。
  if (f === undefined) return;
  m.fetches.delete(fid);
  const hh = m.H;
  const save = H;
  H = hh;
  TYS = hh.tys;
  try {
    if (m.state !== "running" || S !== null) {
      // 停止・dispose 済み（または別の実行中）: 配送せず、関数値を破棄する。
      dropVal(hh, f.tid, f.ptr);
      flushIfIdle(hh);
      return;
    }
    if (m.busy) {
      dropVal(hh, f.tid, f.ptr);
      flushIfIdle(hh);
      uiFail(m, { kind: "host", message: "実行中のマウントへの通信完了の再入" });
      return;
    }
    m.busy = true;
    S = { host: m.prep.host, log: m.prep.log, traceDrop: m.prep.traceDrop, traceDead: false, hostFail: null, stop: -1, used: 0 };
    let fnDropped = false;
    try {
      let fail = null;
      // 応答の篩型の違反は `DecodeError`（言語上の停止は停止として扱う）。
      let rc = 0;
      if (res.a === 0 && site.chk >= 0) rc = clientRefineW(hh, site.chk, res.f[0]);
      if (rc === 1) res = { a: 1, f: [{ a: CLIENT_ERR.decode, f: [] }] };
      const r = rc.fail ? rc : wcall(f.tid, f.ptr, uiBuildValue((a) => resultBlock(site, res, a)), 0);
      fnDropped = true;
      dropVal(hh, f.tid, f.ptr);
      if (r.fail) fail = r.fail;
      else if (S.hostFail !== null) fail = { kind: "host", message: S.hostFail };
      else fail = uiStepEvent(m, r.value);
      flushIfIdle(hh);
      if (fail !== null) uiFail(m, fail);
    } catch (e) {
      if (!fnDropped) dropVal(hh, f.tid, f.ptr);
      try { flush(hh); } catch (e2) { /* 最初の失敗を優先する */ }
      uiFail(m, failOf(e));
    } finally {
      S = null;
      m.busy = false;
    }
  } finally {
    H = save;
  }
}

// ---- import（`sigil_host`。生成した `.wasm` が要求する名前の全体）----
function makeImports() {
  let attrs = [];
  let kids = [];
  const hs = () => H.hs;
  const imports = {
    node_text: (addr, len) => hs().add("node", { t: "text", v: readStr(addr, len) }),
    el_attr: (h) => { attrs.push(hs().take(h, "attr")); },
    el_child: (h) => { kids.push(hs().take(h, "node")); },
    el_end: (tag) => {
      const n = { t: "el", tag, at: attrs, ch: kids };
      attrs = [];
      kids = [];
      return hs().add("node", n);
    },
    frag_end: () => {
      const n = { t: "frag", ch: kids };
      attrs = [];
      kids = [];
      return hs().add("node", n);
    },
    attr_str: (key, addr, len) => hs().add("attr", { k: UI_STR_KEYS[key], v: readStr(addr, len) }),
    attr_bool: (key, b) => hs().add("attr", { k: UI_BOOL_KEYS[key], v: b !== 0 }),
    attr_kind: (arm) => hs().add("attr", { k: "kind", v: arm }),
    attr_event: (kind, tid, ptr) => hs().add("attr", { k: kind === 0 ? "click" : "submit", v: ptr, tid }),
    attr_fn: (kind, tid, ptr) => hs().add("attr", { k: kind === 0 ? "input" : "check", v: ptr, tid }),
    url_check: (addr, len) => {
      const e = uiUrlErr(readStr(addr, len));
      return e === null ? -1 : e;
    },
    // マウント: 木の検査 → 描画。成功はマウントのハンドル、失敗は `-(UiError の腕 + 1)`（消費した値は破棄の待ち行列へ）。
    mount: (rootH, nodeH, slot, view, update, vtid, utid, stid) => mkMount(rootH, nodeH, slot, view, update, 0, vtid, utid, 0, 0, stid),
    client_mount: (rootH, nodeH, slot, view, update, effect, vtid, utid, eftid, etid, stid) =>
      mkMount(rootH, nodeH, slot, view, update, effect, vtid, utid, eftid, etid, stid),
    // `client.fetch`／`client.fetch_auth`（効果 `net.client`）: 同一オリジンへ型付き要求を非同期に発行する。
    // 発行は同期で、戻り値は無い。要求の入れ物と `to_event` の関数値は host が所有し、完了時に Wasm の入口を同期的に呼ぶ。
    fetch: (siteIx, epPtr, tokPtr, boxPtr, fnPtr) => {
      TYS = H.tys;
      const site = H.sites[siteIx];
      const m = S.cm;
      if (m === null || m === undefined) {
        dropVal(H, site.box, boxPtr);
        dropVal(H, site.fn, fnPtr);
        if (S.hostFail === null) S.hostFail = "client.fetch がマウントの効果フックの外で呼ばれた";
        return;
      }
      const hh = m.H;
      const i32 = (a) => new DataView(H.mem.buffer).getInt32(a, true);
      const str = (blk) => readStr(blk + 8, new DataView(H.mem.buffer).getUint32(blk, true));
      // `Endpoint { path: String, method: HttpMethod }`（`Post` は腕 1）と、`fetch_auth` のトークン。
      const path = str(i32(epPtr + 8));
      const post = i32(i32(epPtr + 16)) === 1;
      const tok = tokPtr === 0 ? null : str(tokPtr);
      const fid = ++m.fseq;
      m.fetches.set(fid, { tid: site.fn, ptr: fnPtr });
      const complete = (res) => clientCompleteW(m, fid, site, res);
      clientIssue(m, path, post, tok, {
        dropReq: () => dropVal(hh, site.box, boxPtr),
        encode: () => jsonEncode(site.req, slotRead(site.req, boxPtr + 8, 0), 0),
        respDi: site.resp,
        enter: () => { TYS = hh.tys; },
        finish: (res) => { Promise.resolve().then(() => complete(res)); },
        done: complete,
      });
    },
    // view が停止したとき: 消費した値は Wasm 側で破棄済み。root の権利を解放する（描画はまだ起きていない）。
    abort: (rootH) => {
      const root = hs().take(rootH, "root");
      UI_ACTIVE.delete(root.el);
    },
    release: (h) => {
      const i = h & 0xffff;
      const kind = i > 0 && i < hs().kind.length ? hs().kind[i] : "";
      const v = hs().take(h, kind);
      if (kind === "root") UI_ACTIVE.delete(v.el);
      else if (kind === "node") uiDropTree(null, v);
      else if (kind === "attr") uiDropAttrs([v], H);
    },
    unmount: (h) => {
      const m = hs().take(h, "mount");
      m.handle = 0;
      mountCleanup(m);
    },
    pending_pop: () => {
      const e = H.q.shift();
      if (e === undefined) return 0;
      H.cur = e[1];
      return e[0] + 1;
    },
    pending_ptr: () => H.cur,
  };
  return imports;
}

function customSection(module, name) {
  const sec = WebAssembly.Module.customSections(module, name);
  return sec.length === 0 ? null : JSON.parse(new TextDecoder().decode(sec[0]));
}

function uiController(m, prep) {
  m.prep = prep;
  const status = () => {
    const f = m.failure;
    if (f === null) return { state: m.state };
    const o = { kind: f.kind, message: f.message };
    if (f.error !== undefined) o.error = f.error;
    if (f.stop !== undefined) o.stop = { kind: f.stop.kind, func: f.stop.func, line: f.stop.line, during: f.stop.during };
    return { state: m.state, failure: o };
  };
  const dispose = () => {
    if (m.state === "disposed") return { ok: true };
    if (S !== null) {
      if (m.busy && m.pending === null) m.pending = "実行中の mount への再入";
      return { ok: false, failure: { kind: "host", message: "実行中の mount への再入" } };
    }
    S = { host: prep.host, log: prep.log, traceDrop: prep.traceDrop, traceDead: false, hostFail: null, stop: -1, used: 0 };
    try {
      if (m.handle !== 0) H.hs.take(m.handle, "mount");
      m.handle = 0;
      mountCleanup(m);
      flush();
      return S.hostFail === null ? { ok: true } : { ok: false, failure: { kind: "host", message: S.hostFail } };
    } catch (e) {
      return { ok: false, failure: failOf(e) };
    } finally {
      S = null;
    }
  };
  return Object.freeze({ dispose, status });
}

// 生成した `.wasm`（`WebAssembly.Module`）を `rootElement` に描画する。成功は `{ ok: true, controller, debug }`。
// `debug` は試験用の窓口（生きているブロック数・使用中のハンドル数・import 関数）で、利用者向けの API ではない。
function mountWasm(module, rootElement, host) {
  if (S !== null) return entryFail("実行中の mount への再入");
  const rc = uiRootCheck(rootElement);
  if (rc.fail) return rc.fail;
  const doc = rc.doc;
  const prep = { host, log: null, traceDrop: null };
  const mem = customSection(module, "sigil.memory");
  const stops = customSection(module, "sigil.stops") || [];
  const client = customSection(module, "sigil.client") || { tys: [], sites: [] };
  let inst;
  const hs = new Handles();
  const prev = H;
  H = { hs, q: [], cur: 0, busy: 0, stops, ex: null, mem: null, stopG: null, prep, tys: client.tys, sites: client.sites, chk: client.chk };
  const imports = makeImports();
  try {
    const memory = new WebAssembly.Memory({ initial: mem.initial, maximum: mem.maximum });
    H.mem = memory;
    const sigil_host = Object.assign({ memory }, imports);
    const dbg = { trace: [] };
    const sigil_debug = {
      trace_byte: (b) => { dbg.trace.push(b); },
      trace_end: () => {
        const s = new TextDecoder("utf-8", { ignoreBOM: true }).decode(new Uint8Array(dbg.trace));
        dbg.trace = [];
        if (host && typeof host.traceDrop === "function") host.traceDrop(s);
      },
    };
    inst = new WebAssembly.Instance(module, { sigil_host, sigil_debug });
  } catch (e) {
    H = prev;
    return { ok: false, failure: { kind: "internal", message: String(e) } };
  }
  H.ex = inst.exports;
  H.stopG = inst.exports.stop;
  const mine = H;
  UI_ACTIVE.add(rootElement);
  S = { host, log: null, traceDrop: null, traceDead: false, hostFail: null, stop: -1, used: 0 };
  let res;
  try {
    const rootH = H.hs.add("root", { el: rootElement, doc });
    H.stopG.value = 0;
    const rp = inWasm(() => H.ex.entry(rootH));
    const st = H.stopG.value;
    if (st !== 0) {
      H.stopG.value = 0;
      res = { ok: false, failure: stopFailure(st) };
    } else {
      const code = inWasm(() => H.ex.ui_result(rp));
      if (code > 0) {
        const m = H.hs.get(code, "mount");
        res = { ok: true, controller: uiController(m, prep) };
      } else {
        const name = UI_ERRORS[-code - 1];
        res = { ok: false, failure: { kind: "entry", error: name, message: "UiError." + name } };
      }
    }
    flush();
  } catch (e) {
    res = { ok: false, failure: failOf(e) };
    try { flush(); } catch (e2) { /* 最初の失敗を優先する */ }
  } finally {
    S = null;
  }
  H = prev;
  if (!res.ok) {
    uiScrub(rootElement);
    return res;
  }
  res.debug = {
    live: () => mine.ex.live_blocks(),
    handles: () => mine.hs.live(),
    mem: mine.mem,
  };
  // 以後のイベントでは、この mount の host の状態を現在にする（複数の mount は別々の `mountWasm` の呼び出し）。
  const ctl = res.controller;
  const withH = (f) => (...a) => {
    const save = H;
    H = mine;
    try { return f(...a); } finally { H = save; }
  };
  res.controller = Object.freeze({ dispose: withH(ctl.dispose), status: ctl.status });
  res.debug.imports = new Proxy(imports, {
    get: (t, k) => withH(t[k]),
  });
  return res;
}

// Sigil の Wasm 出力のローダー（ADR 0042 決定 1。自動生成）。`.wasm` を同じ場所から取得し、SHA-256 を照合してから
// コンパイルする。インスタンスとメモリは内部に閉じ、公開するのは `load`（と UI の `mount`）だけ。
const WASM_SHA256 = "23b1deb97fb794ec8c974cebefd60e9219a69b530d142adaffeccb1267ffa115";
const WASM_URL = new URL("./app.wasm", import.meta.url);
const TRACE_DROPS = false;
const INT_MIN = -(1n << 63n);
const INT_MAX = (1n << 63n) - 1n;

function ldHostFail(message) {
  return { ok: false, failure: { kind: "host", message } };
}

function ldEntryFail(message) {
  return { ok: false, failure: { kind: "entry", message } };
}

function toHex(buf) {
  return Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, "0")).join("");
}

async function fetchModule() {
  let bytes;
  try {
    const r = await fetch(WASM_URL);
    if (!r.ok) return { fail: ldHostFail(".wasm を取得できない（HTTP " + r.status + "）") };
    bytes = new Uint8Array(await r.arrayBuffer());
  } catch (e) {
    return { fail: ldHostFail(".wasm を取得できない: " + String(e)) };
  }
  let digest;
  try {
    digest = toHex(await crypto.subtle.digest("SHA-256", bytes));
  } catch (e) {
    return { fail: ldHostFail("SHA-256 を計算できない: " + String(e)) };
  }
  if (digest !== WASM_SHA256) {
    return { fail: ldHostFail(".wasm の SHA-256 が .mjs の値と一致しない（不整合のためコンパイルしない）") };
  }
  try {
    return { module: await WebAssembly.compile(bytes) };
  } catch (e) {
    return { fail: { ok: false, failure: { kind: "internal", message: String(e) } } };
  }
}

function ldWellFormed(s) {
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff) {
      const d = i + 1 < s.length ? s.charCodeAt(i + 1) : 0;
      if (d < 0xdc00 || d > 0xdfff) return false;
      i++;
    } else if (c >= 0xdc00 && c <= 0xdfff) {
      return false;
    }
  }
  return true;
}

function invokeWasm() {
  return ldEntryFail("この生成物は UI の入口（mount を使う）");
}

function mountEntry(module, rootElement, host) {
  return mountWasm(module, rootElement, host);
}


export async function load(host) {
  const r = await fetchModule();
  if (r.fail) {
    const f = r.fail;
    return { ok: false, failure: f.failure, invoke: () => f, mount: () => f };
  }
  const module = r.module;
  return {
    ok: true,
    invoke: (args, h) => invokeWasm(module, args, h === undefined ? host : h),
    mount: (rootElement, h) => mountEntry(module, rootElement, h === undefined ? host : h),
  };
}

export async function mount(rootElement, host) {
  const l = await load(host);
  return l.mount(rootElement, host);
}

