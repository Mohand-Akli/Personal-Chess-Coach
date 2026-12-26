"""Les étiquettes, la précision et les explications, à partir d'une vraie analyse de Stockfish déjà enregistrée."""
import collections
import itertools
import math
import random
import unittest

from src import analyse, chesscom, explications, moteur
from src.echecs import Position

from .outils import LIVRE, FauxChessCom, fiche, opera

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

    def test_une_grosse_perte_est_une_gaffe(self):
        coup = next(x for x in self.d['coups'] if x['san'] == 'c6')
        for apres in ({'t': 'cp', 'v': 900}, {'t': 'mate', 'v': 4}):
            coup.update(meilleur='a6', meilleur_uci='a7a6', avant={'t': 'cp', 'v': 0}, apres=apres, reponse=[], reponse_uci=[])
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


class LesRegards(unittest.TestCase):
    """Les étiquettes viennent de plusieurs recherches légères, comme celle de l'aperçu de chess.com. L'évaluation profonde, elle, sert aux explications et à la précision."""

    def test_une_analyse_les_demande_en_premier(self):
        partie = FauxChessCom().ajouter(1, 0, coups='1.e4 e5 2.Qh5 Nc6 3.Bc4 Nf6 4.Qxf7#')
        travail = analyse.analyser(partie, 'Joueur', LIVRE)
        demandes, _ = next(travail)
        parcours = demandes[:len(analyse.REGARDS)]
        for p, (limite, variantes, sens) in zip(parcours, analyse.REGARDS):
            self.assertIsInstance(p, moteur.Parcours)
            self.assertEqual((p.limite, p.variantes), (limite, variantes))
            self.assertEqual([len(coups) for coups in p.positions], [0, 1, 2, 3, 4, 5, 6][::sens])      # la dernière position est un mat : rien à chercher
        self.assertEqual([(len(coups), noeuds, variantes) for coups, noeuds, variantes in demandes[len(parcours):]], [(k, 60000, 2) for k in range(7)])

        def suites(k):      # Stockfish aurait toujours joué autre chose, et chaque position vaut 10 centipions de plus que la précédente
            return [{'t': 'cp', 'v': 10 * k, 'pv': ['a2a3', 'a7a6'][k % 2:][:1]}, {'t': 'cp', 'v': 0, 'pv': ['h2h3', 'h7h6'][k % 2:][:1]}]
        with self.assertRaises(StopIteration) as fin:
            travail.send([[suites(len(coups)) for coups in p.positions] for p in parcours] + [suites(k) for k in range(7)])
            travail.send([])
            travail.send([])
        for k, x in enumerate(fin.exception.value['coups']):
            self.assertEqual(len(x['regards']), len(analyse.REGARDS))
            for vu in x['regards']:
                self.assertEqual((vu['avant']['v'], vu['second']['v'], vu['meilleur_uci']), (10 * k, 0, ['a2a3', 'a7a6'][k % 2]))
                self.assertEqual((vu['apres']['t'], vu['apres']['v']), ('cp', 10 * (k + 1)) if k < 6 else ('mate', 0))

    def test_l_avancement_compte_un_regard_pour_plusieurs_positions(self):
        vu = []
        travail = analyse.analyser(FauxChessCom().ajouter(1, 0), 'mazidani', LIVRE, lambda fait, total: vu.append((fait, total)))
        demandes, avancer = next(travail)
        for demande in demandes:
            avancer(demande)
        faits = [0] + [fait for fait, _ in vu]
        pas = [b - a for a, b in zip(faits, faits[1:])]
        self.assertEqual(len(pas), len(demandes))
        regard, position = pas[0], pas[len(analyse.REGARDS)]
        self.assertTrue(0 < position <= regard)
        self.assertEqual(pas, [regard] * len(analyse.REGARDS) + [position] * (len(demandes) - len(analyse.REGARDS)))
        self.assertLess(faits[-1], vu[-1][1])      # il reste les coups douteux à vérifier

    def test_ils_votent_a_la_place_de_l_evaluation(self):
        d = opera()
        analyse.etiqueter(d, LIVRE)
        coup = next(x for x in d['coups'] if x['san'] == 'c6')
        for x in d['coups']:
            x['regards'] = [{c: x[c] for c in ('avant', 'apres', 'second', 'meilleur_uci')} for _ in range(4)]
        avant = [x['etiquette'] for x in d['coups']]
        analyse.etiqueter(d, LIVRE)
        self.assertEqual([x['etiquette'] for x in d['coups']], avant)      # tous d'accord avec elle
        for vu in coup['regards']:
            vu.update(meilleur_uci='a7a6', avant={'t': 'cp', 'v': 0}, apres={'t': 'cp', 'v': 900})
        analyse.etiqueter(d, LIVRE)
        self.assertEqual(coup['etiquette'], 'gaffe')
        self.assertLess(coup['perte'], 20)      # ce que le coup coûte vraiment ne change pas

    def test_les_nombres_suivent_la_moyenne_des_regards(self):
        """Donner à chacun l'étiquette la plus votée les pencherait tous du même côté."""
        hesitant, sur = collections.Counter(meilleur=3, tres_bien=1), collections.Counter(bon=4)
        self.assertEqual(collections.Counter(analyse.repartir([hesitant] * 4, ['meilleur'] * 4)), {'meilleur': 3, 'tres_bien': 1})
        self.assertEqual(analyse.repartir([hesitant, sur, hesitant], ['meilleur', 'bon', 'meilleur']), ['meilleur', 'bon', 'meilleur'])
        self.assertEqual(analyse.repartir([], []), [])
        hasard, sans_voix, coups = random.Random(1), 0, 0
        for _ in range(200):
            votes = [collections.Counter(hasard.choices(analyse.ETIQUETTES[4:9], (6, 5, 3, 2, 1), k=6)) for _ in range(hasard.randrange(1, 40))]
            donnees = analyse.repartir(votes, [max(v, key=v.get) for v in votes])
            for e, n in sum(votes, collections.Counter()).items():
                self.assertLess(abs(donnees.count(e) - n / 6), 1)      # à l'arrondi près
            sans_voix += sum(not v[e] for v, e in zip(votes, donnees))
            coups += len(votes)
        self.assertLess(sans_voix / coups, .005)      # presque toujours, au moins un regard a donné cette étiquette au coup

    def test_la_recherche_profonde_choisit_les_coups(self):
        """Les regards comptent une erreur sur deux coups qui se ressemblent : elle va à celui que la recherche profonde juge le plus mal."""
        doute = collections.Counter(bon=3, erreur=3)
        self.assertEqual(analyse.repartir([doute, doute], ['bon', 'gaffe']), ['bon', 'erreur'])
        self.assertEqual(analyse.repartir([doute, doute], ['imprecision', 'tres_bien']), ['erreur', 'bon'])
        self.assertEqual(analyse.repartir([collections.Counter(bon=6), collections.Counter(erreur=6)], ['gaffe', 'bon']), ['bon', 'erreur'])      # mais pas contre tous les regards


DEPART = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'


class CommeChessCom(unittest.TestCase):
    """Des positions de vraies parties, étiquetées comme dans l'aperçu que chess.com montre en fin de partie. Les seuils viennent de 421 aperçus de 260 parties."""
    FINALE = '3R4/5ppk/7p/2N5/K7/p1r2P2/P5PP/b7 w - - 2 37', 'Kb4', -5, -6, -156, 'Rd1', ['c3c2', 'g2g4', 'a1f6', 'd8d7', 'c2a2']

    def test_seul_le_premier_choix_est_le_meilleur(self):
        depart = '8/2q3rk/1p3Rpp/1Pp5/2P5/8/6PP/5RK1 w - - 0 1'
        self.assertEqual(etiquettes((depart, 'R6f3', 40, 40, 40)), ['meilleur'])
        self.assertEqual(etiquettes((depart, 'R6f3', 40, 40, 40, 'R6f2')), ['tres_bien'])      # aussi bon, mais ce n'est pas le premier choix

    def test_ce_que_coute_le_coup(self):
        """0,02, 0,05, 0,10 et 0,20 point attendu : les seuils que publie chess.com."""
        for apres, attendue in ((0, 'tres_bien'), (-30, 'tres_bien'), (-40, 'bon'), (-80, 'bon'), (-100, 'imprecision'), (-170, 'imprecision'), (-190, 'erreur'), (-370, 'erreur'), (-390, 'gaffe')):
            with self.subTest(apres=apres):
                self.assertEqual(etiquettes((DEPART, 'b3', 0, 0, apres, 'e4')), [attendue])

    def test_un_meme_avantage_pese_plus_chez_un_fort_joueur(self):
        self.assertEqual([etiquettes((DEPART, 'b3', 0, 0, -80, 'e4'), elo=elo)[0] for elo in (500, 1500, 2800)], ['bon', 'imprecision', 'erreur'])

    def test_un_enorme_avantage_compte_encore(self):
        self.assertEqual(etiquettes((DEPART, 'b3', 2500, 2400, 2300, 'e4')), ['tres_bien'])
        self.assertEqual(etiquettes((DEPART, 'b3', 2500, 2400, 1500, 'e4')), ['bon'])

    def test_un_coup_force_est_mis_a_part(self):
        self.assertEqual(etiquettes(('7k/8/8/8/8/8/6q1/7K w - - 0 1', 'Kxg2', 0, 0, 0)), ['force'])

    def test_un_mat_garde_a_la_meme_distance_vaut_le_premier_choix(self):
        self.assertEqual(etiquettes(('2q5/6p1/7p/2k5/K7/5P2/6PP/8 b - - 14 58', 'Kc4', 'M4', 'M4', 'M3', 'Qb7')), ['meilleur'])
        self.assertEqual(etiquettes(('1q6/6p1/7p/8/8/2k2P2/K5PP/8 w - - 19 61', 'Ka1', 'M-1', 'M-1', 'M-1', 'g3')), ['meilleur'])

    def test_un_mat_plus_lent_ou_subi_plus_vite(self):
        self.assertEqual(etiquettes(('8/5Rpk/2K4p/8/8/5P2/q5PP/1r6 b - - 3 44', 'Qxf7', 'M4', 'M6', 'M5', 'Rc1+')), ['bon'])
        subi = '8/5qpk/3K3p/8/8/5P2/6PP/4r3 w - - 2 46', 'Kc6', 'M-5', 'M-4'
        self.assertEqual(etiquettes((*subi, 'M-4', 'Kc5')), ['tres_bien'])      # un coup plus tôt
        self.assertEqual(etiquettes((*subi, 'M-3', 'Kc5')), ['bon'])

    def test_un_mat_tout_proche_laisse_passer_est_manque(self):
        self.assertEqual(etiquettes(('4Q3/8/8/6k1/4Q3/7P/7P/6K1 w - - 3 62', 'Qf3', 'M1', 'M2', 'M2', 'Q8g6#')), ['manque'])
        self.assertEqual(etiquettes(('4Q3/8/7k/8/8/5Q1P/7P/6K1 w - - 5 63', 'Qg8', 'M2', 'M2', 0, 'Qg4')), ['manque'])
        self.assertEqual(etiquettes(('4Q3/8/7k/8/8/5Q1P/7P/6K1 w - - 5 63', 'Qg8', 'M6', 'M6', 1100, 'Qg4')), ['imprecision'])      # le mat était encore loin

    def test_dans_une_position_perdue(self):
        """Presque plus rien à perdre sur la courbe, mais un coup qui coûte encore deux pions est une erreur."""
        partie = 'rn3rk1/3b1ppp/5b2/2q5/p1Pp4/1Q3P2/PB1P2PP/2KR1BNR w - - 0 19', 'Qb7'
        for avant, apres, attendue in ((-900, -950, 'tres_bien'), (-900, -1050, 'bon'), (-900, -1110, 'erreur'), (-500, -540, 'tres_bien'), (-2100, -2400, 'tres_bien'), (-500, 'M-2', 'gaffe'), (-1175, 'M-7', 'imprecision')):
            with self.subTest(avant=avant, apres=apres):
                self.assertEqual(etiquettes((*partie, avant, -3000, apres, 'Qa3')), [attendue])

    def test_punir_une_grosse_erreur_est_excellent(self):
        punition = '3R4/5ppk/7p/2N5/1K6/p1r2P2/P5PP/b7 b - - 3 37', 'Rc2', 300, 280, 310
        self.assertEqual(etiquettes((*self.FINALE[:4], -300, *self.FINALE[5:]), punition), ['erreur', 'excellent'])
        self.assertEqual(etiquettes((*self.FINALE[:4], -20, *self.FINALE[5:]), punition), ['tres_bien', 'meilleur'])      # sans erreur à punir

    def test_le_seul_bon_coup_est_excellent(self):
        self.assertEqual(etiquettes((DEPART, 'e4', 50, -200, 50)), ['excellent'])
        self.assertEqual(etiquettes((DEPART, 'e4', 50, 0, 50)), ['meilleur'])      # un autre coup allait presque aussi bien
        self.assertEqual(etiquettes((DEPART, 'e4', -400, -900, -400)), ['meilleur'])      # la position est perdue de toute façon
        prise = 'rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2', 'exd5', 30, 0, 30
        self.assertEqual(etiquettes(prise, ('rnbqkbnr/ppp1pppp/8/3P4/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 2', 'Qxd5', -30, -400, -30))[1], 'meilleur')      # reprendre va de soi

    def test_ne_pas_punir_une_erreur_est_un_coup_manque(self):
        gaffe = 'rn2r1k1/2qb1ppp/5b2/1pP5/p2p4/2PQ1P2/PB1P2PP/2KR1BNR b - - 0 17', 'b4', 460, 100, -60, 'dxc3'
        suivant = 'rn2r1k1/2qb1ppp/5b2/2P5/pp1p4/2PQ1P2/PB1P2PP/2KR1BNR w - - 0 18', 'Kb1', 60, 0, -140, 'cxb4'
        self.assertEqual(etiquettes(gaffe, suivant), ['gaffe', 'manque'])
        self.assertEqual(etiquettes((*gaffe[:4], 440, 'dxc3'), suivant), ['tres_bien', 'erreur'])      # il n'y avait rien à punir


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

    def test_quand_l_evaluation_dement_l_etiquette(self):
        """Les étiquettes viennent de regards rapides, et les phrases d'une recherche plus longue. Quand elles se contredisent, la phrase le dit."""
        d = opera()
        analyse.etiqueter(d, LIVRE)
        k = next(k for k, x in enumerate(d['coups']) if x['san'] == 'Nc3')
        coup = d['coups'][k]
        egal, perdant = {'t': 'cp', 'v': 20}, {'t': 'cp', 'v': 250}

        def phrase(etiquette, joue_mieux, apres):
            coup.update(etiquette=etiquette, avant=egal, apres=apres, reponse=['b5'], reponse_uci=['b7b5'], suite=['a4'], seul_bon=False, chances0=51.8,
                        meilleur='Nc3' if joue_mieux else 'a4', meilleur_uci='b1c3' if joue_mieux else 'a2a4')
            coup['chances1'] = 100 - analyse.chances(apres)
            coup['perte'] = 0 if joue_mieux else max(0, round(coup['chances0'] - coup['chances1'], 1))
            d['coups'][k - 1]['perte'] = 0
            return analyse.ligne(d, k)

        for etiquette, dite in (('imprecision', 'une imprécision'), ('erreur', 'une erreur'), ('manque', 'une occasion manquée'), ('gaffe', 'une gaffe')):
            with self.subTest(etiquette=etiquette):
                c = phrase(etiquette, True, egal)
                self.assertEqual(c['x'], 'Au premier regard, %s. En cherchant plus longtemps, Stockfish ne trouve pas mieux.' % dite)
                self.assertNotIn('b', c)
        self.assertEqual(phrase('erreur', False, {'t': 'cp', 'v': -15})['x'], 'Au premier regard, une erreur. En cherchant plus longtemps, Stockfish le trouve presque aussi bon que a4.')
        self.assertIn('Il fallait jouer a4', phrase('erreur', False, perdant)['x'])
        self.assertEqual(phrase('bon', True, egal)['x'], 'Correct. En cherchant plus longtemps, Stockfish en fait même son premier choix.')
        self.assertEqual(phrase('tres_bien', True, egal)['x'], 'Très bien. En cherchant plus longtemps, Stockfish en fait même son premier choix.')
        self.assertEqual(phrase('excellent', True, egal)['x'], 'Un très bon coup, au bon moment.')
        for etiquette in ('excellent', 'meilleur', 'tres_bien', 'bon'):
            with self.subTest(etiquette=etiquette):
                c = phrase(etiquette, False, perdant)
                self.assertTrue(c['x'].startswith('Un bon coup au premier regard, moins bon quand Stockfish cherche plus longtemps. '), c['x'])
                self.assertIn('a4 était plus précis.', c['x'])
                self.assertEqual(c['bs'], 'a4')
                self.assertNotIn('k', c)      # ce n'est pas une faute à compter
        self.assertNotIn('b', phrase('excellent', False, {'t': 'cp', 'v': -15}))      # à si peu près, pas de « meilleur coup » à côté

    def test_un_mat_plus_lent_se_dit(self):
        d = opera()
        analyse.etiqueter(d, LIVRE)
        k = next(k for k, x in enumerate(d['coups']) if x['san'] == 'Bxd7+')
        d['coups'][k].update(san='h3', uci='h2h3', etiquette='manque', avant={'t': 'mate', 'v': 3}, apres={'t': 'mate', 'v': -4}, meilleur='Bxd7+', meilleur_uci='b5d7', suite=['Bxd7+'], perte=0)
        self.assertEqual(analyse.ligne(d, k)['x'], 'Tu gardes un mat, mais plus lent : Fxd7+ matait en 3.')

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
        d['coups'][k].update(meilleur='a6', meilleur_uci='a7a6', suite=['a6'], avant={'t': 'cp', 'v': -650}, apres={'t': 'cp', 'v': 950}, chances0=8.4, chances1=2.9, reponse=['a4'], reponse_uci=['a2a4'])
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
