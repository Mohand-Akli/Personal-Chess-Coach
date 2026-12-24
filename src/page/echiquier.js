// L'échiquier : une position est un tableau de 64 cases, a8 en premier. Une case vide est un point.
import {dessin} from './pieces.js';
import {badge} from './commun.js';

const COLONNES = 'abcdefgh';
export const DEPART = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR';
export const VERT = '#81b64c';      // la flèche du meilleur coup

export const lire = fen => fen.split(' ')[0].split('/').map(rangee => rangee.replace(/\d/g, n => '.'.repeat(+n))).join('').split('');
const indice = nom => (8 - +nom[1]) * 8 + COLONNES.indexOf(nom[0]);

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

/* Dessine l'échiquier dans un noeud. Options :
   p : position, retourne : les Noirs en bas, coup : cases à encadrer (UCI), badge : [case, étiquette],
   fleches : [[coup UCI, couleur, plus courte ?]], texte : description pour les lecteurs d'écran */
export function afficher(noeud, {p, retourne, coup, badge: pastille, fleches = [], texte = ''}) {
  let html = '';
  for (let y = 0; y < 8; y++) {
    for (let x = 0; x < 8; x++) {
      const colonne = retourne ? 7 - x : x, rangee = retourne ? y : 7 - y, nom = COLONNES[colonne] + (rangee + 1), piece = p[indice(nom)];
      const encadree = coup && (coup.slice(0, 2) === nom || coup.slice(2, 4) === nom);
      html += `<div class="${(colonne + rangee) % 2 ? 'l' : 'd'}${encadree ? ' on' : ''}">${x ? '' : `<u>${rangee + 1}</u>`}${y < 7 ? '' : `<b>${COLONNES[colonne]}</b>`}${
        piece === '.' ? '' : dessin(piece)}${pastille && pastille[0] === nom ? badge(pastille[1]) : ''}</div>`;
    }
  }
  if (fleches.length) html += `<svg class="ar" viewBox="0 0 8 8" aria-hidden="true">${fleches.map(f => fleche(retourne, ...f)).join('')}</svg>`;
  noeud.className = 'bd';
  noeud.setAttribute('role', 'img');
  noeud.setAttribute('aria-label', texte);
  noeud.innerHTML = html;
}

// Une flèche du départ à l'arrivée. Pour un cavalier, elle suit son saut en L.
function fleche(retourne, uci, couleur, courte) {
  const centre = nom => {
    const x = COLONNES.indexOf(nom[0]), y = +nom[1] - 1;
    return retourne ? [7.5 - x, y + .5] : [x + .5, 7.5 - y];
  };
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
