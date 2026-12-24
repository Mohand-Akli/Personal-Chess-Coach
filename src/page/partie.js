// Une partie analysée : l'échiquier, l'explication de chaque coup, le graphique et le tableau, comme sur chess.com.
import {$, $$, ETIQUETTES, FAUTES, RESULTATS, S, api, badge, icone, nombre, pendule, poser, propre, quand} from './commun.js';
import {DEPART, VERT, afficher, jouer, lire} from './echiquier.js';

const QUESTIONS = ['', 'Que vient d’attaquer son dernier coup ?', 'Est-ce que j’ai un échec ou une prise ?',
  'Qui peut prendre ma pièce, et que protégeait-elle ?', 'Quel échec ou quelle prise aura-t-il après mon coup ?'];
const FLECHE = '<svg class="fl" viewBox="0 0 24 12" aria-hidden="true"><path fill="#81b64c" d="M0 4.200h13V0l11 6-11 6V7.800H0z"/></svg>';
const PION = `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 4.200a3.700 3.700 0 0 1 2.300 6.600h1.400v1.700h-1.500c.2 2.600 1.300 4 2.800 5.200v2.100H7v-2.100
  c1.500-1.200 2.600-2.600 2.800-5.200H8.300v-1.700h1.400A3.700 3.700 0 0 1 12 4.200z"/></svg>`;

let demi = 0;            // nombre de demi-coups joués sur l'échiquier
let montre = 'coup';     // ce que montre l'échiquier : le coup joué, la réponse (« reponse ») ou le meilleur coup (« meilleur »)
let reduit = false;      // tableau replié, comme sur chess.com

const mien = k => (k % 2 === 0) === (S.partie.moi.c === 'w');
const numero = k => Math.floor(k / 2) + 1 + (k % 2 ? '...' : '.');
const position = n => S.partie.m.slice(0, n).reduce((p, x) => jouer(p, x.u), lire(DEPART));

export async function ouvrir(id, k) {
  S.partie = await api('/api/partie/' + id);
  demi = k != null ? k + 1 : S.partie.dec != null ? S.partie.dec + 1 : S.partie.m.length;
  montre = 'coup';
}

export function dessiner() {
  const g = S.partie, noirs = g.moi.c === 'b';
  const joueur = (q, classe, id) => `<div class="jo"><span>${propre(q.nom)} <small>(${q.elo})</small></span><span class="clk ${classe}" id="${id}"></span></div>`;
  const bouton = (p, signe, nom) => `<button type="button" data-aller="${p}"${nom ? ` aria-label="${nom}"` : ''}>${signe}</button>`;
  poser($('#vue'), `<div class="wrap"><div class="rv2">
    <div class="bx tit">
      <div><button type="button" class="b2 ret" id="retour"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2.600" stroke-linecap="round" stroke-linejoin="round" d="M15 5l-7 7 7 7"/></svg>Mes parties</button></div>
      <h1>${icone(g.disc)}${RESULTATS[g.r]} ${g.comment} en ${g.disc}</h1>
      <p class="mut">${quand(g.fin)}, avec les ${noirs ? 'Noirs' : 'Blancs'}, ${g.cadence}. Ouverture : ${propre(g.nom)}. ${
        g.compte ? '' : 'Cette partie n’est pas comptée dans tes statistiques. '}<a href="${propre(g.url)}" target="_blank" rel="noopener">Voir sur chess.com</a></p>
    </div>
    <div class="bx pla">
      <div class="jeu">${joueur(g.lui, 'adv', 'temps-lui')}<div class="eb${noirs ? ' n' : ''}" id="eval"><i></i><b class="h"></b><b class="k"></b></div>
        <div id="echiquier"></div>${joueur(g.moi, 'toi', 'temps-moi')}</div>
      <div class="ctl c5">${bouton('debut', '⏮', 'Début')}${bouton('moins', '◀', 'Coup précédent')}${bouton('plus', '▶', 'Coup suivant')}${
        bouton('fin', '⏭', 'Fin')}${bouton('faute', 'Ma faute suivante')}</div>
    </div>
    <div class="bx pan">
      <div class="boite" id="explication" aria-live="polite"></div>
      <div class="bx serre"><svg class="gr" id="graphique" role="img" aria-label="Les chances de gagner des Blancs au fil de la partie"></svg>
        <p class="sm mut">${noirs ? 'En blanc, les chances de ton adversaire : plus il y a de blanc, plus tu es en danger.'
          : 'En blanc, tes chances de gagner : plus il y a de blanc, mieux tu es.'} Clique sur la courbe pour y aller.</p></div>
      ${tableau()}
      <div class="cps" id="coups">${listeDesCoups()}</div>
    </div></div></div>`);
  graphique();
  montrerCoup();
  photos();
}

function listeDesCoups() {
  const duree = m => m.t == null ? '' : nombre(m.t, m.t < 10 ? 1 : 0) + ' s';
  const coup = (m, k) => m ? `<button type="button" data-coup="${k}">${['meilleur', 'tres_bien', 'bon'].includes(m.c) ? '' : badge(m.c)}${m.s}<small>${duree(m)}</small></button>` : '<span></span>';
  let html = '';
  for (let k = 0; k < S.partie.m.length; k += 2) html += `<span>${k / 2 + 1}.</span>${coup(S.partie.m[k], k)}${coup(S.partie.m[k + 1], k + 1)}`;
  return html;
}

/* ---- le tableau de la partie : Blancs à gauche, Noirs à droite ---- */
const RUBRIQUES = [['ouverture', 'Ouverture'], ['tactique', 'Exercices tactiques'], ['strategie', 'Stratégie'], ['finale', 'Finale']];
export const COLONNES = '<colgroup><col><col class="v"><col class="i"><col class="v"></colgroup>';

function tableau() {
  const g = S.partie, ordre = g.moi.c === 'w' ? ['moi', 'lui'] : ['lui', 'moi'], [blancs, noirs] = ordre.map(q => g[q]);
  const vainqueur = {V: 'moi', D: 'lui'}[g.r];
  const rang = (titre, [a, b], milieu = '', classe = '') =>
    `<tr${classe ? ` class="${classe}"` : ''}><th scope="row">${titre}</th><td>${a}</td><td>${milieu}</td><td>${b}</td></tr>`;
  const cases = (a, b) => [`<span class="ca w">${a}</span>`, `<span class="ca">${b}</span>`];
  const joueur = q => `<b title="${propre(g[q].nom)}">${propre(g[q].nom)}</b>
    <span class="ph${q === vainqueur ? ' g' : ''}" data-qui="${q}"${q === vainqueur ? ' title="Vainqueur"' : ''}>${PION}</span>`;
  const compte = (e, q, cote) => {
    const n = g[q].lab[e] || 0, style = `style="color:${ETIQUETTES[e].couleur}"`;
    return n ? `<button type="button" class="nb" data-etiquette="${e}" data-cote="${cote}" ${style} aria-label="${ETIQUETTES[e].nom}, ${cote ? 'Noirs' : 'Blancs'} : ${n}. Voir ces coups">${n}</button>`
      : `<span class="nb" ${style}>0</span>`;
  };
  const secondaires = ['tres_bien', 'bon', 'theorique', 'imprecision'];      // cachées quand le tableau est replié
  return `<div class="bx serre"><table class="tb${reduit ? ' red' : ''}" id="tableau">${COLONNES}
    <tbody>${rang('Joueurs', ordre.map(joueur), '', 'jj')}${rang('Précision', cases(nombre(blancs.prec, 1), nombre(noirs.prec, 1)), '', 'cc')}</tbody>
    <tbody>${Object.keys(ETIQUETTES).map(e => rang(ETIQUETTES[e].nom, ordre.map((q, i) => compte(e, q, i)), badge(e), secondaires.includes(e) ? 'sec' : '')).join('')}
      <tr class="chv"><td></td><td><button type="button" id="replier" aria-expanded="${!reduit}" aria-controls="tableau" aria-label="Réduire ou déplier la liste"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="3.500" d="M4 16.500l8-8 8 8"/></svg></button></td><td></td><td></td></tr></tbody>
    <tbody>${rang('Classement de la partie', cases(blancs.clas ?? '–', noirs.clas ?? '–'), '', 'cc')}</tbody>
    <tbody>${RUBRIQUES.map(([k, titre]) => rang(titre, ordre.map(q => g[q].rub[k] ? badge(g[q].rub[k]) : '<span class="mut" title="Aucun coup de ce type">–</span>'))).join('')}</tbody></table>
    <p class="sm mut">${g.off ? 'La précision est celle de chess.com.' : 'La précision est une estimation, réglée sur les chiffres de chess.com : quelques points d’écart en général.'}
      Le classement de la partie et les quatre dernières lignes sont ${g.off ? '' : 'aussi '}des estimations.</p></div>`;
}

// Les photos de profil publiques, quand chess.com les donne. Sinon, le pion reste.
async function photos() {
  const id = S.partie.id;
  let adresses;
  try { adresses = await api('/api/photos/' + id); } catch { return; }
  if (S.vue !== 'partie' || S.partie.id !== id) return;
  for (const q of ['moi', 'lui']) {
    if (!/^https:\/\/images\.chesscomfiles\.com\//.test(adresses[q] || '')) continue;
    const image = new Image();
    image.alt = '';
    image.referrerPolicy = 'no-referrer';
    image.onload = () => $(`[data-qui=${q}]`)?.replaceChildren(image);
    image.src = adresses[q];
  }
}

/* ---- le graphique : les Blancs en bas, quelle que soit ta couleur ---- */
const HAUTEUR = 120;

export function graphique() {
  const svg = $('#graphique'), g = S.partie, largeur = svg.clientWidth || 400, n = g.m.length, pas = largeur / n;
  const points = [50, ...g.m.map(m => g.moi.c === 'b' ? 100 - m.v : m.v)];
  const x = i => +(pas * i).toFixed(1), y = v => +(HAUTEUR - HAUTEUR * v / 100).toFixed(1);
  // Une courbe lisse qui ne dépasse jamais les points : pente nulle à chaque sommet et à chaque creux.
  const ecarts = points.slice(1).map((v, i) => v - points[i]);
  const pentes = points.map((_, i) => {
    if (i === 0) return ecarts[0];
    if (i === n) return ecarts[n - 1];
    const a = ecarts[i - 1], b = ecarts[i];
    return a * b <= 0 ? 0 : 2 * a * b / (a + b);
  });
  const courbe = ecarts.map((_, i) => `C${x(i + 1 / 3)} ${y(points[i] + pentes[i] / 3)} ${x(i + 2 / 3)} ${y(points[i + 1] - pentes[i + 1] / 3)} ${x(i + 1)} ${y(points[i + 1])}`);
  const dans = (v, max) => Math.max(5, Math.min(max - 5, v));
  const pastilles = g.m.map((m, i) => ![...FAUTES, 'brillant', 'excellent', 'delicat'].includes(m.c) ? ''
    : `<circle cx="${dans(x(i + 1), largeur)}" cy="${dans(y(points[i + 1]), HAUTEUR)}" r="4" fill="${ETIQUETTES[m.c].couleur}" stroke="#172332"><title>${numero(i)}${m.s} : ${ETIQUETTES[m.c].nom}</title></circle>`);
  svg.setAttribute('viewBox', `0 0 ${largeur} ${HAUTEUR}`);
  svg.innerHTML = `<path fill="#fff" d="M0 ${HAUTEUR}V${y(50)}${courbe.join('')}V${HAUTEUR}Z"/><path stroke="#7f8790" d="M0 ${HAUTEUR / 2}H${largeur}"/>
    <path id="curseur" stroke="#38dbff" stroke-width="2.5"/>${pastilles.join('')}`;
  svg.onclick = e => {
    const cadre = svg.getBoundingClientRect();
    aller(Math.max(1, Math.min(n, Math.round(n * (e.clientX - cadre.left) / cadre.width))));
  };
}

/* ---- un coup ---- */
function aller(n) {
  demi = n;
  montre = 'coup';
  montrerCoup();
}

export function montrerCoup() {
  const g = S.partie, noirs = g.moi.c === 'b', k = demi - 1, m = g.m[k], avant = m ? position(k) : lire(DEPART), apres = m ? jouer(avant, m.u) : avant;
  let vue = {p: avant};
  if (m && montre === 'meilleur' && m.b) vue = {p: jouer(avant, m.b), coup: m.b, badge: [m.b.slice(2, 4), 'meilleur']};
  else if (m && montre === 'reponse' && m.r) vue = {p: jouer(apres, m.r), coup: m.r};
  else if (m) vue = {p: apres, coup: m.u, badge: [m.u.slice(2, 4), m.c], fleches: [m.b ? [m.b, VERT] : [m.u, VERT, true]]};
  afficher($('#echiquier'), {...vue, retourne: noirs, texte: m ? `Position après ${numero(k)}${m.s}` : 'Position de départ'});

  barreDEvaluation(m, noirs);
  const reste = moi => {
    for (let i = k; i >= 0; i--) if (mien(i) === moi) return g.m[i].h;
    return g.base || null;
  };
  $('#temps-lui').textContent = pendule(reste(false));
  $('#temps-moi').textContent = pendule(reste(true));
  poser($('#explication'), m ? explication(m, k) : '<p>Position de départ. Avance avec les flèches du clavier.</p>');

  $('#curseur').setAttribute('d', `M${$('#graphique').viewBox.baseVal.width * demi / g.m.length} 0V${HAUTEUR}`);
  const liste = $('#coups');
  $$('button', liste).forEach(b => b.setAttribute('aria-current', +b.dataset.coup === k));
  const actuel = $('[aria-current=true]', liste);
  if (actuel) liste.scrollTop = Math.max(0, actuel.offsetTop - liste.clientHeight / 2);
  for (const p of ['debut', 'moins']) $(`[data-aller=${p}]`).disabled = demi === 0;
  for (const p of ['plus', 'fin']) $(`[data-aller=${p}]`).disabled = demi === g.m.length;
}

// La barre à gauche de l'échiquier : la part des Blancs, et l'évaluation du côté de celui qui mène.
function barreDEvaluation(m, noirs) {
  const barre = $('#eval'), chances = m ? m.v : 50, blancs = noirs ? 100 - chances : chances, texte = (m ? m.e : '0,0').replace(/^[+-]/, ''), enHaut = (blancs >= 50) === noirs;
  $('i', barre).style.height = blancs + '%';
  $('.h', barre).textContent = enHaut ? texte : '';
  $('.k', barre).textContent = enHaut ? '' : texte;
  $('.h', barre).style.color = noirs ? '#262421' : '#fff';
  $('.k', barre).style.color = noirs ? '#fff' : '#262421';
}

function explication(m, k) {
  const g = S.partie, moi = mien(k), faute = FAUTES.includes(m.c), decisif = k === g.dec;
  const choix = (vue, texte) => `<button type="button" data-montre="${vue}" aria-pressed="${montre === vue}">${texte}</button>`;
  let html = `<div class="coup">${badge(m.c)}<span>${numero(k)}${m.s} ${ETIQUETTES[m.c].dit}</span><span class="ev">${m.e === '#' ? 'Mat' : m.e}</span></div>`;
  html += decisif ? `<p><b>${g.tete || (g.r === 'N' ? 'Le tournant de la partie.' : 'Le moment décisif.')}</b> ${g.resume}</p><p class="mut">${g.lecon}</p>` : `<p>${m.x}</p>`;
  if (moi && faute && m.q && !decisif) html += `<p class="mut">La question à te poser : ${QUESTIONS[m.q]}</p>`;
  if (!m.b) html += `<p class="mc">${FLECHE}${m.n ? 'Il n’y avait pas d’autre coup.' : moi ? 'Tu as joué le meilleur coup de l’ordinateur.' : 'C’était le meilleur coup de l’ordinateur.'}</p>`;
  if (m.b || faute && m.r) {
    html += `<div class="seg">${choix('coup', moi ? 'Ton coup' : 'Son coup')}${faute && m.r ? choix('reponse', `${moi ? 'Sa réponse' : 'Ta réponse'} : ${m.rs}`) : ''}${
      m.b ? choix('meilleur', `${FLECHE}Meilleur coup : ${m.bs}`) : ''}</div>`;
  }
  return html;
}

/* ---- déplacements ---- */
export function avancer(ou) {
  const n = S.partie.m.length;
  if (ou !== 'faute') return aller(ou === 'debut' ? 0 : ou === 'fin' ? n : Math.max(0, Math.min(n, demi + (ou === 'plus' ? 1 : -1))));
  const fautes = S.partie.m.map((_, i) => i).filter(i => mien(i) && ['erreur', 'gaffe', 'manque'].includes(S.partie.m[i].c));
  if (fautes.length) aller((fautes.find(i => i + 1 > demi) ?? fautes[0]) + 1);
  else poser($('#explication'), '<p>Aucune erreur ni gaffe de ta part dans cette partie.</p>');
}

// Après un clic dans le tableau ou la liste des coups : revenir à l'échiquier et à l'explication s'ils ne sont plus à l'écran.
function revenir() {
  const noeud = $(innerWidth < 960 ? '.pla' : '#explication'), haut = noeud.getBoundingClientRect().top;
  if (haut < 50 || haut > innerHeight - 160) noeud.scrollIntoView({block: 'start', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth'});
}

export function clic(bouton, q) {
  if (bouton.id === 'replier') {
    reduit = !reduit;
    $('#tableau').classList.toggle('red', reduit);
    bouton.setAttribute('aria-expanded', !reduit);
  } else if (q.etiquette) {
    const coups = S.partie.m.map((_, i) => i).filter(i => i % 2 === +q.cote && S.partie.m[i].c === q.etiquette);
    aller((coups.find(i => i + 1 > demi) ?? coups[0]) + 1);
    revenir();
  } else if (q.coup !== undefined) {
    aller(+q.coup + 1);
    revenir();
  } else if (q.montre) {
    montre = q.montre;
    montrerCoup();
  } else if (q.aller) avancer(q.aller);
  else return false;
  return true;
}
