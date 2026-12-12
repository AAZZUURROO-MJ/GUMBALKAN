/* Vysílač live dat ze Speedhive do přehrávače (běží v tvém prohlížeči, na stránce Speedhive).

   Použití:
   1. Otevři stránku běžící session na speedhive.mylaps.com, adresa má tvar
      https://speedhive.mylaps.com/livetiming/<ID-akce>/sessions/<ID-session>
   2. Otevři konzoli (Chrome: Cmd+Option+J), vlož celý tento soubor a potvrď Enterem.
   3. Otevře se nové okno s přehrávačem v live režimu. Stránku Speedhive nech otevřenou –
      dokud běží, posílá přehrávači data. Vlevo dole na ní je stavový štítek s tlačítkem Stop.

   Skript čte jen veřejná data, která si stránka live timingu načítá sama, a předává je
   oknu přehrávače přímo v prohlížeči. Nikam jinam je neposílá.

   Okruh pozná přehrávač podle názvu trati; jinak ho vnuť parametrem, např. VIEW + "&track=brno". */
(async () => {
  const VIEW = "https://aazzuurroo-mj.github.io/GUMBALKAN/";
  const POLL_MS = 2500;
  // dotaz, který do 8 vteřin celý nedorazí (hlavičky i tělo), se zruší – jinak by jeden zaseknutý dotaz zastavil celé vysílání
  const tfetch = async (u, o) => { const c = new AbortController(), t = setTimeout(() => c.abort(), 8000); try { const r = await fetch(u, Object.assign({ signal: c.signal }, o || {})); const txt = await r.text(); return { ok: r.ok, status: r.status, json: async () => JSON.parse(txt) }; } finally { clearTimeout(t); } };
  const m = location.pathname.match(/livetiming\/([^/]+)\/sessions\/([^/]+)/);
  if (!m) { console.error("Otevři nejdřív stránku konkrétní session (…/livetiming/<akce>/sessions/<session>)."); return; }
  if (window.__rrLive) window.__rrLive.stop();
  const api = `https://lt-api.speedhive.com/api/events/${m[1]}`, base = `${api}/sessions/${m[2]}`, origin = new URL(VIEW).origin;
  const win = window.open(VIEW + "?mode=live&feed=speedhive", "gumbalkan-live");
  if (!win) { console.error("Prohlížeč zablokoval nové okno. Povol této stránce vyskakovací okna a spusť skript znovu."); return; }

  const badge = document.createElement("div");
  badge.style.cssText = "position:fixed;left:12px;bottom:12px;z-index:2147483647;background:#0a5ad6;color:#fff;font:600 13px/1.3 system-ui,sans-serif;padding:8px 10px;border-radius:6px;box-shadow:0 4px 18px rgba(0,0,0,.35);display:flex;gap:10px;align-items:center";
  const txt = document.createElement("span"), btn = document.createElement("button");
  btn.textContent = "Stop"; btn.style.cssText = "font:inherit;color:#0a5ad6;background:#fff;border:0;border-radius:4px;padding:3px 8px;cursor:pointer";
  badge.append(txt, btn); document.body.appendChild(badge);
  const say = s => { txt.textContent = "GUMBALKAN live · " + s; };

  const toMs = s => { if (!s) return null; const p = String(s).split(":").map(Number); if (p.some(isNaN)) return null; return Math.round(p.reduce((a, x) => a * 60 + x, 0) * 1000); };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const comps = {}, seen = {};
  let full = true, timer = null, stopped = false, track = "", sent = 0;
  try { const ev = await tfetch(api + "?sessions=true").then(r => r.json()); track = (ev.t && ev.t.n) || ""; } catch (e) { /* název trati není nutný */ }

  const onMsg = e => { if (e.source === win && e.origin === origin && e.data && e.data.type === "rr-ready") full = true; };
  window.addEventListener("message", onMsg);
  const stop = () => { stopped = true; clearTimeout(timer); window.removeEventListener("message", onMsg); badge.remove(); window.__rrLive = null; };
  btn.addEventListener("click", stop); window.__rrLive = { stop };

  async function tick() {
    if (stopped) return;
    if (win.closed) { say("okno přehrávače je zavřené, vysílání skončilo"); btn.textContent = "Zavřít"; return; }
    try {
      const data = await tfetch(base + "/data").then(r => { if (!r.ok) throw new Error("Speedhive " + r.status); return r.json(); }), at = Date.now(), changed = {};
      let todo = data.l.filter(c => seen[c.id] !== c.ls + "|" + c.tTm).length, done = 0;
      for (const c of data.l) {
        const sig = c.ls + "|" + c.tTm; if (seen[c.id] === sig) continue;
        const r = await tfetch(`${base}/competitor/${c.id}`); comps[c.id] = r.ok ? await r.json() : null;   // 404 = tým zatím neodjel žádné kolo
        seen[c.id] = sig; changed[c.id] = comps[c.id];
        if (todo > 5) say(`načítám kola ${++done}/${todo}`);
        await sleep(60); if (stopped) return;
      }
      const sendFull = full; full = false;
      win.postMessage({ type: "rr-live", v: 1, key: m[2], full: sendFull, at, raceMs: toMs(data.rcTm), track, data, competitors: sendFull ? comps : changed }, origin);
      say(`vysílám · ${data.l.length} týmů · čas závodu ${data.rcTm || "–"} · zpráv ${++sent}`);
    } catch (e) { say("chyba: " + e.message + " (zkouším dál)"); }
    timer = setTimeout(tick, POLL_MS);
  }
  say("startuji…"); tick();
})();
