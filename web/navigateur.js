// La version pour navigateur : rien à installer pour s'en servir. Cette page lance le coach à côté d'elle (travail.js), et propose d'en faire une application.
import {$, S, brancher, poser} from './commun.js';

/* ---- les échanges avec le coach ---- */
const coach = new Worker('travail.js', {type: 'module'}), attentes = new Map();
let numero = 0;

const patience = setTimeout(() => poser($('#vue'), `<div class="wrap etroit"><h1>Le coach se prépare</h1>
  <p>La première fois, il télécharge ce qu’il lui faut : 16 Mo. Ensuite, il s’ouvre en quelques secondes, même sans connexion.</p></div>`), 1500);

coach.onmessage = ({data}) => {
  clearTimeout(patience);
  attentes.get(data.numero)(data);
  attentes.delete(data.numero);
};
coach.onerror = () => {
  clearTimeout(patience);
  for (const suite of attentes.values()) suite({ok: false, texte: '{"erreur": "Le coach n’a pas pu démarrer. Recharge la page, ou essaie avec une version récente de Chrome ou d’Edge."}'});
  attentes.clear();
};
brancher((chemin, corps) => new Promise(suite => {
  attentes.set(++numero, suite);
  coach.postMessage({numero, chemin, corps});
}));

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

/* ---- l'installation ---- */
const agent = navigator.userAgent, mobile = /Android|iPhone|iPad/.test(agent) || /Mac/.test(agent) && navigator.maxTouchPoints > 1;
const installee = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
const INSTALLER = `<b>Installe le coach sur ton ${mobile ? 'téléphone' : 'ordinateur'}.</b> Il aura son icône et sa propre fenêtre.`;
const SAFARI = `<b>Installe le coach sur ton ${mobile ? 'téléphone' : 'Mac'}.</b> ${mobile ? 'Touche le bouton Partager, puis « Sur l’écran d’accueil ».' : 'Dans le menu Fichier, choisis « Ajouter au Dock ».'}
  Sans cela, Safari efface tes analyses après une semaine sans visite.`;
const FIREFOX = '<b>Pour installer le coach comme une application,</b> ouvre cette page dans Chrome ou Edge. Tu peux aussi t’en servir ici.';
let invitation;      // ce que donnent les navigateurs qui n'ont pas encore navigator.install()

$('.tete').insertAdjacentHTML('afterend', `<div class="boite rangee" id="installer" hidden>
  <p></p><button type="button" class="b1" id="poser">Installer</button><button type="button" class="b2" id="refuser">Non merci</button></div>`);

function proposer(texte, bouton = false) {
  if (installee || localStorage.getItem('installer') === 'non') return;
  poser($('#installer p'), texte);
  $('#poser').hidden = !bouton;
  $('#installer').hidden = false;
}

function ranger() {
  localStorage.setItem('installer', 'non');
  $('#installer').hidden = true;
}

if (navigator.install) proposer(INSTALLER, true);
else if (/Firefox/.test(agent) && !mobile) proposer(FIREFOX);
else if (/Safari/.test(agent) && !/Chrom|CriOS|FxiOS|EdgiOS/.test(agent)) proposer(SAFARI);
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
