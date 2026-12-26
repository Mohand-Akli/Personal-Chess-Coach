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

    def test_l_echelle_d_un_stockfish_complet(self):
        self.assertEqual([moteur.vers_complet(v) for v in (0, 40, 352, -352, 712, -712)], [0, 40, 400, -400, 800, -800])
        valeurs = [moteur.vers_complet(v) for v in range(-3000, 3001)]
        self.assertEqual(valeurs, sorted(valeurs))      # un plus grand avantage le reste


class FauxStockfish:
    """Il répond l'effort demandé, sans réfléchir."""
    ouverts = []

    def __init__(self):
        self.ouverts.append(self)

    async def demander(self, ordres):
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
