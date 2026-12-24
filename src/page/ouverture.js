// « Mon ouverture » : ce que tu joues, les lignes que tu connais, celles à apprendre, et ce qui revient trop souvent.
import {$, $$, CADENCES, NOMS, S, icone, poser} from './commun.js';
import {DEPART, afficher, jouer, lire} from './echiquier.js';

const GROUPES = {deja: 'Les lignes que tu connais déjà', apprendre: 'Les lignes à apprendre', piege: 'Les pièges'};
let camp = 'blancs', ligne = 0, etape = 0;

const lignes = () => S.etat.ouv[camp].lignes;

export function dessiner() {
  const O = S.etat.ouv;
  if (!O) return poser($('#vue'), `<div class="wrap"><div class="bx"><h1>Ton ouverture</h1><p>Il faut au moins cinq parties avec une couleur pour voir ce que tu joues. Reviens après quelques parties.</p></div></div>`);
  if (!O[camp]) camp = camp === 'blancs' ? 'noirs' : 'blancs';
  const o = O[camp], premiers = S.etat.premiers[camp] || {}, jouees = CADENCES.filter(c => S.etat.disc[c]), analyses = o.lignes.some(l => l.k !== 'deja');
  const resultat = r => {
    if (!r) return '<td class="mut">jamais</td>';
    const n = r[0] + r[1] + r[2];
    return `<td class="un"><b>${Math.round(100 * r[0] / n)} %</b> sur ${n}</td>`;
  };
  const pas = ([titre, texte]) => `<div class="st"><b>${titre}</b><span>${texte}</span></div>`;
  poser($('#vue'), `<div class="wrap">
    <div class="bx"><h1>${O.titre}</h1>${O.texte.map(p => `<p>${p}</p>`).join('')}
      <div class="seg" role="group" aria-label="Couleur">${['blancs', 'noirs'].filter(c => O[c]).map(c =>
        `<button type="button" data-camp="${c}" aria-pressed="${c === camp}">Avec les ${c === 'blancs' ? 'Blancs' : 'Noirs'} : ${O[c].nom}</button>`).join('')}</div></div>
    <div class="two">
      <div class="bx"><h2>${o.nomLong}</h2>${o.texte.map(p => `<p>${p}</p>`).join('')}
        ${Object.keys(premiers).length ? `<div class="tw"><table class="pal"><thead><tr><th>${O.depuis}</th>${jouees.map(c => `<th>${icone(c)}${NOMS[c]}</th>`).join('')}</tr></thead>
          <tbody>${Object.entries(premiers).map(([nom, r]) => `<tr><td>${nom}</td>${jouees.map(c => resultat(r[c])).join('')}</tr>`).join('')}</tbody></table></div>
          <p class="sm mut">Part de victoires et nombre de parties.</p>` : ''}</div>
      <div class="bx"><h2>${o.placeTitre || 'Ta mise en place'}</h2><div class="steps">${o.place.map(pas).join('')}</div></div></div>
    <div class="ov">
      <div class="bx"><h2 id="nom-ligne"></h2><div id="diagramme"></div>
        <div class="ctl"><button type="button" data-etape="debut">Début</button><button type="button" data-etape="moins">Reculer</button><button type="button" data-etape="plus">Avancer</button><button type="button" data-etape="fin">Fin</button></div>
        <div class="mv" id="suite"></div><div class="boite why" id="commentaire" aria-live="polite"></div></div>
      <div class="bx" id="lignes">${Object.keys(GROUPES).map(k => groupe(k, O.groupes || GROUPES, o)).join('')}
        ${analyses ? '' : '<p class="mut">Les lignes à apprendre viennent des fautes qui se répètent dans tes débuts de partie. Fais analyser plus de parties pour les voir apparaître.</p>'}</div></div>
    ${o.err.length ? `<div class="bx"><h2>${o.errTitre}</h2><div class="steps lr">${o.err.map(pas).join('')}</div></div>` : ''}</div>`);
  choisir(Math.min(ligne, o.lignes.length - 1));
}

function groupe(k, titres, o) {
  const choisies = o.lignes.map((l, i) => [l, i]).filter(([l]) => l.k === k);
  return choisies.length ? `<h2>${titres[k]}</h2><div class="lg">${choisies.map(([l, i]) =>
    `<button type="button" data-ligne="${i}"><b>${l.t}</b><small>${l.f}</small></button>`).join('')}</div>` : '';
}

function choisir(i) {
  ligne = i;
  const l = lignes()[i];
  $('.ov').hidden = !l;
  if (!l) return;
  $$('#lignes button').forEach(b => b.setAttribute('aria-pressed', +b.dataset.ligne === i));
  poser($('#nom-ligne'), l.t);
  $('#suite').innerHTML = l.m.map(([, san], k) => `${k % 2 ? '' : `<span>${k / 2 + 1}.</span>`}<button type="button" data-rang="${k + 1}">${san}</button>`).join('');
  montrer(l.k === 'deja' ? 1 : l.m.length);
}

function montrer(n) {
  const l = lignes()[ligne];
  etape = Math.max(0, Math.min(l.m.length, n));
  const p = l.m.slice(0, etape).reduce((q, m) => jouer(q, m[0]), lire(DEPART)), m = l.m[etape - 1], ton = m && (etape % 2 === 1) === (camp === 'blancs');
  afficher($('#diagramme'), {p, retourne: camp === 'noirs', coup: m && m[0], badge: m && m[3] ? [m[0].slice(2, 4), m[3]] : null, texte: m ? `Position après ${m[1]}` : 'Position de départ'});
  $$('#suite button').forEach(b => b.setAttribute('aria-current', +b.dataset.rang === etape));
  poser($('#commentaire'), m ? `<b>${Math.ceil(etape / 2)}${etape % 2 ? '.' : '...'}${m[1]} <span class="mut sm">${ton ? 'ton coup' : 'son coup'}</span></b><p>${m[2] || 'Un coup de développement.'}</p>
    ${etape === l.m.length ? `<p><b>${l.k === 'deja' || !S.etat.ouv.groupes ? 'La suite.' : 'À retenir.'}</b> ${l.p}</p>` : ''}` : '<p>Position de départ. Clique sur « Avancer ».</p>');
  for (const e of ['debut', 'moins']) $(`[data-etape=${e}]`).disabled = !etape;
  for (const e of ['plus', 'fin']) $(`[data-etape=${e}]`).disabled = etape === l.m.length;
}

export function clic(bouton, q) {
  if (q.camp) {
    camp = q.camp;
    ligne = 0;
    dessiner();
    $(`[data-camp=${camp}]`).focus({preventScroll: true});
  } else if (q.ligne) {
    choisir(+q.ligne);
    if (innerWidth < 900) $('#nom-ligne').scrollIntoView({block: 'center'});
  } else if (q.rang) montrer(+q.rang);
  else if (q.etape) montrer({debut: 0, moins: etape - 1, plus: etape + 1, fin: 99}[q.etape]);
  else return false;
  return true;
}

export const avancer = sens => { if (S.etat.ouv && lignes().length) montrer(etape + (sens === 'plus' ? 1 : -1)); };
