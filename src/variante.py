"""Les coups que tu essaies sur l'échiquier d'une partie analysée : ce qui est permis, et ce que Stockfish en pense.

Un seul Stockfish s'en occupe, à côté de ceux qui analysent les parties. Il met une demi-seconde à démarrer : il reste donc prêt entre deux coups,
et s'arrête quand tu ne joues plus. La position affichée passe avant tout : un nouveau coup interrompt la recherche en cours.

Il peut aussi jouer à la place de ton adversaire (« riposte ») : pour finir une partie gagnée, ou pour réviser ton ouverture."""
import math
import random
import threading

from . import analyse, moteur
from .echecs import Position
from .explications import fr

EFFORTS = RAPIDE, NORMAL, PROFOND = 10000, 60000, 250000      # nœuds : une première idée, puis les deux efforts d'une analyse
RIPOSTE = 30000      # nœuds pour comparer toutes ses réponses, quand il joue à la place de ton adversaire
SOUPLESSE = 100      # en centièmes de pion : à cet écart, un joueur à 600 Elo préfère presque trois fois sur quatre le meilleur de deux coups
SUITE = 5            # demi-coups de la suite prévue que la page peut dérouler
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
            self.positions, self.permis, self.avis, self.lignes, self.ripostes = {(): Position()}, {}, {}, {}, {}
            self.reveil.set()

    def montrer(self, partie, k, coups, evaluer, riposte=None, connues=None):
        """La position après les k premiers coups de la partie, puis ceux que tu essaies : ce qui y est permis, et ce que Stockfish en pense déjà.
        « evaluer » : qu'il la cherche, s'il ne la connaît pas encore. La page redemande alors jusqu'à « fini ».
        « riposte » : qu'il y joue ensuite le coup de ton adversaire. C'est un nombre tiré par la page : le même redonne les mêmes réponses, un autre en essaie de nouvelles.
        « connues » : combien de fois tu as rencontré chaque réponse. Il choisit alors parmi elles, sans rien calculer."""
        if not isinstance(k, int) or not 0 <= k <= len(partie['m']) or not isinstance(coups, list):
            raise ValueError('Cette position est introuvable.')
        if partie is not self.partie:
            self.quitter()
            self.partie = partie
        tout = tuple([x['u'] for x in partie['m'][:k]] + [str(uci) for uci in coups])
        self._jouer(tout, k)
        if connues:
            self.ripostes[tout] = connues
        if evaluer:
            self._evaluer(tout, k, bool(riposte))
        p, permis, suites = self.positions[tout], self._permis(tout), self._avis(tout)[1]
        mieux, lignes = suites[0]['pv'][0] if suites and permis else None, [partie['m'][k - 1]] if k else [None]
        for n in range(k + 1, len(tout) + 1):
            lignes.append(self._ligne(tout[:n], lignes[-1]))
        chances = riposte and self.ripostes.get(tout)
        fin = ('mat' if p.en_echec() else 'pat') if not permis else nulle([self.positions[tout[:n]] for n in range(len(tout) + 1)]) if riposte else None
        return {'permis': permis, 'fin': fin, 'm': lignes[1:], 'mieux': {'u': mieux, 's': fr(p.san(p.lire_uci(mieux)))} if mieux else None,
                'suite': suites[0]['pv'][:SUITE] if suites else [], 'riposte': tirer(chances, riposte, tout) if chances and not fin else None,
                'fini': bool(evaluer) and not self._a_chercher(), 'panne': self.panne}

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
    def _evaluer(self, coups, k, riposte):
        if (coups, k, riposte) != self.affichee:
            self.affichee, self.panne = (coups, k, riposte), None
            self.reveil.set()
        if self._a_chercher() and not self.occupe:
            self.occupe = True
            self.coach.lancer(self._travailler(), 1)

    def _a_chercher(self):
        """Ce que Stockfish doit évaluer maintenant : (coups, effort, variantes), ou None. L'étiquette d'un coup dépend aussi de la position d'avant,
        et de ce qu'a coûté le coup d'avant : de proche en proche, il lui faut tout l'essai."""
        if not self.affichee or self.panne:
            return None
        coups, k, riposte = self.affichee
        permis, essai = self._permis(coups), [coups[:n] for n in range(len(coups), k - 1, -1)]
        if permis and not self._avis(coups)[1]:
            return coups, RAPIDE, 2
        for positions, effort in (essai, NORMAL), (essai[:2], PROFOND):
            if effort == PROFOND and riposte:      # un duel : il répond dès que ton coup a son étiquette, puis t'attend
                return (coups, RIPOSTE, len(permis)) if permis and coups not in self.ripostes else None
            for position in positions:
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
                if suites and demande[1] == RIPOSTE:
                    self.ripostes[demande[0]] = affaiblir(suites, self.partie['lui']['elo'])      # de quoi tirer sa réponse au sort
                elif suites:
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
        connu = self.positions[coups].cle() in livre.positions or coups in self.coach.theorie()      # le livre lit les coups écrits dans le nom d'une ouverture
        d = {'coups': precedent + [x] + reponse, 'elo': self.partie['moi']['elo'], 'elo_lui': self.partie['lui']['elo'],
             'ouverture': ('1...' if precedent else '1.') + x['san'] if connu else ''}
        analyse.etiqueter(d, livre)
        return analyse.ligne(d, len(precedent))

    def _coup(self, coups, avant, ici):
        """Le dernier de ces coups, décrit comme dans une analyse."""
        n, p = len(coups) - 1, self.positions[coups[:-1]]
        return analyse.decrire(n, self._mien(n), p.san(p.lire_uci(coups[-1])), coups[-1], p, avant, self.positions[coups], ici)

    def _coup_connu(self, coups, ligne):
        """Pareil pour un coup qui a déjà sa ligne : elle garde ses chances de gagner et ce qu'il a coûté, mais pas les évaluations."""
        chances = ligne['v'] if self._mien(len(coups) - 1) else 100 - ligne['v']
        avant, ici = [evaluation(chances + ligne['p'], ligne.get('b', ligne['u']))], [evaluation(100 - chances)]
        return dict(self._coup(coups, avant, ici), perte=ligne['p'])

    def _mien(self, n):
        return (n % 2 == 0) == (self.partie['moi']['c'] == 'w')


def souplesse(elo, chances):
    """De combien l'ordinateur se trompe volontiers, en centièmes de pion, quand il joue comme quelqu'un de cet Elo à qui il reste ces chances de gagner.
    À égalité, un joueur se trompe deux fois moins tous les 800 points d'Elo. Dans une position perdue, tout le monde se trompe à peu près autant.
    Réglé sur 3 600 positions de vraies parties, de 200 à 2700 Elo : à chaque niveau, l'ordinateur perd en moyenne autant de chances de gagner par coup
    que ces joueurs, à un point près."""
    perdue = max(0, min(1, (35 - chances) / 25))
    return SOUPLESSE * (perdue + (1 - perdue) * 2 ** ((600 - max(200, min(2800, elo or 1000))) / 800))


def affaiblir(suites, elo):
    """Le poids de chaque réponse quand l'ordinateur joue comme un adversaire de cet Elo : la meilleure est la plus probable, une bien moins bonne ne sort presque jamais.
    Il punit donc tes grosses fautes, mais se trompe assez souvent pour que tu puisses gagner."""
    valeurs = {e['pv'][0]: max(-1500, min(1500, e['v'])) if e['t'] == 'cp' else math.copysign(2000, e['v'] - .5) - 10 * e['v'] for e in suites}
    ecart = souplesse(elo, max(analyse.chances(e) for e in suites))
    return {coup: math.exp((v - max(valeurs.values())) / ecart) for coup, v in valeurs.items()}


def tirer(poids, graine, coups):
    """Une réponse au hasard, selon ces poids. La même graine donne toujours la même dans cette position : la page peut redemander."""
    return random.Random('%s %s' % (graine, ' '.join(coups))).choices(list(poids), list(poids.values()))[0]


def nulle(positions):
    """Pourquoi la partie s'arrête sans vainqueur dans la dernière de ces positions : « repetition », « materiel » ou « cinquante » (coups sans prise ni coup de pion)."""
    p = positions[-1]
    if sum(q.cle() == p.cle() for q in positions) >= 3:
        return 'repetition'
    if ''.join(x for x in p.cases if x not in '.kK').upper() in ('', 'B', 'N'):
        return 'materiel'
    return 'cinquante' if p.demi_coups >= 100 else None


def apres(e):
    """Cette évaluation, une fois son premier coup joué : vue de l'autre camp, et avec un coup de moins avant le mat."""
    return {'t': e['t'], 'v': 1 - e['v'] if e['t'] == 'mate' and e['v'] > 0 else -e['v'], 'pv': e['pv'][1:]}


def evaluation(chances, *pv):
    """L'évaluation qui donne ces chances de gagner : l'inverse d'analyse.chances. Seul un mat donne 0 ou 100."""
    chances = round(chances, 1)
    if 0 < chances < 100:
        return {'t': 'cp', 'v': round(math.log(chances / (100 - chances)) / .00368208), 'pv': list(pv)}
    return {'t': 'mate', 'v': 1 if chances else -1, 'pv': list(pv)}
