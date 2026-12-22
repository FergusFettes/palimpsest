async function post(url: string, body?: unknown) {
  const r = await fetch(url, { method: "POST", headers: { "X-Viewer": "1" }, body: JSON.stringify(body ?? {}) });
  if (!r.ok) throw Error(await r.text());
  return r;
}

export const ask = async <T>(url: string, body?: unknown): Promise<T> => (await post(url, body)).json();

export type Bin<H> = { h: H; take(n: number): Uint8Array; take16(n: number): Uint16Array };

/** A JSON head and then plain arrays, read off one after another. Null when the server answers with JSON alone: there is nothing. */
export async function bin<H>(url: string, body?: unknown): Promise<Bin<H> | null> {
  const r = await post(url, body);
  if (r.headers.get("Content-Type")!.includes("json")) return null;
  const a = await r.arrayBuffer(), n = new DataView(a).getUint32(0, true);
  let o = 4 + n;
  return {
    h: JSON.parse(new TextDecoder().decode(new Uint8Array(a, 4, n))),
    take(l) { const v = new Uint8Array(a, o, l); o += l; return v; },
    take16(l) { const v = new Uint16Array(a.slice(o, o + 2 * l)); o += 2 * l; return v; },
  };
}
