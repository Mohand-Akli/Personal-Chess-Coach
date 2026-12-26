"""Les étiquettes, la précision et les explications, à partir d'une vraie analyse de Stockfish déjà enregistrée."""
import math
import unittest

from src import analyse, chesscom, explications
from src.echecs import Position

from .outils import LIVRE, fiche, opera

MAUVAISES = ('imprecision', 'erreur', 'manque', 'gaffe')


class Etiquettes(unittest.TestCase):
    def setUp(self):
        self.d = opera()
        analyse.etiqueter(self.d, LIVRE)

    def test_partie_de_l_opera(self):
        obtenues = {'%d%s%s' % (x['no'], '.' if x['blancs'] else '...', x['san']): x['etiquette'] for x in self.d['coups']}
        for coup, attendue in {'1.e4': 'theorique', '4...Bxf3': 'imprecision', '6...Nf6': 'erreur', '8.Nc3': 'bon', '9...b5': 'erreur', '16.Qb8+': 'brillant', '17.Rd8#': 'excellent'}.items():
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


def valeur(v):
    """Une évaluation écrite court : 150 (centipions), 'M3' (mate en 3) ou 'M-3' (est maté en 3)."""
    return {'t': 'mate', 'v': int(v[1:])} if isinstance(v, str) else {'t': 'cp', 'v': v}


def etiquettes(*joues, elo=549):
    """Les étiquettes de coups qui se suivent. Chacun : position, coup, évaluations avant, du deuxième choix et après, vues par le joueur du coup,
    puis le premier choix de Stockfish si c'en est un autre, et la réponse."""
    coups = []
    for fen, san, avant, second, apres, *reste in joues:
        p = Position(fen)
        meilleur, reponse = (reste + [None, []])[:2] if len(reste) != 1 else (reste[0], [])
        e = valeur(apres)
        coups.append({'no': 28, 'blancs': p.blancs, 'moi': True, 'san': san, 'uci': p.uci(p.lire_san(san)), 'fen': fen, 'avant': valeur(avant), 'second': valeur(second),
                      'apres': {'t': e['t'], 'v': -e['v']}, 'reponse_uci': reponse, 'reponse': [], 'perte': 0})
        coups[-1]['meilleur'] = meilleur or san
        coups[-1]['meilleur_uci'] = p.uci(p.lire_san(coups[-1]['meilleur']))
    analyse.etiqueter({'elo': elo, 'elo_lui': elo, 'ouverture': '', 'coups': coups}, LIVRE)
    return [x['etiquette'] for x in coups]


class CommeChessCom(unittest.TestCase):
    """Des positions de vraies parties dont chess.com a donné l'étiquette. Évaluations de Stockfish 19."""
    FINALE = '3R4/5ppk/7p/2N5/K7/p1r2P2/P5PP/b7 w - - 2 37', 'Kb4', -5, -6, -156, 'Rd1', ['c3c2', 'g2g4', 'a1f6', 'd8d7', 'c2a2']

    def test_seul_le_premier_choix_est_le_meilleur(self):
        depart = '8/2q3rk/1p3Rpp/1Pp5/2P5/8/6PP/5RK1 w - - 0 1'
        self.assertEqual(etiquettes((depart, 'R6f3', 40, 40, 40)), ['meilleur'])
        self.assertEqual(etiquettes((depart, 'R6f3', 40, 40, 40, 'R6f2')), ['tres_bien'])      # aussi bon, mais ce n'est pas le premier choix

    def test_la_courbe_est_douce_chez_un_debutant(self):
        self.assertEqual(etiquettes(('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', 'b3', 35, 30, -24, 'e4')), ['imprecision'])
        self.assertEqual(etiquettes(('r1b2rk1/ppp2ppp/2n5/8/8/2N5/PPP2PPP/R1B2RK1 b - - 0 1', 'a6', 87, 80, 42, 'Bf5')), ['bon'])

    def test_un_coup_force_est_mis_a_part(self):
        self.assertEqual(etiquettes(('7k/8/8/8/8/8/6q1/7K w - - 0 1', 'Kxg2', 0, 0, 0)), ['force'])

    def test_un_mat_garde_a_la_meme_distance_est_tres_bien(self):
        self.assertEqual(etiquettes(('2q5/6p1/7p/2k5/K7/5P2/6PP/8 b - - 14 58', 'Kc4', 'M4', 'M4', 'M3', 'Qb7')), ['tres_bien'])
        self.assertEqual(etiquettes(('1q6/6p1/7p/8/8/2k2P2/K5PP/8 w - - 19 61', 'Ka1', 'M-1', 'M-1', 'M-1', 'g3')), ['tres_bien'])
        self.assertEqual(etiquettes(('2q5/6p1/7p/2k5/K7/5P2/6PP/8 b - - 14 58', 'Kc4', 'M4', 'M4', 'M3')), ['meilleur'])      # le premier choix de Stockfish

    def test_un_mat_plus_lent_ou_subi_plus_vite_est_bon(self):
        self.assertEqual(etiquettes(('8/5Rpk/2K4p/8/8/5P2/q5PP/1r6 b - - 3 44', 'Qxf7', 'M4', 'M6', 'M5', 'Rc1+')), ['bon'])
        self.assertEqual(etiquettes(('8/5qpk/3K3p/8/8/5P2/6PP/4r3 w - - 2 46', 'Kc6', 'M-5', 'M-4', 'M-4', 'Kc5')), ['bon'])

    def test_un_mat_tout_proche_laisse_passer_est_manque(self):
        self.assertEqual(etiquettes(('4Q3/8/8/6k1/4Q3/7P/7P/6K1 w - - 3 62', 'Qf3', 'M1', 'M2', 'M2', 'Q8g6#')), ['manque'])
        self.assertEqual(etiquettes(('4Q3/8/7k/8/8/5Q1P/7P/6K1 w - - 5 63', 'Qg8', 'M2', 'M2', 0, 'Qg4')), ['manque'])
        self.assertEqual(etiquettes(('4Q3/8/7k/8/8/5Q1P/7P/6K1 w - - 5 63', 'Qg8', 'M6', 'M6', 1100, 'Qg4')), ['bon'])      # le mat était encore loin

    def test_dans_une_position_perdue(self):
        partie = 'rn3rk1/3b1ppp/5b2/2q5/p1Pp4/1Q3P2/PB1P2PP/2KR1BNR w - - 0 19', 'Qb7', -500, -942
        self.assertEqual(etiquettes((*partie, -955, 'Qa3', ['d7c6', 'b7a8', 'c6a8'])), ['erreur'])      # la dame y passe : perdu, mais une erreur quand même
        self.assertEqual(etiquettes((*partie, -540, 'Qa3')), ['tres_bien'])
        self.assertEqual(etiquettes((*partie, 'M-2', 'Qa3')), ['erreur'])
        self.assertEqual(etiquettes((*partie[:2], -1250, -1300, -1400, 'Qa3')), ['erreur'])
        self.assertEqual(etiquettes((*partie[:2], -1600, -1650, -1800, 'Qa3')), ['tres_bien'])      # tout est déjà perdu
        self.assertEqual(etiquettes((*partie[:2], -1175, -1280, 'M-7', 'Qa3')), ['bon'])

    def test_punir_l_erreur_qui_change_la_partie_est_excellent(self):
        punition = '3R4/5ppk/7p/2N5/1K6/p1r2P2/P5PP/b7 b - - 3 37', 'Rc2', 156, 23, 177
        self.assertEqual(etiquettes(self.FINALE, punition), ['erreur', 'excellent'])
        self.assertEqual(etiquettes((*self.FINALE[:4], -20, *self.FINALE[5:]), punition), ['tres_bien', 'meilleur'])      # sans erreur à punir
        self.assertEqual(etiquettes((*self.FINALE[:2], -156, -160, -400, *self.FINALE[5:]), (*punition[:2], 400, 380, 400)), ['erreur', 'excellent'])      # il gagnait déjà

    def test_ne_pas_punir_une_erreur_est_un_coup_manque(self):
        gaffe = 'rn2r1k1/2qb1ppp/5b2/1pP5/p2p4/2PQ1P2/PB1P2PP/2KR1BNR b - - 0 17', 'b4', 460, 100, -60, 'dxc3', ['c3b4', 'b8a6', 'b4b5', 'a6c5']
        self.assertEqual(etiquettes(gaffe, ('rn2r1k1/2qb1ppp/5b2/2P5/pp1p4/2PQ1P2/PB1P2PP/2KR1BNR w - - 0 18', 'Kb1', 60, 0, -140, 'cxb4'))[1], 'manque')
        self.assertEqual(etiquettes(gaffe, ('rn2r1k1/2qb1ppp/5b2/2P5/pp1p4/2PQ1P2/PB1P2PP/2KR1BNR w - - 0 18', 'Kb1', 60, 0, -140, 'cxb4', ['d4c3', 'b2c1', 'c3d2']))[1], 'erreur')      # deux pions partent avec


class CoupsRares(unittest.TestCase):
    """« Brillant » et « excellent », sur des positions de vraies parties dont chess.com a donné l'étiquette. Évaluations de Stockfish 19, pour le camp au trait."""
    FOU_POUR_DEUX_PIONS = '1r5k/2b2prp/1p2p3/p7/2PQ3P/1P3qP1/P4P2/3R1RK1 b - - 3 28', 'Bxg3', 883, 632, 949
    PLUSIEURS_MATS = '1r5k/5prp/1p2p3/p7/2PQ3P/1P1R1qb1/P4P2/5RK1 b - - 1 29', 'Bh2+', 'M2', 'M2', 'M1'

    def test_un_fou_contre_deux_pions_est_brillant_chez_un_debutant(self):
        self.assertEqual(etiquettes(self.FOU_POUR_DEUX_PIONS), ['brillant'])

    def test_a_un_meilleur_niveau_il_faut_donner_davantage(self):
        self.assertEqual(etiquettes(self.FOU_POUR_DEUX_PIONS, elo=1500), ['meilleur'])

    def test_rien_de_brillant_si_la_partie_etait_gagnee_sans_ce_coup(self):
        self.assertEqual(etiquettes(self.PLUSIEURS_MATS), ['meilleur'])
        self.assertEqual(etiquettes(('8/7p/8/8/4P3/2kP4/P1p2RPP/6K1 w - - 1 50', 'Rxc2+', 748, 675, 777), elo=485), ['meilleur'])

    def test_un_echange_n_est_pas_un_sacrifice(self):
        self.assertEqual(etiquettes(('r2q1r1k/1bppbp1p/1p2p3/p3P3/1n1P4/1PNB1N2/P1PQ1PPP/R3K2R b KQ - 1 12', 'Nxd3+', 16, 10, 5)), ['meilleur'])

    def test_le_seul_coup_qui_gagne_est_excellent_meme_si_c_est_mat(self):
        self.assertEqual(etiquettes(('1r5k/5prp/1p2p3/p7/2PQ3P/1P1R1q2/P4P1K/5R2 b - - 0 30', 'Qg2#', 'M1', -2, 'M0')), ['excellent'])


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

    def test_la_precision_se_calcule_a_l_echelle_d_un_stockfish_complet(self):
        self.assertEqual(analyse.grande_echelle({'t': 'cp', 'v': -352}), {'t': 'cp', 'v': -400})      # voir moteur.ECHELLES
        self.assertEqual(analyse.grande_echelle({'t': 'mate', 'v': 3}), {'t': 'mate', 'v': 3})
        self.assertEqual(analyse.exactitude([self.coup(0, 100)] * 20), round(100 - 198 * (1 - math.exp(-7 * (1 / (1 + math.exp(-.0016 * 108)) - .5))), 1))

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

    def test_un_coup_force_n_est_pas_compte(self):
        f = fiche()
        force = next(x for x in f['m'] if x['s'] == 'Cxb8')
        self.assertEqual((force['c'], force['x']), ('force', 'Le seul coup possible.'))
        self.assertNotIn('force', f['lui']['lab'])
        self.assertEqual(sum(f['lui']['lab'].values()), len(f['m']) // 2 - 1)

    def test_un_excellent_coup_dit_pourquoi(self):
        d = opera()
        analyse.etiqueter(d, LIVRE)
        k = next(k for k, x in enumerate(d['coups']) if x['san'] == 'Qb3')
        d['coups'][k].update(etiquette='excellent', seul_bon=True)
        self.assertIn('Le seul bon coup de la position.', explications.expliquer(d, k)['texte'])
        d['coups'][k]['seul_bon'] = False      # d'autres coups gagnaient aussi : ce qui compte, c'est d'avoir puni son erreur
        self.assertEqual(explications.expliquer(d, k)['texte'], 'Le meilleur coup, juste au bon moment : il vient de se tromper, et tu en profites.')
        d['coups'][k]['moi'] = False
        self.assertEqual(explications.expliquer(d, k)['texte'], 'Le meilleur coup, juste au bon moment : tu viens de te tromper, et il en profite.')

    def test_un_mat_en_un_rate_est_montre_meme_si_le_mat_tient_encore(self):
        d = opera()
        d['coups'][-1].update(san='Rd7', uci='d1d7', apres={'t': 'mate', 'v': -2}, reponse=['Nxd7'], reponse_uci=['b8d7'])
        analyse.etiqueter(d, LIVRE)
        self.assertEqual(d['coups'][-1]['etiquette'], 'manque')
        self.assertEqual(explications.expliquer(d, len(d['coups']) - 1)['texte'], 'Tu rates un mat en 1 : 17.Td8#.')

    def test_une_erreur_dans_une_position_perdue_ne_compte_pas_les_miettes(self):
        """« Tes chances de gagner tombent de 6 % à 4 % » n'apprendrait rien."""
        d = opera()
        k = next(k for k, x in enumerate(d['coups']) if x['san'] == 'c6')
        d['coups'][k].update(meilleur='a6', meilleur_uci='a7a6', suite=['a6'], avant={'t': 'cp', 'v': -650}, apres={'t': 'cp', 'v': 800}, chances0=8.4, chances1=5, reponse=['a4'], reponse_uci=['a2a4'])
        analyse.etiqueter(d, LIVRE)
        self.assertEqual(d['coups'][k]['etiquette'], 'erreur')
        self.assertEqual(explications.expliquer(d, k)['texte'], 'Sa position était déjà perdue, et 9.a4 l’aggrave encore. Il fallait jouer a6.')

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
