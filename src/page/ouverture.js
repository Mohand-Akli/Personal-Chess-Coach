// « Mon ouverture » : ce que tu joues, les lignes que tu connais, celles à apprendre, et ce qui revient trop souvent. Tu peux aussi la jouer contre l'ordinateur.
import {$, $$, CADENCES, ETIQUETTES, FAUTES, NOMS, S, devoiler, icone, nombre, numero, pluriel, poser} from './commun.js';
import {DEPART, afficher, jouer, lire} from './echiquier.js';
import {duel} from './duel.js';

const GROUPES = {deja: 'Les lignes que tu connais déjà', apprendre: 'Les lignes à apprendre', piege: 'Les pièges'};
const combien = elo => elo < 1200 ? 8 : elo < 1800 ? 10 : 12;      // coups de ta part, quand tu joues ton ouverture : plus tu es fort, plus elle va loin
const TIENT = 45;        // à partir de ces chances de gagner, elle tient
let camp = 'blancs', ligne = 0, etape = 0;
let partie = null;       // le duel, quand tu joues ton ouverture au lieu de la regarder
let longueur = 8;        // coups à tenir dans ce duel
let rejoues = new Set(); // les coups de ce duel qu'il t'a fallu rejouer : leur rang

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
        `<button type="button" data-camp="${c}" aria-pressed="${c === camp}">Avec les ${c === 'blancs' ? 'Blancs' : 'Noirs'} : ${O[c].nom}</button>`).join('')}</div>
      <div><button type="button" class="b1" id="defier">Joue ton ouverture</button></div></div>
    <div class="two">
      <div class="bx"><h2>${o.nomLong}</h2>${o.texte.map(p => `<p>${p}</p>`).join('')}
        ${Object.keys(premiers).length ? `<div class="tw"><table class="pal"><thead><tr><th>${O.depuis}</th>${jouees.map(c => `<th>${icone(c)}${NOMS[c]}</th>`).join('')}</tr></thead>
          <tbody>${Object.entries(premiers).map(([nom, r]) => `<tr><td>${nom}</td>${jouees.map(c => resultat(r[c])).join('')}</tr>`).join('')}</tbody></table></div>
          <p class="sm mut">Part de victoires et nombre de parties.</p>` : ''}</div>
      <div class="bx"><h2>${o.placeTitre || 'Ta mise en place'}</h2><div class="steps">${o.place.map(pas).join('')}</div></div></div>
    <div class="ov">
      <div class="bx"><div class="seg" role="group" aria-label="Regarder ou jouer"><button type="button" id="regarder">Regarder</button><button type="button" id="jouer">Jouer</button></div>
        <h2 id="nom-ligne"></h2><div id="diagramme"></div>
        <div class="ctl" id="pas"><button type="button" data-etape="debut">Début</button><button type="button" data-etape="moins">Reculer</button><button type="button" data-etape="plus">Avancer</button><button type="button" data-etape="fin">Fin</button></div>
        <div class="mv" id="suite"></div><div class="boite why" id="commentaire" aria-live="polite"></div></div>
      <div class="bx" id="lignes">${Object.keys(GROUPES).map(k => groupe(k, O.groupes || GROUPES, o)).join('')}
        ${analyses ? '' : '<p class="mut">Les lignes à apprendre viennent des fautes qui se répètent dans tes débuts de partie. Fais analyser plus de parties pour les voir apparaître.</p>'}</div></div>
    ${o.err.length ? `<div class="bx"><h2>${o.errTitre}</h2><div class="steps lr">${o.err.map(pas).join('')}</div></div>` : ''}</div>`);
  if (partie) commencer(); else choisir(Math.min(ligne, o.lignes.length - 1));
}

function groupe(k, titres, o) {
  const choisies = o.lignes.map((l, i) => [l, i]).filter(([l]) => l.k === k);
  return choisies.length ? `<h2>${titres[k]}</h2><div class="lg">${choisies.map(([l, i]) =>
    `<button type="button" data-ligne="${i}"><b>${l.t}</b><small>${l.f}</small></button>`).join('')}</div>` : '';
}

function choisir(i) {
  ligne = i;
  const l = lignes()[i];
  partie?.arreter();
  partie = null;
  mode(false);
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

function mode(jeu) {
  $('#regarder').setAttribute('aria-pressed', !jeu);
  $('#jouer').setAttribute('aria-pressed', jeu);
  $('#pas').hidden = jeu;
}

/* ---- jouer ton ouverture : l'ordinateur répond comme tes adversaires, aussi souvent qu'eux ---- */
const RECOMMENCER = '<button type="button" class="b2" id="recommencer">Recommencer</button>';
function commenter(html, ...boutons) {
  poser($('#commentaire'), `<p>${html}</p>${boutons.length ? `<div class="seg">${boutons.join('')}</div>` : ''}`);
  devoiler($('#commentaire'));
}
const juge = (r, n) => `<b>${numero(n)}${r.m[n].s}</b> ${ETIQUETTES[r.m[n].c].dit}.`;
const mieux = ({c, bs}) => c === 'imprecision' && bs ? ` ${bs} était plus précis.` : '';

function commencer() {
  const noirs = camp === 'noirs';
  partie?.arreter();
  rejoues = new Set();
  longueur = combien(S.etat.disc[S.cadence].elo);
  mode(true);
  $('.ov').hidden = false;
  $$('#lignes button').forEach(b => b.setAttribute('aria-pressed', false));
  poser($('#nom-ligne'), `À toi de jouer, avec les ${noirs ? 'Noirs' : 'Blancs'}`);
  $('#suite').replaceChildren();
  commenter('L’ordinateur commence.');
  partie = duel({noirs, position: {couleur: noirs ? 'b' : 'w'}, adresse: '/api/ouverture', note, aToi, fini, panne: texte => commenter(texte, RECOMMENCER)});
  partie.reprendre(0);
}

const lister = r => { $('#suite').innerHTML = r.m.map(({s}, k) => `<div>${k % 2 ? '' : `<span>${k / 2 + 1}.</span>`}<b>${s}</b></div>`).join(''); };

function aToi(r, vues) {
  const n = r.m.length - 1;
  lister(r);
  if (n < 0) return commenter(`Joue ton ouverture, comme dans une partie. L’ordinateur répond ce que tes adversaires jouent le plus souvent. Tiens ${longueur} coups.`);
  const rencontre = vues ? `Tes adversaires l’ont joué ${nombre(vues[0])} fois sur ${nombre(vues[1])} ici.` : 'Je n’ai pas encore vu cette position dans tes parties.';
  commenter(`${n && r.m[n - 1].c ? `${juge(r, n - 1)}${mieux(r.m[n - 1])} ` : ''}${n ? 'Il répond' : 'Il commence par'} <b>${numero(n)}${r.m[n].s}</b>. ${rencontre} À toi.`, ...n ? [RECOMMENCER] : []);
}

// Ton coup a son étiquette. Une imprécision n'arrête rien : l'ouverture que tu as choisie peut en contenir. Une vraie faute, tu la rejoues.
function note(r) {
  const n = r.m.length - 1, {c, x, v} = r.m[n];
  lister(r);
  if (FAUTES.includes(c) && c !== 'imprecision') {
    rejoues.add(n);
    commenter(`${juge(r, n)} ${x || ''}`, `<button type="button" class="b1" data-rejouer="${n}">Rejouer ce coup</button>`);
    return false;
  }
  if (Math.floor(n / 2) + 1 < longueur) return true;
  const floues = r.m.filter((coup, i) => i % 2 === n % 2 && coup.c === 'imprecision').length;
  const reserves = [floues && pluriel(floues, 'imprécision'), rejoues.size && pluriel(rejoues.size, 'coup rejoué', 'coups rejoués')].filter(Boolean).join(' et ');
  commenter(`<b>Après ${longueur} coups, tu as ${nombre(v)} % de chances de gagner${v >= TIENT ? ' : ton ouverture tient' : ''}.</b> ${reserves || 'Que des bons coups'}. Recommence : ses réponses changent à chaque fois.`,
    RECOMMENCER.replace('b2', 'b1'));
  return false;
}

const fini = r => commenter(r.fin === 'mat' ? '<b>Échec et mat !</b>' : '<b>Partie nulle.</b>', RECOMMENCER);

export function clic(bouton, q) {
  if (bouton.id === 'jouer' || bouton.id === 'recommencer') commencer();
  else if (bouton.id === 'defier') {
    commencer();
    $('.ov').scrollIntoView({block: 'start'});
  } else if (bouton.id === 'regarder') choisir(ligne);
  else if (q.rejouer) partie.reprendre(+q.rejouer);
  else if (q.camp) {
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

export const avancer = sens => { if (S.etat.ouv && !partie && lignes().length) montrer(etape + (sens === 'plus' ? 1 : -1)); };
