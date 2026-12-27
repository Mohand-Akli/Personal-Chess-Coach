// Une partie analysée : l'échiquier, l'explication de chaque coup, le graphique et le tableau, comme sur chess.com.
import {$, $$, COMPTEES, ETIQUETTES, FAUTES, RESULTATS, RYTHME, S, api, badge, calme, icone, interroger, liberer, nombre, numero, pause, pendule, poser, prevoir, propre, quand} from './commun.js';
import {VERT, afficher, annoter, annuler, nommer, permettre, rejouer} from './echiquier.js';
import {animer, saluer} from './animation.js';

const QUESTIONS = ['', 'Que vient d’attaquer son dernier coup ?', 'Est-ce que j’ai un échec ou une prise ?',
  'Qui peut prendre ma pièce, et que protégeait-elle ?', 'Quel échec ou quelle prise aura-t-il après mon coup ?'];
const FLECHE = '<svg class="fl" viewBox="0 0 24 12" aria-hidden="true"><path fill="#81b64c" d="M0 4.200h13V0l11 6-11 6V7.800H0z"/></svg>';
const PION = `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 4.200a3.700 3.700 0 0 1 2.300 6.600h1.400v1.700h-1.500c.2 2.600 1.300 4 2.800 5.200v2.100H7v-2.100
  c1.500-1.200 2.600-2.600 2.800-5.200H8.300v-1.700h1.400A3.700 3.700 0 0 1 12 4.200z"/></svg>`;

let demi = 0;            // nombre de demi-coups joués sur l'échiquier
let montre = 'coup';     // ce que montre l'échiquier : le coup joué, la réponse (« reponse ») ou le meilleur coup (« meilleur »)
let essai = null;        // les coups que tu essaies : {k : le nombre de coups de la partie avant eux, coups (UCI), noms (en français), n : combien sont sur l'échiquier}
let affichee = null;     // tous les coups qui mènent à la position dessinée : d'elle à la suivante, on sait quoi animer
let deroulee = 0;        // change dès que tu fais autre chose : la suite que tu regardes cesse de se jouer
let reduit = false;      // tableau replié, comme sur chess.com

const mien = k => (k % 2 === 0) === (S.partie.moi.c === 'w');

export async function ouvrir(id, k) {
  S.partie = await api('/api/partie/' + id);
  demi = k != null ? k + 1 : S.partie.dec != null ? S.partie.dec + 1 : S.partie.m.length;
  montre = 'coup';
  essai = affichee = null;
  demande++;
  reponses.clear();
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
      ${apercu()}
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

// Le résumé que chess.com montre à la fin d'une partie : les trois premières étiquettes de cette liste que tu as eues, tes plus beaux coups d'abord.
const RESUME = ['brillant', 'excellent', 'meilleur', 'tres_bien', 'gaffe', 'manque', 'erreur', 'imprecision', 'bon', 'theorique'];

function apercu() {
  const {lab, prec, c} = S.partie.moi;
  return `<div class="ap" role="group" aria-label="Résumé de ta partie"><div><span class="ca w">${nombre(prec, 1)}</span>Précision</div>${RESUME.filter(e => lab[e]).slice(0, 3).map(e =>
    `<button type="button" data-etiquette="${e}" data-cote="${c === 'w' ? 0 : 1}">${badge(e)}<b style="color:${ETIQUETTES[e].couleur}">${lab[e]}</b>${ETIQUETTES[e].nom}</button>`).join('')}</div>`;
}

function listeDesCoups() {
  const duree = m => m.t == null ? '' : nombre(m.t, m.t < 10 ? 1 : 0) + ' s';
  const coup = (m, k) => m ? `<button type="button" data-coup="${k}">${['meilleur', 'tres_bien', 'bon', 'force'].includes(m.c) ? '' : badge(m.c)}${m.s}<small>${duree(m)}</small></button>` : '<span></span>';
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
    <tbody>${COMPTEES.map(e => rang(ETIQUETTES[e].nom, ordre.map((q, i) => compte(e, q, i)), badge(e), secondaires.includes(e) ? 'sec' : '')).join('')}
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
    <path id="curseur" stroke="#38dbff" stroke-width="2.5" d="M${x(demi)} 0V${HAUTEUR}"/>${pastilles.join('')}`;
  svg.onclick = e => {
    const cadre = svg.getBoundingClientRect();
    aller(Math.max(1, Math.min(n, Math.round(n * (e.clientX - cadre.left) / cadre.width))));
  };
}

/* ---- un coup ---- */
function aller(n, glissee) {
  deroulee++;
  demi = n;
  montre = 'coup';
  essai = null;
  montrerCoup(glissee);
}

// La position affichée : les k premiers coups de la partie, puis ces coups-là.
function ici() {
  const m = S.partie.m[demi - 1];
  if (essai) return {k: essai.k, coups: essai.coups.slice(0, essai.n)};
  if (m?.b && montre === 'meilleur') return {k: demi - 1, coups: [m.b]};
  if (m?.r && montre === 'reponse') return {k: demi, coups: [m.r]};
  return {k: demi, coups: []};
}

const depuisLeDebut = ({k, coups}) => [...S.partie.m.slice(0, k).map(m => m.u), ...coups];

// « glissee » : tu viens de poser la pièce toi-même.
export function montrerCoup(glissee) {
  const g = S.partie, k = demi - 1, m = g.m[k], noirs = g.moi.c === 'b', hier = affichee, coups = affichee = depuisLeDebut(ici()), signes = notes();
  afficher($('#echiquier'), {p: rejouer(coups), coup: coups[coups.length - 1], retourne: noirs,
    texte: essai ? 'Une position que tu essaies' : m ? `Position après ${numero(k)}${m.s}` : 'Position de départ', ...signes});
  animer($('#echiquier'), noirs, {hier, coups, glissee, ...signes});

  const reste = moi => {
    for (let i = essai ? essai.k - 1 : k; i >= 0; i--) if (mien(i) === moi) return g.m[i].h;
    return g.base || null;
  };
  $('#temps-lui').textContent = pendule(reste(false));
  $('#temps-moi').textContent = pendule(reste(true));
  if (!essai) {
    barreDEvaluation(m, noirs);
    poser($('#explication'), m ? explication(m, k) : '<p>Position de départ. Avance avec les flèches du clavier.</p>');
  }
  demander();

  $('#curseur').setAttribute('d', `M${$('#graphique').viewBox.baseVal.width * demi / g.m.length} 0V${HAUTEUR}`);
  const liste = $('#coups');
  $$('button', liste).forEach(b => b.setAttribute('aria-current', +b.dataset.coup === k));
  const actuel = $('[aria-current=true]', liste);
  if (actuel) liste.scrollTop = Math.max(0, actuel.offsetTop - liste.clientHeight / 2);
  for (const p of ['debut', 'moins']) $(`[data-aller=${p}]`).disabled = essai ? !essai.k && !essai.n : demi === 0;
  for (const p of ['plus', 'fin']) $(`[data-aller=${p}]`).disabled = essai ? essai.n === essai.coups.length : demi === g.m.length;
}

// L'étiquette et les flèches de la position affichée, et la case du roi s'il est mat.
function notes() {
  const m = S.partie.m[demi - 1], r = essai && reponses.get(cle(ici())), x = essai ? essai.n ? r?.m[essai.n - 1] : S.partie.m[essai.k - 1] : m;
  const badge = x?.c && [x.u.slice(2, 4), x.c], mat = nom => nom?.endsWith('#') && roi();
  if (essai) return {badge, mat: mat(x?.s), fleches: r?.mieux ? [[r.mieux.u, VERT]] : []};
  if (m?.b && montre === 'meilleur') return {badge: [m.b.slice(2, 4), 'meilleur'], mat: mat(m.bs)};
  if (m?.r && montre === 'reponse') return {mat: mat(m.rs)};
  return m ? {badge, mat: mat(m.s), fleches: [m.b ? [m.b, VERT] : [m.u, VERT, true]]} : {};
}

// La case du roi de celui qui doit jouer.
function roi() {
  const coups = depuisLeDebut(ici());
  return nommer(rejouer(coups).indexOf(coups.length % 2 ? 'k' : 'K'));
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

// Le coup, son étiquette et son évaluation. Pendant un essai, les deux dernières peuvent se faire attendre.
const titre = (m, k) => `${badge(m.c)}<span>${numero(k)}${m.s} ${m.c ? ETIQUETTES[m.c].dit : ''}</span><span class="ev">${m.e === '#' ? 'Mat' : m.e || '…'}</span>`;

function explication(m, k) {
  const g = S.partie, moi = mien(k), faute = FAUTES.includes(m.c), decisif = k === g.dec;
  const choix = (vue, texte) => `<button type="button" data-montre="${vue}" aria-pressed="${montre === vue}">${texte}</button>`;
  let html = `<div class="coup">${titre(m, k)}</div>`;
  html += decisif ? `<p><b>${g.tete || (g.r === 'N' ? 'Le tournant de la partie.' : 'Le moment décisif.')}</b> ${g.resume}</p><p class="mut">${g.lecon}</p>` : `<p>${m.x}</p>`;
  if (moi && faute && m.q && !decisif) html += `<p class="mut">La question à te poser : ${QUESTIONS[m.q]}</p>`;
  if (!m.b && m.c !== 'force') html += `<p class="mc">${FLECHE}${moi ? 'Tu as joué le meilleur coup de l’ordinateur.' : 'C’était le meilleur coup de l’ordinateur.'}</p>`;
  if (m.b || faute && m.r) {
    const mat = montre === 'meilleur' ? m.bs : faute && m.r ? m.rs : '#';      // rien à dérouler après un mat, ni quand aucune réponse ne punit ce coup
    html += `<div class="seg">${choix('coup', moi ? 'Ton coup' : 'Son coup')}${faute && m.r ? choix('reponse', `${moi ? 'Sa réponse' : 'Ta réponse'} : ${m.rs}`) : ''}${
      m.b ? choix('meilleur', `${FLECHE}Meilleur coup : ${m.bs}`) : ''}${mat.endsWith('#') ? '' : '<button type="button" id="suite">Montre-moi la suite</button>'}</div>`;
  }
  if (montre !== 'coup') html += '<p class="sm mut">Tu peux jouer la suite sur l’échiquier.</p>';
  return html;
}

/* ---- les coups que tu essaies : Python dit lesquels sont permis, Stockfish ce qu'ils valent ---- */
const reponses = new Map();      // ce que le coach a dit de chaque position de cette partie
let demande = 0;                 // change avec la position affichée : une réponse en retard ne compte plus
let jouable, notees;             // dans cette position : les coups permis sont en place, et les notes affichées

const cle = ({k, coups}) => `${k} ${coups}`;
const questionner = evaluer => interroger({id: S.partie.id, ...ici(), evaluer});

// Demande au coach ce qu'il sait de la position affichée, jusqu'à ce que Stockfish ait fini de l'évaluer.
async function demander() {
  const celle = ++demande, lieu = cle(ici()), evaluer = !!essai;
  let r = reponses.get(lieu);
  jouable = false;
  notees = notes();
  if (r) recevoir(r);
  while (!r || evaluer && !r.fini) {
    try {
      r = await questionner(evaluer);
    } catch (e) {
      if (celle === demande && essai) poser($('#explication'), `<p>${e.message}</p>`);
      return;
    }
    if (celle !== demande) return;
    reponses.set(lieu, r);
    recevoir(r);
    if (evaluer) await new Promise(suite => setTimeout(suite, r.m[r.m.length - 1]?.c ? 400 : 80));
    if (celle !== demande) return;
  }
}

function recevoir(r) {
  const noeud = $('#echiquier'), retourne = S.partie.moi.c === 'b', choisir = () => { if (!essai) questionner(true).catch(() => {}); };      // Stockfish prend de l'avance
  if (!jouable) permettre(noeud, {retourne, permis: r.permis, choisir, jouer: essayer});
  jouable = true;
  if (!essai) return;
  montrerEssai(r);
  const deja = notees;
  notees = notes();
  if (JSON.stringify(notees) === JSON.stringify(deja)) return;
  annoter(noeud, retourne, notees);
  saluer(noeud, retourne, notees, deja);
}

// Le panneau d'un essai. Ses boutons ne bougent pas, ni quand la ligne s'allonge, ni quand Stockfish précise sa réponse : on peut cliquer vite.
function montrerEssai(r) {
  const {k, n, coups, noms} = essai, m = n ? r.m[n - 1] : S.partie.m[k - 1];
  r.m.forEach((x, i) => { noms[i] = x.s; });
  if (!$('#mieux')) poser($('#explication'), `<div class="coup essai"></div>
    <div class="seg"><button type="button" id="mieux"></button><button type="button" id="abandonner">Revenir à la partie</button></div><div class="mv"></div><p class="mot"></p>`);
  const changer = (selecteur, html) => {
    const noeud = $('#explication ' + selecteur);
    if (noeud.source !== html) poser(noeud, noeud.source = html);
  };
  changer('.coup', m ? titre(m, k + n - 1) : '<span>Position de départ</span>');
  changer('.mv', coups.map((_, i) => {
    const coup = `<button type="button" data-essai="${i + 1}" aria-current="${i + 1 === n}">${noms[i] || '…'}</button>`;
    return i && (k + i) % 2 ? coup : `<div><span>${numero(k + i)}</span>${coup}</div>`;
  }).join(''));
  changer('#mieux', `${FLECHE}Meilleur coup : ${r.mieux ? r.mieux.s : '…'}`);
  changer('.mot', r.fin === 'pat' ? 'Pat : plus aucun coup possible, la partie est nulle.' : r.panne || n && m.x || '');
  $('#mieux').hidden = !!(r.fin || r.panne);
  if (!m || m.e) barreDEvaluation(m, S.partie.moi.c === 'b');
}

// Joue un coup dans la position affichée. Tant que tes coups sont ceux de la partie, tu restes dans la partie.
function essayer(uci, glissee) {
  const lieu = ici(), coups = [...lieu.coups, uci];
  let suivis = 0;
  while (suivis < coups.length && S.partie.m[lieu.k + suivis]?.u === coups[suivis]) suivis++;
  const k = lieu.k + suivis, siens = coups.slice(suivis);
  if (!siens.length) return aller(k, glissee);
  if (essai?.k === k && siens.every((c, i) => c === essai.coups[i])) essai.n = siens.length;      // tu refais un coup défait : la suite est encore là
  else essai = {k, coups: siens, noms: [], n: siens.length};
  deroulee++;
  montrerCoup(glissee);
}

// « Montre-moi la suite » : la punition de ce coup, ou le meilleur coup si c'est lui que tu regardes, puis ce que Stockfish prévoit. Ensuite, c'est un essai comme un autre.
async function derouler() {
  const m = S.partie.m[demi - 1], celle = ++deroulee, vivant = () => celle === deroulee && S.vue === 'partie';
  const {k, coups} = montre === 'meilleur' ? {k: demi - 1, coups: [m.b]} : {k: demi, coups: [m.r]};
  essai = {k, coups, noms: [], n: 1};
  montrerCoup();
  const [suite] = await Promise.all([prevoir({id: S.partie.id, k}, coups, 4, vivant).catch(() => null), pause(RYTHME)]);      // une panne se dit déjà dans l'essai
  if (!suite || !vivant()) return;
  Object.assign(essai, suite);
  while (essai.n < essai.coups.length) {
    essai.n++;
    montrerCoup();
    await pause(RYTHME);
    if (!vivant()) return;
  }
}

export function echapper() {
  if (!annuler() && (essai || montre !== 'coup')) aller(demi);
}

// Tu quittes la partie : le Stockfish des essais peut s'arrêter.
export function fermer() {
  demande++;
  deroulee++;
  essai = null;
  liberer();
}

/* ---- déplacements ---- */
export function avancer(ou) {
  const n = S.partie.m.length;
  deroulee++;
  if (essai && ou !== 'faute') {      // dans l'essai d'abord, puis dans la partie
    const {k, coups} = essai, vers = {debut: 0, moins: essai.n - 1, plus: essai.n + 1, fin: coups.length}[ou];
    if (!essai.n && vers <= 0) return aller(ou === 'debut' ? 0 : Math.max(0, k - 1));
    essai.n = Math.min(vers, coups.length);
    return montrerCoup();
  }
  if (ou !== 'faute') return aller(ou === 'debut' ? 0 : ou === 'fin' ? n : Math.max(0, Math.min(n, demi + (ou === 'plus' ? 1 : -1))));
  const fautes = S.partie.m.map((_, i) => i).filter(i => mien(i) && ['erreur', 'gaffe', 'manque'].includes(S.partie.m[i].c));
  if (fautes.length) aller((fautes.find(i => i + 1 > demi) ?? fautes[0]) + 1);
  else poser($('#explication'), '<p>Aucune erreur ni gaffe de ta part dans cette partie.</p>');
}

// Après un clic dans le tableau ou la liste des coups : revenir à l'échiquier et à l'explication s'ils ne sont plus à l'écran.
function revenir() {
  const noeud = $(innerWidth < 960 ? '.pla' : '#explication'), haut = noeud.getBoundingClientRect().top;
  if (haut < 50 || haut > innerHeight - 160) noeud.scrollIntoView({block: 'start', behavior: calme.matches ? 'auto' : 'smooth'});
}

export function clic(bouton, q) {
  if (bouton.id === 'suite') return derouler();
  deroulee++;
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
  } else if (q.essai) {
    essai.n = +q.essai;
    montrerCoup();
  } else if (bouton.id === 'mieux') {
    const {mieux} = reponses.get(cle(ici())) || {};
    if (mieux) essayer(mieux.u);
  } else if (bouton.id === 'abandonner') {
    aller(demi);
  } else if (q.aller) avancer(q.aller);
  else return false;
  return true;
}
