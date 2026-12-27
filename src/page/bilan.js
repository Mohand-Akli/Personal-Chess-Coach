// « Mon bilan » : tes résultats, ta précision, ta courbe et tes étiquettes dans une cadence.
import {$, CADENCES, COMPTEES, ETIQUETTES, NOMS, S, badge, barres, choixPortee, icone, jour, nombre, parties, pendule, pluriel, poser, propre, proposerAnalyses} from './commun.js';
import {COLONNES} from './partie.js';

// Tes dernières parties analysées, 20 en général. « En progrès » ou « en recul » seulement si le hasard ne suffit pas à l'expliquer. « mieux » : 1 pour un chiffre qui doit monter, -1 sinon.
const dernieres = ({recent, evolution}, cle, mieux) => recent[cle] == null || recent.taille < 10 ? ''
  : `${nombre(recent[cle], 1)} sur tes ${recent.taille} dernières${evolution[cle] ? evolution[cle] === mieux ? ', en progrès' : ', en recul' : ''}`;

// Tes victoires dépendent aussi de tes adversaires, plus forts quand tu montes : c'est ton Elo qui dit si tu avances.
const forme = ({n, forme: {n: taille, pct, points}}) => n < 30 ? ''
  : `${pct} % sur tes ${taille} dernières, et ${points ? `${pluriel(Math.abs(points), 'point')} de ${points > 0 ? 'plus' : 'moins'}` : 'toujours le même Elo'}`;

const chiffre = (valeur, texte, detail = '') => `<div><div class="num">${valeur}</div><p>${texte} <small>${detail}</small></p></div>`;

// Des textes écrits à la main ont une date. Ceux du coach suivent tes parties, comme les chiffres.
export const signature = () => S.etat.conseils[S.cadence]?.main ? `Les textes d’analyse ont été écrits le ${jour(S.etat.date)}. Les chiffres, eux, suivent tes parties.` : '';

export function dessiner() {
  const c = S.cadence, d = S.etat.disc[c], s = d.score, t = S.etat.conseils[c];
  const chiffres = [s.n ? chiffre(`${s.pct} %`, `de victoires sur ${s.n > 1 ? `tes ${s.n} dernières parties` : 'ta seule partie classée'} : ${pluriel(s.v, 'victoire')}, ${pluriel(s.nul, 'nulle')}, ${pluriel(s.d, 'défaite')}`,
    forme(s)) : chiffre('–', 'aucune partie classée ne compte ici pour l’instant')];
  if (d.n) {
    chiffres.push(chiffre(nombre(d.prec, 1), `de précision en moyenne, contre ${nombre(d.prec_lui, 1)} pour tes adversaires`, dernieres(d, 'prec', 1)),
      chiffre(nombre(d.graves, 1), `${d.graves > 1 ? 'fautes graves' : 'faute grave'} par partie, contre ${nombre(d.graves_lui, 1)} pour eux`, dernieres(d, 'graves', -1)));
    if (d.pendule_d[0] != null) chiffres.push(chiffre(pendule(d.pendule_d[0]) + (d.pendule_d[0] < 20 ? ' s' : ''), 'encore à ta pendule quand tu perds (médiane)'));
  }
  const sortie = [['les Blancs', d.sortie?.blancs], ['les Noirs', d.sortie?.noirs]].filter(x => x[1] != null).map(([camp, v], i) => `${nombre(v)} %${i ? '' : ' de chances de gagner'} avec ${camp}`);
  poser($('#vue'), `<div class="wrap">
    <div class="bx"><h1>${icone(c)}${t.titre || `Ton bilan en ${c}`}</h1>${t.texte.map(p => `<p>${p}</p>`).join('')}${choixPortee(d)}</div>
    ${proposerAnalyses(c, d) || plusDeParties(c, d)}
    <div class="figs">${chiffres.join('')}</div>
    <div class="two">
      <div class="bx"><h2>Tes victoires selon ta couleur</h2>${barres([['Avec les Blancs', s.blancs.pct], ['Avec les Noirs', s.noirs.pct]], ' %', 0, 100)}
        ${sortie.length ? `<p class="sm mut">Après 10 coups, tu as en moyenne ${sortie.join(' et ')}.</p>` : ''}</div>
      ${d.n ? `<div class="bx"><h2>Ton résultat selon tes fautes graves</h2><div class="gf">${d.selon.map(selonFautes).join('')}</div>
        <p class="sm mut">Vert : victoires. Gris : nulles. Rouge : défaites. À droite, ta part de victoires.</p></div>` : ''}
    </div>
    <div class="bx"><h2>Ton classement</h2><div class="cvb"><svg id="courbe" role="img" aria-label="Courbe de ton Elo dans chaque cadence"></svg><div id="bulle"></div></div></div>
    ${d.n ? details(d, t) : ''}
    <p class="sm mut pied">Ton Elo et tes victoires suivent toutes tes parties classées.
      ${d.n ? `La précision, les étiquettes et les fautes suivent tes ${d.n > 1 ? `${d.n} ${d.toutes ? '' : 'dernières '}${parties(c)} analysées, du ${jour(d.du)} au ${jour(d.au)}` : 'parties analysées'}.` : ''}
      ${S.etat.exclus.length ? `Les parties contre ${propre(S.etat.exclus.join(', '))} ne comptent pas.` : ''}
      Les étiquettes suivent les règles publiées par chess.com. La précision est une estimation réglée sur ses chiffres officiels. ${signature()}</p></div>`);
  courbe();
}

// Le chemin vers « Compléter ton bilan », tant qu'il reste des parties à analyser.
const plusDeParties = (c, d) => d.analysees >= d.analysables ? '' : `<div class="boite rangee"><p><b>${d.analysees} de tes ${d.analysables} ${parties(c)} sont analysées.</b> Plus il y en a, plus ton bilan est complet.</p>
  <button type="button" class="b1" data-vue="analyses">Analyser plus de parties</button></div>`;

const selonFautes = ([nom, v, n, d]) => {
  const part = (classe, x) => x ? `<i class="${classe}" style="flex:${x}">${x}</i>` : '';
  return `<div><b>${nom}</b><span class="pile">${part('v', v)}${part('n', n)}${part('d', d)}</span><span class="num">${Math.round(100 * v / (v + n + d))} %</span></div>`;
};

function details(d, t) {
  const {phases, seuil, fragile} = d.etude;
  const ligne = e => `<tr><th scope="row">${ETIQUETTES[e].nom}</th>${['moi', 'lui'].map(q =>
    `<td><span class="nb" style="color:${ETIQUETTES[e].couleur}">${nombre(d.lab[q][e] || 0, 1)}</span></td>`).join(`<td>${badge(e)}</td>`)}</tr>`;
  return `<div class="two">
    <div class="bx"><h2>Tes coups, notés comme sur chess.com</h2><table class="tb">${COLONNES}
      <thead><tr><th>Sur 100 coups</th><td>Toi</td><td></td><td>Eux</td></tr></thead><tbody>${COMPTEES.map(ligne).join('')}</tbody></table></div>
    <div class="bx"><h2>À quel moment tu fautes</h2>${barres(phases.map(([nom, taux], i) => [nom, taux, i === fragile?.[0]]), ' %', 1)}
      <p class="sm mut">Part de tes coups qui font perdre au moins ${seuil} points de chances de gagner.</p>
      ${t.forces?.length ? `<h2 class="suite">Tes forces</h2><ul class="pf">${t.forces.map(([titre, texte]) => `<li><b>${titre}</b> ${texte}</li>`).join('')}</ul>` : ''}</div></div>`;
}

/* ---- la courbe de l'Elo ---- */
export function courbe() {
  const svg = $('#courbe');
  if (!svg) return;
  const L = svg.clientWidth, H = svg.clientHeight, donnees = S.etat.courbe, petit = L < 560, gauche = 46, droite = petit ? 88 : 128, haut = 12, bas = 26;
  const presentes = CADENCES.filter(c => donnees.s[c].length), valeurs = presentes.flatMap(c => donnees.s[c].map(p => p[1]));
  const bas0 = Math.min(...valeurs), haut0 = Math.max(...valeurs), pas = [50, 100, 200, 500].find(p => (haut0 - bas0) / p <= 8) || 500;
  const y0 = Math.floor((bas0 - 20) / pas) * pas, y1 = Math.ceil((haut0 + 20) / pas) * pas;
  const x = t => gauche + (L - gauche - droite) * t / donnees.fin, y = v => haut + (H - haut - bas) * (y1 - v) / (y1 - y0);

  let html = '';
  for (let v = y0 + pas; v < y1; v += pas) html += `<path d="M${gauche} ${y(v)}H${L - droite}" stroke="#27435f"/><text x="${gauche - 8}" y="${y(v) + 5}" text-anchor="end">${v}</text>`;
  for (const [t, nom, important] of donnees.mois) if (L >= 700 || important) html += `<text x="${x(t)}" y="${H - 6}" text-anchor="middle">${nom}</text>`;
  for (const c of [...presentes.filter(c => c !== S.cadence), S.cadence].filter(c => presentes.includes(c))) {
    const points = donnees.s[c], actif = c === S.cadence, couleur = actif ? '#38dbff' : '#5f8fbd', epais = actif ? 2.5 : 1.5, [t, v] = points.at(-1);
    html += `<path fill="none" stroke="${couleur}" stroke-width="${epais}" stroke-linejoin="round" d="M${points.map(p => x(p[0]).toFixed(1) + ' ' + y(p[1]).toFixed(1)).join('L')}"/>
      <path stroke="${couleur}" stroke-width="${epais}" stroke-dasharray="2 5" d="M${x(t)} ${y(v)}H${L - droite}"/>
      <circle cx="${x(t)}" cy="${y(v)}" r="${actif ? 5 : 4}" fill="${couleur}" stroke="#0c192b" stroke-width="2"/>`;
  }
  let dernier = -99;      // les noms à droite, écartés s'ils se touchent
  for (const c of [...presentes].sort((a, b) => donnees.s[b].at(-1)[1] - donnees.s[a].at(-1)[1])) {
    const v = donnees.s[c].at(-1)[1], ici = Math.max(y(v), dernier + 19);
    dernier = ici;
    html += `${icone(c, `x="${L - droite + 8}" y="${ici - 8}" width="16" height="16"`)}<text x="${L - droite + 30}" y="${ici + 5}" class="${c === S.cadence ? 'on' : ''}">${NOMS[c]} ${petit ? '' : v}</text>`;
  }
  svg.setAttribute('viewBox', `0 0 ${L} ${H}`);
  svg.innerHTML = html + '<path id="trait" stroke="#b4c3d3" visibility="hidden"/>';

  const cacher = () => { $('#bulle').style.opacity = 0; $('#trait').setAttribute('visibility', 'hidden'); };
  svg.onpointerleave = cacher;
  svg.onpointermove = e => {
    const t = (e.clientX - svg.getBoundingClientRect().left - gauche) / (L - gauche - droite) * donnees.fin, bulle = $('#bulle');
    if (t < 0 || t > donnees.fin) return cacher();
    const elos = presentes.map(c => [c, donnees.s[c].filter(p => p[0] <= t).at(-1)]).filter(([, p]) => p);
    $('#trait').setAttribute('d', `M${x(t)} ${haut}V${H - bas}`);
    $('#trait').setAttribute('visibility', 'visible');
    const date = new Date((donnees.base + Math.floor(t)) * 864e5).toLocaleDateString('fr-FR', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'});
    bulle.innerHTML = `${date}<br>${elos.map(([c, p]) => `${icone(c)}${NOMS[c]} <b>${p[1]}</b>`).join('<br>')}`;
    bulle.style.opacity = 1;
    bulle.style.left = Math.min(L - bulle.offsetWidth - 4, Math.max(0, x(t) + 12)) + 'px';
    bulle.style.top = '14px';
  };
}
