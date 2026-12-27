// « Compléter ton bilan » : tu choisis combien de parties Stockfish analyse, il s'en occupe pendant que tu fais autre chose.
import {$, CADENCES, NOMS, S, analyseEnCours, icone, pluriel, poser, reprise, temps} from './commun.js';

const NOMBRES = [20, 50, 100, 200, 500, 1000];
let cadence = '', nombre = 100;      // ce que tu as choisi

const restantes = () => Object.entries(S.etat.disc).reduce((n, [c, d]) => n + (!cadence || c === cadence ? d.analysables - d.analysees : 0), 0);

const mobile = matchMedia('(pointer: coarse)').matches;
const conseil = mobile ? 'Branche ton appareil et garde le coach à l’écran : s’il passe derrière une autre application, les analyses s’arrêtent. Sur un ordinateur, c’est plus rapide.'
  : 'Laisse le coach ouvert dans sa fenêtre et ton ordinateur branché, sans le mettre en veille ni fermer l’écran. Tu peux partir.';

const jauge = (texte, part) => `<div class="jauge"><span>${texte}</span><span class="pg"><i style="width:${part}%"></i></span></div>`;

function avancement() {
  const {file, faites, sautees = 0, coupure} = S.tache, total = faites + sautees + file.length;
  return `<h2>${pluriel(faites, 'partie analysée', 'parties analysées')} sur ${total}</h2>
    ${jauge(coupure ? 'chess.com ne répond pas. Je réessaie toutes les 30 secondes.' : `Encore environ ${temps(file.length)}.`, 100 * (faites + sautees + (S.tache.fait || 0) / (S.tache.total || 100)) / total)}
    <p>${conseil}</p><p>Chaque partie prête compte tout de suite dans ton bilan. Si tu fermes le coach, il te proposera de reprendre.</p>
    <div class="seg"><button type="button" class="b2" id="arreter">Arrêter</button><button type="button" class="b2" data-vue="bilan">Voir mon bilan</button></div>`;
}

function choix() {
  const reste = restantes();
  if (!reste) return `<h2>Combien de parties ?</h2>${cadences()}<p>Tout est déjà analysé ici. Ton bilan est complet.</p>`;
  const possibles = NOMBRES.filter(n => n < reste);
  if (nombre > reste) nombre = reste;
  return `<h2>Combien de parties ?</h2>${cadences()}
    <div class="seg" role="group" aria-label="Nombre de parties">${[...possibles, reste].map(n =>
      `<button type="button" data-nombre="${n}" aria-pressed="${n === nombre}">${n === reste ? `Toutes (${n})` : n}</button>`).join('')}</div>
    <label class="autre">Ou écris un nombre <input id="nombre" type="number" inputmode="numeric" min="1" max="${reste}" value="${nombre}"></label>
    <p id="duree"></p>
    <div><button type="button" class="b1" id="lancer"></button></div>`;
}

const cadences = () => `<div class="seg" role="group" aria-label="Cadence"><button type="button" data-choix="" aria-pressed="${!cadence}">Toutes</button>${
  CADENCES.filter(c => S.etat.disc[c]).map(c => `<button type="button" data-choix="${c}" aria-pressed="${c === cadence}">${NOMS[c]}</button>`).join('')}</div>`;

// Ce qui dépend du nombre choisi : l'écrire ne redessine pas le champ où tu tapes.
function annoncer() {
  if (!$('#lancer')) return;
  poser($('#duree'), nombre ? `<b>Cela va prendre environ ${temps(nombre)}.</b> ${conseil}` : 'Écris au moins 1.');
  $('#lancer').disabled = !nombre;
  $('#lancer').textContent = nombre > 1 ? `Analyser ${nombre} parties` : 'Analyser une partie';
}

export function dessiner() {
  const {disc} = S.etat;
  poser($('#vue'), `<div class="wrap">
    <div class="bx"><h1>Compléter ton bilan</h1>
      <p>Plus Stockfish analyse de parties, plus ton bilan te ressemble : ta précision, tes forces, les erreurs qui reviennent. Il commence par les plus récentes et calcule sur ton appareil.</p></div>
    ${reprise()}
    <div class="boite" id="lot">${analyseEnCours() ? avancement() : choix()}</div>
    <div class="bx"><h2>Où tu en es</h2><div class="jauges">${CADENCES.filter(c => disc[c]).map(c => jauge(`${icone(c)}<b>${NOMS[c]}</b> ${pluriel(disc[c].analysees, 'partie analysée', 'parties analysées')} sur ${disc[c].analysables}`,
        100 * disc[c].analysees / (disc[c].analysables || 1))).join('')}</div></div></div>`);
  annoncer();
}

// Pendant les analyses, seul l'avancement change.
export function avancee() {
  if ($('#lot') && analyseEnCours()) {
    if (!$('#lot #arreter')) return dessiner();
    const actif = document.activeElement?.closest('#lot button');      // le clavier reste sur le même bouton
    poser($('#lot'), avancement());
    if (actif) $(actif.id ? '#arreter' : '#lot [data-vue]').focus({preventScroll: true});
  }
}

// Rend ce qu'il faut demander au coach, ou rien si le clic n'a changé que l'affichage.
export function clic(bouton, q) {
  if (bouton.id === 'lancer') return {cadence: cadence || undefined, nombre};
  if (q.choix !== undefined) cadence = q.choix;
  else if (q.nombre) nombre = +q.nombre;
  else return;
  dessiner();
  $(q.nombre ? `[data-nombre="${q.nombre}"]` : `[data-choix="${q.choix}"]`)?.focus({preventScroll: true});
}

export function saisir(champ) {
  nombre = Math.max(0, Math.min(restantes(), Math.floor(+champ.value) || 0));
  for (const b of document.querySelectorAll('[data-nombre]')) b.setAttribute('aria-pressed', +b.dataset.nombre === nombre);
  annoncer();
}
