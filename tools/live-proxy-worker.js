/* Přeposílač live stavu závodu pro přehrávač (Cloudflare Worker + databáze D1, stačí plán zdarma).

   Jak to funguje: přehrávač, který dostává data ze stránky Speedhive (viz tools/speedhive-live.js),
   sem každé 3 vteřiny pošle celý stav závodu. Ostatní přehrávače v live režimu si ho odsud čtou.
   Worker sám na Speedhive nesahá.

   Nasazení: v Cloudflare vytvoř databázi D1, připoj ji k workeru jako binding se jménem DB
   a vlož tento soubor jako kód workeru. Tabulku si worker založí sám.

   Zapisovat smí jen stránka z ALLOW (hlídá se hlavička Origin, kterou prohlížeč nedovolí podvrhnout
   cizí stránce; mimo prohlížeč ji podvrhnout jde – není to zabezpečení pro citlivá data). */
const ALLOW = ["https://aazzuurroo-mj.github.io"];   // vlastní doménu přehrávače přidej sem
const MAX_BYTES = 1500000;
let ready = false, memo = null;                      // memo: poslední stav přečtený z databáze, platí 1,5 s

export default {
  async fetch(request, env) {
    const url = new URL(request.url), origin = request.headers.get("Origin") || "";
    const cors = { "Access-Control-Allow-Origin": ALLOW.includes(origin) ? origin : ALLOW[0], "Vary": "Origin", "Access-Control-Allow-Methods": "GET, POST, OPTIONS", "Access-Control-Allow-Headers": "Content-Type", "Cache-Control": "no-store" };
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    if (url.pathname !== "/state") return new Response("Not found", { status: 404, headers: cors });
    if (!ready) { await env.DB.exec("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, body TEXT, at INTEGER)"); ready = true; }
    const now = Date.now();
    if (request.method === "POST") {
      if (!ALLOW.includes(origin)) return new Response("Forbidden", { status: 403, headers: cors });
      const body = await request.text();
      if (body.length > MAX_BYTES) return new Response("Too large", { status: 413, headers: cors });
      try { JSON.parse(body); } catch (e) { return new Response("Bad JSON", { status: 400, headers: cors }); }
      await env.DB.prepare("INSERT INTO state (id, body, at) VALUES (1, ?1, ?2) ON CONFLICT(id) DO UPDATE SET body = ?1, at = ?2").bind(body, now).run();
      memo = { body, at: now, read: now };
      return new Response(null, { status: 204, headers: cors });
    }
    if (request.method !== "GET") return new Response("Method not allowed", { status: 405, headers: cors });
    if (!memo || now - memo.read > 1500) {
      const row = await env.DB.prepare("SELECT body, at FROM state WHERE id = 1").first();
      memo = { body: row ? row.body : null, at: row ? row.at : 0, read: now };
    }
    if (!memo.body) return new Response(null, { status: 204, headers: cors });
    return new Response('{"age":' + (now - memo.at) + ',"state":' + memo.body + "}", { headers: { ...cors, "Content-Type": "application/json" } });
  }
};
