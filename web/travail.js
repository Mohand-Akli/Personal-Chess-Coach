// Le coach lui-même, à côté de la page. Python y tourne grâce à Pyodide, et chaque Stockfish calcule dans son propre fil.
import {loadPyodide} from './pyodide/pyodide.mjs';

/* ---- Stockfish ---- */
class Stockfish {
  attentes = [];      // les demandes pas encore servies, dans l'ordre
  lignes = [];

  constructor() {
    this.fil = new Worker('stockfish/stockfish-19-lite-single.js');
    this.fil.onmessage = ({data}) => {
      if (data === 'readyok') return clearTimeout(this.delai);
      this.lignes.push(data);
      if (!data.startsWith('bestmove')) return;
      this.attentes.shift().suite(this.lignes.join('\n'));
      this.lignes = [];
    };
    this.fil.onerror = () => this.abandonner();
    this.delai = setTimeout(() => this.abandonner(), 60000);      // la première fois, il faut le télécharger
    this.fil.postMessage('isready');
  }

  // Rend la réponse à ces ordres, jusqu'à la ligne « bestmove ».
  demander(ordres) {
    return new Promise((suite, echec) => {
      this.attentes.push({suite, echec});
      if (this.panne) return this.abandonner();
      for (const ordre of ordres.split('\n')) this.fil.postMessage(ordre);
    });
  }

  abandonner() {
    this.panne = true;
    for (const {echec} of this.attentes.splice(0)) echec(Error('Stockfish ne répond pas'));
  }

  // Finit tout de suite la recherche en cours.
  interrompre() {
    this.fil.postMessage('stop');
  }

  fermer() {
    clearTimeout(this.delai);
    this.fil.terminate();
  }
}

/* ---- chess.com ---- */
// Python s'arrête jusqu'à la réponse. La page, elle, continue de vivre : elle est dans un autre fil.
function echanger(adresse, delai) {
  const demande = new XMLHttpRequest();
  demande.open('GET', adresse, false);
  demande.responseType = 'arraybuffer';
  demande.timeout = delai * 1000;
  try {
    demande.send();
  } catch {
    return [0];
  }
  return [demande.status, demande.response ?? undefined, ...['Expires', 'Last-Modified', 'Cache-Control'].map(nom => demande.getResponseHeader(nom) ?? undefined)];
}

// De combien de secondes l'horloge de l'appareil est en avance sur la vraie heure, que donne le site.
let avance = 0;
fetch('sw.js', {method: 'HEAD', cache: 'no-store'}).then(reponse => {
  const ecart = (Date.now() - Date.parse(reponse.headers.get('Date'))) / 1000 - .5;
  if (Math.abs(ecart) > 2) avance = ecart;
}).catch(() => {});

/* ---- Python ---- */
// Quand son téléchargement est coupé, ou que le navigateur est trop ancien, Pyodide l'écrit dans la console et ne finit jamais. Ici, on l'apprend.
const echecPython = new Promise((_, echec) => {
  const {instantiateStreaming} = WebAssembly;
  WebAssembly.instantiateStreaming = (...tout) => {
    const suite = instantiateStreaming(...tout);
    suite.catch(echec);
    return suite;
  };
});

let commencer;
const anciennes = new Promise(suite => { commencer = suite; });      // les données d'une première version pour Android, {nom: contenu} en JSON. La page le dit d'abord

// Une première version les gardait elle-même. Elles restent là-bas tant que celles d'ici n'ont pas survécu à une fermeture.
function reprendre(FS, fichiers) {
  if (!fichiers) return;
  if (FS.readdir('/donnees').includes('joueurs')) return postMessage({reprises: true});
  for (const [nom, texte] of Object.entries(JSON.parse(fichiers))) {
    FS.mkdirTree('/donnees/' + nom.split('/').slice(0, -1).join('/'));
    FS.writeFile('/donnees/' + nom, texte);
  }
}

async function demarrer() {
  const [python, fichiers] = await Promise.race([echecPython, Promise.all([loadPyodide(), fetch('coach.json').then(reponse => reponse.json())])]);
  const {FS} = python;
  FS.mkdirTree('/coach/src');
  for (const [nom, texte] of Object.entries(fichiers)) FS.writeFile('/coach/src/' + nom, texte);
  FS.mkdir('/donnees');      // gardé par le navigateur : chaque fichier écrit y reste
  const {mount} = FS.mount(FS.filesystems.IDBFS, {autoPersist: true}, '/donnees');
  mount.idbPersistState = 'lecture';      // rien ne s'enregistre avant la fin de la lecture : ce qui n'est pas encore lu serait effacé
  await new Promise((suite, echec) => FS.syncfs(true, erreur => erreur ? echec(erreur) : suite()));
  mount.idbPersistState = 0;
  reprendre(FS, await anciennes);
  python.runPython('import sys; sys.path.insert(0, "/coach")');
  const web = python.pyimport('src.web');
  web.demarrer('/donnees', echanger, () => avance, () => new Stockfish(), navigator.hardwareConcurrency || 4);
  return web.repondre;
}

const pret = demarrer();
onmessage = async ({data}) => {
  if ('anciennes' in data) return commencer(data.anciennes);
  const {numero, chemin, corps} = data;
  try {
    const reponse = (await pret)(chemin, corps);
    postMessage({numero, ok: reponse.startsWith('200 '), texte: reponse.slice(4)});
  } catch (erreur) {
    console.error(erreur);
    postMessage({numero, panne: String(erreur?.message ?? erreur)});
  }
};
