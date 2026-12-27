// « Prochain palier » : ce qu'il te manque, les questions à te poser, tes objectifs et tous tes paliers.
import {$, CADENCES, NOMS, S, cap, icone, jour, nombre, pluriel, poser, proposerAnalyses} from './commun.js';
import {signature} from './bilan.js';

const PAUSE = 45 * 86400;      // au-delà, on conseille de s'échauffer

export function dessiner() {
  const c = S.cadence, d = S.etat.disc[c], t = S.etat.conseils[c], plan = t?.plan || {regles: [], buts: [], cols: []};
  const but = cap(), ici = but.cadence === c, manque = d.prochain - d.elo;
  // Un titre et un texte écrits à la main valent pour le cap du jour où ils ont été écrits. Dès qu'un palier passe, la page parle du suivant.
  const alors = S.etat.date ? cap(S.etat.date) : {}, ecrits = plan.titre && plan.cible === d.prochain && but.cadence === alors.cadence && but.niveau === alors.niveau;
  poser($('#vue'), `<div class="wrap">
    <div class="bx"><h1>${icone(c)}${ecrits ? plan.titre : `${ici ? 'Passer' : 'Vers'} ${d.prochain} en ${c}`}</h1>
      ${(ecrits ? plan.texte : constats(c, d, ici)).map(p => `<p>${p}</p>`).join('')}
      ${apresUnePause(c)}
      <p>Il te manque <b>${pluriel(manque, 'point')}</b> pour ${d.prochain}, soit environ ${pluriel(Math.ceil(manque / 8), 'victoire')} de plus que de défaites.${
        ici ? '' : ` Ton cap du moment reste ${but.niveau} en ${but.cadence}.`}</p>
      ${ici ? '' : `<div><button type="button" class="b2" data-cadence="${but.cadence}">Voir le plan ${but.niveau} en ${but.cadence}</button></div>`}</div>
    ${proposerAnalyses(c, d)}
    ${plan.regles.length ? `<div class="bx"><h2>${plan.reglesTitre || 'Avant chaque coup'}</h2>
      <ol class="ck4">${plan.regles.map(([titre, texte]) => `<li><b>${titre}</b><span>${texte}</span></li>`).join('')}</ol></div>` : ''}
    ${plan.buts?.length && d.n ? objectifs(d, plan.buts) : ''}
    ${plan.cols.length ? `<div class="plan">${plan.cols.map(([titre, points]) => `<div><h2>${titre}</h2><ul class="pf">${points.map(p => `<li>${p}</li>`).join('')}</ul></div>`).join('')}</div>` : ''}
    <div class="bx"><h2>Tes paliers, un par un</h2>${paliers(but)}</div>
    <p class="sm mut pied">Le cap : passer chaque palier dans les trois cadences, dans l’ordre bullet, blitz, rapide, avant de viser le suivant. ${signature()}</p></div>`);
}

function constats(c, d, ici) {
  const passe = d.prochain - 100, date = (S.etat.paliers.find(p => p.s === passe) || {})[c], phrases = [];
  if (date && (!S.etat.date || date > S.etat.date)) {
    phrases.push(`<b>Tu as passé ${passe} en ${c} le ${jour(date)}.</b>${d.elo < passe ? ` Ton Elo est redescendu à ${d.elo} depuis, mais le palier reste acquis.` : ''}`);
  }
  if (ici) phrases.push('<b>C’est ton cap du moment.</b>');
  if (d.gachees > 1) phrases.push(`Ta réserve est là : sur tes ${d.n} ${d.toutes ? '' : 'dernières '}parties analysées, ${d.gachees} t’ont échappé alors que tu avais plus de ${d.gagnant} % de chances de gagner.`);
  return phrases;
}

function apresUnePause(c) {
  const derniere = S.etat.liste.find(p => p.d === c && !p.hors);
  if (!derniere || Date.now() / 1000 - derniere.fin < PAUSE) return '';
  return `<p>Attention aux premières parties : ta dernière en ${c} date du ${jour(derniere.fin)}. Après une longue pause, chess.com fait bouger l’Elo plus fort, dans les deux sens.
    Échauffe-toi avec quelques parties non classées.</p>`;
}

function objectifs(d, buts) {
  const valeurs = {pct: d.score.recent.pct, prec: d.recent.prec, graves: d.recent.graves, sb: d.recent.sortie.blancs, sn: d.recent.sortie.noirs};
  const ligne = ([nom, cle, cible, sens, decimales = 0, unite = '']) => {
    const v = valeurs[cle], atteint = v != null && (sens === 'max' ? v <= cible : v >= cible);
    return `<span>${nom}</span><span>${nombre(v, decimales)}${unite}</span><span>${nombre(cible, decimales)}${unite}</span><span class="${atteint ? 'ok' : 'mut'}">${atteint ? 'Atteint' : 'À faire'}</span>`;
  };
  return `<div class="bx"><h2>Tes objectifs, mis à jour à chaque partie analysée</h2><div class="but">
    <span class="t">Sur tes ${d.recent.taille} dernières</span><span class="t">Aujourd’hui</span><span class="t">Objectif</span><span class="t"></span>${buts.map(ligne).join('')}</div></div>`;
}

function paliers(but) {
  const jouees = CADENCES.filter(c => S.etat.disc[c]);
  const case_ = (p, c) => p[c] ? `<td class="ok">${jour(p[c])}</td>`
    : c === but.cadence && p.s === but.niveau ? `<td class="cap">Ton cap, encore ${pluriel(p.s - S.etat.disc[c].elo, 'point')}</td>` : '<td class="mut">à venir</td>';
  return `<div class="tw"><table class="pal"><thead><tr><th>Palier</th>${jouees.map(c => `<th>${icone(c)}${NOMS[c]}</th>`).join('')}</tr></thead>
    <tbody>${S.etat.paliers.slice(-5).reverse().map(p => `<tr><td>${p.s}</td>${jouees.map(c => case_(p, c)).join('')}</tr>`).join('')}</tbody></table></div>`;
}
