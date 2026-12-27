// Ce que toutes les vues partagent : l'état de la page, les échanges avec le coach, les textes et les icônes.

export const S = {
  etat: null,                     // tout ce que le coach sait (/api/etat)
  vue: 'parties',
  cadence: 'rapide',              // la cadence affichée
  partie: null,                   // la partie ouverte (/api/partie/…)
  tache: {file: [], faites: 0},   // les analyses en cours (/api/tache)
  discrete: false,                // l'analyse en cours a été lancée par la page, pas par toi : elle ne bloque rien et ne se remarque que dans la liste
};

export const $ = (selecteur, racine = document) => racine.querySelector(selecteur);
export const $$ = (selecteur, racine = document) => [...racine.querySelectorAll(selecteur)];

/* ---- texte ---- */
export const propre = texte => String(texte ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

// La typographie française : espaces insécables devant « : ; ? ! » % », vraies apostrophes, « aura-t-il » et « ouvre-le » d'un seul tenant.
const typographie = texte => texte
  .replace(/ (?=[:;?!»%](?!\w))/g, '\u00a0').replace(/« /g, '«\u00a0')
  .replace(/…(?=[a-zA-Z])/g, '…\u2060').replace(/([a-zà-ÿ])'(?=[a-zà-ÿ])/gi, '$1’').replace(/-t-(?=il|elle|on\b)/g, '\u2011t\u2011')
  .replace(/([a-zà-ÿ])-(?=(?:le|la|les|lui|leur|moi|toi)[ \u00a0.,<])/g, '$1\u2011');

export const poser = (noeud, html) => { noeud.innerHTML = typographie(html); };

export const nombre = (x, decimales = 0) =>
  x == null ? '–' : x.toLocaleString('fr-FR', {minimumFractionDigits: decimales, maximumFractionDigits: decimales});
export const pluriel = (n, mot, plusieurs = mot + 's') => `${n} ${n > 1 ? plusieurs : mot}`;
export const numero = k => Math.floor(k / 2) + 1 + (k % 2 ? '...' : '.');      // le numéro du coup, d'après combien ont été joués avant lui : « 12. » ou « 12... »
export const pendule = s => s == null ? '' : s < 20 ? nombre(s, 1) : `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

const ecrire = (t, options) => new Date(t * 1000).toLocaleString('fr-FR', options);
export const jour = t => ecrire(t, {day: 'numeric', month: 'long', year: 'numeric'});
export const quand = t => ecrire(t, {day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit'});
export const heure = t => ecrire(t, {hour: '2-digit', minute: '2-digit'});

/* ---- cadences ---- */
export const CADENCES = ['bullet', 'blitz', 'rapide'];      // l'ordre dans lequel on passe les paliers
export const NOMS = {bullet: 'Bullet', blitz: 'Blitz', rapide: 'Rapide'};
export const RESULTATS = {V: 'Victoire', D: 'Défaite', N: 'Nulle'};
export const parties = cadence => cadence === 'rapide' ? 'parties rapides' : `parties de ${cadence}`;

const DESSINS = {
  bullet: `<g transform="rotate(45 12 12)"><path fill="#e9ad2b" d="M12 .5c3.300 2.700 4.900 5.900 4.900 9.700v5.300H7.100v-5.300C7.100 6.400 8.700 3.200 12 .5z"/>
    <path fill="#b47a12" d="M7.100 16.900h9.800v2.300H7.100zM6.300 20.600h11.400v2.700H6.300z"/></g>`,
  blitz: '<path fill="#fcd93f" d="M15.300.6L4 13.800h6.300L8.100 23.400 20 9.600h-6.700z"/>',
  rapide: `<path fill="#81b64c" fill-rule="evenodd" d="M9 .7h6v2.600h-1.600v1.600a9.300 9.300 0 1 1-2.800 0V3.300H9zM12 7.700a6.400 6.400 0 1 0 0 12.800 6.400 6.400 0 0 0 0-12.800z"/>
    <path stroke="#81b64c" stroke-width="2.600" stroke-linecap="round" d="M12 14.100l2.900-3.300M19.300 5.300l1.500 1.500"/>`,
};
export const icone = (cadence, attributs = 'class="ic"') =>
  DESSINS[cadence] ? `<svg ${attributs} viewBox="0 0 24 24" aria-hidden="true">${DESSINS[cadence]}</svg>` : '';

/* ---- étiquettes : noms, couleurs et ordre du tableau de chess.com ---- */
const exclamation = x => `<path d="M${x - 2} 3.900h4l-.5 10.200h-3z"/><path d="M${x - 1.7} 15.900h3.400v3.400h-3.400z"/>`;
const question = x => `<path fill="none" stroke="#fff" stroke-width="3.300" d="M${x - 3.2} 8.500c0-2.100 1.300-3 3.200-3s3.200 1 3.200 2.700c0 2.700-3 2.700-3 5.900"/>
  <path d="M${x - 1.5} 15.900h3.400v3.400h-3.400z"/>`;

export const ETIQUETTES = {
  brillant: {nom: 'Brillant', dit: 'est un coup brillant', couleur: '#26c2a3', dessin: exclamation(8.7) + exclamation(15.3)},
  excellent: {nom: 'Excellent', dit: 'est un excellent coup', couleur: '#749bbf', dessin: exclamation(12)},
  delicat: {nom: 'Délicat', dit: 'est un coup délicat', couleur: '#7a66f4', dessin: exclamation(7.5) + question(15.2)},
  theorique: {nom: 'Théorique', dit: 'est un coup théorique', couleur: '#d5a47c',
    dessin: '<path d="M3.600 5.600l7.600 2v11.700l-7.600-2zM20.400 5.600l-7.600 2v11.700l7.600-2z"/>'},
  meilleur: {nom: 'Meilleur', dit: 'est le meilleur coup', couleur: '#81b64c',
    dessin: '<path d="M12 3.500l2.400 5.500 6 .6-4.500 4 1.300 5.900L12 16.400l-5.200 3.100 1.300-5.900-4.500-4 6-.6z"/>'},
  tres_bien: {nom: 'Très bien', dit: 'est un très bon coup', couleur: '#81b64c',
    dessin: `<path d="M4.800 11h3v7.400h-3zM9 11.300l3.500-6.200c.4-.7 2.300-.4 2.500 1.200.1 1-.2 2.200-.6 3.500h3.400c1.300 0 1.900 1 1.600 2.100l-1.400 4.900
      c-.3 1.200-1 1.700-2.200 1.700h-4.100c-1.200 0-2-.3-2.700-.9z"/>`},
  bon: {nom: 'Bon', dit: 'est un bon coup', couleur: '#95b776',
    dessin: '<path fill="none" stroke="#fff" stroke-width="3.500" d="M4.900 12l5.200 5.100L19.300 7.200"/>'},
  imprecision: {nom: 'Imprécision', dit: 'est une imprécision', couleur: '#f7c631', dessin: question(8.3) + exclamation(16.1)},
  erreur: {nom: 'Erreur', dit: 'est une erreur', couleur: '#ffa459', dessin: question(11.9)},
  manque: {nom: 'Manqué', dit: 'est un gain manqué', couleur: '#ff7769',
    dessin: '<path stroke="#fff" stroke-width="4.200" d="M6.700 6.700l10.600 10.600M17.300 6.700L6.700 17.300"/>'},
  gaffe: {nom: 'Gaffe', dit: 'est une gaffe', couleur: '#fa412d', dessin: question(7.7) + question(16.1)},
  force: {nom: 'Forcé', dit: 'est un coup forcé', couleur: '#96a88c', dessin: '<path d="M4.600 9.800h7.600V5.900l7.400 6.100-7.400 6.100v-3.900H4.600z"/>'},
  mat: {nom: 'Échec et mat', couleur: '#e02f3b',      // sur le roi, couché
    dessin: `<path transform="rotate(-90 12 12)" d="M10.800 2.800h2.400v1.900h1.900v2.200h-1.900v1.900h-2.400V6.900H8.900V4.700h1.900zM12 11.300c1.500-2.700 7.300-2.500 7.100 1.500-.1 2.100-1.800 3.200-2.600 4.300h-9
      c-.8-1.100-2.500-2.200-2.600-4.300-.2-4 5.600-4.200 7.100-1.500zM7.300 18.300h9.400v2.700H7.300z"/>`},
};
export const COMPTEES = Object.keys(ETIQUETTES).filter(e => !['force', 'mat'].includes(e));      // comme sur chess.com, un coup forcé n'entre pas dans les tableaux
export const FAUTES = ['imprecision', 'erreur', 'manque', 'gaffe'];
export const REUSSIS = ['brillant', 'excellent', 'delicat', 'theorique', 'meilleur', 'tres_bien', 'bon', 'force'];

export function badge(etiquette) {
  const e = ETIQUETTES[etiquette];
  if (!e) return '<span></span>';
  return `<span class="bg" style="background:${e.couleur}" title="${e.nom}"><svg viewBox="0 0 24 24" role="img" aria-label="${e.nom}" fill="#fff">${e.dessin}</svg></span>`;
}

/* ---- les échanges avec le coach ---- */
let transmettre;
export const brancher = comment => { transmettre = comment; };      // web/navigateur.js s'en charge

export async function api(adresse, demande) {
  const reponse = await transmettre(adresse, demande && JSON.stringify(demande)), donnees = JSON.parse(typographie(reponse.texte));
  if (!reponse.ok) throw Error(donnees.erreur || 'Le coach ne répond pas.');
  return donnees;
}

export const relire = async () => { S.etat = await api('/api/etat'); };

/* ---- les coups que tu essaies : ce qui est permis dans une position d'une partie analysée, et ce que Stockfish en pense ---- */
let reveille = false;      // un Stockfish est prêt pour tes essais

export const interroger = (demande, adresse = '/api/variante') => {
  reveille = reveille || demande.evaluer;
  return api(adresse, demande);
};
export const pause = ms => new Promise(suite => setTimeout(suite, ms));

// Redemande jusqu'à ce que la réponse suffise : Stockfish cherche pendant ce temps. Rend null si la page est passée à autre chose (« vivant » dit non).
export async function patienter(demande, vivant, suffit, adresse) {
  while (true) {
    const r = await interroger(demande, adresse);
    if (!vivant()) return null;
    if (r.panne) throw Error(r.panne);
    if (suffit(r)) return r;
    await pause(80);
    if (!vivant()) return null;
  }
}

// « Montre-moi la suite » : après ces coups, ceux que Stockfish prévoit (cinq au plus). Rend tous les coups (UCI) et leurs noms, ou null si la page est passée à autre chose.
export const RYTHME = 1000;      // en millisecondes, d'un coup au suivant
export async function prevoir(position, coups, combien, vivant) {
  const r = await patienter({...position, coups, evaluer: true}, vivant, r => r.fini || r.fin || r.m[r.m.length - 1].c);
  if (!r) return null;
  const tous = [...coups, ...r.suite.slice(0, combien)], {m} = await interroger({...position, coups: tous, evaluer: false});
  return vivant() ? {coups: tous, noms: m.map(x => x.s)} : null;
}
export function liberer() {      // tu n'essaies plus rien : il peut s'arrêter
  if (reveille) api('/api/variante', {}).catch(() => {});
  reveille = false;
}

/* ---- le cap ---- */
// Le premier palier pas encore passé, dans l'ordre bullet, blitz, rapide, parmi les cadences que tu joues en ce moment.
// Avec une date : le cap de ce jour-là.
export function cap(date = Infinity) {
  for (const palier of S.etat.paliers)
    for (const c of CADENCES)
      if (S.etat.disc[c]?.actif && !(palier[c] && palier[c] <= date)) return {cadence: c, niveau: palier.s};
  return {};
}

/* ---- morceaux de page communs ---- */
export const calme = matchMedia('(prefers-reduced-motion: reduce)');

// Sur un téléphone, ce que le coach répond à ton coup peut tomber sous l'écran : la page glisse juste assez pour le montrer, sans jamais cacher l'échiquier.
export function devoiler(texte) {
  const echiquier = $('#diagramme'), {top, bottom} = echiquier.getBoundingClientRect(), libre = getComputedStyle(echiquier).position === 'sticky' ? Infinity : top - $('nav').offsetHeight - 8;
  const glisse = Math.min(texte.getBoundingClientRect().bottom + 12 - innerHeight, libre);      // à côté du texte, l'échiquier reste en place quand la page glisse
  if (bottom <= innerHeight && glisse > 0) scrollBy({top: glisse, behavior: calme.matches ? 'auto' : 'smooth'});      // s'il n'est pas à l'écran, tu fais autre chose
}

export const analyseEnCours = () => S.tache.file.length > 0 && !S.discrete;      // des analyses que tu as demandées

export const barres = (lignes, unite = '', decimales = 0, maximum = Math.max(...lignes.map(l => l[1]), .001)) =>
  `<div class="bars">${lignes.map(([nom, valeur, forte]) => `
    <div class="br${forte ? ' hot' : ''}"><b>${nom}</b><span class="num">${nombre(valeur, decimales)}${valeur == null ? '' : unite}</span>
      <i style="width:${Math.max(1.5, 100 * (valeur || 0) / maximum)}%"></i></div>`).join('')}</div>`;

// Le temps que prennent une vingtaine d'analyses.
export const patience = () => `Compte quelques minutes. ${matchMedia('(pointer: coarse)').matches ? 'Garde le coach à l’écran, sinon ton appareil le met en pause.' : 'Garde cette fenêtre ouverte.'}`;

// Quand trop peu de parties sont analysées dans une cadence, ou qu'elles l'ont été avec d'anciennes règles : le bouton pour en analyser vingt d'un coup.
export function proposerAnalyses(cadence, d) {
  if (!d.a_analyser || d.n >= 10 && !d.a_refaire) return '';
  const deja = d.a_refaire ? `Les étiquettes sont maintenant plus proches de celles de l’aperçu de chess.com. ${d.a_refaire > 1 ? `${d.a_refaire} parties ont été notées` : 'Une partie a été notée'} avant ce changement.`
    : d.n ? `Stockfish n’a analysé ${d.n > 1 ? `que ${d.n} parties` : 'qu’une partie'} ici : les chiffres seront plus sûrs avec une vingtaine.`
    : `Stockfish n’a encore analysé aucune de tes ${parties(cadence)}.`;
  return `<div class="boite"><h2>${d.a_refaire ? 'Des étiquettes plus justes' : d.n ? 'Encore peu de parties analysées' : 'Rien d’analysé pour l’instant'}</h2>
    <p>${deja} ${patience()}</p>
    <div>${boutonAnalyses(cadence, d.a_analyser > 1 ? `mes ${d.a_analyser} dernières ${parties(cadence)}` : 'ma dernière partie')} ${combien()}</div></div>`;
}

// « 5 h 30 », « 35 minutes » : le temps que prendront ces parties, d'après celui des précédentes sur cet appareil.
export function temps(parties) {
  const minutes = parties * S.etat.duree / 60;
  if (minutes < 1.5) return 'une minute';
  if (minutes < 55) return `${Math.round(minutes < 10 ? minutes : minutes / 5) * (minutes < 10 ? 1 : 5)} minutes`;
  const quarts = Math.round(minutes / 15), h = Math.floor(quarts / 4);
  return h >= 10 ? `${Math.round(minutes / 60)} heures` : `${h} h${quarts % 4 ? ` ${15 * quarts % 60}` : ''}`;
}

// Une longue analyse n'est pas allée au bout : le coach a été fermé, ou une panne l'a arrêtée.
export const reprise = () => !S.etat.reste || analyseEnCours() ? '' : `<div class="boite"><h2>Une analyse s’est arrêtée en route</h2>
  <p>Il reste ${pluriel(S.etat.reste, 'partie')}, environ ${temps(S.etat.reste)}.</p><div><button type="button" class="b1" id="reprendre">Reprendre</button></div></div>`;

export const combien = () => '<button type="button" class="b2" data-vue="analyses">Choisir combien de parties</button>';

// Le bilan suit toutes tes parties analysées, ou seulement les dernières : le choix apparaît quand il y a une différence.
export const choixPortee = d => d.analysees <= d.fenetre ? '' : `<div class="seg" role="group" aria-label="Parties prises en compte">
  <button type="button" data-portee="toutes" aria-pressed="${d.toutes}">Toutes tes parties analysées</button><button type="button" data-portee="recentes" aria-pressed="${!d.toutes}">Les ${d.fenetre} dernières</button></div>`;

export const boutonAnalyses = (cadence, lesquelles) => analyseEnCours() ? '<button type="button" class="b1" disabled>Analyses en cours…</button>'
  : `<button type="button" class="b1" data-lot="${cadence}">Analyser ${lesquelles}</button>`;
