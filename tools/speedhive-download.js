/* Stažení jedné session ze Speedhive live timingu do souboru JSON.

   Použití:
   1. V prohlížeči otevři stránku session na speedhive.mylaps.com, adresa má tvar
      https://speedhive.mylaps.com/livetiming/<ID-akce>/sessions/<ID-session>
   2. Otevři konzoli (Chrome: Cmd+Option+J), vlož celý tento soubor a potvrď Enterem.
   3. Prohlížeč stáhne soubor <ID-session>_raw.json. Ten ulož do složky races/
      a přidej ho do races/index.json.

   Skript čte jen veřejná data, která si stránka live timingu načítá sama.
   Live timing drží jen poslední akce časomíry, starší závody z něj mizí. */
(async () => {
  const m = location.pathname.match(/livetiming\/([^/]+)\/sessions\/([^/]+)/);
  if (!m) { console.error("Otevři nejdřív stránku konkrétní session (…/livetiming/<akce>/sessions/<session>)."); return; }
  const base = `https://lt-api.speedhive.com/api/events/${m[1]}/sessions/${m[2]}`;
  const data = await fetch(base + "/data").then(r => r.json());
  const competitors = {};
  for (const c of data.l) {
    const r = await fetch(`${base}/competitor/${c.id}`);
    competitors[c.id] = r.ok ? await r.json() : null;   // 404 = tým neodjel žádné kolo
    await new Promise(z => setTimeout(z, 120));
  }
  const out = { fetchedAt: new Date().toISOString(), eventId: m[1], sessionId: m[2], data, competitors };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], { type: "application/octet-stream" }));
  a.download = `${m[2]}_raw.json`;
  document.body.appendChild(a); a.click(); a.remove();
  console.log(`Hotovo: ${Object.values(competitors).filter(Boolean).length} týmů s koly.`);
})();
