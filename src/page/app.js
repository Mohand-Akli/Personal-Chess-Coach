// Le chef d'orchestre : l'en-tête, la navigation, les clics et les nouvelles parties. Chaque vue a son propre fichier.
import {$, CADENCES, NOMS, S, api, cap, heure, icone, pluriel, poser, quand, relire} from './commun.js';
import * as accueil from './accueil.js';
import * as bilan from './bilan.js';
import * as erreurs from './erreurs.js';
import * as ouverture from './ouverture.js';
import * as palier from './palier.js';
import * as partie from './partie.js';
import * as parties from './parties.js';

// Les polices arrivent après la page : une connexion lente ne retarde pas l'affichage.
document.head.append(Object.assign(document.createElement('link'), {
  rel: 'stylesheet', href: 'https://fonts.googleapis.com/css2?family=Montserrat:wght@600;700;800&family=Open+Sans:wght@400;600;700&display=swap'}));

const VUES = {parties, partie, bilan, erreurs, palier, ouverture, reglages: {dessiner: accueil.reglages}};
const ONGLETS = [['parties', 'Mes parties'], ['bilan', 'Mon bilan'], ['erreurs', 'Mes erreurs'], ['palier', 'Prochain palier'], ['ouverture', 'Mon ouverture']];
const pret = () => S.etat?.disc && Object.keys(S.etat.disc).length > 0;

/* ---- l'en-tête ---- */
let message = '';
export function info(texte = '') {
  message = texte;
  const travail = parties.texteAvancement();
  const bouton = S.tache.file.length > 1 ? ' <button type="button" class="b2 mini" id="arreter">Arrêter</button>' : '';
  poser($('#info'), travail && !texte ? travail + bouton : texte || (S.etat?.maj ? `À jour à ${heure(S.etat.maj)}.` : ''));
}

// La cadence en surbrillance : celle de la vue, de la partie ouverte, ou du tri de la liste.
const cadenceActive = () => ({parties: parties.liste.cadence, partie: S.partie?.disc, ouverture: null, reglages: null})[S.vue] ?? (['bilan', 'erreurs', 'palier'].includes(S.vue) ? S.cadence : null);

function tuile(c, but, active) {
  const d = S.etat.disc[c], base = d.prochain - 100, manque = pluriel(d.prochain - d.elo, 'point');
  const dans = v => Math.max(2, Math.min(100, v - base));
  return `<button type="button" data-cadence="${c}" aria-pressed="${c === active}">
    <span class="tn">${icone(c)}${NOMS[c]} <small>${d.controle}</small></span><span class="num">${d.elo}</span>
    <span class="tv">${d.score.n ? `<b>${d.score.pct} %</b> de victoires` : ''}</span>
    <span class="tr" aria-hidden="true"><i style="width:${dans(d.elo)}%"></i>${d.record > base && d.record < d.prochain ? `<em style="left:${d.record - base}%"></em>` : ''}</span>
    <span class="tx">${c === but.cadence ? `<b>Ton cap : ${d.prochain}</b>, encore ${manque}.` : `Palier ${d.prochain} dans ${manque}.`} Record ${d.record}.</span></button>`;
}

function entete() {
  const montrer = pret();
  $('#actions').hidden = !montrer;
  $('nav').hidden = !montrer;
  const presentes = montrer ? CADENCES.filter(c => S.etat.disc[c]) : [], but = montrer ? cap() : {};
  $('#tuiles').style.setProperty('--n', presentes.length || 1);
  poser($('#tuiles'), presentes.map(c => tuile(c, but, cadenceActive())).join(''));
  if (!montrer) return info(message);
  $('#onglets').innerHTML = ONGLETS.map(([v, nom]) =>
    `<button type="button" role="tab" data-vue="${v}" aria-selected="${v === S.vue || v === 'parties' && S.vue === 'partie'}">${nom}</button>`).join('');
  const onglets = $('#onglets'), actif = $('[aria-selected=true]', onglets);
  if (actif) onglets.scrollLeft = actif.offsetLeft - onglets.offsetLeft - 40;
  info(message);
}

/* ---- la navigation : chaque vue a son adresse, donc le bouton Précédent du navigateur marche ---- */
function dessiner() {
  if (!S.etat.pseudo) { entete(); return accueil.accueil(); }
  if (!pret()) { entete(); return accueil.lecture(); }
  if (S.vue === 'partie') S.cadence = S.partie.disc;
  if (!S.etat.disc[S.cadence]) S.cadence = CADENCES.find(c => S.etat.disc[c]);
  entete();
  VUES[S.vue].dessiner();
  if (!S.etat.stockfish) $('#vue > .wrap').insertAdjacentHTML('afterbegin', accueil.sansStockfish());
}

function aller(vue, {haut = true, tout = false} = {}) {
  S.vue = vue;
  const suite = {partie: S.partie?.id, parties: parties.liste.cadence || 'toutes', reglages: 'joueur'}[vue] || S.cadence, adresse = `#${vue}-${suite}`;
  if (adresse !== location.hash) history.pushState(null, '', adresse);
  dessiner();
  const y = $('nav').offsetTop;
  if (haut && (tout || scrollY > y)) scrollTo(0, y);
}

async function lireAdresse() {
  const [vue, suite] = location.hash.slice(1).split('-');
  S.vue = VUES[vue] ? vue : 'parties';
  if (S.vue === 'partie' && S.partie?.id !== suite) {
    try { await partie.ouvrir(suite); } catch { S.vue = 'parties'; }
  }
  if (S.vue === 'parties') parties.liste.cadence = S.etat.disc?.[suite] ? suite : null;
  else if (S.etat.disc?.[suite]) S.cadence = suite;
  dessiner();
}

/* ---- les nouvelles parties ---- */
const PAUSE = 20000;      // entre deux recherches automatiques, en millisecondes
let derniere = 0, rappel;

async function actualiser(discret) {
  if ($('#maj').disabled) return;
  clearTimeout(rappel);
  const bouton = $('#maj'), avant = S.etat.disc;
  bouton.disabled = true;
  bouton.classList.add('va');
  info('Je demande tes nouvelles parties à chess.com…');
  try {
    const {nouvelles, attendue} = await api('/api/actualiser', {});
    await relire();
    if (nouvelles && !discret) {
      Object.assign(parties.liste, {cadence: null, resultat: 'tout'});
      aller('parties');
    } else if (nouvelles) ['partie', 'reglages'].includes(S.vue) ? entete() : dessiner();
    if (attendue) rappel = setTimeout(() => actualiser(true), 3 * PAUSE);
    info(attendue ? 'Ta partie est finie, mais chess.com ne l’a pas encore publiée. Je la guette, elle s’affichera toute seule.' : nouvelles ? nouveautes(nouvelles, avant) : discret ? '' : `Rien de nouveau sur chess.com. Ta dernière partie : ${quand(S.etat.liste[0].fin)}.`);
  } catch (e) {
    info(e.message);
  } finally {
    derniere = Date.now();
    bouton.disabled = false;
    bouton.classList.remove('va');
  }
}

function nouveautes(n, avant) {
  const communes = CADENCES.filter(c => S.etat.disc[c] && avant[c]), apres = S.etat.disc;
  const elos = communes.filter(c => avant[c].elo !== apres[c].elo).map(c => `${NOMS[c]} : ${avant[c].elo} → ${apres[c].elo}`);
  const passes = communes.filter(c => apres[c].prochain > avant[c].prochain).map(c => ` Palier ${apres[c].prochain - 100} passé en ${c} ! Le prochain est ${apres[c].prochain}.`);
  return `${pluriel(n, 'nouvelle partie', 'nouvelles parties')}. ${elos.length ? elos.join(', ') + '.' : 'Ton Elo n’a pas changé.'}${passes.join('')}`;
}

/* ---- les analyses ---- */
let attendue = null;      // la partie que tu viens de demander : elle s'ouvre toute seule une fois prête
let arretees = false;     // tu as cliqué sur « Arrêter »

function suivre() {
  parties.suivre({
    avancee: () => info(),
    changement: () => { if (S.vue === 'parties' || !S.etat.disc[S.cadence].n) dessiner(); else entete(); },
    fin: async erreur => {
      const id = attendue;
      attendue = null;
      if (erreur) { await relire(); dessiner(); return info(erreur); }
      if (id && S.vue === 'parties') { await partie.ouvrir(id); return aller('partie', {tout: true}); }
      if (['parties', 'bilan', 'erreurs', 'palier'].includes(S.vue)) dessiner();
      if (arretees) return info('Analyses arrêtées. Les parties déjà prêtes sont gardées.');
      info(S.tache.faites > 1 ? 'Tes analyses sont prêtes.' : S.tache.faites ? 'Ton analyse est prête dans « Mes parties ».' : '');
    },
  }).catch(e => { S.tache = {file: [], faites: 0}; dessiner(); info(e.message); });
}

async function demander(demande) {
  try {
    const seule = demande.id && !S.tache.file.length;
    S.tache = await api('/api/analyser', demande);
    arretees = false;
    attendue = seule ? demande.id : null;
    if (demande.id) info(); else dessiner();
    suivre();
  } catch (e) {
    info(e.message);
  }
}

/* ---- les clics et le clavier ---- */
async function clic(e) {
  const b = e.target.closest('button');
  if (!b || b.disabled) return;
  const q = b.dataset;
  if (b.id === 'maj') return actualiser();
  if (b.id === 'roue') return aller('reglages', {tout: true});
  if (b.id === 'arreter') { arretees = true; S.tache = await api('/api/arreter', {}); return; }
  if (b.id === 'installe') return verifierStockfish(b);
  if (b.id === 'relire') { await api(S.etat.liste ? '/api/actualiser' : '/api/lire', {}); return attendreLecture(); }
  if (b.id === 'autre') { S.etat.pseudo = null; return dessiner(); }
  if (b.id === 'retour') return revenirALaListe();
  if (q.lot !== undefined) return demander(q.lot ? {cadence: q.lot} : {});
  if (q.cadence) return changerDeCadence(q.cadence);
  if (q.vue) {
    if (q.vue === 'palier' && S.vue !== 'palier') S.cadence = cap().cadence || S.cadence;
    aller(q.vue);
    return $(`#onglets [data-vue=${q.vue}]`).focus({preventScroll: true});
  }
  if (q.partie) {
    if (S.etat.liste.find(p => p.id === q.partie).t == null) return demander({id: q.partie});
    try {
      await partie.ouvrir(q.partie, q.au === undefined ? null : +q.au);
      return aller('partie', {tout: true});
    } catch (erreur) { return info(erreur.message); }
  }
  VUES[S.vue]?.clic?.(b, q);
}

function changerDeCadence(c) {
  erreurs.toutes();
  S.cadence = c;
  if (['parties', 'partie'].includes(S.vue)) {
    Object.assign(parties.liste, {cadence: S.vue === 'parties' && parties.liste.cadence === c ? null : c, limite: 40});
    aller('parties', {haut: false});
  } else aller(['ouverture', 'reglages'].includes(S.vue) ? 'bilan' : S.vue, {haut: false});
  $(`#tuiles [data-cadence=${c}]`).focus({preventScroll: true});
}

function revenirALaListe() {
  const id = S.partie.id;
  aller('parties');
  const ligne = $('#p' + id);
  if (!ligne) return;
  ligne.scrollIntoView({block: 'center'});
  ligne.focus({preventScroll: true});
}

async function verifierStockfish(bouton) {
  bouton.disabled = true;
  const {stockfish} = await api('/api/stockfish', {});
  await relire();
  dessiner();
  info(stockfish ? 'Stockfish est prêt.' : 'Stockfish reste introuvable. Vérifie l’installation, puis réessaie.');
}

document.addEventListener('click', e => clic(e).catch(erreur => info(erreur.message)));

document.addEventListener('submit', async e => {
  if (e.target.id !== 'joueur') return;
  e.preventDefault();
  const avant = S.etat.pseudo;
  if (!await accueil.envoyer(e.target)) return;
  if (!pret()) return attendreLecture();
  if (avant !== S.etat.pseudo) Object.assign(parties.liste, {cadence: null, resultat: 'tout'});
  aller('parties');
  scrollTo(0, 0);      // le message est en haut de la page
  info('Réglages enregistrés.');
});

document.addEventListener('keydown', e => {
  const sens = {ArrowRight: 'plus', ArrowLeft: 'moins'}[e.key];
  if (!sens || e.metaKey || e.ctrlKey || e.altKey || e.target.closest('#onglets, input') || !VUES[S.vue]?.avancer) return;
  VUES[S.vue].avancer(sens);
  e.preventDefault();
});

let retard;
addEventListener('resize', () => {
  clearTimeout(retard);
  retard = setTimeout(() => {
    bilan.courbe();
    if (S.vue === 'partie' && S.partie && $('#graphique')) { partie.graphique(); partie.montrerCoup(); }
  }, 120);
});
// Tu reviens sur la page après une partie : le coach va la chercher sans que tu cliques.
document.addEventListener('visibilitychange', () => { if (!document.hidden && pret() && Date.now() - derniere > PAUSE) actualiser(true); });
addEventListener('popstate', () => lireAdresse());

/* ---- le démarrage ---- */
async function attendreLecture() {
  while (true) {
    await relire();
    dessiner();
    if (pret() || !S.etat.lecture || S.etat.lecture.erreur) break;
    await new Promise(suite => setTimeout(suite, 500));
  }
  if (!pret()) return;
  S.cadence = cap().cadence || S.cadence;
  aller('parties', {haut: false});
  info('Tes parties sont là.');
}

(async () => {
  try {
    await relire();
    if (!pret()) {
      info('');
      dessiner();
      if (S.etat.pseudo) { if (!S.etat.lecture) await api(S.etat.liste ? '/api/actualiser' : '/api/lire', {}); await attendreLecture(); }
      return;
    }
    S.cadence = cap().cadence || S.cadence;
    S.tache = await api('/api/tache');
    await lireAdresse();
    if (S.tache.file.length) suivre();
    await actualiser(true);
  } catch (e) {
    info(e.message);
  }
})();
