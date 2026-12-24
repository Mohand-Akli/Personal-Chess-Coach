"""Les étiquettes, la précision et les explications, à partir d'une vraie analyse de Stockfish déjà enregistrée."""
import unittest

from src import analyse, chesscom
from src.echecs import Position

from .outils import LIVRE, fiche, opera

MAUVAISES = ('imprecision', 'erreur', 'manque', 'gaffe')


class Etiquettes(unittest.TestCase):
    def setUp(self):
        self.d = opera()
        analyse.etiqueter(self.d, LIVRE)

    def test_partie_de_l_opera(self):
        obtenues = {'%d%s%s' % (x['no'], '.' if x['blancs'] else '...', x['san']): x['etiquette'] for x in self.d['coups']}
        for coup, attendue in {'1.e4': 'theorique', '4...Bxf3': 'erreur', '6...Nf6': 'erreur', '8.Nc3': 'bon', '9...b5': 'erreur', '16.Qb8+': 'brillant', '17.Rd8#': 'excellent'}.items():
            with self.subTest(coup=coup):
                self.assertEqual(obtenues[coup], attendue)

    def test_le_premier_choix_de_stockfish_n_est_jamais_une_faute(self):
        for x in self.d['coups']:
            if x['uci'] == x['meilleur_uci']:
                self.assertEqual(x['perte'], 0)
                self.assertNotIn(x['etiquette'], MAUVAISES)

    def test_une_gaffe_coute_du_materiel_ou_un_mat(self):
        coup = next(x for x in self.d['coups'] if x['san'] == 'c6')      # un coup tranquille
        self.assertFalse(analyse.coute(coup))
        self.assertTrue(analyse.coute(dict(coup, apres={'t': 'mate', 'v': 3})))
        self.assertTrue(analyse.coute(next(x for x in self.d['coups'] if x['san'] == 'b5')))      # laisse prendre un pion

    def test_une_grosse_perte_sans_materiel_reste_une_erreur(self):
        coup = next(x for x in self.d['coups'] if x['san'] == 'c6')
        coup.update(meilleur='a6', meilleur_uci='a7a6', avant={'t': 'cp', 'v': 0}, apres={'t': 'cp', 'v': 900}, reponse=[], reponse_uci=[])
        analyse.etiqueter(self.d, LIVRE)
        self.assertEqual(coup['etiquette'], 'erreur')
        coup['apres'] = {'t': 'mate', 'v': 4}
        analyse.etiqueter(self.d, LIVRE)
        self.assertEqual(coup['etiquette'], 'gaffe')


class CoupsRares(unittest.TestCase):
    """« Brillant » et « excellent », sur des positions de vraies parties dont chess.com a donné l'étiquette. Évaluations de Stockfish 19, pour le camp au trait."""
    FOU_POUR_DEUX_PIONS = '1r5k/2b2prp/1p2p3/p7/2PQ3P/1P3qP1/P4P2/3R1RK1 b - - 3 28', 'Bxg3', 883, 632, 949
    PLUSIEURS_MATS = '1r5k/5prp/1p2p3/p7/2PQ3P/1P1R1qb1/P4P2/5RK1 b - - 1 29', 'Bh2+', 'mat', 'mat', 'mat'

    def etiquette(self, fen, san, avant, second, apres, elo=549):
        p = Position(fen)
        e = lambda v: {'t': 'mate', 'v': 2} if v == 'mat' else {'t': 'cp', 'v': v}
        x = {'no': 28, 'blancs': p.blancs, 'moi': True, 'san': san, 'uci': p.uci(p.lire_san(san)), 'fen': fen, 'avant': e(avant), 'second': e(second),
             'apres': {'t': 'mate', 'v': -1} if apres == 'mat' else {'t': 'cp', 'v': -apres}, 'reponse_uci': [], 'perte': 0}
        x['meilleur_uci'] = x['uci']
        analyse.etiqueter({'elo': elo, 'elo_lui': elo, 'ouverture': '', 'coups': [x]}, LIVRE)
        return x['etiquette']

    def test_un_fou_contre_deux_pions_est_brillant_chez_un_debutant(self):
        self.assertEqual(self.etiquette(*self.FOU_POUR_DEUX_PIONS), 'brillant')

    def test_a_un_meilleur_niveau_il_faut_donner_davantage(self):
        self.assertEqual(self.etiquette(*self.FOU_POUR_DEUX_PIONS, elo=1500), 'meilleur')

    def test_rien_de_brillant_si_la_partie_etait_gagnee_sans_ce_coup(self):
        self.assertEqual(self.etiquette(*self.PLUSIEURS_MATS), 'meilleur')
        self.assertEqual(self.etiquette('8/7p/8/8/4P3/2kP4/P1p2RPP/6K1 w - - 1 50', 'Rxc2+', 748, 675, 777, elo=485), 'meilleur')

    def test_un_echange_n_est_pas_un_sacrifice(self):
        self.assertEqual(self.etiquette('r2q1r1k/1bppbp1p/1p2p3/p3P3/1n1P4/1PNB1N2/P1PQ1PPP/R3K2R b KQ - 1 12', 'Nxd3+', 16, 10, 5), 'meilleur')

    def test_le_seul_coup_qui_gagne_est_excellent_meme_si_c_est_mat(self):
        self.assertEqual(self.etiquette('1r5k/5prp/1p2p3/p7/2PQ3P/1P1R1q2/P4P1K/5R2 b - - 0 30', 'Qg2#', 'mat', -2, 'mat'), 'excellent')


class Precision(unittest.TestCase):
    def coup(self, avant, apres, meilleur=False):
        return {'uci': 'e2e4', 'meilleur_uci': 'e2e4' if meilleur else 'd2d4', 'avant': {'t': 'cp', 'v': avant}, 'apres': {'t': 'cp', 'v': apres}, 'seul': False}

    def test_partie_parfaite(self):
        # Stockfish change un peu d'avis d'un coup à l'autre : cela ne doit rien coûter quand on a joué son premier choix.
        self.assertEqual(analyse.exactitude([self.coup(30, 10, meilleur=True)] * 20), 100)
        self.assertLess(analyse.exactitude([self.coup(30, 10)] * 20), 100)

    def test_plus_on_perd_moins_on_est_precis(self):
        notes = [analyse.exactitude([self.coup(0, perte)] * 20) for perte in (0, 50, 150, 400)]
        self.assertEqual(notes, sorted(notes, reverse=True))
        self.assertGreaterEqual(notes[-1], 0)

    def test_un_coup_force_ne_compte_pas(self):
        self.assertIsNone(analyse.exactitude([dict(self.coup(0, 900), seul=True)]))

    def test_classement(self):
        self.assertIsNone(analyse.classement(None, 800, 800))
        self.assertLess(analyse.classement(50, 800, 800), analyse.classement(80, 800, 800))
        self.assertGreaterEqual(analyse.classement(0, 400, 400), 100)


class LaFiche(unittest.TestCase):
    def test_vue_du_gagnant(self):
        f = fiche()
        self.assertEqual((f['id'], f['disc'], f['cadence'], f['r'], f['comment']), ('1858', 'rapide', '10 min', 'V', 'par échec et mat'))
        self.assertGreater(f['moi']['prec'], 90)
        self.assertGreater(f['moi']['prec'], f['lui']['prec'])
        self.assertEqual([x['s'] for x in f['m'][:4]], ['e4', 'e5', 'Cf3', 'd6'])      # notation française
        self.assertEqual(f['m'][-1]['e'], '#')

    def test_vue_du_perdant(self):
        f = fiche(moi='black')
        self.assertEqual((f['r'], f['moi']['c'], f['comment']), ('D', 'b', 'par échec et mat'))
        self.assertTrue(f['resume'] and f['lecon'])
        self.assertEqual(f['dec'] % 2, 1)      # le moment décisif d'une défaite est un coup du perdant

    def test_chaque_coup_montre_une_position_jouable(self):
        f, p = fiche(), Position()
        for x in f['m']:
            if 'b' in x:
                self.assertIn(p.lire_uci(x['b']), p.legaux())
            p = p.jouer(p.lire_uci(x['u']))
            if 'r' in x:
                self.assertIn(p.lire_uci(x['r']), p.legaux())
            self.assertTrue(x['x'], x['s'])

    def test_la_precision_officielle_passe_avant_l_estimation(self):
        d = opera()
        analyse.etiqueter(d, LIVRE)
        f = analyse.fiche(d, 'Joueur', officiel={'white': 97.3, 'black': 61.2})
        self.assertEqual((f['moi']['prec'], f['lui']['prec'], f['off']), (97.3, 61.2, True))


class ChessCom(unittest.TestCase):
    def test_pseudos(self):
        self.assertTrue(chesscom.pseudo_valide('Joueur_1-2'))
        for mauvais in ('ab', 'a' * 26, '../..', 'a b', '', None, 12):
            self.assertFalse(chesscom.pseudo_valide(mauvais))

    def test_cadences(self):
        self.assertEqual([chesscom.cadence(c) for c in ('600', '180+2', '30', '90')], ['10 min', '3 min + 2 s', '30 s', '1 min 30 s'])


if __name__ == '__main__':
    unittest.main()
