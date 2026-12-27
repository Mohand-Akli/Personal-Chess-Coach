// « Finis tes parties » : celles que tu avais presque gagnées. Tu reprends au dernier moment où tout allait bien, et tu fais mat contre l'ordinateur.
import {$, $$, ETIQUETTES, S, api, badge, devoiler, jour, nombre, numero, pluriel, poser} from './commun.js';
import {duel} from './duel.js';

const MOITIE = 50;      // sous ces chances, ta victoire t'échappe
const NULLES = {
  pat: 'Pat : il n’a plus aucun coup, et il n’est pas en échec. La partie est nulle. Quand tu gagnes largement, laisse toujours une case à son roi.',
  repetition: 'La même position est revenue trois fois : la partie est nulle. Change de plan avant la troisième.',
  materiel: 'Il ne reste plus assez de pièces pour faire mat : la partie est nulle.',
  cinquante: 'Cinquante coups sans prise ni coup de pion : la partie est nulle.',
};
const RESULTATS = {D: 'tu as perdu', N: 'tu as fait nulle'};

let choisie = null, partie = null;      // la partie de la liste, et le duel en cours
let dernier = '';                       // ce que dit la page : on le retrouve en revenant sur cet onglet
let limite = 6, arretee = false;        // arretee : la partie est finie, ou l'ordinateur attend que tu décides de la suite

const liste = () => S.etat.finir[S.cadence] || [];

export function dessiner() {
  const toutes = liste(), faites = toutes.filter(x => x.faite).length;
  if (!toutes.length) {
    return poser($('#consigne'), `<p class="boite vide">Rien à finir ici : aucune partie ne t’a échappé alors que tu avais plus de ${S.etat.disc[S.cadence].gagnant} % de chances de gagner.</p>`);
  }
  if (!toutes.includes(choisie)) {
    choisie = toutes.find(x => choisie && x.g === choisie.g) || toutes.find(x => !x.faite) || toutes[0];
    if (partie && partie.g !== choisie.g) oublier();
  }
  poser($('#consigne'), `<p>Tu avais presque gagné ces parties, et elles t’ont échappé. Reprends-les au dernier moment où tout allait bien. L’ordinateur joue à peu près comme tes adversaires : à toi de faire mat.</p>
      ${faites ? `<p><b>${pluriel(faites, 'partie finie', 'parties finies')} sur ${toutes.length}.</b></p>` : ''}
      <div class="lg" id="a-finir">${toutes.slice(0, limite).map(ligne).join('')}</div>
      ${toutes.length > limite ? '<div><button type="button" class="b2" id="plus">Afficher plus de parties</button></div>' : ''}`);
  poser($('#exemple'), `<div id="diagramme"></div><div class="boite say" id="mot" aria-live="polite"></div>
    <p class="sm mut">Partie du ${jour(choisie.fin)} contre un ${choisie.adv}. <button type="button" class="b2 mini" data-partie="${choisie.g}" data-au="${choisie.k - 1}">Ouvrir la partie</button></p>`);
  if (!partie) return commencer();
  dire(dernier);
  partie.duel.montrer();
  if (!arretee) partie.duel.reprendre();
}

const ligne = x => `<button type="button" data-finir="${x.g}" aria-pressed="${x === choisie}"><b>${x.r === 'D' ? 'Défaite' : 'Nulle'} contre un ${x.adv}</b>
  <small>${x.faite ? `${badge('meilleur')} Finie` : `${x.av} % au ${x.no}e coup`}</small></button>`;

export function oublier() {
  partie?.duel.arreter();
  partie = null;
  arretee = false;
}

function dire(html, ...boutons) {
  dernier = html + (boutons.length ? `<div class="seg">${boutons.join('')}</div>` : '');
  if (!$('#mot')) return;
  poser($('#mot'), dernier);
  devoiler($('#mot'));
}
const bouton = (action, nom, classe = 'b2') => `<button type="button" class="${classe}" data-duel="${action}">${nom}</button>`;
const RECOMMENCER = bouton('recommencer', 'Recommencer');

async function commencer() {
  const x = choisie;
  oublier();
  dire('<p>Je prépare la position…</p>');
  let m;
  try { ({m} = await api('/api/partie/' + x.g)); } catch (e) { return dire(`<p>${e.message}</p>`, RECOMMENCER); }
  if (x !== choisie || partie || !$('#a-finir')) return;
  partie = {g: x.g, duel: duel({noirs: x.n, avant: m.slice(0, x.k).map(coup => coup.u), position: {id: x.g, k: x.k}, note, aToi, fini, panne: texte => dire(`<p>${texte}</p>`, RECOMMENCER)})};
  partie.duel.reprendre();
}

const nom = (r, n = r.m.length) => `${numero(choisie.k + n - 1)}${r.m[n - 1].s}`;

function aToi(r) {
  const n = r.m.length;
  if (!n) return dire(`<p>Tu as les ${choisie.n ? 'Noirs' : 'Blancs'} et <b>${choisie.av} % de chances de gagner</b>. Dans la partie, ${RESULTATS[choisie.r]}. Cette fois, finis-la.</p>`);
  const mien = n > 1 && r.m[n - 2].c ? `${nom(r, n - 1)} ${ETIQUETTES[r.m[n - 2].c].dit}. ` : '';
  dire(`<p>${mien}Il répond <b>${nom(r)}</b>. À toi.</p>`, RECOMMENCER);
}

// Ton coup a son étiquette. Si la victoire t'échappe, l'ordinateur attend : tu peux reprendre avant ta plus grosse faute.
function note(r) {
  const coup = r.m[r.m.length - 1];
  if (coup.v >= MOITIE || r.m.slice(0, -2).some(x => x.v < MOITIE)) return true;      // tu as déjà choisi de continuer
  arretee = true;
  dire(`<p><b>Elle t’échappe : il te reste ${nombre(coup.v)} % de chances.</b> ${nom(r)} ${ETIQUETTES[coup.c].dit}. ${coup.x || ''}</p>`,
    bouton(`reprendre-${pire(r)}`, 'Reprendre avant ma faute', 'b1'), bouton('continuer', 'Continuer'));
  return false;
}

// Combien de coups précédaient ta plus grosse faute de ce duel.
const pire = r => r.m.reduce((n, x, i) => i % 2 === 0 && x.p > (r.m[n]?.p ?? -1) ? i : n, 0);

function fini(r, mien) {
  arretee = true;
  if (r.fin === 'mat' && mien) {
    choisie = liste().find(x => x.g === choisie.g) || choisie;      // la page a pu relire tes parties entre-temps
    choisie.faite = true;
    api('/api/finie', {id: choisie.g}).catch(() => {});
    $$('#a-finir button').forEach(b => { if (b.dataset.finir === choisie.g) poser($('small', b), `${badge('meilleur')} Finie`); });
    const suivante = liste().find(x => !x.faite);
    return dire(`<p><b>Échec et mat, tu l’as finie !</b> ${pluriel(Math.ceil(r.m.length / 2), 'coup')} pour gagner. Dans la partie, ${RESULTATS[choisie.r]}.</p>`,
      ...suivante ? [bouton('suivante', 'Partie suivante', 'b1')] : [], RECOMMENCER);
  }
  dire(r.fin === 'mat' ? `<p><b>Échec et mat, contre toi.</b> ${nom(r)} finit la partie.</p>` : `<p><b>Partie nulle.</b> ${NULLES[r.fin]}</p>`,
    bouton(`reprendre-${r.fin === 'mat' ? pire(r) : r.m.length - (mien ? 1 : 2)}`, r.fin === 'mat' ? 'Reprendre avant ma faute' : 'Reprendre mon dernier coup', 'b1'), RECOMMENCER);
}

export function clic(b, q) {
  if (b.id === 'plus') {
    limite *= 3;
    dessiner();
  } else if (q.finir) choisir(liste().find(x => x.g === q.finir));
  else if (q.duel) {
    const [action, n] = q.duel.split('-');
    arretee = false;
    if (action === 'recommencer') commencer();
    if (action === 'suivante') choisir(liste().find(x => !x.faite));
    if (action === 'continuer') { dire('<p>Il réfléchit…</p>'); partie.duel.repondre(); }
    if (action === 'reprendre') partie.duel.reprendre(+n);
  } else return false;
  return true;
}

function choisir(x) {
  choisie = x;
  oublier();
  dessiner();
  if (innerWidth < 960) $('#diagramme').scrollIntoView({block: 'start'});
}
