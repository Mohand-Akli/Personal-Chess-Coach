// L'animation « Arcade » de chess.com, refaite d'après ce qu'on en voit : une traînée de lumière, un éclat sur les prises, une bulle pour les beaux coups.
// Chaque effet connaît dès le départ son délai et sa durée : un nouveau coup arrête tout net, et rien ne continue de tourner.
import {$, ETIQUETTES} from './commun.js';
import {cellule, indice, place, rejouer} from './echiquier.js';
import {dessin} from './pieces.js';

const TRAJET = 240, RETARD = 130, FIN = TRAJET + RETARD;      // en millisecondes : la pièce arrive, et la queue de sa traînée la rejoint
const calme = matchMedia('(prefers-reduced-motion: reduce)');
let effets = [];

// Ajoute un effet sur une case.
function ajouter(noeud, classe, [x, y], html = '') {
  noeud.insertAdjacentHTML('beforeend', `<i class="${classe}" style="left:${12.5 * x}%;top:${12.5 * y}%">${html}</i>`);
  return noeud.lastElementChild;
}

// Anime un élément par étapes : [milliseconde, style]. Sauf « garder », il disparaît ensuite.
function lancer(element, etapes, {delai = 0, garder} = {}) {
  const duree = etapes[etapes.length - 1][0];
  const effet = element.animate(etapes.map(([t, style]) => ({offset: t / duree, ...style})), {duration: duree, delay: delai, fill: 'backwards'});
  if (!garder) effet.onfinish = () => element.remove();
  effets.push(effet);
}

// La pièce, déjà dessinée sur sa case d'arrivée, y vient tout droit et à vitesse constante. Avec un arc (en cases), elle passe au-dessus d'une autre.
function glisser(noeud, retourne, de, vers, {lueur, arc = 0}) {
  const depart = place(retourne, de), [dx, dy] = place(retourne, vers).map((v, i) => v - depart[i]), piece = $('.pc', cellule(noeud, retourne, vers));
  const trajet = t => { const u = Math.max(0, Math.min(1, t / TRAJET)); return [dx * u, dy * u - 4 * arc * u * (1 - u)]; };
  const etapes = arc ? Array.from({length: 21}, (_, i) => i * FIN / 20) : [0, RETARD, TRAJET, FIN];
  lancer(piece, etapes.map(t => [t, {transform: `translate(${trajet(t).map((v, i) => 100 * (v - [dx, dy][i]) + '%')})`}]), {garder: true});
  lancer(piece, [[0, {zIndex: 6}], [FIN, {zIndex: 6}]], {garder: true});
  if (!lueur) return;
  const cap = Math.atan2(dy, dx);
  lancer(ajouter(noeud, 'trainee ' + lueur, depart), etapes.map(t => {
    const [x1, y1] = trajet(t - RETARD - .5), [x2, y2] = trajet(t + .5), ecart = Math.atan2(y2 - y1, x2 - x1) - cap;
    const angle = cap + Math.atan2(Math.sin(ecart), Math.cos(ecart));      // sans jamais faire un tour complet entre deux étapes
    return [t, {transform: `translate(${100 * x1}%,${100 * y1}%) rotate(${angle}rad) scaleX(${Math.hypot(x2 - x1, y2 - y1)})`, opacity: Math.min(1, (FIN - t) / RETARD)}];
  }));
}

// Une prise : la pièce s'éteint dans un disque de feu, qui remplit la case.
function eclater(noeud, ou, piece, delai) {
  const eclat = ajouter(noeud, 'eclat', ou, '<i></i>'), taille = n => ({transform: `scale(${n})`});
  lancer(eclat, [[0, {opacity: 1}], [330, {opacity: 1}], [600, {opacity: 0}]], {delai});
  lancer(eclat.firstChild, [[0, taille(0)], [150, taille(0)], [180, taille(1)], [225, taille(1)], [260, taille(1.5)], [600, taille(1.5)]], {delai});
  lancer(ajouter(noeud, 'prise', ou, dessin(piece)), [[0, {opacity: 1, ...taille(1)}], [150, {opacity: 1, ...taille(1)}], [230, {opacity: 0, ...taille(.5)}]], {delai});
}

// Un beau coup ou un mat : la case prend la couleur de son étiquette, une bulle le nomme, puis la pastille va se poser dans son coin.
function celebrer(noeud, retourne, nom, etiquette, sansBulle) {
  const [x, y] = place(retourne, nom), {nom: mot, couleur, dessin: symbole} = ETIQUETTES[etiquette], centre = {opacity: 0, transform: 'translate(-70%,70%) scale(2.2)'};
  const grand = ajouter(noeud, 'grand', [x, y], `<svg viewBox="0 0 24 24" fill="#fff">${symbole}</svg>`);
  grand.style.background = couleur;
  lancer(grand, [[0, {opacity: 0}], [30, {opacity: 0}], [200, {opacity: .92}], [1000, {opacity: .92}], [1200, {opacity: 0}]]);
  lancer($('.bg', cellule(noeud, retourne, nom)), [[0, centre], [1000, centre], [1250, {opacity: 1, transform: 'none'}]], {garder: true});
  if (sansBulle) return;
  const bulle = ajouter(noeud, 'bulle', [x + .4, y], etiquette === 'mat' ? mot : mot + ' !'), haut = {transform: `translateY(${y ? '-50%' : '0'})`};
  bulle.style.color = couleur;
  if (x > 5) Object.assign(bulle.style, {left: 'auto', right: '1%'});      // sans dépasser de l'échiquier
  lancer(bulle, [[0, {opacity: 0, transform: 'none'}], [30, {opacity: 0, transform: 'none'}], [200, {opacity: 1, ...haut}], [1000, {opacity: 1, ...haut}], [1150, {opacity: 0, ...haut}]]);
}

// Ce que l'échiquier vient d'annoncer : un coup brillant ou excellent, un mat. « deja » : ce qu'il montrait avant.
export function saluer(noeud, retourne, {badge, mat}, deja = {}) {
  if (calme.matches) return;
  if (['brillant', 'excellent'].includes(badge?.[1]) && badge[1] !== deja.badge?.[1]) {
    const [x, y] = place(retourne, badge[0]), [x2, y2] = place(retourne, mat || badge[0]);
    celebrer(noeud, retourne, ...badge, mat && y === y2 && Math.abs(x - x2) < 3);      // sa bulle recouvrirait celle du mat
  }
  if (mat && !deja.mat) celebrer(noeud, retourne, mat, 'mat');
}

// Passe d'une position à l'autre. hier, coups : tous les coups qui menaient à la première, et qui mènent à celle qu'on vient de dessiner (UCI), depuis « depart ».
// Un pas en avant, ou un coup à la place d'un autre : il se joue. Un pas en arrière : la pièce revient. Plus loin, rien ne bouge.
export function animer(noeud, retourne, {depart, hier, coups, glissee, ...notes}) {
  for (const effet of effets) effet.cancel();
  effets = [];
  if (!hier || calme.matches) return;
  let communs = 0;
  while (communs < coups.length && coups[communs] === hier[communs]) communs++;
  if (Math.abs(coups.length - hier.length) > 1 || communs < Math.min(coups.length, hier.length) - 1) return;
  const recule = communs === coups.length, uci = recule ? hier[communs] : coups[coups.length - 1];
  if (!uci) return;      // la même position, dessinée à nouveau

  const de = uci.slice(0, 2), vers = uci.slice(2, 4), p = rejouer(recule ? coups : coups.slice(0, -1), depart), piece = p[indice(de)], lueur = piece === piece.toUpperCase() ? 'clair' : 'sombre';
  const fleches = !glissee && $('.ar', noeud);
  if (fleches) lancer(fleches, [[0, {opacity: 0}], [FIN, {opacity: 0}], [FIN + 130, {opacity: 1}]], {garder: true});      // elles cacheraient la traînée
  const tour = /k/i.test(piece) && {eg: ['h', 'f'], ec: ['a', 'd']}[de[0] + vers[0]]?.map(colonne => colonne + de[1]);
  if (recule) {
    glisser(noeud, retourne, vers, de, {});
    if (tour) glisser(noeud, retourne, tour[1], tour[0], {});
    return;
  }
  if (!glissee) {
    for (const nom of [de, vers]) lancer(ajouter(noeud, 'cadre ' + lueur, place(retourne, nom)), [[0, {opacity: 1}], [110, {opacity: 0}]]);
    glisser(noeud, retourne, de, vers, {lueur});
  }
  if (tour) glisser(noeud, retourne, ...tour, {lueur, arc: place(retourne, de)[1] ? .5 : -.5});      // vers le milieu de l'échiquier
  const prise = p[indice(vers)] !== '.' ? vers : /p/i.test(piece) && de[0] !== vers[0] && vers[0] + de[1];      // ou le pion pris en passant
  if (prise) eclater(noeud, place(retourne, prise), p[indice(prise)], glissee ? -150 : 0);      // lâchée à la main, la pièce est déjà là
  saluer(noeud, retourne, notes);
}
