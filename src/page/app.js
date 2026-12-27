// Le chef d'orchestre : l'en-tête, la navigation, les clics et les nouvelles parties. Chaque vue a son propre fichier.
import {$, $$, CADENCES, NOMS, S, analyseEnCours, api, cap, heure, icone, pause, pluriel, poser, quand, relire} from './commun.js';
import {dessin} from './pieces.js';
import * as accueil from './accueil.js';
import * as analyses from './analyses.js';
import * as bilan from './bilan.js';
import * as erreurs from './erreurs.js';
import * as ouverture from './ouverture.js';
import * as palier from './palier.js';
import * as partie from './partie.js';
import * as parties from './parties.js';

// Les polices arrivent après la page : une connexion lente ne retarde pas l'affichage.
document.head.append(Object.assign(document.createElement('link'), {
  rel: 'stylesheet', href: 'https://fonts.googleapis.com/css2?family=Montserrat:wght@600;700;800&family=Open+Sans:wght@400;600;700&display=swap'}));

const VUES = {analyses, parties, partie, bilan, erreurs, palier, ouverture, reglages: {dessiner: accueil.reglages}};
const ONGLETS = [['parties', 'Mes parties'], ['bilan', 'Mon bilan'], ['erreurs', 'M’entraîner'], ['palier', 'Prochain palier'], ['ouverture', 'Mon ouverture']];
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
const cadenceActive = () => ({parties: parties.liste.cadence, partie: S.partie?.disc, ouverture: null, reglages: null, analyses: null})[S.vue] ?? (['bilan', 'erreurs', 'palier'].includes(S.vue) ? S.cadence : null);

// Le chemin vers le prochain palier, sur une rangée d'échiquier : le pion avance d'une case tous les 14 points environ, et devient Dame à 100.
function piste(points) {
  const ici = Math.max(0, Math.min(6, Math.floor(points * 7 / 100)));
  return `<span class="piste" aria-hidden="true">${[...Array(8).keys()].map(i => `<i${i < ici ? ' class="fait"' : ''}>${i === ici ? dessin('P') : i === 7 ? dessin('Q') : ''}</i>`).join('')}</span>`;
}

function tuile(c, but, active) {
  const d = S.etat.disc[c], manque = pluriel(d.prochain - d.elo, 'point');
  return `<button type="button" data-cadence="${c}" aria-pressed="${c === active}">
    <span class="tn">${icone(c)}${NOMS[c]} <small>${d.controle}</small></span><span class="num">${d.elo}</span>
    <span class="tv">${d.score.n ? `<b>${d.score.pct} %</b> de victoires` : ''}</span>
    ${piste(d.elo - d.prochain + 100)}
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
    `<button type="button" role="tab" data-vue="${v}" aria-selected="${v === S.vue || v === 'parties' && S.vue === 'partie' || v === 'bilan' && S.vue === 'analyses'}">${nom}</button>`).join('');
  const onglets = $('#onglets'), actif = $('[aria-selected=true]', onglets);
  if (actif) onglets.scrollLeft = actif.offsetLeft - onglets.offsetLeft - 40;
  info(message);
}

/* ---- la navigation : chaque vue a son adresse, donc le bouton Précédent du navigateur marche ---- */
function dessiner() {
  if (!S.etat.pseudo) { entete(); return accueil.accueil(); }
  if (!pret()) { entete(); return accueil.lecture(); }
  if (S.vue === 'partie') S.cadence = S.partie.disc;
  else partie.fermer();
  if (!S.etat.disc[S.cadence]) S.cadence = CADENCES.find(c => S.etat.disc[c]);
  entete();
  VUES[S.vue].dessiner();
}

function aller(vue, {haut = true, tout = false} = {}) {
  S.vue = vue;
  const suite = {partie: S.partie?.id, parties: parties.liste.cadence || 'toutes', reglages: 'joueur', analyses: 'plus'}[vue] || S.cadence, adresse = `#${vue}-${suite}`;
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

/* ---- les nouvelles parties : la page dit quand tu reviens, le serveur sait quand demander quoi à chess.com (guet.py) ---- */
const ABSENCE = 45000, REESSAI = 30000;      // en millisecondes : l'absence après laquelle tu as pu finir une partie, et l'attente après une coupure
let enCours = false, rappel, manque = false;      // manque : l'heure du rappel est passée pendant que tu étais ailleurs
let parClic = false;      // tu as cliqué sur « Actualiser » : le bouton charge jusqu'à ce que chess.com réponde du neuf
let touchee = false;      // touchee : tu te sers de la page depuis le début de la recherche, elle ne change donc pas de vue toute seule

async function chercher(motif) {
  if (enCours || !S.etat?.liste) return;
  enCours = true;
  manque = false;
  clearTimeout(rappel);
  if (motif !== 'rappel') {
    [parClic, touchee] = [parClic || motif === 'clic', false];
    info('Je regarde si tu as une nouvelle partie…');
  }
  let attente = REESSAI;
  tourner(true);
  try {
    const r = await api('/api/actualiser', {motif});
    if (r.dans > 10 && r.etat === 'attente') {      // le dernier regard date de moins d'une minute
      info(`${S.etat.maj ? `À jour à ${heure(S.etat.maj)}. ` : ''}Je regarde de nouveau dans moins d’une minute.`);
      tourner(parClic);
    } else if (r.etat !== 'attente') {
      const nouvelles = await arrivees();
      expliquer(r);
      if (!nouvelles) info(r.etat === 'copies' ? `Je cherche ta partie. chess.com me fait attendre jusqu’à ${arrivee(r)}.` : parClic ? `Rien de nouveau sur chess.com. Ta dernière partie : ${quand(S.etat.liste[0].fin)}.` : '');
      parClic &&= !nouvelles && r.etat === 'copies';
      tourner(parClic);
    }
    attente = r.dans * 1000;
  } catch (e) {
    tourner(false);
    info(e.message);
  }
  enCours = false;
  if (attente) rappel = setTimeout(() => { if (document.hidden) manque = true; else chercher('rappel'); }, attente);
}

function tourner(oui) {
  $('#maj').disabled = oui;
  $('#maj').classList.toggle('va', oui);
}

// Relit l'état du coach, et montre les parties qui viennent d'arriver. Rend leur nombre.
async function arrivees() {
  const {liste, disc} = S.etat, connues = new Set(liste.map(p => p.id));
  await relire();
  const n = S.etat.liste.filter(p => !connues.has(p.id)).length;
  if (!n) return 0;
  if (!touchee && S.vue !== 'reglages') {
    Object.assign(parties.liste, {cadence: null, resultat: 'tout'});
    aller('parties', {haut: false});
    scrollTo(0, 0);
  } else if (['partie', 'reglages', 'erreurs', 'ouverture'].includes(S.vue)) entete();      // tu lis, ou tu joues : rien ne bouge
  else dessiner();
  info(nouveautes(n, disc));
  analyserToutSeul();
  return n;
}

// chess.com redonne les mêmes listes pendant une demi-heure. D'ici là, ta partie se trouve dans celle de ton adversaire.
const arrivee = r => heure(60 * Math.ceil(Date.now() / 60000 + r.dans / 60));
function expliquer(r) {
  $('#contre').hidden = r.etat !== 'copies';
  if (r.etat !== 'copies') return;
  poser($('#copies'), `${r.finie ? `Ta partie finie à ${heure(r.finie)} s’affichera` : 'Si tu viens d’en finir une, elle s’affichera'} toute seule à ${arrivee(r)}.
    L’attente vient de chess.com, pas du coach : après chaque demande, il redonne la même liste pendant environ 30 minutes. Pour voir ta partie tout de suite, écris le pseudo de ton adversaire.`);
}

async function chercherContre(form) {
  const bouton = $('button', form), echec = $('#echec');
  bouton.disabled = true;
  echec.textContent = '';
  try {
    await api('/api/contre', {pseudo: form.adversaire.value});
    touchee = false;
    if (await arrivees()) {
      clearTimeout(rappel);
      parClic = false;
      tourner(false);
      form.reset();
      form.hidden = true;
    } else echec.textContent = 'Je ne vois pas de nouvelle partie contre ce joueur. Vérifie son pseudo.';
  } catch (e) {
    echec.textContent = e.message;
  }
  bouton.disabled = false;
}

function nouveautes(n, avant) {
  const communes = CADENCES.filter(c => S.etat.disc[c] && avant[c]), apres = S.etat.disc;
  const elos = CADENCES.filter(c => apres[c] && apres[c].elo !== avant[c]?.elo).map(c => `${NOMS[c]} : ${avant[c] ? avant[c].elo + ' → ' : ''}${apres[c].elo}`);
  const passes = communes.filter(c => apres[c].prochain > avant[c].prochain).map(c => ` Palier ${apres[c].prochain - 100} passé en ${c} ! Le prochain est ${apres[c].prochain}.`);
  return `${pluriel(n, 'nouvelle partie', 'nouvelles parties')}. ${elos.length ? elos.join(', ') + '.' : 'Ton Elo n’a pas changé.'}${passes.join('')}`;
}

/* ---- les analyses ---- */
let attendue = null;      // la partie que tu viens de demander : elle s'ouvre toute seule une fois prête
let arretees = false;     // tu as cliqué sur « Arrêter »
const tentees = new Set();      // les parties que la page a déjà essayé d'analyser toute seule
let retenue = false;            // rien ne doit démarrer pendant un changement de joueur

function suivre() {
  parties.suivre({
    avancee: () => { if (!S.discrete) info(); if (S.vue === 'analyses') analyses.avancee(); },
    changement: () => { if (['parties', 'analyses'].includes(S.vue) || !S.etat.disc[S.cadence].n) dessiner(); else entete(); },
    fin: async erreur => {
      const id = attendue, seule = S.discrete;
      attendue = null;
      S.discrete = false;
      if (erreur) await relire();
      if (seule) {
        if (['parties', 'analyses', 'bilan', 'palier'].includes(S.vue) || S.vue === 'erreurs' && !$('#exercice')) dessiner();      // ailleurs, tu lis ou tu joues
        return erreur ? undefined : analyserToutSeul();      // chess.com ne répond peut-être plus : les suivantes attendront
      }
      if (id && S.vue === 'parties' && S.etat.liste.find(p => p.id === id).t != null) {      // même arrêtée en route, une ancienne analyse s'ouvre
        await partie.ouvrir(id);
        aller('partie', {tout: true});
        return erreur && info(erreur);
      }
      if (erreur) { dessiner(); return info(erreur); }
      if (['parties', 'analyses', 'bilan', 'erreurs', 'palier'].includes(S.vue)) dessiner();
      if (!arretees) analyserToutSeul();
      if (arretees) return info('Analyses arrêtées. Les parties déjà prêtes sont gardées.');
      const ratees = S.tache.sautees ? ` ${pluriel(S.tache.sautees, 'partie illisible a été sautée', 'parties illisibles ont été sautées')}.` : '';
      info(S.tache.faites > 1 ? `Tes analyses sont prêtes.${ratees}` : S.tache.faites ? 'Ton analyse est prête dans « Mes parties ».' : '');
    },
  }).catch(e => { S.tache = {file: [], faites: 0}; dessiner(); info(e.message); });
}

// Une nouvelle partie s'analyse dès que tu regardes le coach, sans que tu cliques. Une à la fois : si tu pars, il y a peu à refaire.
const tactile = matchMedia('(pointer: coarse)').matches, present = () => !document.hidden && (tactile || document.hasFocus());      // un téléphone ne montre qu'une chose à la fois
function analyserToutSeul() {
  if (!S.etat?.auto || !pret() || S.tache.file.length || S.discrete || retenue || !present()) return;
  const p = S.etat.liste.find(p => p.neuf && p.t == null && !p.hors && !tentees.has(p.id));
  if (p) demander({id: p.id}, true);
}
async function laisserTomber() {
  if (!S.discrete || !S.tache.file.length) return;
  tentees.delete(S.tache.file[0]);
  S.tache = await api('/api/arreter', {});
}
// Pour ce que le coach refuse pendant une analyse : celle que la page a lancée s'arrête, et repart après.
async function sansAnalyse(action) {
  retenue = true;
  try {
    await laisserTomber();
    while (S.discrete || !S.tache.file.length && (await api('/api/tache')).occupe) await pause(50);
    await action();
  } catch (e) {
    info(e.message);
  }
  retenue = false;
  analyserToutSeul();
}

async function demander(demande, toutSeul = false) {
  try {
    if (toutSeul) tentees.add(demande.id);
    else if (S.discrete && S.tache.file[0] !== demande.id) await laisserTomber();      // ce que tu demandes passe avant
    S.discrete = toutSeul;
    const seule = demande.id && !toutSeul && S.tache.file.every(id => id === demande.id);
    S.tache = await api('/api/analyser', demande);
    arretees = false;
    attendue = seule ? demande.id : null;
    if (toutSeul) return suivre();
    if (demande.id) info(); else dessiner();
    suivre();
  } catch (e) {
    S.discrete = false;
    info(e.message);
  }
}

/* ---- les clics et le clavier ---- */
async function clic(e) {
  const b = e.target.closest('button');
  if (!b || b.disabled) return;
  const q = b.dataset;
  if (b.id === 'maj') return chercher('clic');
  touchee = true;
  if (b.id === 'roue') return aller('reglages', {tout: true});
  if (b.id === 'arreter') { arretees = true; S.tache = await api('/api/arreter', {}); return; }
  if (b.id === 'relire') { if (S.etat.liste) return chercher('clic'); await api('/api/lire', {}); return attendreLecture(); }
  if (b.id === 'autre') { S.etat.pseudo = null; return dessiner(); }
  if (b.id === 'reprendre') return demander({reprendre: true});
  if (b.id === 'retour') return revenirALaListe();
  if (b.id === 'sauvegarder') return accueil.sauvegarder(b);
  if (b.id === 'ouvrir') return $('#fichier').click();
  if (q.auto) {
    await api('/api/regler', {auto: q.auto === 'true'});
    await relire();
    $$('[data-auto]').forEach(x => x.setAttribute('aria-pressed', x === b));
    return S.etat.auto ? analyserToutSeul() : laisserTomber();
  }
  if (q.lot !== undefined) return demander(q.lot ? {cadence: q.lot} : {});
  if (q.cadence) return changerDeCadence(q.cadence);
  if (q.portee) {
    await api('/api/portee', {toutes: q.portee === 'toutes'});
    await relire();
    dessiner();
    return $(`[data-portee=${q.portee}]`)?.focus({preventScroll: true});
  }
  if (q.vue) {
    if (q.vue === 'palier' && S.vue !== 'palier') S.cadence = cap().cadence || S.cadence;
    aller(q.vue);
    return $(`#onglets [data-vue=${q.vue}]`)?.focus({preventScroll: true});
  }
  if (q.partie) {
    const p = S.etat.liste.find(p => p.id === q.partie), refaire = p.vieille && S.vue === 'parties' && !analyseEnCours();
    if (p.t == null || refaire) return demander({id: q.partie});
    try {
      await partie.ouvrir(q.partie, q.au === undefined ? null : +q.au);
      return aller('partie', {tout: true});
    } catch (erreur) { return info(erreur.message); }
  }
  if (S.vue === 'analyses') {
    const demande = analyses.clic(b, q);
    return demande && demander(demande);
  }
  VUES[S.vue]?.clic?.(b, q);
}

function changerDeCadence(c) {
  erreurs.toutes();
  S.cadence = c;
  if (['parties', 'partie'].includes(S.vue)) {
    Object.assign(parties.liste, {cadence: S.vue === 'parties' && parties.liste.cadence === c ? null : c, limite: 40});
    aller('parties', {haut: false});
  } else aller(['ouverture', 'reglages', 'analyses'].includes(S.vue) ? 'bilan' : S.vue, {haut: false});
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

document.addEventListener('click', e => clic(e).catch(erreur => info(erreur.message)));

document.addEventListener('submit', async e => {
  e.preventDefault();
  if (e.target.id === 'contre') return chercherContre(e.target);
  const avant = S.etat.pseudo;
  await sansAnalyse(async () => { if (await accueil.envoyer(e.target)) await accueillir(avant, 'Réglages enregistrés.'); });
});

document.addEventListener('change', async e => {
  if (e.target.id !== 'fichier' || !e.target.files.length) return;
  const avant = S.etat.pseudo;
  await sansAnalyse(async () => {
    const dit = await accueil.restaurer(e.target.files[0]);
    e.target.value = '';      // le même fichier peut être rouvert
    if (dit) await accueillir(avant, dit);
  });
});

// Les réglages ont changé, ou une sauvegarde vient d'être ouverte. « avant » : le joueur que suivait le coach.
async function accueillir(avant, message) {
  const autre = avant !== S.etat.pseudo;
  if (autre) {      // ce que l'on attendait concernait l'autre joueur
    clearTimeout(rappel);
    parClic = false;
    tourner(false);
    $('#contre').hidden = true;
  }
  if (!pret()) return attendreLecture();
  if (autre) Object.assign(parties.liste, {cadence: null, resultat: 'tout'});
  aller('parties');
  scrollTo(0, 0);      // le message est en haut de la page
  info(message);
  if (!autre) return;
  const {length} = S.etat.liste;
  await chercher('retour');
  if (S.etat.liste.length === length) info(message);      // rien de plus important à dire
}

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') return VUES[S.vue]?.echapper?.();
  const sens = {ArrowRight: 'plus', ArrowLeft: 'moins'}[e.key];
  if (!sens || e.metaKey || e.ctrlKey || e.altKey || e.target.closest('#onglets, input') || !VUES[S.vue]?.avancer) return;
  VUES[S.vue].avancer(sens);
  touchee = true;
  e.preventDefault();
});
for (const geste of ['wheel', 'touchmove', 'input']) addEventListener(geste, () => { touchee = true; }, {passive: true});
document.addEventListener('input', e => { if (e.target.id === 'nombre') analyses.saisir(e.target); });
addEventListener('pointerdown', e => { if (e.target.closest('.bd')) touchee = true; });

let retard;
addEventListener('resize', () => {
  clearTimeout(retard);
  retard = setTimeout(() => {
    bilan.courbe();
    if (S.vue === 'partie' && S.partie && $('#graphique')) partie.graphique();
  }, 120);
});
addEventListener('popstate', () => lireAdresse());

// Tu reviens sur la page après une partie : le coach va la chercher sans que tu cliques.
let parti = document.hidden || !document.hasFocus() ? Date.now() : null;      // la page a pu s'ouvrir dans un autre onglet, ou derrière une autre fenêtre
const partir = () => {
  parti ??= Date.now();
  if (!present()) laisserTomber().catch(() => {});
};
function revenir() {
  if (parti === null || document.hidden) return;
  const absence = Date.now() - parti;
  parti = null;
  if (!S.etat?.liste) return;
  if (absence >= ABSENCE) chercher('retour');
  else if (manque) chercher('rappel');
}
const regarder = () => { revenir(); analyserToutSeul(); };
document.addEventListener('visibilitychange', () => document.hidden ? partir() : regarder());
addEventListener('blur', partir);
addEventListener('focus', regarder);

/* ---- le démarrage ---- */
async function attendreLecture() {
  while (true) {
    await relire();
    dessiner();
    if (pret() || !S.etat.lecture || S.etat.lecture.erreur) break;
    await pause(500);
  }
  if (!pret()) return;
  S.cadence = cap().cadence || S.cadence;
  aller('parties', {haut: false});
  info('Tes parties sont là.');
  analyserToutSeul();
}

(async () => {
  try {
    await relire();
    if (!S.etat.liste) {
      info('');
      dessiner();
      if (S.etat.pseudo) { if (!S.etat.lecture) await api('/api/lire', {}); await attendreLecture(); }
      return;
    }
    S.cadence = cap().cadence || S.cadence;
    S.tache = await api('/api/tache');
    await lireAdresse();
    if (S.tache.file.length) suivre();
    await chercher('retour');
    analyserToutSeul();
  } catch (e) {
    info(e.message);
  }
})();
