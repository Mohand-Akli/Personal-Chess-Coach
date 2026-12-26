"""Le coach lui-même : tes réglages, tes parties, les analyses en cours. La page lui parle à travers serveur.py.

Tout est rangé dans le dossier « donnees », sur ton appareil :
- reglages.json : ton pseudo et les joueurs à ignorer ;
- joueurs/<pseudo>/historique.json : une ligne par partie jouée ;
- joueurs/<pseudo>/guet.json : jusqu'à quelle heure toutes tes parties sont là ;
- joueurs/<pseudo>/parties/<id>.json : les parties analysées ;
- joueurs/<pseudo>/photos.json : les adresses des photos de profil ;
- joueurs/<pseudo>/conseils.json : des conseils écrits à la main (facultatif, voir conseils.py et repertoire.py).
"""
import collections
import json
import os
import sys
import threading
import time

from . import analyse, chesscom, conseils, moteur, stats
from .echecs import lire_pgn
from .guet import Guet
from .ouvertures import Livre
from .repertoire import repertoire
from .variante import Variante

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DONNEES = os.path.join(RACINE, 'donnees')
JOUR = 86400


class Refus(Exception):
    """Une demande que le coach ne peut pas satisfaire. Le message s'affiche sur la page."""


class Arret(Exception):
    """Tu as demandé d'arrêter les analyses."""


def lire(chemin, defaut=None, ecarter=True):
    """Le contenu d'un fichier, ou « defaut » s'il n'existe pas. Un fichier abîmé est mis de côté, sans empêcher le coach de démarrer."""
    try:
        with open(chemin, encoding='utf-8-sig') as f:
            contenu = json.load(f)
        if defaut is None or isinstance(contenu, type(defaut)):
            return contenu
        probleme = 'le contenu n’a pas la forme attendue'
    except FileNotFoundError:
        return defaut
    except ValueError as e:
        probleme = str(e)
    if ecarter:
        os.replace(chemin, chemin + '.abime')
    print('Fichier illisible, %s : %s (%s)' % ('mis de côté' if ecarter else 'ignoré', chemin, probleme), flush=True)
    return defaut


def ecrire(chemin, contenu):
    """Écrit en deux temps : une coupure ne peut pas abîmer le fichier."""
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(contenu, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(chemin + '.tmp', chemin)


def trop_courte(ligne):
    """Moins de trois coups chacun : rien à analyser, sauf si c'est un mat."""
    coups = ligne['debut'].split()
    return len(coups) < 6 and not (coups and coups[-1].endswith('#'))


class Coach:
    def __init__(self, donnees=DONNEES, client=chesscom):
        self.donnees, self.client = donnees, client      # client : la source des parties, remplacée dans les tests
        self.livre = Livre()
        self.verrou = threading.RLock()      # protège les données
        self.reseau = threading.Lock()       # une seule demande à la fois à chess.com
        self.reglages = lire(self._chemin('reglages.json'), {})
        self.stockfish = moteur.trouver(self.reglages.get('stockfish'))
        self.file = collections.deque()      # parties à analyser, dans l'ordre des demandes
        self.tache = {'faites': 0}
        self.occupe = False                  # une analyse est en cours, une seule à la fois
        self.signaler = lambda faites, restantes: None      # l'application Android y branche sa notification
        self.lancer = self._en_arriere_plan      # comment mener un long travail : web.py fait autrement
        self.variante = Variante(self)       # les coups que tu essaies sur l'échiquier
        self._charger(self.reglages.get('pseudo'))

    def _en_arriere_plan(self, travail, nombre=None):
        threading.Thread(target=moteur.mener, args=(travail, self.stockfish, nombre), daemon=True).start()

    # ------------------------------------------------------------ le joueur
    def _chemin(self, *noms):
        return os.path.join(self.donnees, *noms)

    def _du_joueur(self, *noms):
        return self._chemin('joueurs', self.pseudo.lower(), *noms)

    def _charger(self, pseudo):
        self.pseudo = pseudo if chesscom.pseudo_valide(pseudo) else None
        self.historique, self.parties, self.photos, self.ecrits = [], {}, {}, {}
        self._repertoire = (None, None)
        self.ratees = set()      # parties que Stockfish n'a pas pu analyser : on ne les propose plus d'office
        self.lecture = None      # avancement de la toute première lecture des parties
        self.variante.quitter()
        if self.pseudo:
            self.historique = lire(self._du_joueur('historique.json'), [])
            self.photos = lire(self._du_joueur('photos.json'), {})
            self.ecrits = lire(self._du_joueur('conseils.json'), {}, ecarter=False)      # écrit à la main : on n'y touche pas
            dossier = self._du_joueur('parties')
            if os.path.isdir(dossier):
                lues = {f[:-5]: lire(os.path.join(dossier, f), {}) for f in os.listdir(dossier) if f.endswith('.json') and not f.startswith('.')}
                self.parties = {i: p for i, p in lues.items() if p}
        self.guet = Guet(self, lire(self._du_joueur('guet.json'), {}).get('complet') if self.pseudo else None)      # il sait quand demander quoi à chess.com
        self._trier()

    def _trier(self):
        """Décide quelles parties comptent, selon les joueurs que tu ignores."""
        ignores = {x.lower() for x in self.reglages.get('exclus', [])}
        for h in self.historique:
            h['exclu'] = h['adversaire'].lower() in ignores
            h['compte'] = h['classee'] and not h['exclu']
            if h['id'] in self.parties:
                self.parties[h['id']]['compte'] = h['compte']
        self._repertoire = (None, None)

    def choisir(self, pseudo, exclus=()):
        """Change de joueur ou de joueurs ignorés. La première fois, lance la lecture de toutes ses parties."""
        pseudo, exclus = str(pseudo or '').strip(), [str(x).strip() for x in exclus if str(x).strip()]
        if not chesscom.pseudo_valide(pseudo):
            raise Refus('Ce pseudo n’est pas valide. Il se compose de 3 à 25 lettres, chiffres, tirets ou tirets bas.')
        mauvais = next((x for x in exclus if not chesscom.pseudo_valide(x)), None)
        if mauvais:
            raise Refus('« %s » n’est pas un pseudo valide.' % mauvais[:30])
        change = not self.pseudo or pseudo.lower() != self.pseudo.lower()
        if change:
            self._verifier_libre()
            profil = self.client.profil(pseudo)
            if not profil:
                raise Refus('Aucun joueur ne s’appelle « %s » sur chess.com.' % pseudo)
            pseudo = profil.get('url', pseudo).rstrip('/').split('/')[-1]      # avec ses majuscules
        with self.reseau, self.verrou:
            if change:
                self._verifier_libre()
            self.reglages.update(pseudo=pseudo if change else self.pseudo, exclus=exclus)
            ecrire(self._chemin('reglages.json'), self.reglages)
            if change:
                self._charger(pseudo)
            self._trier()
        if not self.historique:
            self.premiere_lecture()

    def _verifier_libre(self):
        if self.occupe or self.lecture and not self.lecture.get('erreur'):
            raise Refus('Attends la fin du travail en cours avant de changer de joueur.')

    # ------------------------------------------------------------ les parties, sur chess.com
    def premiere_lecture(self):
        """Lit toutes tes parties, en arrière-plan. Une nouvelle tentative reprend où la précédente s'est arrêtée."""
        with self.verrou:
            if self.lecture and not self.lecture.get('erreur'):
                return
            self.lecture = {'fait': 0, 'total': 0}
        self.lancer(self._premiere_lecture())

    def _premiere_lecture(self):
        try:
            with self.reseau:
                mois = self.client.archives(self.pseudo)
            self.lecture['total'] = len(mois)
            for i, m in enumerate(mois):
                if not self.guet.recents.get(m):
                    with self.reseau:
                        self.guet.recevoir((m, 'json'), garder=len(mois))
                self.lecture['fait'] = i + 1
                yield moteur.PAUSE
            with self.reseau:
                self.ajouter([g for parties in self.guet.recents.values() for g in parties.values()])
                self.guet.oublier()
                self.guet.finir()
                if self.historique:
                    self.lecture = None
                else:
                    self.lecture['erreur'] = 'Aucune partie de bullet, de blitz ou de rapide pour ce joueur.'
        except Exception as e:
            self.lecture['erreur'] = str(e) or repr(e)

    def _verifier_lu(self):
        """Chercher une nouvelle partie avant d'avoir lu toutes les anciennes ferait croire que celles-ci sont déjà là."""
        if self.lecture:
            raise Refus('Attends que le coach ait lu toutes tes parties.')

    def actualiser(self, motif='clic'):
        """Avance la recherche de tes nouvelles parties (voir guet.py). Rend son état, et dans combien de secondes la page doit rappeler."""
        with self.reseau:
            self._verifier_lu()
            return self.guet.actualiser(motif)

    def contre(self, pseudo):
        """Cherche ta partie dans la liste de ton adversaire. Rend le nombre de nouvelles parties."""
        pseudo = str(pseudo or '').split('?')[0].strip().rstrip('/').split('/')[-1]      # un lien vers son profil convient aussi
        if not chesscom.pseudo_valide(pseudo):
            raise Refus('Ce pseudo n’est pas valide. Écris-le comme sur chess.com.')
        if pseudo.lower() == self.pseudo.lower():
            raise Refus('C’est ton pseudo. Il me faut celui de ton adversaire.')
        with self.reseau:
            self._verifier_lu()
            return self.guet.contre(pseudo)

    def dater(self, complet):
        """Retient jusqu'à quelle heure toutes tes parties sont là : le coach peut s'arrêter sans oublier celles qui manquent."""
        ecrire(self._du_joueur('guet.json'), {'complet': complet})

    def ajouter(self, lues):
        """Range les nouvelles parties d'un seul coup : une coupure ne laisse rien à moitié. Rend leur nombre.
        Une même partie peut venir de deux listes, sous deux identifiants : on la reconnaît à son heure de fin, car on n'en joue qu'une à la fois."""
        with self.verrou:
            connues, nouvelles, corrigees = {h['fin']: h for h in self.historique}, [], 0
            for g in lues:
                h = connues.get(g['end_time'])
                if h:
                    if g.get('accuracies'):
                        self._officialiser(h['id'], g['accuracies'])
                    if g.get('rated') not in (None, h['classee']):      # l'une des deux listes ne dit pas si la partie est classée
                        h['classee'], corrigees = g['rated'], corrigees + 1
                    continue
                try:
                    h = self._ligne(g)
                except (KeyError, TypeError, ValueError):      # il manque une information : on lit quand même les autres
                    continue
                nouvelles.append(h)
                connues[h['fin']] = h
            if nouvelles or corrigees:
                self.historique = sorted(self.historique + nouvelles, key=lambda h: h['fin'])
                self._trier()
                ecrire(self._du_joueur('historique.json'), [{c: v for c, v in h.items() if c not in ('exclu', 'compte')} for h in self.historique])
            return len(nouvelles)

    def _ligne(self, g):
        """Une partie de chess.com, réduite à une ligne de l'historique."""
        moi, lui = ('white', 'black') if g['white']['username'].lower() == self.pseudo.lower() else ('black', 'white')
        r = g[moi]['result']
        return {'id': chesscom.identifiant(g), 'fin': g['end_time'], 'cadence': chesscom.CADENCES[g['time_class']], 'controle': g['time_control'], 'couleur': moi[0],
                'adversaire': g[lui]['username'], 'resultat': 'V' if r == 'win' else 'N' if r in analyse.NULLES else 'D', 'elo': g[moi]['rating'],
                'elo_lui': g[lui]['rating'], 'classee': g.get('rated') is not False, 'debut': ' '.join(san for san, _ in lire_pgn(g['pgn'], limite=10))}

    def _officialiser(self, i, precisions):
        """chess.com calcule la précision d'une partie quand tu demandes son bilan là-bas : son chiffre remplace alors l'estimation."""
        p = self.parties.get(i)
        if not p or p.get('off'):
            return
        for q, couleur in (('moi', p['moi']['c']), ('lui', 'b' if p['moi']['c'] == 'w' else 'w')):
            p[q]['prec'] = precisions['white' if couleur == 'w' else 'black']
            p[q]['clas'] = analyse.classement(p[q]['prec'], p['moi']['elo'], p['lui']['elo'])
        p['off'] = True
        ecrire(self._du_joueur('parties', i + '.json'), p)

    def _retrouver(self, h):
        """Une partie telle que chess.com la donne, avec tous ses coups. Celles des derniers mois lus sont encore en mémoire."""
        mois, guet = chesscom.mois_de(h['fin']), self.guet
        lectures = [lambda format=f: guet.lire((mois, format)) for f in ('json', 'pgn')] + [lambda format=f: guet.chez(h['adversaire'], mois, format) for f in ('json', 'pgn')]
        with self.reseau:
            for lecture in [None] + lectures:
                if lecture:
                    lecture()
                g = guet.recents.get(mois, {}).get(h['fin'])
                if g:
                    return g
        raise RuntimeError('Cette partie n’est plus dans les archives de chess.com.')

    def photo(self, nom):
        """Adresse de la photo de profil publique d'un joueur, gardée un mois. None s'il n'en a pas, ou si chess.com ne répond pas."""
        if not chesscom.pseudo_valide(nom):
            return None
        gardee = self.photos.get(nom.lower())
        if gardee and time.time() - gardee[1] < 30 * JOUR:
            return gardee[0]
        try:
            adresse = (self.client.profil(nom) or {}).get('avatar')
        except chesscom.Injoignable:
            return gardee[0] if gardee else None
        with self.verrou:
            self.photos[nom.lower()] = [adresse, int(time.time())]
            ecrire(self._du_joueur('photos.json'), self.photos)
        return adresse

    # ------------------------------------------------------------ les analyses, avec Stockfish
    def chercher_stockfish(self):
        self.stockfish = moteur.trouver(self.reglages.get('stockfish'))
        return self.stockfish

    def demander(self, ids):
        """Ajoute des parties à la file d'analyse."""
        if not self.stockfish and not self.chercher_stockfish():
            raise Refus('Stockfish n’est pas installé : sans lui, le coach ne peut pas analyser tes parties.')
        with self.verrou:
            lignes = {h['id']: h for h in self.historique}
            for i in ids:
                if i not in lignes:
                    raise Refus('Cette partie est introuvable.')
                if i not in self.file and not self._a_jour(i) and not trop_courte(lignes[i]):
                    self.file.append(i)
            if self.file and not self.occupe:
                self.occupe, self.tache = True, {'faites': 0}
                self.lancer(self._travailler())
        return self.avancement()

    def dernieres(self, cadence=None, nombre=20):
        """Tes dernières parties classées pas encore analysées, ou à refaire, de la plus récente à la plus ancienne."""
        voulues = [h for h in reversed(self.historique) if h['compte'] and cadence in (None, h['cadence']) and not trop_courte(h) and h['id'] not in self.ratees][:nombre]
        return [h['id'] for h in voulues if not self._a_jour(h['id'])]

    def _a_jour(self, i):
        """Cette partie est-elle analysée, et avec les règles d'aujourd'hui ?"""
        return i in self.parties and self.parties[i].get('regles') == analyse.REGLES

    def arreter(self):
        """Vide la file et interrompt l'analyse en cours."""
        with self.verrou:
            self.file.clear()
        return self.avancement()

    def avancement(self):
        with self.verrou:
            return dict(self.tache, file=list(self.file))

    def _travailler(self):
        """Analyse les parties de la file, l'une après l'autre."""
        while True:
            with self.verrou:
                self.signaler(self.tache['faites'], len(self.file))
                if not self.file:
                    self.occupe = False
                    return
                i = self.file[0]
                self.tache.update(id=i, fait=0, total=100)
                self.tache.pop('erreur', None)
            try:
                yield from self._analyser(i)
            except Arret:
                continue
            except Exception as e:      # une partie illisible ou une coupure : on s'arrête là, et la page dit pourquoi
                with self.verrou:
                    self.file.clear()
                    self.tache['erreur'] = str(e) or repr(e)
                    if not isinstance(e, (chesscom.Injoignable, OSError)):
                        self.ratees.add(i)
                continue
            with self.verrou:
                self.tache['faites'] += 1
                if self.file and self.file[0] == i:
                    self.file.popleft()

    def _analyser(self, i):
        def progres(fait, total):
            if i not in self.file:
                raise Arret()
            self.tache.update(fait=fait, total=total)

        h = next(h for h in self.historique if h['id'] == i)
        g = dict(self._retrouver(h), rated=h['classee'])
        d = yield from analyse.analyser(g, self.pseudo, self.livre, progres)
        f = dict(analyse.fiche(d, self.pseudo, compte=not h['exclu'], officiel=g.get('accuracies')), id=i)
        with self.verrou:
            ecrire(self._du_joueur('parties', i + '.json'), f)
            self.parties[i] = f

    def essayer(self, i, k, coups, evaluer=False):
        """La position après les k premiers coups de cette partie, puis ceux que tu essaies (voir variante.py)."""
        with self.verrou:
            partie = self.parties.get(str(i))
            if not partie:
                raise Refus('Cette partie est introuvable.')
            try:
                return self.variante.montrer(partie, k, coups, evaluer)
            except ValueError as e:
                raise Refus(str(e))

    # ------------------------------------------------------------ ce que la page affiche
    def etat(self):
        """Tout ce dont la page a besoin, sauf le détail des parties."""
        with self.verrou:
            e = {'stockfish': bool(self.stockfish), 'systeme': {'darwin': 'mac', 'win32': 'windows', 'android': 'android', 'emscripten': 'web'}.get(sys.platform, 'linux'),
                 'pseudo': self.pseudo, 'exclus': self.reglages.get('exclus', []), 'lecture': self.lecture}
            if not self.pseudo or not self.historique:
                return e
            etapes, analysees = stats.paliers(self.historique), [p for p in self.parties.values() if p['compte']]
            e.update(maj=self.guet.vu, courbe=stats.courbes(self.historique), paliers=etapes, disc={}, conseils={}, date=self.ecrits.get('date'))
            for c in stats.CADENCES:
                niveau = stats.niveau(self.historique, c, etapes)
                if niveau:
                    bilan, score = stats.bilan(analysees, c), stats.score(self.historique, c)
                    a_analyser = self.dernieres(c)
                    e['disc'][c] = dict(bilan or {'n': 0}, score=score, a_analyser=len(a_analyser), a_refaire=sum(i in self.parties for i in a_analyser), **niveau)
                    e['disc'][c]['controle'] = chesscom.cadence(niveau['controle'])
                    ecrits = self.ecrits.get('disc', {}).get(c)
                    e['conseils'][c] = dict(ecrits, main=True) if ecrits else conseils.conseils(bilan, score, c) if bilan else None
            if e['disc'] and not any(d['actif'] for d in e['disc'].values()):
                for d in e['disc'].values():
                    d['actif'] = True
            ecrit = self.ecrits.get('ouv')
            e['ouv'] = ecrit or self._mon_repertoire()
            e['premiers'] = stats.premiers_coups(self.historique, (ecrit or {}).get('systemes'), self.ecrits.get('ouv_depuis') if ecrit else None)
            e['liste'] = [self._resume(h) for h in reversed(self.historique)]
            return e

    def _mon_repertoire(self):
        """Le répertoire, recalculé seulement quand une partie s'ajoute."""
        cle = (len(self.historique), len(self.parties))
        if self._repertoire[0] != cle:
            self._repertoire = (cle, repertoire(self.historique, list(self.parties.values()), self.livre))
        return self._repertoire[1]

    def _resume(self, h):
        """Une partie dans la liste, avec son moment décisif si elle est déjà analysée."""
        o = {'id': h['id'], 'd': h['cadence'], 'r': h['resultat'], 'n': h['couleur'] == 'b', 'op': h['adversaire'], 'a': h['elo_lui'], 'fin': h['fin']}
        if not h['compte']:
            o['hors'] = True
        p = self.parties.get(h['id'])
        if p:
            o.update(t=p.get('resume', ''), p=p['moi']['prec'])
            if not self._a_jour(h['id']):
                o['vieille'] = True
            if p.get('dec') is not None:
                x = p['m'][p['dec']]
                o.update(l=x['c'], s='%d%s%s' % (p['dec'] // 2 + 1, '...' if p['dec'] % 2 else '.', x['s']))
        elif trop_courte(h):
            o['court'] = True
        elif time.time() - h['fin'] < 2 * JOUR:
            o['neuf'] = True
        return o
