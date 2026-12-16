import { load } from "./app.mjs";
const host = {
  log() {},
  traceDrop() {},
  fetch: (url, init) => fetch(url, init),
};
const l = await load(host);
const r = l.mount(document.getElementById("root"), host);
if (!r.ok) {
  console.error(r.failure);
}
