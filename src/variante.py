"""Les coups que tu essaies sur l'échiquier d'une partie analysée : ce qui est permis, et ce que Stockfish en pense.

Un seul Stockfish s'en occupe, à côté de ceux qui analysent les parties. Il met une demi-seconde à démarrer : il reste donc prêt entre deux coups,
et s'arrête quand tu ne joues plus. La position affichée passe avant tout : un nouveau coup interrompt la recherche en cours."""
import math
import threading

from . import analyse, moteur
from .echecs import Position
from .explications import fr

EFFORTS = RAPIDE, NORMAL, PROFOND = 10000, 60000, 250000      # nœuds : une première idée, puis les deux efforts d'une analyse
REPOS = 90      # secondes sans nouveau coup avant d'arrêter Stockfish


class Variante:
    def __init__(self, coach):
        self.coach = coach
        self.reveil = threading.Event()      # la position affichée a changé. web.py met le sien à la place
        self.occupe = False                  # Stockfish cherche, ou attend le coup suivant
        self.quitter()

    def quitter(self):
        """Tu ne regardes plus cette partie : tout s'oublie, et Stockfish s'arrête."""
        with self.coach.verrou:
            self.partie, self.affichee, self.panne = None, None, None
            # Une position a pour nom tous les coups qui y mènent, depuis le début de la partie.
            self.positions, self.permis, self.avis, self.lignes = {(): Position()}, {}, {}, {}
            self.reveil.set()

    def montrer(self, partie, k, coups, evaluer):
        """La position après les k premiers coups de la partie, puis ceux que tu essaies : ce qui y est permis, et ce que Stockfish en pense déjà.
        « evaluer » : qu'il la cherche, s'il ne la connaît pas encore. La page redemande alors jusqu'à « fini »."""
        if not isinstance(k, int) or not 0 <= k <= len(partie['m']) or not isinstance(coups, list):
            raise ValueError('Cette position est introuvable.')
        if partie is not self.partie:
            self.quitter()
            self.partie = partie
        tout = tuple([x['u'] for x in partie['m'][:k]] + [str(uci) for uci in coups])
        self._jouer(tout, k)
        if evaluer:
            self._evaluer(tout, k)
        p, permis, suites = self.positions[tout], self._permis(tout), self._avis(tout)[1]
        mieux, lignes = suites[0]['pv'][0] if suites and permis else None, [partie['m'][k - 1]] if k else [None]
        for n in range(k + 1, len(tout) + 1):
            lignes.append(self._ligne(tout[:n], lignes[-1]))
        return {'permis': permis, 'fin': None if permis else 'mat' if p.en_echec() else 'pat', 'm': lignes[1:],
                'mieux': {'u': mieux, 's': fr(p.san(p.lire_uci(mieux)))} if mieux else None, 'fini': bool(evaluer) and not self._a_chercher(), 'panne': self.panne}

    # ------------------------------------------------------------ les règles du jeu
    def _jouer(self, coups, k):
        """Joue ces coups à partir de la dernière position connue. Les k premiers sont permis d'avance : ils viennent de la partie."""
        n = len(coups)
        while coups[:n] not in self.positions:
            n -= 1
        for n in range(n, len(coups)):
            if n >= k and coups[n] not in self._permis(coups[:n]):
                raise ValueError('Ce coup n’est pas permis.')
            p = self.positions[coups[:n]]
            self.positions[coups[:n + 1]] = p.jouer(p.lire_uci(coups[n]))

    def _permis(self, coups):
        if coups not in self.permis:
            p = self.positions[coups]
            self.permis[coups] = [p.uci(c) for c in p.legaux()]
        return self.permis[coups]

    # ------------------------------------------------------------ Stockfish
    def _evaluer(self, coups, k):
        if (coups, k) != self.affichee:
            self.affichee, self.panne = (coups, k), None
            self.reveil.set()
        if self._a_chercher() and not self.occupe:
            if self.coach.stockfish or self.coach.chercher_stockfish():
                self.occupe = True
                self.coach.lancer(self._travailler(), 1)
            else:
                self.panne = 'Stockfish n’est pas installé : tu peux jouer, mais sans évaluation.'

    def _a_chercher(self):
        """Ce que Stockfish doit évaluer maintenant : (coups, effort, variantes), ou None. L'étiquette d'un coup dépend aussi de la position d'avant,
        et de l'étiquette du coup d'avant : de proche en proche, il lui faut tout l'essai."""
        if not self.affichee or self.panne:
            return None
        coups, k = self.affichee
        if self._permis(coups) and not self._avis(coups)[1]:
            return coups, RAPIDE, 2
        essai = [coups[:n] for n in range(len(coups), k - 1, -1)]
        for position, effort in [(p, NORMAL) for p in essai] + [(p, PROFOND) for p in essai[:2]]:
            if self._permis(position) and self.avis.get(position, (0,))[0] < effort:
                return position, effort, 2
        return None

    def _travailler(self):
        """Évalue la position affichée, puis attend la suivante."""
        while True:
            with self.coach.verrou:
                self.reveil.clear()      # d'abord : un coup joué juste après ne se perd pas
                demande = self._a_chercher()
                if not self.affichee:
                    self.occupe = False
                    return
            try:
                suites = yield moteur.Veille(demande, self.reveil, REPOS)
            except Exception as e:
                with self.coach.verrou:
                    self.occupe, self.panne = False, str(e) or repr(e)
                return
            with self.coach.verrou:
                if suites:
                    self.avis[demande[0]] = demande[1], suites
                elif not demande and not self.reveil.is_set():
                    self.occupe = False
                    return

    def _avis(self, coups):
        """L'effort de Stockfish pour cette position, et ses meilleures suites. Tant qu'il ne l'a pas vraiment cherchée, c'est ce qu'il en disait plus tôt,
        si on joue ce qu'il prévoyait : dérouler sa suite ne fait jamais attendre."""
        if not self._permis(coups):      # il n'a rien à dire d'un mat ou d'un pat
            return PROFOND, [{'t': 'mate' if self.positions[coups].en_echec() else 'cp', 'v': 0, 'pv': []}]
        effort, suites = self.avis.get(coups, (0, None))
        if effort < NORMAL:
            for n in range(1, min(len(coups), 12) + 1):
                if coups[:-n] in self.avis:
                    ancien, (e, *_) = self.avis[coups[:-n]]
                    if len(e['pv']) > n and tuple(e['pv'][:n]) == coups[-n:]:
                        for _ in range(n):
                            e = apres(e)
                        return ancien, [e]
                    break
        return effort, suites

    # ------------------------------------------------------------ ce que la page affiche d'un coup
    def _ligne(self, coups, precedente):
        """Le dernier de ces coups, comme dans une fiche (voir analyse.ligne). Son évaluation vient d'abord, puis son étiquette.
        « precedente » : la ligne du coup d'avant, qu'il soit de la partie ou de l'essai."""
        ici, avant = self._avis(coups), self._avis(coups[:-1])
        if self.lignes.get(coups, (None,))[0] != (ici, avant, precedente):
            self.lignes[coups] = (ici, avant, precedente), self._etiquette(coups, ici, avant, precedente)
        return self.lignes[coups][1]

    def _etiquette(self, coups, ici, avant, precedente):
        n, livre = len(coups) - 1, self.coach.livre
        if min(ici[0], avant[0]) < NORMAL or precedente and 'c' not in precedente:      # il faut le même effort que dans une analyse
            p = self.positions[coups[:-1]]
            c = {'u': coups[-1], 's': fr(p.san(p.lire_uci(coups[-1])))}
            if ici[1]:
                e = ici[1][0]
                c.update(e=analyse.note({'apres': e, 'blancs': n % 2 == 0}), v=round(100 - analyse.chances(e) if self._mien(n) else analyse.chances(e), 1))
            return c
        # Une partie réduite à trois coups suffit : celui d'avant, celui-ci, et la meilleure réponse.
        x, precedent, reponse = self._coup(coups, avant[1], ici[1]), [self._coup_connu(coups[:-1], precedente)] if precedente else [], []
        if ici[1][0]['pv']:
            suivants = coups + (ici[1][0]['pv'][0],)
            self._jouer(suivants, len(suivants))
            reponse = [self._coup(suivants, ici[1], [apres(ici[1][0])])]
        connu = self.positions[coups].cle() in livre.positions      # le livre lit les coups écrits dans le nom d'une ouverture
        d = {'coups': precedent + [x] + reponse, 'elo': self.partie['moi']['elo'], 'elo_lui': self.partie['lui']['elo'],
             'ouverture': ('1...' if precedent else '1.') + x['san'] if connu else ''}
        analyse.etiqueter(d, livre)
        return analyse.ligne(d, len(precedent))

    def _coup(self, coups, avant, ici):
        """Le dernier de ces coups, décrit comme dans une analyse."""
        n, p = len(coups) - 1, self.positions[coups[:-1]]
        return analyse.decrire(n, self._mien(n), p.san(p.lire_uci(coups[-1])), coups[-1], p, avant, self.positions[coups], ici)

    def _coup_connu(self, coups, ligne):
        """Pareil pour un coup qui a déjà sa ligne : elle garde son étiquette et ses chances de gagner, mais pas les évaluations."""
        chances = ligne['v'] if self._mien(len(coups) - 1) else 100 - ligne['v']
        avant, ici = [evaluation(chances + ligne['p'], ligne.get('b', ligne['u']))], [evaluation(100 - chances)]
        return Etiquete(self._coup(coups, avant, ici), perte=ligne['p'], etiquette=ligne['c'])

    def _mien(self, n):
        return (n % 2 == 0) == (self.partie['moi']['c'] == 'w')


class Etiquete(dict):
    """Un coup qui garde son étiquette. analyse.etiqueter la lit pour juger le coup suivant, mais commence par les refaire toutes."""

    def __setitem__(self, cle, valeur):
        if cle != 'etiquette':
            super().__setitem__(cle, valeur)


def apres(e):
    """Cette évaluation, une fois son premier coup joué : vue de l'autre camp, et avec un coup de moins avant le mat."""
    return {'t': e['t'], 'v': 1 - e['v'] if e['t'] == 'mate' and e['v'] > 0 else -e['v'], 'pv': e['pv'][1:]}


def evaluation(chances, *pv):
    """L'évaluation qui donne ces chances de gagner : l'inverse d'analyse.chances. Seul un mat donne 0 ou 100."""
    chances = round(chances, 1)
    if 0 < chances < 100:
        return {'t': 'cp', 'v': round(math.log(chances / (100 - chances)) / .00368208), 'pv': list(pv)}
    return {'t': 'mate', 'v': 1 if chances else -1, 'pv': list(pv)}
