// Jouer contre l'ordinateur, un coup chacun : tu joues, Stockfish note ton coup, puis il répond. Sert à finir une partie (finir.js) et à réviser ton ouverture (ouverture.js).
import {$, interroger, patienter, pause} from './commun.js';
import {afficher, annoter, nommer, permettre, rejouer} from './echiquier.js';
import {animer, saluer} from './animation.js';

const REFLEXION = 700;      // en millisecondes, au moins, entre l'étiquette de ton coup et sa réponse

/* noirs : tu as les Noirs. avant : les coups déjà joués (UCI). position et adresse : ce qu'il faut dire au coach pour qu'il retrouve la partie.
   La page suit la partie grâce à ces fonctions :
   note(r)       ton dernier coup a son étiquette. Si elle rend faux, l'ordinateur attend (voir « repondre »)
   aToi(r, vues) à toi de jouer. vues : combien de fois tu as rencontré sa réponse, quand il s'agit de ton ouverture
   fini(r, mien) mat ou nulle, et si c'est ton coup qui y mène
   panne(texte)  Stockfish ou le coach ne répond plus
   Chaque réponse r est celle du coach : r.m décrit tous les coups depuis le début du duel. */
export function duel({noirs, avant = [], position, adresse, note, aToi, fini, panne}) {
  const riposte = 1 + Math.floor(Math.random() * 1e6);      // un tirage par partie : ses réponses changent d'une fois à l'autre
  let coups = [], affiches = null, signes = {}, tour = 0;      // tour : change à chaque coup, une réponse en retard ne compte plus

  const lancer = () => { const celui = ++tour, noeud = $('#diagramme'); return () => celui === tour && noeud.isConnected; };      // non plus si tu quittes la page
  const demander = (evaluer, vivant, suffit) => patienter({...position, coups, evaluer, riposte}, vivant, suffit, adresse);

  function dessiner(glissee) {
    const noeud = $('#diagramme'), tous = [...avant, ...coups];
    afficher(noeud, {p: rejouer(tous), coup: tous[tous.length - 1], retourne: noirs, texte: 'Ta partie contre l’ordinateur', ...signes});
    animer(noeud, noirs, {hier: affiches, coups: tous, glissee, ...signes});
    affiches = tous;
  }

  // L'étiquette de ton coup, et le roi couché s'il est mat.
  function signer(r, mien) {
    const {u, c} = r.m[r.m.length - 1] || {}, tous = [...avant, ...coups], avantLui = signes;
    signes = {badge: mien && c && [u.slice(2, 4), c], mat: r.fin === 'mat' && nommer(rejouer(tous).indexOf(tous.length % 2 ? 'k' : 'K'))};
    annoter($('#diagramme'), noirs, signes);
    saluer($('#diagramme'), noirs, signes, avantLui);
  }

  const proteger = action => async (...choses) => {
    const noeud = $('#diagramme');
    try { await action(...choses); } catch (e) { if (noeud.isConnected) panne(e.message); }
  };

  const avancer = () => { interroger({...position, coups, evaluer: true}, adresse).catch(() => {}); };      // Stockfish prend de l'avance pendant que tu réfléchis

  const attendre = proteger(async vues => {      // ton coup
    const vivant = lancer(), r = await demander(false, vivant, () => true);
    if (!r) return;
    if (r.fin) { signer(r, false); return fini(r, false); }
    aToi(r, vues);
    permettre($('#diagramme'), {retourne: noirs, permis: r.permis, choisir: avancer, jouer});
  });

  const jouer = proteger(async (uci, glissee) => {
    const vivant = lancer();
    coups = [...coups, uci];
    signes = {};
    dessiner(glissee);
    const r = await demander(true, vivant, r => r.m[r.m.length - 1].c);
    if (!r) return;
    signer(r, true);
    if (r.fin) return fini(r, true);
    if (note(r) !== false) await repondre();
  });

  const repondre = proteger(async () => {      // le coup de l'ordinateur
    const vivant = lancer(), [r] = await Promise.all([demander(true, vivant, r => r.riposte || r.fin), pause(REFLEXION)]);
    if (!r || !vivant()) return;
    if (r.fin) return fini(r, true);
    coups = [...coups, r.riposte];
    signes = {};
    dessiner();
    await attendre(r.vues);
  });

  const tonTour = () => (avant.length + coups.length) % 2 === +noirs;
  return {
    repondre,
    get coups() { return coups; },
    // La page a été redessinée : la même position, sans rien animer.
    montrer() {
      affiches = null;
      dessiner();
    },
    // Laisse jouer celui dont c'est le tour, après les n premiers coups du duel.
    reprendre(n) {
      coups = coups.slice(0, n);
      signes = {};
      dessiner();
      if (!tonTour()) return repondre();
      if (coups.length) avancer();      // le coach a pu tout oublier : il lui faut revoir ces coups avant de noter le suivant
      return attendre();
    },
    arreter() { tour++; },
  };
}
