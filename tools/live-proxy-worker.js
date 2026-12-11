/* Prostředník mezi přehrávačem a Speedhive live timingem (Cloudflare Worker, stačí plán zdarma).

   Proč: prohlížeč nedovolí stránce na github.io číst data přímo ze Speedhive. Worker je přečte za ni
   a pošle je dál s hlavičkou, která to přehrávači povolí. Zároveň si odpověď 2 vteřiny pamatuje,
   takže se Speedhive ptá jednou za všechny diváky.

   Nasazení: Cloudflare dashboard → Workers & Pages → Create → Worker → Deploy → Edit code,
   vložit celý tento soubor a znovu Deploy. Adresu workeru (https://<jméno>.<účet>.workers.dev)
   pak zná přehrávač jako zdroj live dat.

   Worker čte jen veřejná data, která si stránka live timingu načítá sama, a nic neukládá. */
const ALLOW = ["https://aazzuurroo-mj.github.io"];          // odkud smí přehrávač číst; vlastní doménu přidej sem
const UPSTREAM = "https://lt-api.speedhive.com";
const PATHS = /^\/api\/events(\/[A-Za-z0-9-]+(\/trackmap|\/sessions\/[A-Za-z0-9-]+\/(data|announcements))?)?$/;
const TTL_MS = 2000;
const memo = new Map();                                      // adresa → { at, status, type, body }

export default {
  async fetch(request) {
    const url = new URL(request.url), origin = request.headers.get("Origin") || "";
    const cors = { "Access-Control-Allow-Origin": ALLOW.includes(origin) ? origin : ALLOW[0], "Vary": "Origin", "Access-Control-Allow-Methods": "GET, OPTIONS" };
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    if (request.method !== "GET" || !PATHS.test(url.pathname)) return new Response("Not found", { status: 404, headers: cors });
    const query = url.pathname === "/api/events" ? "?userName=&paidOnly=true" : url.searchParams.get("sessions") === "true" ? "?sessions=true" : "";
    const target = UPSTREAM + url.pathname + query, now = Date.now();
    let hit = memo.get(target);
    if (!hit || now - hit.at > TTL_MS) {
      const up = await fetch(target, { headers: { "Accept": "application/json" } });
      hit = { at: now, status: up.status, type: up.headers.get("Content-Type") || "application/json", body: await up.text() };
      if (memo.size > 200) memo.clear();
      memo.set(target, hit);
    }
    return new Response(hit.body, { status: hit.status, headers: { ...cors, "Content-Type": hit.type, "Cache-Control": "no-store" } });
  }
};
