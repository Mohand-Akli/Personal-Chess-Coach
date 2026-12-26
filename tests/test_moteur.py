"""Le dialogue avec Stockfish. Les tests qui en ont besoin sont sautés s'il n'est pas installé."""
import io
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


class Echelle(unittest.TestCase):
    """Les formules d'analyse.py sont réglées sur Stockfish 19. À avantage égal, Stockfish 17 donne des évaluations plus petites."""

    def evaluer(self, nom, *scores):
        """Ce que rend un faux Stockfish qui porte ce nom et répond ces évaluations."""
        infos = ['info depth 9 multipv %d score %s nodes 100 pv e2e4 e7e5' % (k + 1, s) for k, s in enumerate(scores)]
        reponses = io.StringIO('\n'.join(['id name ' + nom, 'id author X', 'uciok', 'readyok'] + infos + ['bestmove e2e4']) + '\n')
        with mock.patch('subprocess.Popen', return_value=mock.Mock(stdout=reponses)):
            return [(s['t'], s['v']) for s in moteur.Moteur('stockfish').evaluer([], 100, len(scores))]

    def test_stockfish_17_est_ramene_a_l_echelle_du_19(self):
        for nom in ('Stockfish 17', 'Stockfish 17.1'):
            with self.subTest(nom=nom):
                self.assertEqual(self.evaluer(nom, 'cp 400', 'cp 200', 'cp 100', 'cp 0', 'cp -100', 'cp -400'),
                                 [('cp', 540), ('cp', 235), ('cp', 100), ('cp', 0), ('cp', -100), ('cp', -540)])

    def test_un_mat_reste_un_mat(self):
        self.assertEqual(self.evaluer('Stockfish 17.1', 'mate 400', 'mate -3'), [('mate', 400), ('mate', -3)])

    def test_les_autres_versions_ne_changent_pas(self):
        for nom in ('Stockfish 19', 'Stockfish 16.1', 'Stockfish 170', 'Stockfish dev-20261117-abc', ''):
            with self.subTest(nom=nom):
                self.assertEqual(self.evaluer(nom, 'cp 400', 'cp -400'), [('cp', 400), ('cp', -400)])

    def test_un_plus_grand_avantage_le_reste(self):
        valeurs = [moteur.comme_stockfish_19(v) for v in range(-1500, 1501)]
        self.assertEqual(valeurs, sorted(valeurs))


class FausseEquipe:
    """Des moteurs qui répondent l'effort demandé, sans réfléchir."""
    ouvertes = []

    def __init__(self, chemin, nombre):
        if not chemin:
            raise moteur.StockfishAbsent('Stockfish est introuvable.')
        self.ouvertes.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        self.ouvertes.remove(self)

    def evaluer_tout(self, demandes, apres_chacune):
        for _ in demandes:
            apres_chacune()
        return [effort for _, effort, _ in demandes]


class Etapes(unittest.TestCase):
    """Un long travail donne des positions à évaluer, reçoit leurs évaluations, et recommence jusqu'à son résultat."""

    def setUp(self):
        FausseEquipe.ouvertes = self.ouvertes = []
        remplacement = mock.patch.object(moteur, 'Equipe', FausseEquipe)
        remplacement.start()
        self.addCleanup(remplacement.stop)
        self.compte = mock.Mock()

    def test_chaque_etape_recoit_ses_evaluations(self):
        def travail():
            self.assertEqual((yield [([], 10, 1), ([], 20, 1)], self.compte), [10, 20])
            self.assertEqual(len(self.ouvertes), 1)
            self.assertEqual((yield [([], 30, 1)], self.compte), [30])
            self.assertEqual(len(self.ouvertes), 1)      # la même équipe sert jusqu'au bout
            return 'fini'
        self.assertEqual(moteur.mener(travail(), 'stockfish'), 'fini')
        self.assertEqual((self.compte.call_count, self.ouvertes), (3, []))

    def test_sans_position_stockfish_n_est_pas_lance(self):
        def travail():
            self.assertEqual((yield moteur.PAUSE), [])
            self.assertEqual((yield [], self.compte), [])
            return 'fini'
        self.assertEqual(moteur.mener(travail(), None), 'fini')

    def test_un_seul_moteur_si_on_le_demande(self):
        def travail():
            yield [([], 10, 1)], self.compte
        with mock.patch.object(moteur, 'Equipe', side_effect=FausseEquipe) as equipe:
            moteur.mener(travail(), 'stockfish', 1)
        equipe.assert_called_once_with('stockfish', 1)

    def test_une_erreur_revient_au_travail_qui_decide_de_la_suite(self):
        self.compte.side_effect = ZeroDivisionError
        def travail(rattraper):
            try:
                yield [([], 10, 1)], self.compte
            except rattraper:
                yield moteur.PAUSE
                return 'rattrapée'
        self.assertEqual(moteur.mener(travail(ZeroDivisionError), 'stockfish'), 'rattrapée')
        self.assertEqual(moteur.mener(travail(moteur.StockfishAbsent), None), 'rattrapée')
        with self.assertRaises(ZeroDivisionError):
            moteur.mener(travail(KeyError), 'stockfish')
        self.assertEqual(self.ouvertes, [])


@unittest.skipUnless(STOCKFISH, 'Stockfish n’est pas installé')
class Dialogue(unittest.TestCase):
    def test_trouve_un_mat_en_un(self):
        with moteur.Equipe(STOCKFISH, 1) as equipe:
            suites = equipe.evaluer('e2e4 e7e5 f1c4 b8c6 d1h5 g8f6'.split(), 20000, 2)
        self.assertEqual((suites[0]['t'], suites[0]['v'], suites[0]['pv']), ('mate', 1, ['h5f7']))
        self.assertEqual(len(suites), 2)

    def test_tout_est_referme(self):
        with moteur.Equipe(STOCKFISH, 2) as equipe:
            equipe.moteurs[1].programme.kill()      # celui-là s'est arrêté avant la fin
        for m in equipe.moteurs:
            self.assertTrue(m.programme.stdin.closed and m.programme.stdout.closed)
            self.assertIsNotNone(m.programme.returncode)

    def test_plusieurs_positions_a_la_fois(self):
        compte = mock.Mock()
        with moteur.Equipe(STOCKFISH, 2) as equipe:
            r = equipe.evaluer_tout([('e2e4 e7e5 f1c4 b8c6 d1h5 g8f6'.split(), 5000, 1), ([], 5000, 2), ('f2f3 e7e5 g2g4'.split(), 5000, 1)], compte)
        self.assertEqual([len(suites) for suites in r], [1, 2, 1])      # dans l'ordre des demandes
        self.assertEqual((r[0][0]['pv'], r[2][0]['pv'], compte.call_count), (['h5f7'], ['d8h4'], 3))

    def test_analyse_une_partie_entiere(self):
        partie, etapes = FauxChessCom().ajouter(1, 1735689600), []
        d = moteur.mener(analyse.analyser(partie, 'Joueur', LIVRE, lambda fait, total: etapes.append(fait / total), noeuds=(5000, 20000)), STOCKFISH)
        self.assertEqual(len(d['coups']), 33)
        self.assertEqual(d['coups'][-1]['etiquette'], 'excellent')      # l'échec et mat : le seul coup qui gagne
        self.assertEqual(etapes[-1], 1)
        f = analyse.fiche(d, 'Joueur')
        self.assertGreater(f['moi']['prec'], f['lui']['prec'])


if __name__ == '__main__':
    unittest.main()
