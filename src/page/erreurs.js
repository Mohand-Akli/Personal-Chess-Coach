// « M'entraîner » : ta dose du jour, toutes tes fautes graves, les punir à la place de ton adversaire, et finir tes parties presque gagnées (finir.js).
import {$, ETIQUETTES, REUSSIS, RYTHME, S, api, badge, choixPortee, devoiler, icone, interroger, jour, numero, patienter, pause, pluriel, poser, prevoir, proposerAnalyses} from './commun.js';
import {VERT, afficher, annoter, annuler, jouer, lire, nommer, permettre, rejouer} from './echiquier.js';
import {animer, saluer} from './animation.js';
import * as finir from './finir.js';

const FAMILLES = {
  menace: ['Tu ne vois pas sa menace', 'Son dernier coup attaque une pièce, et tu joues autre chose.'],
  cadeau: ['Tu passes à côté d’un gain', 'Une pièce, une combinaison ou un mat était là pour toi.'],
  prise: ['Tu donnes une pièce', 'Tu la poses sur une case attaquée, ou tu retires ce qui la protégeait.'],
  tactique: ['Tu subis une tactique', 'Fourchette, attaque double ou suite forcée qui gagne du matériel.'],
  roi: ['Tu oublies ton roi', 'Un mat court, ou une attaque directe contre ton roi.'],
  position: ['Ta position se dégrade', 'Rien ne tombe tout de suite, mais tes chances chutent.'],
};
const PUNISSABLES = ['menace', 'prise', 'tactique', 'roi'];      // les fautes qu'une bonne réponse punit tout de suite
const EXERCICES = {dose: ['Ta dose du jour', dose], toutes: ['Toutes tes erreurs', toutesTesErreurs], punir: ['Punis ta faute', punir], finir: ['Finis tes parties', finir.dessiner]};

let exercice = 'dose', famille = 'tout', rang = 0;
let liste = [];          // les positions de cet exercice : d'abord celles qu'il te reste à trouver
let seance = null;       // ta dose du jour, et ce que tu y as déjà répondu (/api/dose)
let montres = null;      // les coups joués sur le diagramme : de cette position à la suivante, on sait quoi animer
let demande = 0;         // change avec la position affichée : une réponse en retard ne compte plus

export const toutes = () => { famille = 'tout'; };

export function dessiner() {
  const c = S.cadence, d = S.etat.disc[c];
  demande++;
  const titre = `<h1>${icone(c)}Entraîne-toi en ${c}</h1>`, analyses = proposerAnalyses(c, d);
  if (!d.n) return poser($('#vue'), `<div class="wrap"><div class="bx">${titre}${analyses || '<p class="mut">Aucune partie à analyser ici.</p>'}</div></div>`);
  poser($('#vue'), `<div class="wrap"><div class="er ${exercice}" id="exercice"><div class="bx">${titre}
      <div class="seg" role="group" aria-label="Exercices">${Object.entries(EXERCICES).map(([k, [nom]]) =>
        `<button type="button" data-exercice="${k}" aria-pressed="${k === exercice}">${nom}</button>`).join('')}</div>${analyses}</div>
    <div class="bx" id="consigne"></div><div class="bx" id="exemple"></div></div></div>`);
  EXERCICES[exercice][1]();
}

/* ---- les positions trouvées : le coach les garde avec tes parties ---- */
const cle = e => e.g + '-' + e.k;
const trouve = e => S.etat.trouves.includes(cle(e) + (exercice === 'punir' ? '!' : ''));      // punir ta faute ne dit pas que tu sais l'éviter
function retenir(e) {
  if (trouve(e)) return;
  const punie = exercice === 'punir';
  S.etat.trouves.push(cle(e) + (punie ? '!' : ''));
  api('/api/trouve', {id: e.g, k: e.k, punie}).catch(() => {});      // au pire, cette position te sera proposée à nouveau
}
const aTrouverDAbord = exemples => exemples.sort((a, b) => trouve(a) - trouve(b));

/* ---- toutes tes erreurs, rangées par type ---- */
function toutesTesErreurs() {
  const c = S.cadence, d = S.etat.disc[c], t = S.etat.conseils[c] || {}, maximum = Math.max(1, ...Object.values(d.familles));
  const triees = Object.entries(d.familles).sort((a, b) => (a[0] === 'position') - (b[0] === 'position') || b[1] - a[1]);
  poser($('#consigne'), `${t.errTitre ? `<h2>${t.errTitre}</h2>` : ''}${(t.errTexte || []).map(p => `<p>${p}</p>`).join('')}${choixPortee(d)}
      <div class="fa">${triees.map(([k, n]) => `<button type="button" data-famille="${k}" aria-pressed="${famille === k}">
        <b>${FAMILLES[k][0]}</b><span class="num">${n}</span><i style="width:${100 * n / maximum}%"></i><span class="r">${t.familles?.[k]?.texte || FAMILLES[k][1]}</span></button>`).join('')}</div>
      <p class="sm mut">${pluriel(d.nfautes, 'faute grave', 'fautes graves')} sur ${d.n > 1 ? `tes ${d.n} ${d.toutes ? '' : 'dernières '}parties analysées` : 'une partie analysée'} : un coup qui te coûte au moins 20 points de chances de gagner.
        ${famille === 'tout' ? 'Choisis un type pour voir ses exemples.' : '<button type="button" class="b2 mini" data-famille="tout">Voir tous les types</button>'}</p>`);
  rang = 0;
  liste = aTrouverDAbord(d.exemples.filter(e => famille === 'tout' || e.fam === famille));
  exemple();
}

/* ---- ta faute, vue par ton adversaire ---- */
function punir() {
  const {punitions: [prises, total]} = S.etat.disc[S.cadence];
  rang = 0;
  liste = aTrouverDAbord(S.etat.disc[S.cadence].exemples.filter(e => e.r && PUNISSABLES.includes(e.fam)));
  poser($('#consigne'), `<p>Prends la place de ton adversaire. Tu viens de faire une faute : trouve comment la punir. À force, tu verras le danger avant de jouer.</p>
    ${total > 9 ? `<p><b>${prises} fois sur ${total}</b>, la punition était une prise ou un échec : regarde-les toujours en premier.</p>` : ''}`);
  exemple();
}

/* ---- ta dose du jour : cinq positions, et celles que tu rates reviennent (voir entrainement.py) ---- */
async function dose(encore) {
  const celle = ++demande;
  let recue;
  try { recue = await api('/api/dose', {cadence: S.cadence, encore}); } catch (e) { return poser($('#consigne'), `<p>${e.message}</p>`); }
  if (celle !== demande) return;
  seance = recue;
  liste = seance.positions;
  poser($('#consigne'), `<p>${liste.length ? `${pluriel(liste.length, 'position tirée', 'positions tirées')} de tes parties. ` : ''}Trouvée du premier coup, une position ne revient plus. Ratée, elle revient demain, puis de plus en plus tard.</p>
    <div class="pts" id="points" role="group" aria-label="Les positions du jour"></div>`);
  rang = liste.findIndex(e => !(cle(e) in seance.notes));
  if (rang < 0) bilanDeLaDose(); else exemple();
}

function noter(e, juste) {
  if (exercice !== 'dose' || cle(e) in seance.notes) return;      // seule ta première réponse du jour compte
  seance.notes[cle(e)] = juste;
  api('/api/reviser', {id: e.g, k: e.k, juste}).catch(() => {});
}

function points() {
  if (exercice !== 'dose') return;
  poser($('#points'), liste.map((e, i) => {
    const note = seance.notes[cle(e)], dit = note === undefined ? 'à faire' : note ? 'trouvée' : 'ratée';
    return `<button type="button" data-rang="${i}" aria-current="${i === rang}" aria-label="Position ${i + 1}, ${dit}">${note === undefined ? i + 1 : badge(note ? 'meilleur' : 'manque')}</button>`;
  }).join(''));
}

async function bilanDeLaDose() {
  const celle = ++demande, c = S.cadence;
  try { seance = {...await api('/api/dose', {cadence: c}), notes: seance.notes}; } catch { /* le décompte de tout à l'heure suffira */ }
  if (celle !== demande) return;
  rang = -1;
  points();
  const {notes, demain, neuves} = seance, trouvees = liste.filter(e => notes[cle(e)]).length, reste = S.etat.finir[c].some(x => !x.faite);
  poser($('#exemple'), !liste.length ? '<p class="boite vide">Aucune faute à revoir ici. Bravo.</p>' : `<div class="boite"><h2>${trouvees} sur ${liste.length} du premier coup</h2>
    <p>${demain ? `${demain > 1 ? `${demain} positions reviennent` : 'Une position revient'} demain.` : 'Rien à revoir demain.'} ${neuves ? `Il t’en reste ${neuves > 1 ? `${neuves} nouvelles` : 'une nouvelle'}.` : 'Tu as vu toutes tes positions.'}</p>
    <div class="seg">${neuves ? `<button type="button" class="b1" id="encore">${neuves > 4 ? 'Cinq autres' : 'Continuer'}</button>` : ''}${reste ? '<button type="button" class="b2" data-exercice="finir">Finis tes parties</button>' : ''}</div></div>`);
}

/* ---- une position : d'où elle vient, et ce qu'on peut en voir ---- */
// Où commence l'exercice : combien de coups ont été joués, la position, qui joue, et le dernier coup.
const depart = e => exercice === 'punir' ? {k: e.k + 1, p: jouer(lire(e.f), e.c), noirs: !e.n, dernier: e.c} : {k: e.k, p: lire(e.f), noirs: e.n, dernier: e.o};
const position = e => ({id: e.g, k: depart(e).k});
const camp = noirs => noirs ? 'Noirs' : 'Blancs';

// Chaque vue : le nom de son bouton, les coups joués depuis le départ, ce qu'on dessine, ce qu'on dit.
function vuesDe(e) {
  if (exercice === 'punir') {
    return {
      avant: ['À toi de punir', [], {}, `Tu as maintenant les ${camp(!e.n)}. <b>${numero(e.k)}${e.s}</b> vient d’être joué, et c’est une faute. À toi de la punir.`],
      reponse: ['Voir la punition', [e.r], {badge: 'meilleur', san: e.rs}, `<b>${numero(e.k + 1)}${e.rs}</b> punit ce coup. Dans ta partie : ${e.x}`],
    };
  }
  const vues = {
    avant: ['À toi', [], {}, `Tu as les ${camp(e.n)} et ${e.av} % de chances de gagner. Trouve le bon coup et joue-le sur l’échiquier.`],
    coup: ['Ton erreur', [e.c], {badge: e.l, fleches: e.b ? [[e.b, VERT]] : []}, `<b>${numero(e.k)}${e.s}</b> : ${ETIQUETTES[e.l].dit.replace(/^est \S+ /, '')}, de ${e.av} % à ${e.ap} %. ${e.x}`],
  };
  if (e.r) vues.reponse = ['Sa réponse', [e.c, e.r], {san: e.rs}, `<b>${e.rs}</b> : voilà ce que ton coup permettait. ${e.x}`];
  if (e.b) vues.meilleur = ['Meilleur coup', [e.b], {badge: 'meilleur', san: e.bs}, `<b>${e.bs}</b> était le meilleur coup. ${e.x}`];
  if (exercice === 'dose' && !(cle(e) in seance.notes)) return {avant: vues.avant, meilleur: ['Voir la solution', ...(vues.meilleur || vues.coup).slice(1)]};      // le reste donnerait la réponse
  return vues;
}

function exemple(vue = 'avant') {
  const noeud = $('#exemple');
  demande++;
  if (!liste.length) return poser(noeud, '<p class="boite vide">Aucune faute de ce type. Bravo.</p>');
  const voulu = Math.max(0, Math.min(liste.length - 1, rang)), e = liste[voulu], ancien = $('#diagramme', noeud);
  if (voulu !== rang || ancien?.dataset.rang !== String(rang)) montres = null;      // une autre position : rien à animer
  rang = voulu;
  const actif = noeud.contains(document.activeElement) ? document.activeElement.dataset : {};      // le clavier reste sur le même bouton
  const [, coups, notes, texte] = vuesDe(e)[vue], reussis = liste.filter(trouve).length;
  if (vue !== 'avant') noter(e, false);      // tu as préféré voir la solution
  points();
  poser(noeud, `${exercice === 'dose' ? '' : `<div class="pas"><button type="button" data-pas="-1"${rang ? '' : ' disabled'}>Précédent</button>
      <span class="sm mut">Exemple ${rang + 1} sur ${liste.length}${trouve(e) ? ', trouvé' : ''}${reussis ? `<br>${pluriel(reussis, 'bon coup trouvé', 'bons coups trouvés')}` : ''}</span>
      <button type="button" data-pas="1"${rang < liste.length - 1 ? '' : ' disabled'}>Suivant</button></div>`}
    <div id="diagramme" data-rang="${rang}"></div>
    <div class="seg" id="vues"></div>
    <div class="boite say" id="mot" aria-live="polite"></div>
    <p class="sm mut" id="origine">${origine(e, vue)}</p>`);
  boutons(e, vue);
  montrer(e, coups, notes, `Position ${rang + 1}`);
  dire(`<p>${texte}</p>`, ...vue === 'avant' ? [] : [...exercice === 'dose' ? prochaine() : [], ...voirLaSuite(notes.san)]);
  if (vue === 'avant') proposer(e);
  if (actif.voir) $(`[data-voir=${vue}]`, noeud)?.focus({preventScroll: true});
  if (actif.pas) ($(`.pas [data-pas="${actif.pas}"]:enabled`, noeud) || $('.pas [data-pas]:enabled', noeud))?.focus({preventScroll: true});
}

// D'où vient la position. Le nom de la faute donnerait la réponse : il attend la tienne.
const origine = (e, vue) => `${vue === 'avant' && (exercice === 'punir' || exercice === 'dose' && !(cle(e) in seance.notes)) ? '' : `${e.t}. `}Partie du ${jour(e.fin)} contre un ${e.adv}.
  <button type="button" class="b2 mini" data-partie="${e.g}" data-au="${e.k}">Ouvrir la partie</button>`;
const boutons = (e, vue) => poser($('#vues'), Object.entries(vuesDe(e)).map(([k, [nom]]) => `<button type="button" data-voir="${k}" aria-pressed="${k === vue}">${nom}</button>`).join(''));

// Ce qu'on dessine autour des pièces après ces coups. badge : l'étiquette du dernier, san : son nom, qui dit s'il y a mat.
function signer(e, coups, {badge: etiquette, san, fleches}) {
  const {p, noirs} = depart(e), battu = noirs === (coups.length % 2 === 1) ? 'K' : 'k';      // le roi de celui qui doit jouer
  return {fleches, badge: etiquette && [coups[coups.length - 1].slice(2, 4), etiquette], mat: san?.endsWith('#') && nommer(rejouer(coups, p).indexOf(battu))};
}

// Dessine la position de l'exemple après ces coups.
function montrer(e, coups, notes, texte, glissee) {
  const noeud = $('#diagramme'), {p, noirs, dernier} = depart(e), signes = signer(e, coups, notes);
  afficher(noeud, {p: rejouer(coups, p), coup: coups[coups.length - 1] || dernier, retourne: noirs, texte, ...signes});
  animer(noeud, noirs, {depart: p, hier: montres, coups, glissee, ...signes});
  montres = coups;
}

/* ---- à toi de jouer : Python dit quels coups sont permis, Stockfish ce que vaut le tien ---- */
function dire(html, ...actions) {
  poser($('#mot'), html + (actions.length ? `<div class="seg">${actions.join('')}</div>` : ''));
  devoiler($('#mot'));
}
const REESSAYER = '<button type="button" class="b1" data-voir="avant">Réessayer</button>';
const voirLaSuite = san => san?.endsWith('#') ? [] : ['<button type="button" class="b2" id="suite">Montre-moi la suite</button>'];      // après un mat, il n'y en a pas

// Le bouton pour passer à la position suivante. Dans la dose, c'est la prochaine sans réponse, puis le résultat.
function prochaine() {
  const reste = exercice === 'dose' ? liste.findIndex(e => !(cle(e) in seance.notes)) : rang + 1 < liste.length ? rang + 1 : -1;
  if (reste >= 0) return [`<button type="button" class="b1" data-rang="${reste}">Position suivante</button>`];
  return exercice === 'dose' ? ['<button type="button" class="b1" id="resultat">Voir mon résultat</button>'] : [];
}

async function proposer(e) {
  const celle = demande;
  let r;
  try { r = await interroger({...position(e), coups: [], evaluer: false}); } catch (erreur) { return celle === demande && $('#mot') && dire(`<p>${erreur.message}</p>`); }
  if (celle !== demande || S.vue !== 'erreurs') return;
  permettre($('#diagramme'), {retourne: depart(e).noirs, permis: r.permis, choisir: () => interroger({...position(e), coups: [], evaluer: true}).catch(() => {}),      // Stockfish prend de l'avance
    jouer: (uci, glissee) => essayer(e, uci, glissee)});
}

async function essayer(e, uci, glissee) {
  const celle = ++demande, vivant = () => celle === demande && S.vue === 'erreurs';
  const connu = (exercice === 'punir' ? {[e.r]: {s: e.rs, c: 'meilleur', x: ''}} : {[e.c]: {s: e.s, c: e.l, x: e.x}, [e.b]: {s: e.bs, c: 'meilleur', x: ''}})[uci];      // déjà jugés pendant l'analyse
  montrer(e, [uci], {badge: connu?.c, san: connu?.s}, 'Ton essai', glissee);
  if (connu) return conclure(e, uci, connu);
  dire('<p>Stockfish regarde ton coup…</p>');
  try {
    const r = await patienter({...position(e), coups: [uci], evaluer: true}, vivant, r => r.m[0].c);
    if (!r) return;
    const [coup] = r.m, noeud = $('#diagramme'), signes = signer(e, [uci], {badge: coup.c, san: coup.s});
    annoter(noeud, depart(e).noirs, signes);
    saluer(noeud, depart(e).noirs, signes);
    conclure(e, uci, coup);
  } catch (erreur) {
    if (vivant()) dire(`<p>Ce n’est pas le meilleur coup. ${erreur.message}</p>`, REESSAYER);
  }
}

// L'explication d'un coup, sans les phrases qui donnent la réponse.
const sansReponse = (x, ...reponses) => (x.match(/.+?\.(?= |$)/g) || []).filter(phrase => !/^ ?Il fallait/.test(phrase) && !reponses.some(r => r && phrase.includes(r))).join('');

function conclure(e, uci, {s, c, x, bs}) {
  const juge = `${s} ${ETIQUETTES[c].dit}.`, reussi = REUSSIS.includes(c), premier = exercice === 'dose' && !(cle(e) in seance.notes);
  noter(e, reussi);
  points();
  boutons(e, 'essai');      // ta réponse est donnée : tu peux tout voir
  poser($('#origine'), origine(e, 'essai'));
  if (!reussi) {
    const indice = exercice !== 'punir' ? sansReponse(x, bs, e.bs) : /[x+#]/.test(e.rs) ? 'Regarde d’abord les échecs et les prises.' : 'Ce n’est ni un échec ni une prise : cherche une menace.';
    return dire(`<p><b>${exercice !== 'punir' && uci === e.c ? 'C’est encore ton coup de la partie.' : 'Pas encore.'}</b> ${juge} ${indice}${premier ? ' Cette position reviendra demain.' : ''}</p>`, REESSAYER);
  }
  retenir(e);
  const [meilleur, son] = exercice === 'punir' ? [e.r, e.rs] : [e.b, e.bs];
  dire(`<p><b>${premier ? 'Bravo, du premier coup !' : 'Bravo !'}</b> ${juge}${uci === meilleur || !son ? '' : ` Le meilleur était ${son}.`} ${exercice === 'punir' ? `Dans ta partie : ${e.x}` : `Dans la partie, tu avais joué ${e.s}.`}</p>
    ${exercice === 'dose' || liste.some(autre => !trouve(autre)) ? '' : '<p>Tu as retrouvé un bon coup dans chacune de ces positions.</p>'}`, ...prochaine(), ...voirLaSuite(s));
}

/* ---- la suite prévue par Stockfish se joue toute seule sur le diagramme ---- */
async function derouler() {
  const e = liste[rang], celle = ++demande, vivant = () => celle === demande && S.vue === 'erreurs', debut = montres.length, {k} = depart(e);
  const faute = exercice !== 'punir' && montres.join() === e.c;      // la suite s'arrête sur un coup de celui qui y gagne : ton adversaire après ta faute, toi après un bon coup
  dire('<p>Stockfish cherche la suite…</p>');
  try {
    const suite = await prevoir(position(e), montres, faute ? 5 : 4, vivant);
    if (!suite) return;
    const enLettres = n => suite.noms.map((nom, i) => `${(k + i) % 2 === 0 || !i ? numero(k + i) : ''}${i === n - 1 ? `<b>${nom}</b>` : nom}`).join(' ');
    for (let n = debut + 1; n <= suite.coups.length; n++) {
      montrer(e, suite.coups.slice(0, n), {san: suite.noms[n - 1]}, 'La suite');
      dire(`<p>${enLettres(n)}</p>`);
      await pause(RYTHME);
      if (!vivant()) return;
    }
    dire(`<p>${enLettres(suite.coups.length)}</p>`, '<button type="button" class="b2" data-voir="avant">Revenir à la position</button>', ...prochaine());
  } catch (erreur) {
    if (vivant()) dire(`<p>${erreur.message}</p>`);
  }
}

/* ---- les clics et le clavier ---- */
export function clic(bouton, q) {
  if (q.exercice) {
    exercice = q.exercice;
    famille = 'tout';
    dessiner();
    $(`.seg [data-exercice=${exercice}]`).focus({preventScroll: true});
  } else if (exercice === 'finir') return finir.clic(bouton, q);
  else if (q.famille) {
    famille = q.famille;
    dessiner();
    if (innerWidth < 960) $('#exemple').scrollIntoView({block: 'start'});      // sinon, tu ne vois pas que les exemples ont changé
  } else if (q.pas) {
    rang += +q.pas;
    exemple();
  } else if (q.rang) {
    rang = +q.rang;
    exemple();
  } else if (q.voir) exemple(q.voir);
  else if (bouton.id === 'suite') derouler();
  else if (bouton.id === 'resultat') bilanDeLaDose();
  else if (bouton.id === 'encore') dose(true);
  else return false;
  return true;
}

export function echapper() {
  if (!annuler() && exercice !== 'finir' && liste.length && rang >= 0) exemple();
}

export function avancer(sens) {
  if (!S.etat.disc[S.cadence].n || exercice === 'finir' || exercice === 'dose') return;
  rang += sens === 'plus' ? 1 : -1;
  exemple();
}
