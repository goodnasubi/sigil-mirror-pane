"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const {createHash} = require("node:crypto");
const bridge = fs.readFileSync(__dirname + "/wasm_bridge.js", "utf8");
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
hash("");
if (process.versions.node.split(".")[0] !== "22") process.exit(4);
require("./isolate.node");

// 親は応答まで次のフレームを送らない。
function read() {
    const chunks = [];
    for (;;) {
        const buf = Buffer.alloc(16384);
        const n = fs.readSync(0, buf);
        if (!n) throw Error("EOF");
        chunks.push(buf.subarray(0, n));
        if (buf[n-1] === 10) return JSON.parse(Buffer.concat(chunks));
    }
}
function write(message) {
    const bytes = Buffer.from(JSON.stringify(message) + "\n");
    for (let i = 0; i < bytes.length;)
        i += fs.writeSync(1, bytes, i);
}

const functions = new Set(("node_text el_attr el_child el_end attr_str attr_event " +
    "attr_fn client_mount fetch abort release unmount pending_pop pending_ptr log").split(" "));

function validate(bytes, app) {
    const digest = hash(bytes);
    const declarations = [...app.matchAll(/^const WASM_SHA256 = "([a-f0-9]{64})";$/gm)];
    if (declarations.length !== 1 || declarations[0][1] !== digest)
        throw Error("SHA-256 不整合");
    const mod = new WebAssembly.Module(bytes);
    let memory = false;
    for (const {module, name, kind} of WebAssembly.Module.imports(mod)) {
        if (module === "sigil_host") {
            if (name === "memory" && kind === "memory" && !memory) {
                memory = true;
                continue;
            }
            if (functions.has(name) && kind === "function") continue;
        }
        if (module === "sigil_debug" && kind === "function" &&
            ["trace_byte", "trace_end"].includes(name)) continue;
        throw Error("許可外インポート");
    }
    if (!memory) throw Error("必須インポート sigil_host.memory 不足");
    const sections = WebAssembly.Module.customSections(mod, "sigil.memory");
    if (sections.length !== 1) throw Error("sigil.memory 不正");
    const {initial} = JSON.parse(new TextDecoder().decode(sections[0]));
    if (!Number.isInteger(initial) || initial < 0 || initial >= 2048)
        throw Error("初期ページ数上限");
    return digest;
}

function start({url, boot, app, wasm}) {
    const bytes = Buffer.from(wasm, "base64");
    const digest = validate(bytes, app);
    const context = vm.createContext({});
    const setup = vm.runInContext(bridge, context);
    const dispatch = setup(url, JSON.stringify([...bytes]), digest,
        s => JSON.stringify([...Buffer.from(s)]),
        (s, fatal, ignoreBOM) => new TextDecoder("utf8", {fatal, ignoreBOM})
            .decode(Uint8Array.from(JSON.parse(s))),
        s => hash(Uint8Array.from(JSON.parse(s))),
        (target, method, body) => {
            write({fetch: target, method, body});
            return JSON.stringify(read());
        });
    function source(name, code) {
        return new vm.SourceTextModule(code, {
            context, initializeImportMeta(meta) { meta.url = new URL(name, url).href; }
        });
    }
    const entry = source("boot.mjs", boot);
    const library = source("app.mjs", app);
    settle(entry.link((specifier, ref) => {
        if (ref !== entry || specifier !== "./app.mjs") throw Error("許可外モジュール");
        return library;
    }));
    settle(entry.evaluate());
    return dispatch;
}

// 非同期 I/O は親だけが行う。各操作に属する Promise を全て処理してから待機する。
function settle(promise) {
    let done = false, error;
    promise.then(() => done = true, e => error = e);
    process._tickCallback();
    if (error) throw error;
    if (!done) throw Error("未完了の起動処理");
}

try {
    const dispatch = start(read());
    for (;;) {
        write({result: JSON.parse(dispatch("null"))});
        dispatch(JSON.stringify(read()));
        process._tickCallback();
    }
} catch (e) {
    const detail = String(e).slice(0, 180);
    write({error: /allocation failed|out of memory|Unable to grow|could not allocate/i.test(detail)
        ? "メモリ上限 256 MiB" : detail});
    read();
}
