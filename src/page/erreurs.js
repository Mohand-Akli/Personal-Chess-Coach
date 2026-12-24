// « Mes erreurs » : tes fautes graves rangées par type, et chaque exemple à rejouer.
import {$, ETIQUETTES, S, icone, jour, pluriel, poser, proposerAnalyses} from './commun.js';
import {VERT, afficher, jouer, lire} from './echiquier.js';

const FAMILLES = {
  menace: ['Tu ne vois pas sa menace', 'Son dernier coup attaque une pièce, et tu joues autre chose.'],
  cadeau: ['Tu passes à côté d’un gain', 'Une pièce, une combinaison ou un mat était là pour toi.'],
  prise: ['Tu donnes une pièce', 'Tu la poses sur une case attaquée, ou tu retires ce qui la protégeait.'],
  tactique: ['Tu subis une tactique', 'Fourchette, attaque double ou suite forcée qui gagne du matériel.'],
  roi: ['Tu oublies ton roi', 'Un mat court, ou une attaque directe contre ton roi.'],
  position: ['Ta position se dégrade', 'Rien ne tombe tout de suite, mais tes chances chutent.'],
};
let famille = 'tout', rang = 0;

export const toutes = () => { famille = 'tout'; };
const exemples = () => S.etat.disc[S.cadence].exemples.filter(e => famille === 'tout' || e.fam === famille);

export function dessiner() {
  const c = S.cadence, d = S.etat.disc[c], t = S.etat.conseils[c] || {};
  const titre = `<div class="bx"><h1>${icone(c)}${t.errTitre || `Tes fautes graves en ${c}`}</h1>${(t.errTexte || []).map(p => `<p>${p}</p>`).join('')}</div>`;
  if (!d.n) return poser($('#vue'), `<div class="wrap">${titre}${
    proposerAnalyses(c, d) || (S.etat.stockfish ? '<p class="mut">Aucune partie à analyser ici.</p>' : '')}</div>`);
  const maximum = Math.max(1, ...Object.values(d.familles));
  const triees = Object.entries(d.familles).sort((a, b) => (a[0] === 'position') - (b[0] === 'position') || b[1] - a[1]);
  poser($('#vue'), `<div class="wrap">${titre}${proposerAnalyses(c, d)}<div class="er">
    <div class="bx"><div class="fa">${triees.map(([k, n]) => `<button type="button" data-famille="${k}" aria-pressed="${famille === k}">
        <b>${FAMILLES[k][0]}</b><span class="num">${n}</span><i style="width:${100 * n / maximum}%"></i><span class="r">${t.familles?.[k]?.texte || FAMILLES[k][1]}</span></button>`).join('')}</div>
      <p class="sm mut">${pluriel(d.nfautes, 'faute grave', 'fautes graves')} sur ${d.n > 1 ? `tes ${d.n} dernières parties analysées` : 'une partie analysée'} : un coup qui te coûte au moins 20 points de chances de gagner.
        ${famille === 'tout' ? 'Choisis un type pour voir ses exemples.' : '<button type="button" class="b2 mini" data-famille="tout">Voir tous les types</button>'}</p></div>
    <div class="bx" id="exemple"></div></div></div>`);
  rang = 0;
  exemple();
}

// Un exemple, vu de quatre façons : la position à résoudre, ton coup, la réponse adverse, le meilleur coup.
function exemple(vue = 'avant') {
  const liste = exemples(), noeud = $('#exemple');
  if (!liste.length) return poser(noeud, '<p class="boite vide">Aucune faute de ce type. Bravo.</p>');
  rang = Math.max(0, Math.min(liste.length - 1, rang));
  const actif = noeud.contains(document.activeElement) ? document.activeElement.dataset : {};      // le clavier reste sur le même bouton
  const e = liste[rang], avant = lire(e.f), apres = jouer(avant, e.c);
  const vues = {
    avant: ['À toi', {p: avant, coup: e.o}, `Tu as les ${e.n ? 'Noirs' : 'Blancs'} et ${e.av} % de chances de gagner. Cherche ton coup, puis regarde « Meilleur coup ».`],
    coup: ['Ton coup', {p: apres, coup: e.c, badge: [e.c.slice(2, 4), e.l], fleches: e.b ? [[e.b, VERT]] : []},
      `<b>${e.no}${e.n ? '...' : '.'}${e.s}</b> : ${ETIQUETTES[e.l].dit.replace(/^est \S+ /, '')}, de ${e.av} % à ${e.ap} %. ${e.x}`],
  };
  if (e.r) vues.reponse = ['Sa réponse', {p: jouer(apres, e.r), coup: e.r}, `<b>${e.rs}</b> : voilà ce que ton coup permettait. ${e.x}`];
  if (e.b) vues.meilleur = ['Meilleur coup', {p: jouer(avant, e.b), coup: e.b, badge: [e.b.slice(2, 4), 'meilleur']}, `<b>${e.bs}</b> était le meilleur coup. ${e.x}`];
  poser(noeud, `<div class="pas"><button type="button" data-pas="-1"${rang ? '' : ' disabled'}>Précédent</button><span class="sm mut">Exemple ${rang + 1} sur ${liste.length}</span>
      <button type="button" data-pas="1"${rang < liste.length - 1 ? '' : ' disabled'}>Suivant</button></div>
    <div id="diagramme"></div>
    <div class="seg">${Object.entries(vues).map(([k, [nom]]) => `<button type="button" data-voir="${k}" aria-pressed="${k === vue}">${nom}</button>`).join('')}</div>
    <div class="say" aria-live="polite"><p>${vues[vue][2]}</p></div>
    <p class="sm mut">${e.t}. Partie du ${jour(e.fin)} contre un ${e.adv}. <button type="button" class="b2 mini" data-partie="${e.g}" data-au="${e.k}">Ouvrir la partie</button></p>`);
  afficher($('#diagramme'), {...vues[vue][1], retourne: e.n, texte: `Exemple ${rang + 1}, ${vues[vue][0]}`});
  if (actif.voir) $(`[data-voir=${vue}]`, noeud).focus({preventScroll: true});
  if (actif.pas) ($(`[data-pas="${actif.pas}"]:enabled`, noeud) || $('[data-pas]:enabled', noeud))?.focus({preventScroll: true});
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

export function avancer(sens) {
  if (!S.etat.disc[S.cadence].n) return;
  rang += sens === 'plus' ? 1 : -1;
  exemple();
}
