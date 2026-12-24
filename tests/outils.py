"""De quoi tester sans Internet et sans compte réel : une partie célèbre, déjà analysée, et un chess.com de rechange."""
import copy
import json
import os

from src import analyse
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
    """Remplace le module chesscom : un joueur, des parties, et des pannes à la demande."""

    def __init__(self):
        self.parties_du_mois = {}
        self.pannes = 0
        self.en_retard = set()      # parties finies que la liste du mois ne montre pas encore
        self.demandes = []

    def ajouter(self, numero, fin, blancs='Joueur', noirs='Adversaire', gagnant='white', genre='blitz', elo=800, classee=True, coups=OPERA):
        import datetime
        d = datetime.datetime.fromtimestamp(fin, datetime.timezone.utc)
        perdant = 'black' if gagnant == 'white' else 'white'
        g = {'url': 'https://www.chess.com/game/live/%d' % numero, 'pgn': '[Event "Live Chess"]\n\n' + coups, 'time_control': {'blitz': '180', 'bullet': '60', 'rapid': '600'}[genre],
             'end_time': fin, 'rated': classee, 'time_class': genre, 'rules': 'chess', 'eco': 'https://www.chess.com/openings/Philidor-Defense',
             'white': {'username': blancs, 'rating': elo}, 'black': {'username': noirs, 'rating': elo}}
        g[gagnant]['result'], g[perdant]['result'] = 'win', 'checkmated'
        self.parties_du_mois.setdefault((d.year, d.month), []).append(g)
        return g

    def profil(self, pseudo):
        self.demandes.append('profil ' + pseudo)
        if pseudo.lower() not in ('joueur', 'autre', 'adversaire'):
            return None
        return {'url': 'https://www.chess.com/member/' + pseudo.capitalize(), 'avatar': 'https://images.chesscomfiles.com/%s.png' % pseudo.lower()}

    def archives(self, pseudo):
        return sorted(self.parties_du_mois)

    def parties(self, pseudo, annee, mois):
        self.demandes.append('%d-%02d' % (annee, mois))
        if self.pannes:
            self.pannes -= 1
            from src.chesscom import Injoignable
            raise Injoignable()
        return self._de(pseudo, [g for g in self.parties_du_mois.get((annee, mois), []) if g['url'].split('/')[-1] not in self.en_retard])

    def _de(self, pseudo, parties):
        return copy.deepcopy([g for g in parties if pseudo.lower() in (g['white']['username'].lower(), g['black']['username'].lower())])

    def dernieres_classees(self, pseudo):
        self.demandes.append('elo')
        toutes = self._de(pseudo, [g for mois in self.parties_du_mois.values() for g in mois if g['rated']])
        return {c: max(g['end_time'] for g in toutes if g['time_class'] == c) for c in {g['time_class'] for g in toutes}}

    def directes(self, pseudo, controle):
        self.demandes.append('direct ' + controle)
        return self._de(pseudo, [g for mois in self.parties_du_mois.values() for g in mois if g['time_control'] == controle])
