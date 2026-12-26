// L'échiquier : une position est un tableau de 64 cases, a8 en premier. Une case vide est un point.
import {dessin} from './pieces.js';
import {$, $$, badge} from './commun.js';

const COLONNES = 'abcdefgh';
export const DEPART = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR';
export const VERT = '#81b64c';      // la flèche du meilleur coup

export const lire = fen => fen.split(' ')[0].split('/').map(rangee => rangee.replace(/\d/g, n => '.'.repeat(+n))).join('').split('');
export const indice = nom => (8 - +nom[1]) * 8 + COLONNES.indexOf(nom[0]);
export const nommer = i => COLONNES[i % 8] + (8 - (i >> 3));      // l'inverse

// La position après un coup UCI : prise en passant, promotion et roque compris.
export function jouer(position, uci) {
  const p = position.slice(), de = indice(uci.slice(0, 2)), vers = indice(uci.slice(2, 4)), piece = p[de];
  if (/p/i.test(piece) && de % 8 !== vers % 8 && p[vers] === '.') p[vers + (piece === 'P' ? 8 : -8)] = '.';
  p[vers] = uci[4] ? (piece === 'P' ? uci[4].toUpperCase() : uci[4]) : piece;
  p[de] = '.';
  if (/k/i.test(piece) && Math.abs(de - vers) === 2) {
    const petit = vers > de, tour = petit ? vers + 1 : vers - 2;
    p[petit ? vers - 1 : vers + 1] = p[tour];
    p[tour] = '.';
  }
  return p;
}

export const rejouer = (coups, depart = lire(DEPART)) => coups.reduce((p, uci) => jouer(p, uci), depart);      // depuis le début de la partie, sauf mention contraire

/* Dessine l'échiquier dans un noeud. Options :
   p : position, retourne : les Noirs en bas, coup : cases à encadrer (UCI), badge : [case, étiquette], mat : la case du roi mat,
   fleches : [[coup UCI, couleur, plus courte ?]], texte : description pour les lecteurs d'écran */
export function afficher(noeud, {p, retourne, coup, texte = '', ...notes}) {
  let html = '';
  for (let y = 0; y < 8; y++) {
    for (let x = 0; x < 8; x++) {
      const colonne = retourne ? 7 - x : x, rangee = retourne ? y : 7 - y, nom = COLONNES[colonne] + (rangee + 1), piece = p[indice(nom)];
      const encadree = coup && (coup.slice(0, 2) === nom || coup.slice(2, 4) === nom);
      html += `<div class="${(colonne + rangee) % 2 ? 'l' : 'd'}${encadree ? ' on' : ''}">${x ? '' : `<u>${rangee + 1}</u>`}${y < 7 ? '' : `<b>${COLONNES[colonne]}</b>`}${
        piece === '.' ? '' : dessin(piece)}</div>`;
    }
  }
  if (jeu?.noeud === noeud) jeu = null;      // les coups permis étaient ceux de la position d'avant
  noeud.className = 'bd';
  noeud.setAttribute('role', 'img');
  noeud.setAttribute('aria-label', texte);
  noeud.innerHTML = html;
  annoter(noeud, retourne, notes);
}

// Change l'étiquette et les flèches sans toucher aux pièces : Stockfish peut répondre pendant que tu en tiens une.
export function annoter(noeud, retourne, {badge: pastille, mat, fleches = []}) {
  $$('.bg, .ar', noeud).forEach(n => n.remove());
  const poser = (nom, etiquette) => cellule(noeud, retourne, nom).insertAdjacentHTML('beforeend', badge(etiquette));
  if (pastille) poser(...pastille);
  if (mat) poser(mat, 'mat');
  if (fleches.length) noeud.insertAdjacentHTML('beforeend', `<svg class="ar" viewBox="0 0 8 8" aria-hidden="true">${fleches.map(f => fleche(retourne, ...f)).join('')}</svg>`);
}

// La colonne et la rangée où une case se dessine, depuis le coin en haut à gauche.
export const place = (retourne, nom) => {
  const x = COLONNES.indexOf(nom[0]), y = 8 - nom[1];
  return retourne ? [7 - x, 7 - y] : [x, y];
};
export const cellule = (noeud, retourne, nom) => {
  const [x, y] = place(retourne, nom);
  return noeud.children[8 * y + x];
};

// Une flèche du départ à l'arrivée. Pour un cavalier, elle suit son saut en L.
function fleche(retourne, uci, couleur, courte) {
  const centre = nom => place(retourne, nom).map(v => v + .5);
  const unite = (x, y) => { const n = Math.hypot(x, y) || 1; return [x / n, y / n]; };
  const [x1, y1] = centre(uci.slice(0, 2)), [x2, y2] = centre(uci.slice(2, 4)), dx = x2 - x1, dy = y2 - y1;
  const coude = Math.abs(dx * dy) === 2 ? (Math.abs(dx) > Math.abs(dy) ? [x2, y1] : [x1, y2]) : null;
  const [ax, ay] = coude ? unite(coude[0] - x1, coude[1] - y1) : unite(dx, dy);      // direction au départ
  const [bx, by] = coude ? unite(x2 - coude[0], y2 - coude[1]) : [ax, ay];           // direction à l'arrivée
  const recul = courte ? .4 : .08, pointe = [x2 - bx * recul, y2 - by * recul], base = [pointe[0] - bx * .42, pointe[1] - by * .42];
  return `<g opacity=".88" fill="${couleur}">
    <path fill="none" stroke="${couleur}" stroke-width=".17" d="M${x1 + ax * .3} ${y1 + ay * .3}${coude ? `L${coude[0]} ${coude[1]}` : ''}L${base[0]} ${base[1]}"/>
    <path d="M${pointe[0]} ${pointe[1]}L${base[0] - by * .25} ${base[1] + bx * .25}L${base[0] + by * .25} ${base[1] - bx * .25}Z"/></g>`;
}

/* ---- jouer sur l'échiquier : toucher une pièce puis une case, ou glisser la pièce ---- */
const PROMOTIONS = {q: 'Dame', r: 'Tour', b: 'Fou', n: 'Cavalier'};
let jeu = null;          // {noeud, retourne, permis : coups UCI, choisir : appelée quand tu choisis une pièce, jouer(coup, glissé ?)}
let choisie = '';        // la case de la pièce choisie
let tenue = null;        // la pièce sous le doigt ou la souris
let deja, glissee;       // à propos du dernier geste : la pièce était déjà choisie, la pièce a été glissée

const depuis = nom => nom ? jeu.permis.filter(uci => uci.startsWith(nom)) : [];
const laCase = nom => cellule(jeu.noeud, jeu.retourne, nom);

// Laisse jouer ces coups dans la position affichée, jusqu'au prochain appel d'afficher.
export function permettre(noeud, options) {
  jeu = {noeud, ...options};
  choisie = '';
  tenue = null;
  for (const uci of jeu.permis) laCase(uci.slice(0, 2)).classList.add('pr');
  noeud.setAttribute('role', 'group');
  Object.assign(noeud, {onpointerdown: prendre, onpointermove: glisser, onpointerup: lacher, onpointercancel: reposer, onclick: toucher});
}

// La case sous le doigt, ou '' en dehors de l'échiquier.
function sous(e) {
  const cadre = jeu.noeud.getBoundingClientRect();
  const x = Math.floor(8 * (e.clientX - cadre.left) / cadre.width), y = Math.floor(8 * (e.clientY - cadre.top) / cadre.height);
  if (x < 0 || x > 7 || y < 0 || y > 7) return '';
  return jeu.retourne ? COLONNES[7 - x] + (y + 1) : COLONNES[x] + (8 - y);
}

function choisir(nom) {
  $$('.ch, .va, .pe', jeu.noeud).forEach(n => n.classList.remove('ch', 'va', 'pe'));
  choisie = nom;
  if (!nom) return;
  laCase(nom).classList.add('ch');
  for (const uci of depuis(nom)) {
    const vers = laCase(uci.slice(2, 4));
    vers.classList.add($('.pc', vers) ? 'pe' : 'va');
  }
  jeu.choisir();
}

function prendre(e) {
  if (!jeu || e.button || !e.isPrimary) return;
  const nom = sous(e);
  deja = nom === choisie;
  glissee = false;
  if (!depuis(nom).length || $('.pm', jeu.noeud)) return;
  if (!deja) choisir(nom);
  tenue = {nom, piece: $('.pc', laCase(nom)), x: e.clientX, y: e.clientY};
  jeu.noeud.setPointerCapture(e.pointerId);
}

function glisser(e) {
  if (!jeu || !tenue || !glissee && Math.hypot(e.clientX - tenue.x, e.clientY - tenue.y) < 5) return;
  glissee = true;
  const cadre = laCase(tenue.nom).getBoundingClientRect(), survolee = sous(e), loupe = e.pointerType === 'mouse' ? '' : 'translateY(-55%) scale(1.8)';      // un doigt cache la pièce
  tenue.piece.classList.add('ten');
  tenue.piece.style.transform = `translate(${e.clientX - cadre.left - cadre.width / 2}px,${e.clientY - cadre.top - cadre.height / 2}px) ${loupe}`;
  $$('.vi', jeu.noeud).forEach(n => n.classList.remove('vi'));
  if (survolee) laCase(survolee).classList.add('vi');
}

// Remet la pièce tenue sur sa case. Elle reste choisie.
function reposer() {
  if (!jeu || !tenue) return;
  tenue.piece.classList.remove('ten');
  tenue.piece.style.transform = '';
  $$('.vi', jeu.noeud).forEach(n => n.classList.remove('vi'));
  tenue = null;
}

function lacher(e) {
  if (!jeu || !tenue) return;
  reposer();
  if (glissee) tenter(sous(e), true);
}

// Un vrai clic, pas le début d'un défilement ni la fin d'une glissade.
function toucher(e) {
  if (!jeu) return;
  const promotion = e.target.closest('.pm button'), nom = sous(e);
  if (promotion) jeu.jouer(promotion.value, $('.pm', jeu.noeud).dataset.glissee === 'true');
  else if (!glissee && !annuler() && !tenter(nom, false) && (deja || nom !== choisie)) choisir(nom !== choisie && depuis(nom).length ? nom : '');
}

// Joue la pièce choisie vers cette case, si c'est permis.
function tenter(nom, glissee) {
  const coups = depuis(choisie).filter(uci => uci.slice(2, 4) === nom);
  if (coups.length > 1) promouvoir(coups, glissee);
  else if (coups.length) jeu.jouer(coups[0], glissee);
  return coups.length > 0;
}

function promouvoir(coups, glissee) {
  const [x, y] = place(jeu.retourne, coups[0].slice(2, 4)), blancs = coups[0][3] === '8';
  jeu.noeud.insertAdjacentHTML('beforeend', `<div class="pm${y ? ' bas' : ''}" style="left:${12.5 * x}%" data-glissee="${glissee}">${coups.map(uci =>
    `<button type="button" value="${uci}" aria-label="${PROMOTIONS[uci[4]]}">${dessin(blancs ? uci[4].toUpperCase() : uci[4])}</button>`).join('')}</div>`);
}

// Referme le choix de la promotion. Rend faux s'il n'était pas ouvert.
export function annuler() {
  const choix = jeu && $('.pm', jeu.noeud);
  choix?.remove();
  return !!choix;
}
