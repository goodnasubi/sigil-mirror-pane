// 文書の realm に渡すのは値だけ。親への通信関数はクロージャーに閉じ込める。
((url, data, expected, encode, decode, sha, request) => {
    const bytes = Uint8Array.from(JSON.parse(data));
    const unpack = hex => Uint8Array.from(hex.match(/../g), x => parseInt(x, 16));
    const pack = buf => JSON.stringify([...new Uint8Array(buf)]);
    const native = WebAssembly;
    // 信頼しないモジュールには検証したバイト列のコンパイルだけを提供する。
    const Uint8 = Uint8Array;
    const sameBytes = buf => {
        const view = new Uint8(buf);
        if (view.length !== bytes.length) return false;
        for (let i = 0; i < bytes.length; i++)
            if (view[i] !== bytes[i]) return false;
        return true;
    };
    let mounted = false, failure;
    class Memory {
        constructor({initial, maximum}) {
            if (!Number.isInteger(initial) || initial >= 2048) throw Error("初期ページ数上限");
            return new native.Memory({initial, maximum});
        }
    }
    // 生の Module を渡すと constructor で別のバイト列をコンパイルできる。
    // この文書の一つのコンパイル結果だけを不透明な参照で扱う。
    let compiled;
    const handle = Object.freeze(Object.create(null));
    function checked(ref) {
        if (!compiled || ref !== handle) throw Error("未検査の Wasm");
        return compiled;
    }
    class Instance {
        constructor(ref, imports) {
            const instance = new native.Instance(checked(ref), imports);
            mounted = true;
            this.exports = instance.exports;
        }
    }
    globalThis.WebAssembly = {
        Memory, Instance,
        Module: {
            imports: ref => native.Module.imports(checked(ref)),
            customSections: (ref, name) => native.Module.customSections(checked(ref), name)
        },
        async compile(buf) {
            if (!sameBytes(buf) || sha(pack(buf)) !== expected) throw Error("SHA-256 不整合");
            compiled ??= new native.Module(bytes);
            return handle;
        }
    };
    globalThis.TextEncoder = class {
        encode(s) { return Uint8Array.from(JSON.parse(encode(String(s)))); }
    };
    globalThis.TextDecoder = class {
        constructor(_, opts = {}) { this.options = opts; }
        decode(buf) {
            try { return decode(pack(buf), !!this.options.fatal, !!this.options.ignoreBOM); }
            catch { throw Error("UTF-8 不正"); }
        }
    };
    globalThis.crypto = {subtle: {async digest(algorithm, buf) {
        if (algorithm !== "SHA-256") throw Error("未対応のダイジェスト");
        return unpack(sha(pack(buf))).buffer;
    }}};
    globalThis.URL = class {
        constructor(path, base) {
            this.href = base ? base.slice(0, base.lastIndexOf("/") + 1) + path.replace(/^\.\//, "") : path;
            this.origin = this.href.split("/").slice(0, 3).join("/");
        }
        toString() { return this.href; }
    };
    const asset = new URL("./app.wasm", url).href;
    globalThis.fetch = async (target, init) => {
        if (String(target) === asset && !init)
            return {ok: true, status: 200, arrayBuffer: async () => bytes.slice().buffer};
        const r = JSON.parse(request(String(target), String(init.method), String(init.body)));
        return {status: r.status, text: async () => r.text};
    };
    globalThis.console = {error(e) { failure = e.message || "mount 失敗"; }};

    class Element {
        constructor(tag) {
            this.localName = tag;
            this.ownerDocument = document;
            this.isConnected = true;
            this.children = [];
            this.events = new Map();
        }
        get firstChild() { return this.children[0] ?? null; }
        get textContent() { return this.children.map(c => c.textContent).join(""); }
        setAttribute(k, v) { if (k === "id") this.id = v; }
        replaceChildren(...children) { this.children = children; }
        addEventListener(type, fn) { this.events.set(type, fn); }
        removeEventListener(type) { this.events.delete(type); }
        find(test) {
            if (test(this)) return this;
            for (const c of this.children) {
                const result = c.find?.(test);
                if (result) return result;
            }
        }
    }
    const byId = id => root.find(e => e.id === id);
    globalThis.document = {
        location: new URL(url), defaultView: {Element, URL},
        createElement: tag => new Element(tag),
        createTextNode: textContent => ({textContent}),
        getElementById: byId
    };
    const root = new Element("div");
    root.id = "root";
    return command => {
        if (failure || !mounted) throw Error(failure || "Wasm 未起動");
        const op = JSON.parse(command);
        if (!op) return JSON.stringify([byId("out").textContent, byId("n").textContent]);
        if (op.submit) root.find(e => e.localName === "button").events.get("click")({});
        else {
            const el = byId(op.id);
            el.value = op.value;
            el.events.get("input")({});
        }
    };
})
