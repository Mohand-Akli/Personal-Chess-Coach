// Garde les fichiers du coach sur l'appareil : il s'ouvre vite, même sans connexion, et se met à jour tout seul à l'ouverture suivante.
const FICHIERS = {};      // nom -> empreinte SHA-256. construire.py remplit cette liste

const ICI = new URL('./', location), RESERVE = 'coach';
const adresse = nom => new URL(`${nom}?${encodeURIComponent(FICHIERS[nom])}`, ICI).href;      // un fichier modifié change d'adresse, les autres restent en place

async function prendre(nom) {
  const reserve = await caches.open(RESERVE);
  if (await reserve.match(adresse(nom))) return;
  const demander = cache => fetch(new URL(nom, ICI), {cache, integrity: 'sha256-' + FICHIERS[nom]});      // une version périmée est refusée
  await reserve.put(adresse(nom), await demander('default').catch(() => demander('reload')));
}

async function trier() {
  const reserve = await caches.open(RESERVE), utiles = new Set(Object.keys(FICHIERS).map(adresse));
  for (const demande of await reserve.keys()) if (!utiles.has(demande.url)) await reserve.delete(demande);
}

async function servir(nom, demande) {
  return await (await caches.open(RESERVE)).match(adresse(nom)) ?? fetch(demande);
}

addEventListener('install', e => e.waitUntil(Promise.all(Object.keys(FICHIERS).map(prendre))));
addEventListener('activate', e => e.waitUntil(trier()));
addEventListener('fetch', e => {
  const {origin, pathname} = new URL(e.request.url), nom = pathname.slice(ICI.pathname.length) || 'index.html';
  if (e.request.method === 'GET' && origin === ICI.origin && pathname.startsWith(ICI.pathname) && Object.hasOwn(FICHIERS, nom)) e.respondWith(servir(nom, e.request));
});
