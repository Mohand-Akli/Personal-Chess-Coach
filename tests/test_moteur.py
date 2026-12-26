"""Les échanges avec Stockfish : ce qu'on lui dit, ce qu'il répond, et comment un long travail avance."""
import unittest
from unittest import mock

from src import moteur, web


class Dialogue(unittest.TestCase):
    def test_il_oublie_tout_avant_chaque_position(self):
        """Sans cela, sa réponse dépendrait de ce qu'il vient de chercher, donc du nombre de Stockfish, donc de l'appareil."""
        self.assertEqual(moteur.ordres(['e2e4', 'e7e5'], 60000, 2), ['ucinewgame', 'setoption name MultiPV value 2', 'position startpos moves e2e4 e7e5', 'go nodes 60000'])
        self.assertEqual(moteur.ordres([], 10, 1)[2], 'position startpos')

    def test_ses_reponses(self):
        lignes = ['info string NNUE', 'info depth 8 multipv 1 score cp 10 nodes 50 pv d2d4', 'info depth 9 multipv 1 score cp 40 nodes 100 pv e2e4 e7e5',
                  'info depth 9 multipv 2 score mate -3 nodes 100 pv g2g4', 'bestmove e2e4']
        self.assertEqual(moteur.lire_suites(lignes), [{'t': 'cp', 'v': 40, 'pv': ['e2e4', 'e7e5']}, {'t': 'mate', 'v': -3, 'pv': ['g2g4']}])
        self.assertEqual(moteur.lire_suites(['info depth 9 score cp 400 nodes 100 pv e2e4 e7e5']), [{'t': 'cp', 'v': 400, 'pv': ['e2e4', 'e7e5']}])

    def test_un_parcours_garde_sa_memoire(self):
        """Comme l'aperçu de chess.com, un regard avance dans la partie sans rien oublier. Un seul Stockfish s'en charge : la réponse reste la même partout."""
        self.assertEqual(moteur.etapes(moteur.Parcours([['e2e4'], []], 'depth 8', 3)), [
            ['ucinewgame', 'setoption name MultiPV value 3', 'position startpos moves e2e4', 'go depth 8'], ['position startpos', 'go depth 8']])

    def test_un_regard_s_en_tient_a_la_derniere_profondeur_finie(self):
        """Arrêté en pleine recherche, Stockfish mélange deux profondeurs : ici, d2d4 vient de passer devant, et e2e4 s'affiche une deuxième fois."""
        finies = ['info depth 7 multipv 1 score cp 30 nodes 900 pv e2e4 e7e5', 'info depth 7 multipv 2 score cp 20 nodes 900 pv d2d4 d7d5']
        coupees = ['info depth 8 multipv 1 score cp 45 nodes 1000 pv d2d4 g8f6', 'info depth 7 multipv 2 score cp 30 nodes 1000 pv e2e4 e7e5', 'bestmove d2d4']
        self.assertEqual(moteur.lire_finies(finies + coupees), [{'t': 'cp', 'v': 30, 'pv': ['e2e4', 'e7e5']}, {'t': 'cp', 'v': 20, 'pv': ['d2d4', 'd7d5']}])
        self.assertEqual(moteur.lire_finies(finies), moteur.lire_suites(finies))
        self.assertEqual(moteur.lire_finies(['info depth 9 score mate 1 nodes 40 pv d1h5']), [{'t': 'mate', 'v': 1, 'pv': ['d1h5']}])      # un seul coup possible

    def test_l_echelle_d_un_stockfish_complet(self):
        self.assertEqual([moteur.vers_complet(v) for v in (0, 40, 352, -352, 712, -712)], [0, 40, 400, -400, 800, -800])
        valeurs = [moteur.vers_complet(v) for v in range(-3000, 3001)]
        self.assertEqual(valeurs, sorted(valeurs))      # un plus grand avantage le reste


class FauxStockfish:
    """Il répond l'effort demandé, sans réfléchir."""
    ouverts = []

    def __init__(self):
        self.ouverts.append(self)
        self.recus = []

    async def demander(self, ordres):
        self.recus.append(ordres.split('\n'))
        return 'info depth 1 score cp %s nodes 1 pv e2e4\nbestmove e2e4' % ordres.split()[-1]

    def fermer(self):
        self.ouverts.remove(self)


class Etapes(unittest.IsolatedAsyncioTestCase):
    """Un long travail donne des positions à évaluer, reçoit leurs évaluations, et recommence jusqu'à son résultat."""

    def setUp(self):
        FauxStockfish.ouverts = self.ouverts = []
        self.compte = mock.Mock()

    async def test_chaque_etape_recoit_ses_evaluations(self):
        def travail():
            self.assertEqual([suites[0]['v'] for suites in (yield [([], 10, 1), ([], 20, 1)], self.compte)], [10, 20])
            self.assertEqual(len(self.ouverts), 3)
            self.assertEqual([suites[0]['v'] for suites in (yield [([], 30, 1)], self.compte)], [30])
            self.assertEqual(len(self.ouverts), 3)      # les mêmes servent jusqu'au bout
            return 'fini'
        self.assertEqual(await web.mener(travail(), FauxStockfish, 3), 'fini')
        self.assertEqual((self.compte.call_count, self.ouverts), (3, []))

    async def test_un_parcours_occupe_un_seul_stockfish(self):
        parcours, seule = moteur.Parcours([[], ['e2e4'], ['e2e4', 'e7e5']], 'depth 7', 2), ([], 60000, 2)

        def travail():
            vues, *autres = yield [parcours, seule, seule, seule, seule], self.compte
            self.assertEqual([suites[0]['v'] for suites in vues], [7, 7, 7])      # une évaluation par position, dans l'ordre demandé
            self.assertEqual([suites[0]['v'] for suites in autres], [60000] * 4)
            self.assertEqual(self.ouverts[0].recus[:3], moteur.etapes(parcours))      # les autres demandes passent à côté, ou attendent
            return 'fini'
        self.assertEqual(await web.mener(travail(), FauxStockfish, 2), 'fini')
        self.assertEqual(self.compte.call_count, 5)      # il compte pour une demande

    async def test_rien_a_evaluer(self):
        def travail():
            self.assertEqual((yield moteur.PAUSE), [])
            self.assertEqual(self.ouverts, [])      # inutile d'en démarrer
            return 'fini'
        self.assertEqual(await web.mener(travail(), FauxStockfish, 3), 'fini')

    async def test_une_erreur_arrive_dans_le_travail(self):
        def travail(attendue):
            try:
                yield [([], 10, 1)], mock.Mock(side_effect=ZeroDivisionError)
            except attendue:
                yield moteur.PAUSE
                return 'rattrapée'
        self.assertEqual(await web.mener(travail(ZeroDivisionError), FauxStockfish, 1), 'rattrapée')
        with self.assertRaises(ZeroDivisionError):
            await web.mener(travail(KeyError), FauxStockfish, 1)
        self.assertEqual(self.ouverts, [])


if __name__ == '__main__':
    unittest.main()
