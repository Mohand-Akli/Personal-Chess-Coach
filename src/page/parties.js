// « Mes parties » : la liste. Un clic ouvre la partie, et la fait d'abord analyser si besoin.
import {$, RESULTATS, S, api, badge, boutonAnalyses, combien, analyseEnCours, icone, jour, nombre, patience, pause, pluriel, poser, propre, quand, relire, reprise} from './commun.js';

const L = {cadence: null, resultat: 'tout', limite: 40};
const FILTRES = [['tout', 'Toutes'], ['V', 'Victoires'], ['D', 'Défaites'], ['N', 'Nulles']];
export {L as liste};

const date = t => new Date(t * 1000).getFullYear() === new Date().getFullYear() ? quand(t) : jour(t);

// Ce qu'on dit d'une partie : l'avancement de son analyse, son moment décisif, ou l'invitation à cliquer.
function resume(p) {
  const rang = S.tache.file.indexOf(p.id), part = Math.round(100 * (S.tache.fait || 0) / (S.tache.total || 100));
  if (rang === 0) return `<b>Stockfish analyse cette partie…</b> ${part} %<span class="pg"><i style="width:${Math.max(3, part)}%"></i></span>`;
  if (rang > 0) return `<b>En attente.</b> ${rang === 1 ? 'C’est la prochaine.' : `Encore ${rang} avant elle.`}`;
  if (p.t != null) return `<b>${propre(p.s)}</b> ${p.t}`;
  if (p.court) return 'Arrêtée dès le début. Rien à analyser.';
  return `<span class="cq">${p.neuf ? 'Nouvelle partie. ' : ''}Clique pour l’analyser.</span>`;
}

function ligne(p) {
  const balise = p.court && p.t == null ? 'div' : 'button';
  return `<${balise} class="lp${balise === 'div' ? ' mut' : ''}" id="p${p.id}"${balise === 'div' ? '' : ` type="button" data-partie="${p.id}"`}>
    ${icone(p.d)}<span class="rv ${p.r}" role="img" aria-label="${RESULTATS[p.r]}">${p.r}</span>${badge(p.l)}<span class="r">${resume(p)}</span>
    <span class="m">${p.n ? 'Noirs' : 'Blancs'} contre ${propre(p.op)} (${p.a})<br>${date(p.fin)}${p.hors ? ', pas comptée' : ''}${
      p.p != null ? `<br>Précision ${nombre(p.p, 1)}` : ''}</span></${balise}>`;
}

export function dessiner() {
  const {liste, disc} = S.etat, choisies = liste.filter(p => (!L.cadence || p.d === L.cadence) && (L.resultat === 'tout' || p.r === L.resultat));
  const analysees = liste.filter(p => p.t != null).length, titre = L.cadence ? `Tes parties ${L.cadence === 'rapide' ? 'rapides' : 'de ' + L.cadence}` : 'Tes parties';
  const debut = analysees < 10 && Object.values(disc).some(d => d.a_analyser) ? `<div class="boite"><h2>Pour commencer</h2>
    <p>Fais analyser tes 20 dernières parties : tes erreurs, tes conseils et ton ouverture apparaîtront au fur et à mesure. ${patience()}</p>
    <div>${boutonAnalyses('', 'mes 20 dernières parties')} ${combien()}</div></div>` : '';
  poser($('#vue'), `<div class="wrap">
    <div class="bx"><h1>${icone(L.cadence)}${titre}</h1>
      <p>Clique sur une partie pour l’ouvrir. La première fois, Stockfish l’analyse : compte une vingtaine de secondes, ou un peu plus sur un appareil ancien.
        ${debut ? '' : '<button type="button" class="b2 mini" data-vue="analyses">En analyser beaucoup d’un coup</button>'}</p>
      <div class="seg" role="group" aria-label="Filtrer">${FILTRES.map(([k, nom]) =>
        `<button type="button" data-resultat="${k}" aria-pressed="${L.resultat === k}">${nom}</button>`).join('')}${
        L.cadence ? `<button type="button" data-cadence="${L.cadence}">Voir toutes les cadences</button>` : ''}</div></div>
    ${reprise() || debut}
    <div class="ls">${choisies.slice(0, L.limite).map(ligne).join('') || '<p class="lp">Aucune partie de ce type.</p>'}</div>
    ${choisies.length > L.limite ? '<div><button type="button" class="b2" id="plus">Afficher plus de parties</button></div>' : ''}</div>`);
}

export function clic(bouton, q) {
  if (bouton.id === 'plus') L.limite *= 2;
  else if (q.resultat) Object.assign(L, {resultat: q.resultat, limite: 40});
  else return false;
  dessiner();
  if (q.resultat) $(`[data-resultat="${q.resultat}"]`).focus({preventScroll: true});
  return true;
}

/* ---- la file d'analyses : elle vit sur le serveur, et continue même si la page se recharge ---- */
const marquer = id => {
  const noeud = $(`#p${id} .r`), p = S.etat.liste.find(x => x.id === id);
  if (noeud && p) poser(noeud, resume(p));
};

// Suit les analyses jusqu'à la dernière. « changement » est appelé à chaque partie finie, « fin » quand la file est vide.
let suivi = false;
export async function suivre({avancee, changement, fin}) {
  if (suivi) return;
  suivi = true;
  try {
    let {faites} = S.tache, avant = [];
    while (true) {
      avancee();
      for (const id of new Set([...avant, ...S.tache.file].slice(0, 40))) marquer(id);      // celle qui vient de sortir de la file aussi
      avant = S.tache.file;
      if (S.tache.faites !== faites) {
        faites = S.tache.faites;
        await relire();
        changement();
      }
      if (!S.tache.file.length) break;
      await pause(350);
      S.tache = await api('/api/tache');
    }
    fin(S.tache.erreur);
  } finally {
    suivi = false;
  }
}

export const texteAvancement = () => {
  const {file, fait, total, faites} = S.tache;
  if (!analyseEnCours()) return '';
  if (S.tache.coupure) return 'chess.com ne répond pas. Les analyses reprendront toutes seules.';
  const part = Math.round(100 * (fait || 0) / (total || 100));
  return file.length === 1 && !faites ? `Stockfish analyse ta partie : ${part} %.` : `Stockfish analyse tes parties : ${pluriel(faites, 'prête')} sur ${faites + (S.tache.sautees || 0) + file.length}.`;
};
