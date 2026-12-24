"""Le dialogue avec Stockfish. Ces tests sont sautés s'il n'est pas installé."""
import os
import sys
import tempfile
import unittest
from unittest import mock

from src import analyse, moteur

from .outils import LIVRE, FauxChessCom

STOCKFISH = moteur.trouver()


class Recherche(unittest.TestCase):
    def test_la_variable_stockfish_passe_en_premier(self):
        with tempfile.TemporaryDirectory() as dossier:
            faux = os.path.join(dossier, 'stockfish.exe' if sys.platform == 'win32' else 'stockfish')
            with open(faux, 'w') as f:
                f.write('')
            os.chmod(faux, 0o755)
            with mock.patch.dict(os.environ, STOCKFISH=faux):
                self.assertEqual(moteur.trouver(), faux)
                self.assertEqual(moteur.trouver(os.path.join(dossier, 'absent')), faux)

    def test_sans_stockfish(self):
        with self.assertRaises(moteur.StockfishAbsent):
            moteur.Equipe(None, 1)


@unittest.skipUnless(STOCKFISH, 'Stockfish n’est pas installé')
class Dialogue(unittest.TestCase):
    def test_trouve_un_mat_en_un(self):
        with moteur.Equipe(STOCKFISH, 1) as equipe:
            suites = equipe.evaluer('e2e4 e7e5 f1c4 b8c6 d1h5 g8f6'.split(), 20000, 2)
        self.assertEqual((suites[0]['t'], suites[0]['v'], suites[0]['pv']), ('mate', 1, ['h5f7']))
        self.assertEqual(len(suites), 2)

    def test_analyse_une_partie_entiere(self):
        partie, etapes = FauxChessCom().ajouter(1, 1735689600), []
        d = analyse.analyser(partie, 'Joueur', LIVRE, STOCKFISH, lambda fait, total: etapes.append(fait / total), noeuds=(5000, 20000), moteurs=2)
        self.assertEqual(len(d['coups']), 33)
        self.assertEqual(d['coups'][-1]['etiquette'], 'meilleur')      # l'échec et mat
        self.assertEqual(etapes[-1], 1)
        f = analyse.fiche(d, 'Joueur')
        self.assertGreater(f['moi']['prec'], f['lui']['prec'])


if __name__ == '__main__':
    unittest.main()
