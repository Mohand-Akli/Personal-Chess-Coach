// « Mes erreurs » : tes fautes graves rangées par type, et chaque position à rejouer, jusqu'à ce que tu trouves le bon coup.
import {$, ETIQUETTES, S, api, choixPortee, icone, interroger, jour, pluriel, poser, proposerAnalyses} from './commun.js';
import {VERT, afficher, annoter, annuler, lire, nommer, permettre, rejouer} from './echiquier.js';
import {animer, saluer} from './animation.js';

const FAMILLES = {
  menace: ['Tu ne vois pas sa menace', 'Son dernier coup attaque une pièce, et tu joues autre chose.'],
  cadeau: ['Tu passes à côté d’un gain', 'Une pièce, une combinaison ou un mat était là pour toi.'],
  prise: ['Tu donnes une pièce', 'Tu la poses sur une case attaquée, ou tu retires ce qui la protégeait.'],
  tactique: ['Tu subis une tactique', 'Fourchette, attaque double ou suite forcée qui gagne du matériel.'],
  roi: ['Tu oublies ton roi', 'Un mat court, ou une attaque directe contre ton roi.'],
  position: ['Ta position se dégrade', 'Rien ne tombe tout de suite, mais tes chances chutent.'],
};
const REUSSIS = ['brillant', 'excellent', 'delicat', 'theorique', 'meilleur', 'tres_bien', 'bon'];

let famille = 'tout', rang = 0;
let liste = [];          // les exemples de ce type : d'abord ceux qu'il te reste à trouver
let montres = null;      // les coups joués sur le diagramme : de cette position à la suivante, on sait quoi animer
let demande = 0;         // change avec la position affichée : une réponse en retard ne compte plus

// Les positions où tu as déjà trouvé un bon coup. Le coach les garde avec tes parties.
const trouve = e => S.etat.trouves.includes(e.g + '-' + e.k);
function retenir(e) {
  if (trouve(e)) return;
  S.etat.trouves.push(e.g + '-' + e.k);
  api('/api/trouve', {id: e.g, k: e.k}).catch(() => {});      // au pire, cette position te sera proposée à nouveau
}

export const toutes = () => { famille = 'tout'; };

export function dessiner() {
  const c = S.cadence, d = S.etat.disc[c], t = S.etat.conseils[c] || {};
  const titre = `<div class="bx"><h1>${icone(c)}${t.errTitre || `Tes fautes graves en ${c}`}</h1>${(t.errTexte || []).map(p => `<p>${p}</p>`).join('')}${choixPortee(d)}</div>`;
  if (!d.n) return poser($('#vue'), `<div class="wrap">${titre}${
    proposerAnalyses(c, d) || '<p class="mut">Aucune partie à analyser ici.</p>'}</div>`);
  const maximum = Math.max(1, ...Object.values(d.familles));
  const triees = Object.entries(d.familles).sort((a, b) => (a[0] === 'position') - (b[0] === 'position') || b[1] - a[1]);
  poser($('#vue'), `<div class="wrap">${titre}${proposerAnalyses(c, d)}<div class="er">
    <div class="bx"><div class="fa">${triees.map(([k, n]) => `<button type="button" data-famille="${k}" aria-pressed="${famille === k}">
        <b>${FAMILLES[k][0]}</b><span class="num">${n}</span><i style="width:${100 * n / maximum}%"></i><span class="r">${t.familles?.[k]?.texte || FAMILLES[k][1]}</span></button>`).join('')}</div>
      <p class="sm mut">${pluriel(d.nfautes, 'faute grave', 'fautes graves')} sur ${d.n > 1 ? `tes ${d.n} ${d.toutes ? '' : 'dernières '}parties analysées` : 'une partie analysée'} : un coup qui te coûte au moins 20 points de chances de gagner.
        ${famille === 'tout' ? 'Choisis un type pour voir ses exemples.' : '<button type="button" class="b2 mini" data-famille="tout">Voir tous les types</button>'}</p></div>
    <div class="bx" id="exemple"></div></div></div>`);
  rang = 0;
  liste = d.exemples.filter(e => famille === 'tout' || e.fam === famille).sort((a, b) => trouve(a) - trouve(b));
  exemple();
}

// Un exemple, vu de quatre façons : la position à résoudre, le coup de la partie, la réponse adverse, le meilleur coup.
function exemple(vue = 'avant') {
  const noeud = $('#exemple');
  demande++;
  if (!liste.length) return poser(noeud, '<p class="boite vide">Aucune faute de ce type. Bravo.</p>');
  const voulu = Math.max(0, Math.min(liste.length - 1, rang)), e = liste[voulu];
  if (voulu !== rang || !noeud.contains($('#diagramme')) || $('#diagramme').dataset.rang !== String(rang)) montres = null;      // un autre exemple : rien à animer
  rang = voulu;
  const actif = noeud.contains(document.activeElement) ? document.activeElement.dataset : {};      // le clavier reste sur le même bouton
  const vues = {
    avant: ['À toi', [], {}, `Tu as les ${e.n ? 'Noirs' : 'Blancs'} et ${e.av} % de chances de gagner. Trouve le bon coup et joue-le sur l’échiquier.`],
    coup: ['Ton erreur', [e.c], {badge: e.l, fleches: e.b ? [[e.b, VERT]] : []}, `<b>${e.no}${e.n ? '...' : '.'}${e.s}</b> : ${ETIQUETTES[e.l].dit.replace(/^est \S+ /, '')}, de ${e.av} % à ${e.ap} %. ${e.x}`],
  };
  if (e.r) vues.reponse = ['Sa réponse', [e.c, e.r], {san: e.rs}, `<b>${e.rs}</b> : voilà ce que ton coup permettait. ${e.x}`];
  if (e.b) vues.meilleur = ['Meilleur coup', [e.b], {badge: 'meilleur', san: e.bs}, `<b>${e.bs}</b> était le meilleur coup. ${e.x}`];
  const [, coups, notes, texte] = vues[vue], reussis = liste.filter(trouve).length;
  poser(noeud, `<div class="pas"><button type="button" data-pas="-1"${rang ? '' : ' disabled'}>Précédent</button>
      <span class="sm mut">Exemple ${rang + 1} sur ${liste.length}${trouve(e) ? ', trouvé' : ''}${reussis ? `<br>${pluriel(reussis, 'bon coup trouvé', 'bons coups trouvés')}` : ''}</span>
      <button type="button" data-pas="1"${rang < liste.length - 1 ? '' : ' disabled'}>Suivant</button></div>
    <div id="diagramme" data-rang="${rang}"></div>
    <div class="seg">${Object.entries(vues).map(([k, [nom]]) => `<button type="button" data-voir="${k}" aria-pressed="${k === vue}">${nom}</button>`).join('')}</div>
    <div class="say" id="mot" aria-live="polite"><p>${texte}</p></div>
    <p class="sm mut">${e.t}. Partie du ${jour(e.fin)} contre un ${e.adv}. <button type="button" class="b2 mini" data-partie="${e.g}" data-au="${e.k}">Ouvrir la partie</button></p>`);
  montrer(e, coups, notes, `Exemple ${rang + 1}, ${vues[vue][0]}`);
  if (vue === 'avant') proposer(e);
  if (actif.voir) $(`[data-voir=${vue}]`, noeud).focus({preventScroll: true});
  if (actif.pas) ($(`.pas [data-pas="${actif.pas}"]:enabled`, noeud) || $('.pas [data-pas]:enabled', noeud))?.focus({preventScroll: true});
}

// Ce qu'on dessine autour des pièces après ces coups. badge : l'étiquette du dernier, san : son nom, qui dit s'il y a mat.
function signer(e, coups, {badge, san, fleches}) {
  const battu = e.n === (coups.length % 2 === 1) ? 'K' : 'k';      // le roi de celui qui doit jouer
  return {fleches, badge: badge && [coups[coups.length - 1].slice(2, 4), badge], mat: san?.endsWith('#') && nommer(rejouer(coups, lire(e.f)).indexOf(battu))};
}

// Dessine la position de l'exemple après ces coups.
function montrer(e, coups, notes, texte, glissee) {
  const noeud = $('#diagramme'), depart = lire(e.f), signes = signer(e, coups, notes);
  afficher(noeud, {p: rejouer(coups, depart), coup: coups[coups.length - 1] || e.o, retourne: e.n, texte, ...signes});
  animer(noeud, e.n, {depart, hier: montres, coups, glissee, ...signes});
  montres = coups;
}

/* ---- à toi de jouer : Python dit quels coups sont permis, Stockfish ce que vaut le tien ---- */
const dire = html => poser($('#mot'), html);

async function proposer(e) {
  const celle = demande, position = {id: e.g, k: e.k, coups: []};
  let r;
  try { r = await interroger({...position, evaluer: false}); } catch (erreur) { return celle === demande && $('#mot') && dire(`<p>${erreur.message}</p>`); }
  if (celle !== demande || S.vue !== 'erreurs') return;
  permettre($('#diagramme'), {retourne: e.n, permis: r.permis, choisir: () => interroger({...position, evaluer: true}).catch(() => {}),      // Stockfish prend de l'avance
    jouer: (uci, glissee) => essayer(e, uci, glissee)});
}

async function essayer(e, uci, glissee) {
  const celle = ++demande, connu = {[e.c]: {s: e.s, c: e.l, x: e.x}, [e.b]: {s: e.bs, c: 'meilleur'}}[uci];      // déjà jugés pendant l'analyse
  montrer(e, [uci], {badge: connu?.c, san: connu?.s}, 'Ton essai', glissee);
  if (connu) return conclure(e, uci, connu);
  dire('<p>Stockfish regarde ton coup…</p>');
  while (true) {
    let r, erreur;
    try { r = await interroger({id: e.g, k: e.k, coups: [uci], evaluer: true}); } catch (panne) { erreur = panne.message; }
    if (celle !== demande || S.vue !== 'erreurs') return;
    const coup = r?.m[0];
    if (erreur || r.panne) return dire(`<p>Ce n’est pas le meilleur coup. ${erreur || r.panne}</p>${REESSAYER}`);
    if (coup.c) {
      const noeud = $('#diagramme'), signes = signer(e, [uci], {badge: coup.c, san: coup.s});
      annoter(noeud, e.n, signes);
      saluer(noeud, e.n, signes);
      return conclure(e, uci, coup);
    }
    await new Promise(suite => setTimeout(suite, 80));
    if (celle !== demande) return;
  }
}

const REESSAYER = '<button type="button" class="b1" data-voir="avant">Réessayer</button>';

// L'explication d'un coup, sans les phrases qui donnent la réponse.
const sansReponse = (x, ...reponses) => (x.match(/.+?\.(?= |$)/g) || []).filter(phrase => !/^ ?Il fallait/.test(phrase) && !reponses.some(r => r && phrase.includes(r))).join('');

function conclure(e, uci, {s, c, x, bs}) {
  const juge = `${s} ${ETIQUETTES[c].dit}.`;
  if (!REUSSIS.includes(c)) return dire(`<p><b>${uci === e.c ? 'C’est encore ton coup de la partie.' : 'Pas encore.'}</b> ${juge} ${sansReponse(x, bs, e.bs)}</p>${REESSAYER}`);
  retenir(e);
  const reste = liste.some(autre => !trouve(autre));
  dire(`<p><b>Bravo !</b> ${juge}${uci === e.b || !e.bs ? '' : ` Le meilleur était ${e.bs}.`} Dans la partie, tu avais joué ${e.s}.</p>${
    rang < liste.length - 1 ? '<button type="button" class="b1" data-pas="1">Exemple suivant</button>' : reste ? '' : '<p>Tu as retrouvé un bon coup dans chacune de ces positions.</p>'}`);
}

export function clic(bouton, q) {
  if (q.famille) {
    famille = q.famille;
    dessiner();
  } else if (q.pas) {
    rang += +q.pas;
    exemple();
  } else if (q.voir) exemple(q.voir);
  else return false;
  return true;
}

export function echapper() {
  if (!annuler() && liste.length) exemple();
}

export function avancer(sens) {
  if (!S.etat.disc[S.cadence].n) return;
  rang += sens === 'plus' ? 1 : -1;
  exemple();
}
