// L'accueil d'un nouveau joueur, la première lecture de ses parties, les réglages et l'aide pour installer Stockfish.
import {$, S, api, navigateur, poser, propre, relire, telephone} from './commun.js';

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

export function accueil() {
  poser($('#vue'), `<div class="wrap etroit">
    <h1>Bienvenue</h1>
    <p>Donne ton pseudo chess.com. Le coach lit tes parties publiques, Stockfish cherche tes erreurs, et tout reste sur ton ${telephone() ? 'téléphone' : navigateur() ? 'appareil' : 'ordinateur'}. Aucun mot de passe n’est demandé.</p>
    ${formulaire('', [], 'Commencer')}</div>`);
  if (!matchMedia('(pointer: coarse)').matches) $('#pseudo').focus();      // au doigt, le clavier sortirait tout seul et ferait glisser la page
}

// Stockfish est sous licence GPL : quand on le fournit, on dit où est sa licence et où est son code.
const fourni = (version, code) => `${version} est fourni avec le coach. C’est un logiciel libre : voici <a href="licences.txt" target="_blank">les licences</a>
  et <a href="${code}" target="_blank" rel="noopener">son code source</a>.`;

function stockfish() {
  if (telephone()) return fourni('Stockfish 17.1', 'https://github.com/official-stockfish/Stockfish/tree/sf_17.1');
  if (navigateur()) return fourni('Stockfish 19, dans sa version légère pour navigateur,', 'https://github.com/nmrugg/stockfish.js/tree/v19.0.2');
  return S.etat.stockfish ? 'Installé. Le coach peut analyser tes parties.' : 'Introuvable pour l’instant. L’aide est en haut de la page.';
}

const donnees = () => telephone() ? 'Dans l’application, sur ton téléphone. Si tu la désinstalles, elles s’effacent.'
  : navigator.standalone ? 'Dans le coach, sur ton appareil. Si tu supprimes son icône de l’écran d’accueil, elles s’effacent.'      // un iPhone ou un iPad
  : navigateur() ? 'Sur ton appareil, gardées par ce navigateur. Si tu effaces les données du site, elles s’effacent aussi.'
  : 'Dans le dossier « donnees » du coach, sur ton ordinateur.';

export function reglages() {
  const e = S.etat;
  poser($('#vue'), `<div class="wrap etroit">
    <h1>Réglages</h1>
    ${formulaire(e.pseudo, e.exclus, 'Enregistrer')}
    <div class="bx"><h2>Où sont tes données ?</h2>
      <p>${donnees()} Chaque joueur a ses propres données : tu peux changer de pseudo, puis revenir, sans rien perdre.</p></div>
    <div class="bx"><h2>Stockfish</h2><p>${stockfish()}</p></div></div>`);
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

const INSTALLER = {
  android: '<p>Il est pourtant fourni avec l’application : réinstalle-la.</p>',
  mac: '<p>Sur Mac, avec <a href="https://brew.sh/fr" target="_blank" rel="noopener">Homebrew</a>, tape dans le Terminal :</p><pre>brew install stockfish</pre>',
  linux: '<p>Sur Ubuntu ou Debian, tape dans un terminal :</p><pre>sudo apt install stockfish</pre>',
  windows: `<p>Télécharge la version Windows sur <a href="https://stockfishchess.org/download/" target="_blank" rel="noopener">stockfishchess.org</a>,
    décompresse-la, puis glisse le dossier obtenu dans le dossier « moteur » du coach. Crée ce dossier s’il n’existe pas.</p>`,
};

export const sansStockfish = () => S.etat.stockfish ? '' : `<div class="boite alerte"><h2>Il manque Stockfish</h2>
  <p>C’est le moteur gratuit qui analyse tes parties. Sans lui, tu vois tes résultats, mais pas tes erreurs.</p>
  ${INSTALLER[S.etat.systeme]}
  <div><button type="button" class="b1" id="installe">C’est fait, vérifier</button></div></div>`;
