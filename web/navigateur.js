// Lance le coach à côté de la page (travail.js), et propose d'en faire une application.
import {$, S, brancher, poser} from './commun.js';

// L'application Android est une fenêtre sur ce site. Elle peut garder l'écran allumé, et donner les données de ses premières versions (MainActivity.java).
const {Telephone} = window;
const agent = navigator.userAgent, installee = Telephone || navigator.standalone || matchMedia('(display-mode: standalone)').matches;
const refuse = () => localStorage.getItem('installer') === 'non', refuser = () => localStorage.setItem('installer', 'non');

/* ---- l'installation sur iPhone et iPad ---- */
// Là, aucune page ne peut s'installer elle-même : il faut passer par le bouton Partager. L'application installée a ses propres données :
// on l'installe donc avant de commencer, et avant de rien télécharger.
const apple = agent.match(/iPhone|iPad/)?.[0] ?? (/Mac/.test(agent) && navigator.maxTouchPoints > 1 && 'iPad');      // un iPad se présente comme un Mac
if (apple && !installee && !refuse()) await guider();

async function guider() {
  const dessin = traits => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${traits}</svg>`;
  const partager = dessin('<path d="M8 10H5.500v11h13V10H16M12 15V3M8 6.500L12 2.500l4 4"/>'), derouler = dessin('<path d="M5 9l7 7 7-7"/>');
  const ajouter = dessin('<rect x="3.500" y="3.500" width="17" height="17" rx="4"/><path d="M12 8v8M8 12h8"/>');
  const version = parseFloat(agent.match(/Version\/(\S+) (?:Mobile\/\S+ )?Safari\/\S+$/)?.[1]);      // celle de Safari : les autres navigateurs se présentent autrement
  const menu = dessin(version < 27 ? '<path stroke-width="3" d="M5 12h.01M12 12h.01M19 12h.01"/>' : '<path d="M4 6.500h16M4 12h16M4 17.500h11"/>');
  const debut = !/Safari/.test(agent) ? 'Ouvre d’abord cette page dans Safari.' : !version ? `Touche le bouton Partager ${partager} de ton navigateur.`
    : apple === 'iPad' ? `Touche ${partager} en haut de l’écran.` : version < 26 ? `Touche ${partager} en bas de l’écran.`
    : `Touche ${menu} à côté de l’adresse, puis ${partager} « Partager ».`;
  $('#info').textContent = '';
  poser($('#vue'), `<div class="wrap etroit">${version < 16.4 ? `<h1>Ton ${apple} doit être mis à jour</h1>
    <p>Le coach a besoin d’iOS 16.4, ou d’une version plus récente. La mise à jour se fait dans Réglages, Général, puis Mise à jour logicielle.</p>`
    : `<h1>Installe le coach sur ton ${apple}</h1>
    <ol class="guide"><li><p>${debut}</p></li>
      <li><p>${version >= 27 ? `Touche ${derouler} « En voir plus », puis` : 'Fais défiler la liste, puis choisis'} ${ajouter} « Sur l’écran d’accueil ».</p></li>
      <li><p>Touche « Ajouter ».</p></li></ol>
    <p>C’est tout : ouvre « Coach échecs » depuis ton écran d’accueil.</p>
    <div><button type="button" class="b2" id="continuer">Continuer sans installer</button></div>
    <p class="sm mut">Dans ce cas, tes analyses s’effacent après une semaine sans visite.</p>`}</div>`);
  await new Promise(suite => $('#continuer')?.addEventListener('click', suite));      // un appareil trop ancien s'arrête là
  refuser();
  $('#vue').replaceChildren();
}

// Dans l'application installée, un texte ouvert à part remplirait l'écran, sans bouton pour revenir : les licences s'affichent sous leur lien.
addEventListener('click', async e => {
  const lien = (navigator.standalone || Telephone) && e.target.closest('[href="licences.txt"]');
  if (!lien) return;
  e.preventDefault();
  const texte = document.createElement('pre');
  texte.style.whiteSpace = 'pre-wrap';
  lien.closest('p').after(texte);
  lien.replaceWith(lien.textContent);
  texte.textContent = await (await fetch(lien.href)).text();
});

/* ---- les échanges avec le coach ---- */
const coach = new Worker('travail.js', {type: 'module'}), attentes = new Map();
coach.postMessage({anciennes: Telephone?.anciennes()});
let numero = 0, perdu = false;      // perdu : il n'a pas démarré, il ne répondra à rien

// Sa première réponse se fait attendre : la page dit pourquoi, puis propose de relancer. L'application installée sur un iPhone n'a pas de bouton pour cela.
let patience = setTimeout(() => {
  poser($('#vue'), `<div class="wrap etroit"><h1>Le coach se prépare</h1>
    <p>La première fois, il télécharge ce qu’il lui faut : 8 Mo. Ensuite, il s’ouvre en quelques secondes, même sans connexion.</p></div>`);
  patience = setTimeout(() => {
    $('#vue .wrap').insertAdjacentHTML('beforeend', `<p>C’est plus long que d’habitude. Si ta connexion est bonne, relance-le.</p>
      <div><button type="button" class="b1" id="relancer">Relancer</button></div>`);
    $('#relancer').onclick = () => location.reload();
  }, 25000);
}, 1500);

function panne(detail = '') {
  clearTimeout(patience);
  if (!S.etat) $('#vue').replaceChildren();      // il ne se prépare plus
  const suite = [`Vérifie ta connexion, puis ${Telephone || apple && installee ? 'ferme-le et rouvre-le' : 'recharge la page'}.`,
    apple ? 'Il lui faut au moins iOS 16.4.' : !Telephone && 'Sinon, essaie avec une version récente de Chrome ou d’Edge.', detail && `(${detail})`];
  return {ok: false, texte: JSON.stringify({erreur: `Le coach n’a pas pu démarrer. ${suite.filter(Boolean).join(' ')}`})};
}

coach.onmessage = ({data}) => {
  if (data.reprises) return Telephone.oublier();
  clearTimeout(patience);
  attentes.get(data.numero)(data.panne ? panne(data.panne) : data);
  attentes.delete(data.numero);
};
coach.onerror = () => {
  perdu = !S.etat;
  for (const suite of attentes.values()) suite(panne());
  attentes.clear();
};
brancher(async (chemin, corps) => {
  if (perdu) return panne();
  const analyses = ['/api/analyser', '/api/tache', '/api/arreter'].includes(chemin);
  if (chemin === '/api/analyser') allumer(true);      // sans attendre la réponse : le navigateur n'accepte que juste après un clic
  const reponse = await new Promise(suite => {
    attentes.set(++numero, suite);
    coach.postMessage({numero, chemin, corps});
  });
  if (analyses) allumer(JSON.parse(reponse.texte).file?.length > 0);
  return reponse;
});

// L'écran reste allumé pendant les analyses : un téléphone en veille arrête tout.
let ecran;      // la demande en cours. Le navigateur y met fin quand on quitte la page : au retour, il en faut une autre
function allumer(oui) {
  Telephone?.allumer(oui);
  if (oui && !document.hidden) ecran ??= navigator.wakeLock?.request('screen').catch(() => {});
  else {
    ecran?.then(demande => demande?.release());
    ecran = undefined;
  }
}
document.addEventListener('visibilitychange', () => allumer(false));

/* ---- une seule fenêtre à la fois ---- */
// Deux coachs en même temps écraseraient leurs données : la dernière fenêtre ouverte prend la main.
navigator.locks.request('coach', {steal: true}, () => new Promise(() => {})).catch(() => {
  coach.terminate();
  clearTimeout(patience);
  S.etat = null;
  for (const cache of ['nav', '#actions', '#contre', '#installer']) $(cache).hidden = true;
  for (const vide of ['#tuiles', '#info']) $(vide).replaceChildren();
  poser($('#vue'), `<div class="wrap etroit"><h1>Le coach est ouvert dans une autre fenêtre</h1>
    <p>Tu peux fermer celle-ci.</p><div><button type="button" class="b1" id="ici">Continuer ici</button></div></div>`);
  $('#ici').onclick = () => location.reload();
});

/* ---- l'installation ailleurs ---- */
const INSTALLER = `<b>Installe le coach sur ton ${/Android/.test(agent) ? 'téléphone' : 'ordinateur'}.</b> Il aura son icône et sa propre fenêtre.`;
const SAFARI = '<b>Installe le coach sur ton Mac.</b> Dans le menu Fichier, choisis « Ajouter au Dock ». Sans cela, Safari efface tes analyses après une semaine sans visite.';
const FIREFOX = '<b>Pour installer le coach comme une application,</b> ouvre cette page dans Chrome ou Edge. Tu peux aussi t’en servir ici.';
let invitation;      // ce que donnent les navigateurs qui n'ont pas encore navigator.install()

$('.tete').insertAdjacentHTML('afterend', `<div class="boite rangee" id="installer" hidden>
  <p></p><button type="button" class="b1" id="poser">Installer</button><button type="button" class="b2" id="refuser">Non merci</button></div>`);

function proposer(texte, bouton = false) {
  if (installee || apple || refuse()) return;
  poser($('#installer p'), texte);
  $('#poser').hidden = !bouton;
  $('#installer').hidden = false;
}

function ranger() {
  refuser();
  $('#installer').hidden = true;
}

if (navigator.install) proposer(INSTALLER, true);
else if (/Firefox/.test(agent) && !/Android/.test(agent)) proposer(FIREFOX);
else if (/Safari/.test(agent) && !/Chrom/.test(agent)) proposer(SAFARI);
addEventListener('beforeinstallprompt', e => {
  e.preventDefault();
  invitation = e;
  proposer(INSTALLER, true);
});
addEventListener('appinstalled', ranger);
$('#refuser').onclick = ranger;
$('#poser').onclick = async () => {
  try {
    if (navigator.install) await navigator.install();
    else if ((await invitation.prompt()).outcome !== 'accepted') return;
    ranger();
  } catch (erreur) {
    if (erreur.name !== 'AbortError') poser($('#installer p'), 'L’installation n’a pas marché ici. Cherche « Installer » dans le menu de ton navigateur.');
  }
};

/* ---- le démarrage ---- */
await import('./app.js');
navigator.serviceWorker?.register('sw.js').catch(console.warn);      // le site reste sur l'appareil (sw.js)
if (!/Firefox/.test(agent)) navigator.storage?.persist?.();      // que le navigateur n'efface pas ses données pour gagner de la place. Firefox poserait une question
