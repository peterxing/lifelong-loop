// Downloads that don't give up at the first hiccup. Good connections drop one now and then, and so do servers.
const PAUSES = [300, 1000, 2500, 5000];

/** Fetches a file as text, json, blob or arrayBuffer. Tries five times if the connection drops or the server is briefly unwell. */
export async function bring(url, kind) {
  for (let k = 0; ; k++) {
    let why;
    try {
      const r = await fetch(url);
      if (r.ok) return await r[kind]();
      why = new Error(`${r.status} ${url}`);
      if (r.status < 500 && r.status !== 408 && r.status !== 429) k = PAUSES.length;  // it isn't there, so asking again won't help
    } catch (e) { why = e; }
    if (k >= PAUSES.length) throw why;
    await new Promise((go) => setTimeout(go, PAUSES[k] * (0.7 + Math.random() * 0.6)));
  }
}
