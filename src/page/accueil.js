// L'accueil d'un nouveau joueur, la première lecture de ses parties, les réglages et la sauvegarde.
import {$, S, api, pluriel, poser, propre, relire} from './commun.js';

const formulaire = (pseudo, exclus, bouton) => `
  <form class="form" id="joueur">
    <label for="pseudo">Ton pseudo chess.com</label>
    <input id="pseudo" name="pseudo" required minlength="3" maxlength="25" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="go" value="${propre(pseudo)}">
    <label for="exclus">Joueurs à ignorer <span class="mut">(facultatif)</span></label>
    <input id="exclus" name="exclus" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="go" aria-describedby="aide" value="${propre(exclus.join(', '))}">
    <p class="sm mut" id="aide">Un ami contre qui tu joues pour rire, par exemple. Sépare les pseudos par des virgules. Ces parties restent visibles, mais ne comptent pas dans tes statistiques.</p>
    <p class="faux" id="refus" role="alert"></p>
    <div><button class="b1">${bouton}</button></div>
  </form>`;

// Les boutons d'une sauvegarde, et ce que le coach en dit. Aucun type de fichier n'est exigé : un téléphone refuserait ceux qu'il ne connaît pas.
const boutonsSauvegarde = avant => `<div class="seg">${avant}<button type="button" class="b2" id="ouvrir">Ouvrir une sauvegarde</button></div>
  <input type="file" id="fichier" hidden><p id="garde" role="status"></p><p class="faux" id="abime" role="alert"></p>`;

export function accueil() {
  poser($('#vue'), `<div class="wrap etroit">
    <h1>Bienvenue</h1>
    <p>Donne ton pseudo chess.com. Le coach lit tes parties publiques, Stockfish cherche tes erreurs, et tout reste sur ton appareil. Aucun mot de passe n’est demandé.</p>
    ${formulaire('', [], 'Commencer')}
    <div class="bx pied"><p>Tu as déjà le coach sur un autre appareil ? Retrouve toutes tes analyses avec sa sauvegarde.</p>${boutonsSauvegarde('')}</div></div>`);
  if (!matchMedia('(pointer: coarse)').matches) $('#pseudo').focus();      // au doigt, le clavier sortirait tout seul et ferait glisser la page
}

// Stockfish est sous licence GPL : on dit où est sa licence et où est son code.
const STOCKFISH = `Stockfish 19, dans sa version légère pour navigateur, est fourni avec le coach. C’est un logiciel libre : voici <a href="licences.txt" target="_blank">les licences</a>
  et <a href="https://github.com/nmrugg/stockfish.js/tree/v19.0.2" target="_blank" rel="noopener">son code source</a>.`;

const donnees = () => navigator.standalone ? 'Dans le coach, sur ton appareil. Si tu supprimes son icône de l’écran d’accueil, elles s’effacent.'      // un iPhone ou un iPad
  : 'Sur ton appareil, gardées par ce navigateur. Si tu effaces les données du site, elles s’effacent aussi.';

export function reglages() {
  const e = S.etat;
  poser($('#vue'), `<div class="wrap etroit">
    <h1>Réglages</h1>
    ${formulaire(e.pseudo, e.exclus, 'Enregistrer')}
    <div class="bx"><h2>Où sont tes données ?</h2>
      <p>${donnees()} Chaque joueur a ses propres données : tu peux changer de pseudo, puis revenir, sans rien perdre.</p></div>
    <div class="bx"><h2>Sauvegarde</h2>
      <p>Un seul fichier contient tes parties, tes analyses et ton entraînement. Garde-le de côté, ou envoie-le sur ton ${tactile() ? 'ordinateur' : 'téléphone'} et ouvre-le là-bas dans le coach : tu y retrouves tout.
        Ouvrir une sauvegarde n’efface rien ici.</p>
      ${boutonsSauvegarde('<button type="button" class="b1" id="sauvegarder">Sauvegarder</button>')}</div>
    <div class="bx"><h2>Tes nouvelles parties</h2>
      <p>Stockfish peut les analyser dès qu’elles arrivent, tant que tu regardes le coach. Il s’arrête quand tu passes à autre chose : il ne ralentit pas la partie que tu joues.</p>
      <div class="seg" role="group" aria-label="Analyse des nouvelles parties">${[[true, 'Toutes seules'], [false, 'Quand je clique']].map(([oui, nom]) =>
        `<button type="button" data-auto="${oui}" aria-pressed="${e.auto === oui}">${nom}</button>`).join('')}</div></div>
    <div class="bx"><h2>Stockfish</h2><p>${STOCKFISH}</p></div></div>`);
}

/* ---- la sauvegarde ---- */
const tactile = () => matchMedia('(pointer: coarse)').matches;

// Prépare le fichier et l'enregistre. Sur un téléphone qui sait le faire, il s'envoie : là, un fichier enregistré est difficile à retrouver.
export async function sauvegarder(bouton) {
  bouton.disabled = true;
  poser($('#garde'), 'Je prépare ton fichier…');
  try {
    const {nom, contenu} = await api('/api/sauvegarde', {}), fichier = new File([Uint8Array.from(atob(contenu), c => c.charCodeAt(0))], nom, {type: 'application/octet-stream'});
    if (tactile() && navigator.canShare?.({files: [fichier]})) await partager(fichier);
    else telecharger(fichier);
  } catch (e) {
    poser($('#garde'), e.message);
  }
  bouton.disabled = false;
}

function telecharger(fichier) {
  const lien = Object.assign(document.createElement('a'), {href: URL.createObjectURL(fichier), download: fichier.name});
  lien.click();
  setTimeout(() => URL.revokeObjectURL(lien.href), 60000);
  poser($('#garde'), `C’est fait : « ${propre(fichier.name)} » est dans tes téléchargements.`);
}

// Le partage n'est permis que juste après un clic. Si préparer le fichier a pris trop de temps, il en faut un second.
async function partager(fichier) {
  try {
    await navigator.share({files: [fichier]});
    poser($('#garde'), 'C’est fait.');
  } catch (e) {
    if (e.name === 'AbortError') return poser($('#garde'), '');      // tu as fermé la fenêtre de partage
    poser($('#garde'), 'Ton fichier est prêt. <button type="button" class="b1" id="partager">Envoyer ou enregistrer</button>');
    $('#partager').onclick = () => partager(fichier);
  }
}

// Ajoute ici ce que contient une sauvegarde. Rend ce qu'elle a apporté, ou null.
export async function restaurer(fichier) {
  const bouton = $('#ouvrir');
  bouton.disabled = true;
  bouton.textContent = 'J’ouvre ta sauvegarde…';
  $('#abime').textContent = '';
  try {
    if (fichier.size > 5e7) throw Error('Ce fichier n’est pas une sauvegarde du coach.');
    const lecteur = new FileReader(), lu = new Promise((suite, echec) => Object.assign(lecteur, {onload: suite, onerror: () => echec(Error('Ce fichier ne peut pas être lu.'))}));
    lecteur.readAsDataURL(fichier);
    await lu;
    const {parties, analyses} = await api('/api/restaurer', {contenu: lecteur.result.split(',')[1] || ''});
    await relire();
    return parties || analyses ? `Sauvegarde ouverte : ${pluriel(parties, 'partie')} et ${pluriel(analyses, 'analyse')} en plus.` : 'Sauvegarde ouverte : tu avais déjà tout.';
  } catch (e) {
    $('#abime').textContent = e.message;
    bouton.disabled = false;
    bouton.textContent = 'Ouvrir une sauvegarde';
    return null;
  }
}

export async function envoyer(form) {
  const bouton = $('button', form), exclus = form.exclus.value.split(/[\s,;]+/).filter(Boolean);
  bouton.disabled = true;
  $('#refus').textContent = '';
  try {
    await api('/api/joueur', {pseudo: form.pseudo.value.trim(), exclus});
    await relire();
    return true;
  } catch (e) {
    $('#refus').textContent = e.message;
    return false;
  } finally {
    bouton.disabled = false;
  }
}

// Des parties, mais aucune classée : il n'y a pas d'Elo à suivre.
const sansClassee = () => poser($('#vue'), `<div class="wrap etroit"><h1>Pas encore de partie classée</h1>
    <p>${propre(S.etat.pseudo)} n’a joué que des parties amicales. Le coach suit ton Elo : joue une partie classée en bullet, en blitz ou en rapide, puis reviens ici.</p>
    <div class="seg"><button type="button" class="b1" id="relire">Regarder mes nouvelles parties</button><button type="button" class="b2" id="autre">Changer de pseudo</button></div></div>`);

// La toute première fois : le coach lit toutes tes parties, mois par mois.
export function lecture() {
  if (S.etat.liste && !S.etat.lecture) return sansClassee();
  const {fait, total, erreur} = S.etat.lecture || {fait: 0, total: 0}, part = total ? Math.round(100 * fait / total) : 0;
  poser($('#vue'), `<div class="wrap etroit"><h1>Je lis tes parties</h1>
    ${erreur ? `<p class="faux" role="alert">${propre(erreur)}</p>
      <div class="seg"><button type="button" class="b1" id="relire">Réessayer</button><button type="button" class="b2" id="autre">Changer de pseudo</button></div>`
    : `<p>${total ? `Mois ${fait} sur ${total}.` : 'Je demande la liste à chess.com.'} Cette étape n’a lieu qu’une fois.</p>
      <span class="pg" role="progressbar" aria-valuenow="${part}" aria-valuemin="0" aria-valuemax="100"><i style="width:${Math.max(3, part)}%"></i></span>`}</div>`);
}
