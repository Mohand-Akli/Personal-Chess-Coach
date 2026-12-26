"""De quoi tester sans Internet et sans compte réel : une partie célèbre, déjà analysée, et un chess.com de rechange."""
import copy
import functools
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait

from src import analyse, chesscom, moteur, suivi
from src.ouvertures import Livre

LIVRE = Livre()
# La partie de l'Opéra : Paul Morphy contre le duc de Brunswick et le comte Isouard, Paris, 1858. La pendule est inventée.
OPERA = '''1.e4 e5 2.Nf3 d6 3.d4 Bg4 4.dxe5 Bxf3 5.Qxf3 dxe5 6.Bc4 Nf6 7.Qb3 Qe7 8.Nc3 c6 9.Bg5 b5 10.Nxb5 cxb5 11.Bxb5+ Nbd7
12.O-O-O Rd8 13.Rxd7 Rxd7 14.Rd1 Qe6 15.Bxd7+ Nxd7 16.Qb8+ Nxb8 17.Rd8#'''
MINUIT = 1735689600      # 1er janvier 2025, à minuit (temps universel)
JOUR = 86400


def opera():
    """L'analyse brute de Stockfish, telle qu'analyse.analyser la rend, sans les étiquettes."""
    with open(os.path.join(os.path.dirname(__file__), 'exemples', 'opera.json'), encoding='utf-8') as f:
        return json.load(f)


def fiche(**changements):
    """La partie de l'Opéra prête à afficher, vue par les Blancs, ou par les Noirs avec moi='black'."""
    d = opera()
    if changements.get('moi') == 'black':
        d.update(lui=d['lui'], elo=d['elo_lui'], elo_lui=d['elo'], resultat=d['resultat_lui'], resultat_lui=d['resultat'])
        for x in d['coups']:
            x['moi'] = not x['moi']
    d.update(changements)
    analyse.etiqueter(d, LIVRE)
    return analyse.fiche(d, 'Joueur')


def ligne(numero, elo, cadence='blitz', resultat='V', **autres):
    """Une ligne de l'historique, comme suivi.py les range. Une partie par jour."""
    h = {'id': str(numero), 'fin': MINUIT + numero * JOUR, 'cadence': cadence, 'controle': '180', 'couleur': 'wb'[numero % 2], 'adversaire': 'Adversaire',
         'resultat': resultat, 'elo': elo, 'elo_lui': elo, 'classee': True, 'debut': 'e4 e5 Nf3 Nc6', 'exclu': False, 'compte': True}
    return dict(h, **autres)


class FauxChessCom:
    """Remplace le module chesscom : un joueur, des parties et des pannes à la demande. Comme le vrai, il met quelques secondes à publier une partie,
    puis redonne la même réponse pendant une demi-heure à qui redemande la même adresse."""

    def __init__(self):
        self.parties_du_mois = {}
        self.pannes = 0
        self.gardees = {}      # adresse -> (heure, réponse)
        self.demandes = []

    def ajouter(self, numero, fin, blancs='Joueur', noirs='Adversaire', gagnant='white', genre='blitz', elo=800, classee=True, coups=OPERA):
        perdant = 'black' if gagnant == 'white' else 'white'
        g = {'url': 'https://www.chess.com/game/live/%d' % numero, 'pgn': '[Event "Live Chess"]\n\n' + coups, 'time_control': {'blitz': '180', 'bullet': '60', 'rapid': '600'}[genre],
             'end_time': fin, 'rated': classee, 'time_class': genre, 'rules': 'chess', 'eco': 'https://www.chess.com/openings/Philidor-Defense',
             'white': {'username': blancs, 'rating': elo}, 'black': {'username': noirs, 'rating': elo}}
        g[gagnant]['result'], g[perdant]['result'] = 'win', 'checkmated'
        self.parties_du_mois.setdefault(chesscom.mois_de(fin), []).append(g)
        return g

    def profil(self, pseudo):
        self.demandes.append('profil ' + pseudo)
        if pseudo.lower() not in ('joueur', 'autre', 'adversaire'):
            return None
        return {'url': 'https://www.chess.com/member/' + pseudo.capitalize(), 'avatar': 'https://images.chesscomfiles.com/%s.png' % pseudo.lower()}

    def archives(self, pseudo):
        return sorted(self.parties_du_mois)

    def parties(self, pseudo, annee, mois):
        return self._servir('%s %d-%02d' % (pseudo.lower(), annee, mois), lambda: self._publiees(pseudo, (annee, mois)))

    def parties_pgn(self, pseudo, annee, mois):
        """La même liste, gardée à part. L'identifiant n'est pas le même, et il manque deux informations."""
        return self._servir('%s %d-%02d pgn' % (pseudo.lower(), annee, mois), lambda: [
            dict({c: v for c, v in g.items() if c != 'accuracies'}, rated=None, url=g['url'].replace('live/', 'live/pgn-')) for g in self._publiees(pseudo, (annee, mois))])

    def dernieres_classees(self, pseudo):
        return self._servir(pseudo.lower() + ' elo', lambda: {chesscom.CADENCES[g['time_class']]: g['end_time'] for g in
                                                              sorted(self._publiees(pseudo), key=lambda g: g['end_time']) if g['rated']})

    def _publiees(self, pseudo, mois=None):
        toutes = [g for m, parties in self.parties_du_mois.items() for g in parties if mois in (None, m)]
        return [g for g in toutes if g['end_time'] <= time.time() - 4 and pseudo.lower() in (g['white']['username'].lower(), g['black']['username'].lower())]

    def _servir(self, adresse, preparer):
        self.demandes.append(adresse)
        if self.pannes:
            self.pannes -= 1
            raise chesscom.Injoignable()
        maintenant = time.time()
        heure, reponse = self.gardees.get(adresse, (0, None))
        if maintenant - heure >= chesscom.VIE:
            heure, reponse = self.gardees[adresse] = maintenant, preparer()
        return chesscom.Reponse(copy.deepcopy(reponse), maintenant - heure, heure + chesscom.VIE - maintenant)


class PasDeStockfish:
    """Ce que les essais ont à la place de Stockfish. Certains y mettent mieux (test_variante.py)."""

    def __init__(self, nombre):
        raise RuntimeError('Aucun essai ne devrait en avoir besoin.')


Equipe = PasDeStockfish


def veiller(equipe, demande, signal, delai):
    """Ce que fait web.veiller, avec un fil de plus."""
    if not demande:
        signal.wait(delai)
        return None
    with ThreadPoolExecutor(1) as ouvrier:
        recherche = ouvrier.submit(equipe.evaluer, *demande)
        recherche.add_done_callback(lambda _: signal.set())
        signal.wait()
        finie = recherche.done()
        while not recherche.done():      # un « stop » qui arrive avant le début de la recherche se perd
            equipe.interrompre()
            wait([recherche], .05)
        return recherche.result() if finie else None


def mener(travail, nombre=None):
    """Ce que fait web.mener, dans un autre fil : l'essai peut ainsi attendre, sans boucle d'événements."""
    equipe, suite = None, functools.partial(next, travail)
    try:
        while True:
            try:
                etape = suite()
            except StopIteration:
                return
            try:
                if etape[0] and not equipe:
                    equipe = Equipe(nombre)
                suite = functools.partial(travail.send, veiller(equipe, *etape) if isinstance(etape, moteur.Veille) else equipe.evaluer_tout(*etape) if etape[0] else [])
            except Exception as e:
                suite = functools.partial(travail.throw, e)
    finally:
        if equipe:
            equipe.fermer()


suivi.Coach.lancer = lambda coach, travail, nombre=None: threading.Thread(target=mener, args=(travail, nombre), daemon=True).start()
