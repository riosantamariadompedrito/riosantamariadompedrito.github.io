/* Guarda a página no celular para abrir mesmo sem internet. O nível (dados.json) não é guardado aqui:
   a própria página mostra o último recebido, com a hora e o aviso de que está sem conexão. */
const CAIXA = 'rio-3';
const BASE = ['./', 'icones/192.png', 'fontes/barlow-condensed-latin-700-normal.woff2', 'fontes/barlow-condensed-latin-600-normal.woff2', 'fontes/barlow-latin-400-normal.woff2', 'fontes/barlow-latin-600-normal.woff2'];
self.addEventListener('install', e => e.waitUntil(caches.open(CAIXA).then(c => c.addAll(BASE)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(n => Promise.all(n.filter(x => x !== CAIXA).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || u.pathname.endsWith('/dados.json')) return;
  const chave = u.origin + u.pathname;   // sem o ?v=...: de cada arquivo fica só a versão mais nova
  const guardado = () => caches.match(chave);
  e.respondWith(new Promise((ok, erro) => {
    const espera = setTimeout(async () => { const g = await guardado(); if (g) ok(g); }, 4000);
    fetch(e.request).then(r => {
      clearTimeout(espera);
      if (r.ok) { const c = r.clone(); caches.open(CAIXA).then(k => k.put(chave, c)); }
      ok(r);
    }, async f => { clearTimeout(espera); const g = await guardado(); g ? ok(g) : erro(f); });
  }));
});
