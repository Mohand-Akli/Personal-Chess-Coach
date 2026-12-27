"""Les coups que tu essaies sur l'échiquier d'une partie analysée. Stockfish est remplacé, sauf dans les deux derniers essais."""
import json
import threading
import unittest
from unittest import mock

from src import analyse, demandes, moteur, variante
from src.echecs import Position
from src.suivi import Refus

from . import outils
from .outils import fiche, opera
from .test_suivi import AvecUnCoach, attendre

PAT = 'e2e3 a7a5 d1h5 a8a6 h5a5 h7h5 h2h4 a6h6 a5c7 f7f6 c7d7 e8f7 d7b7 d8d3 b7b8 d3h7 b8c8 f7g6 c8e6'      # le plus court qui soit


def suites(*trouvees):
    """Ce que rend Stockfish : (évaluation en centièmes de pion, coups), ou ('mat en', coups)."""
    return [{'t': 'mate' if isinstance(v, str) else 'cp', 'v': int(v), 'pv': pv.split()} for v, pv in trouvees]


class AvecUnePartie(AvecUnCoach):
    """La partie de l'Opéra est analysée. Les recherches s'ajoutent à une liste, et chaque essai les déroule à la main."""

    def setUp(self):
        super().setUp()
        self.partie, self.recherches = fiche(), []
        self.coach.parties['1858'] = self.partie
        self.coach.lancer = lambda travail, nombre: self.recherches.append((travail, nombre))

    def montrer(self, coups='', k=0, evaluer=True):
        return self.coach.essayer('1858', k, coups.split(), evaluer)

    def derouler(self, repondre, coups='', k=0):
        """Montre cette position et répond à la place de Stockfish jusqu'à ce qu'il n'ait plus rien à chercher. Rend les demandes, et ce que la page affiche à la fin."""
        self.montrer(coups, k)
        travail, faites = self.recherches[-1][0], []
        self.addCleanup(travail.close)
        etape = travail.send(None)
        while etape.demande:
            faites.append(etape.demande)
            etape = travail.send(repondre(*etape.demande))
        return faites, self.montrer(coups, k)


class CeQuiEstPermis(AvecUnePartie):
    """Les règles viennent d'echecs.py : la page n'en sait rien. Tout se joue ici depuis le début de la partie."""

    def test_au_debut_et_en_route(self):
        r = self.montrer()
        self.assertEqual((len(r['permis']), r['fin'], r['m']), (20, None, []))
        r = self.montrer('d2d4', k=2)      # 1.e4 e5, puis d4 à la place de Cf3
        self.assertEqual((r['m'][0]['s'], 'e5d4' in r['permis'], 'd4e5' in r['permis']), ('d4', True, False))

    def test_a_la_suite_de_la_partie(self):
        p = Position()
        for k, x in enumerate(self.partie['m']):
            self.assertEqual(set(self.montrer(k=k, evaluer=False)['permis']), {p.uci(c) for c in p.legaux()})
            p = p.jouer(p.lire_uci(x['u']))
        self.assertEqual(self.montrer(k=len(self.partie['m']), evaluer=False)['fin'], 'mat')
        self.assertEqual(self.recherches, [])      # tu ne fais que regarder : Stockfish n'est pas lancé

    def test_les_coups_impossibles_sont_refuses(self):
        for coups in ('e2e5', 'e7e5', 'e2e4 e2e4', 'e2e4q', 'zz', 'e2', '0000'):
            with self.subTest(coups=coups), self.assertRaises(Refus):
                self.montrer(coups)
        for k, coups in ((-1, []), (99, []), ('2', []), (None, []), (0, 'e2e4'), (0, None), (0, [None]), (0, [['e2e4']])):
            with self.subTest(k=k, coups=coups), self.assertRaises(Refus):
                self.coach.essayer('1858', k, coups, True)
        self.assertEqual(self.recherches, [])

    def test_une_partie_inconnue(self):
        with self.assertRaises(Refus):
            self.coach.essayer('999', 0, [], True)

    def test_promotion(self):
        r = self.montrer('a2a4 b7b5 a4b5 a7a6 b5a6 h7h6 a6a7 h6h5')
        self.assertEqual([u for u in r['permis'] if u.startswith('a7b8')], ['a7b8q', 'a7b8r', 'a7b8b', 'a7b8n'])
        with self.assertRaises(Refus):
            self.montrer('a2a4 b7b5 a4b5 a7a6 b5a6 h7h6 a6a7 h6h5 a7b8')      # il faut choisir la pièce
        self.assertEqual(self.montrer('a2a4 b7b5 a4b5 a7a6 b5a6 h7h6 a6a7 h6h5 a7b8n')['m'][-1]['s'], 'axb8=C')

    def test_roque(self):
        debut = 'e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 '
        self.assertIn('e1g1', self.montrer(debut)['permis'])
        r = self.montrer(debut + 'e1g1')
        self.assertEqual(r['m'][-1]['s'], 'O-O')
        self.assertNotIn('e1g1', self.montrer(debut + 'e1f1 d7d6 f1e1 a7a6')['permis'])      # le roi a bougé

    def test_prise_en_passant(self):
        self.assertIn('e5d6', self.montrer('e2e4 a7a6 e4e5 d7d5')['permis'])
        self.assertEqual(self.montrer('e2e4 a7a6 e4e5 d7d5 e5d6')['m'][-1]['s'], 'exd6')
        self.assertNotIn('e5d6', self.montrer('e2e4 a7a6 e4e5 d7d5 h2h3 h7h6')['permis'])      # trop tard

    def test_mat_et_pat(self):
        """Stockfish n'a rien à dire de ces positions : leur évaluation est connue d'avance."""
        for coups, fin, note, chances in (('f2f3 e7e5 g2g4 d8h4', 'mat', '#', 0), (PAT, 'pat', '0,0', 50)):
            with self.subTest(fin=fin):
                r = self.montrer(coups)
                self.assertEqual((r['permis'], r['fin'], r['mieux'], r['m'][-1]['e'], r['m'][-1]['v']), ([], fin, None, note, chances))


class CeQuePenseStockfish(AvecUnePartie):
    def test_un_seul_moteur_et_l_effort_d_une_analyse(self):
        faites, r = self.derouler(lambda coups, effort, variantes: suites((20, 'a7a6 b2b3'), (10, 'a7a5 b2b3')), 'e2e4')
        self.assertEqual([(len(coups), effort, variantes) for coups, effort, variantes in faites], [(1, 10000, 2), (1, 60000, 2), (0, 60000, 2), (1, 250000, 2), (0, 250000, 2)])
        self.assertEqual([nombre for _, nombre in self.recherches], [1])
        self.assertTrue(r['fini'])

    def test_l_evaluation_arrive_puis_s_affine(self):
        self.assertEqual((self.montrer('e2e4')['m'], self.montrer('e2e4')['fini']), ([{'u': 'e2e4', 's': 'e4'}], False))      # tout de suite : rien que le coup
        travail = self.recherches[0][0]
        next(travail)
        travail.send(suites((-30, 'c7c5 g1f3'), (-35, 'e7e5 g1f3')))
        r = self.montrer('e2e4')
        self.assertEqual((r['m'][0]['e'], r['mieux'], 'c' in r['m'][0], r['fini']), ('+0,3', {'u': 'c7c5', 's': 'c5'}, False, False))      # l'étiquette attend le même effort qu'une analyse
        travail.send(suites((-40, 'c7c5 g1f3'), (-45, 'e7e5 g1f3')))
        travail.send(suites((35, 'e2e4 c7c5'), (30, 'd2d4 d7d5')))
        r = self.montrer('e2e4')
        self.assertEqual((r['m'][0]['e'], r['m'][0]['c'], r['fini']), ('+0,4', 'theorique', False))
        self.assertEqual(len(self.recherches), 1)
        travail.close()

    def test_les_etiquettes_sont_celles_d_une_analyse(self):
        """Rejouer les coups de la partie, comme si on les essayait : mêmes évaluations, mêmes étiquettes, mêmes phrases."""
        bruts = opera()['coups']
        for k, x in enumerate(bruts):
            attendu = self.partie['m'][k]
            if attendu['c'] == 'theorique':      # le nom de l'ouverture en décide, et une variante n'en a pas
                continue
            avis = {j: self.suites(bruts[j], bruts[j]['avant'], bruts[j]['suite']) for j in range(k - 2, k + 1)}
            if x['reponse']:
                avis[k + 1] = self.suites(bruts[k + 1], x['apres'], x['reponse'])
            for debut in (k, k - 2):      # le coup d'avant vient de la partie, puis de la variante
                self.coach.variante.quitter()
                c = self.derouler(lambda coups, effort, variantes: avis[len(coups)], ' '.join(y['uci'] for y in bruts[debut:k + 1]), debut)[1]['m'][-1]
                with self.subTest(coup=x['san'], k=k, debut=debut):
                    self.assertEqual({lettre: c.get(lettre) for lettre in 'uscvepxkqnbr'}, {lettre: attendu.get(lettre) for lettre in 'uscvepxkqnbr'})

    def test_un_coup_force(self):
        prevus = 'e2e4 e7e5', 'e7e5 g1f3', 'd2d4 d7d5', 'g7g6 h5d1', 'h5d1 e7e5'
        r = self.derouler(lambda coups, *_: suites((20, prevus[len(coups)])), 'e2e4 f7f6 d1h5 g7g6')[1]
        self.assertEqual((r['m'][-1]['c'], r['m'][-1]['x']), ('force', 'Le seul coup possible.'))

    def test_ce_qu_a_coute_le_coup_d_avant_compte(self):
        """Punir une grosse faute est excellent : il faut donc savoir ce qu'elle a coûté, qu'elle vienne de la partie ou de l'essai."""
        avis = {10: suites((230, 'f3b3 d8d7'), (200, 'f1c4 g8f6')), 11: suites((-230, 'd8d7 b3b7'), (-250, 'b7b6 f1c4'))}
        for perte, attendu in ((22.0, 'excellent'), (3.0, 'meilleur')):
            with self.subTest(perte=perte, ou='dans la partie'):
                self.coach.variante.quitter()
                self.partie['m'][9].update(v=70.0, p=perte, b='d8f6')      # 5...dxe5
                self.assertEqual(self.derouler(lambda coups, *_: avis[len(coups)], 'f3b3', 10)[1]['m'][-1]['c'], attendu)
        self.coach.variante.quitter()
        avis = {10: avis[10], 11: suites((250, 'b8c6 c1g5')), 12: suites((0, 'f3b3 d8d7'), (-10, 'f1c4 g8f6')), 13: suites((0, 'd8d7 b3b7'))}
        faites, r = self.derouler(lambda coups, *_: avis[len(coups)], 'a2a3 a7a6 f3b3', 10)      # joués d'un trait
        self.assertEqual([x['c'] for x in r['m'][1:]], ['manque', 'excellent'])
        self.assertEqual([(len(coups), effort) for coups, effort, _ in faites], [(13, 10000), (13, 60000), (12, 60000), (11, 60000), (10, 60000), (13, 250000), (12, 250000)])

    @staticmethod
    def suites(x, e, sans):
        """Ce que Stockfish avait dit de la position où ce coup est joué."""
        p, pv = Position(x['fen']), []
        for san in sans:
            pv.append(p.uci(p.lire_san(san)))
            p = p.jouer(p.lire_uci(pv[-1]))
        second = x['second'] and [dict(x['second'], pv=[Position(x['fen']).uci(Position(x['fen']).lire_san(x['second_san']))])]
        return [dict(e, pv=pv)] + (second or [])

    def test_apres_le_meilleur_coup_la_suite_est_deja_connue(self):
        """Dérouler la suite de Stockfish ne fait pas attendre : elle dit elle-même ce qui vient après, et le premier choix n'est jamais une faute."""
        self.derouler(lambda *_: suites((50, 'g1f3 b8c6 f1b5 a7a6'), (30, 'd2d4 e5d4')), k=2)
        r = self.montrer('g1f3', k=2)
        self.assertEqual((r['m'][0]['e'], r['mieux'], 'c' in r['m'][0], r['fini']), ('+0,5', {'u': 'b8c6', 's': 'Cc6'}, True, False))
        r = self.montrer('g1f3 b8c6', k=2)
        self.assertEqual((r['m'][1]['e'], r['mieux']), ('+0,5', {'u': 'f1b5', 's': 'Fb5'}))
        self.derouler(lambda *_: suites(('3', 'd1h5 g7g6 h5g6')), k=4)
        self.assertEqual(self.montrer('d1e2', k=4)['mieux'], None)      # un autre coup : on ne sait pas
        self.coach.variante.avis[tuple(x['u'] for x in self.partie['m'][:4])] = 250000, suites(('3', 'f3g5 g7g6 g5f7'))
        self.assertEqual(self.montrer('f3g5', k=4)['m'][0]['e'], 'M2')      # il restait trois coups avant le mat, en voilà un de joué

    def test_chaque_position_n_est_evaluee_qu_une_fois(self):
        reponse = suites((20, 'a7a6 b2b3'), (10, 'a7a5 b2b3'))
        self.derouler(lambda *_: reponse, 'e2e4')
        travail = self.recherches[0][0]
        self.montrer('e2e4 g8f6')
        etape, faites = travail.send(None), []
        while etape.demande:
            faites.append(etape.demande[:2])
            etape = travail.send(reponse)
        self.assertEqual(faites, [(('e2e4', 'g8f6'), effort) for effort in variante.EFFORTS])      # la position d'avant est déjà connue
        self.assertTrue(self.montrer('e2e4')['fini'])      # en arrière : rien à refaire
        self.assertIsNone(travail.send(None).demande)
        self.assertEqual(len(self.recherches), 1)

    def test_une_recherche_interrompue_ne_compte_pas(self):
        self.montrer('e2e4')
        travail = self.recherches[0][0]
        self.assertEqual(next(travail).demande[0], ('e2e4',))
        self.assertFalse(self.coach.variante.reveil.is_set())
        self.montrer('e2e4')      # la page redemande la même position : la recherche continue
        self.assertFalse(self.coach.variante.reveil.is_set())
        self.montrer('d2d4')
        self.assertTrue(self.coach.variante.reveil.is_set())
        self.assertEqual(travail.send(None).demande, (('d2d4',), 10000, 2))
        self.assertNotIn(('e2e4',), self.coach.variante.avis)
        travail.close()

    def test_une_panne_se_dit_puis_s_oublie(self):
        self.montrer('e2e4')
        travail = self.recherches[0][0]
        next(travail)
        with self.assertRaises(StopIteration):
            travail.throw(RuntimeError('Stockfish s’est arrêté.'))
        r = self.montrer('e2e4')
        self.assertEqual((r['panne'], r['fini'], len(self.recherches)), ('Stockfish s’est arrêté.', True, 1))      # inutile d'insister sur la même position
        self.assertIsNone(self.montrer('e2e4 e7e5')['panne'])
        self.assertEqual(len(self.recherches), 2)

    def test_changer_de_partie_ou_de_joueur_oublie_tout(self):
        self.derouler(lambda *_: suites((20, 'a7a6 b2b3')), 'e2e4')
        self.coach.parties['1859'] = fiche(moi='black')
        self.assertEqual(self.coach.essayer('1859', 0, ['e2e4'], True)['m'], [{'u': 'e2e4', 's': 'e4'}])
        self.coach._charger(None)
        self.assertIsNone(self.coach.variante.affichee)

    def test_les_chances_d_une_fiche_redonnent_une_evaluation(self):
        for chances in (0, .4, 3.2, 38, 50, 61.7, 99, 99.6, 100):
            self.assertAlmostEqual(analyse.chances(variante.evaluation(chances)), chances, delta=.05)


class ContreLOrdinateur(AvecUnePartie):
    """Pour finir une partie gagnée, l'ordinateur joue à la place de ton adversaire, sans être trop fort."""

    def test_il_repond_apres_ton_etiquette(self):
        permis = self.montrer('e2e4', evaluer=False)['permis']

        def repondre(coups, effort, variantes):
            return suites((20, 'a7a6 b2b3'), (10, 'a7a5 b2b3')) if variantes == 2 else suites(*[(0, u) for u in permis])
        self.assertIsNone(self.coach.essayer('1858', 0, ['e2e4'], True, 7)['riposte'])
        travail, faites = self.recherches[-1][0], []
        etape = travail.send(None)
        while etape.demande:
            faites.append((len(etape.demande[0]), *etape.demande[1:]))
            etape = travail.send(repondre(*etape.demande))
        travail.close()
        self.assertEqual(faites, [(1, 10000, 2), (1, 60000, 2), (0, 60000, 2), (1, variante.RIPOSTE, 20)])      # et il s'arrête là : c'est à toi
        r = self.coach.essayer('1858', 0, ['e2e4'], True, 7)
        self.assertIn(r['riposte'], r['permis'])
        self.assertEqual({self.coach.essayer('1858', 0, ['e2e4'], True, 7)['riposte'] for _ in range(20)}, {r['riposte']})      # la page redemande : il ne change pas d'avis
        self.assertGreater(len({self.coach.essayer('1858', 0, ['e2e4'], True, graine)['riposte'] for graine in range(1, 60)}), 10)      # une nouvelle partie : d'autres réponses
        self.assertEqual((r['m'][0]['c'], r['mieux']['s']), ('theorique', 'a6'))      # comparer toutes ses réponses ne change pas ton étiquette
        self.assertIsNone(self.montrer('e2e4')['riposte'])

    def test_une_reponse_connue_ne_se_calcule_pas(self):
        r = self.coach.variante.montrer(self.partie, 0, ['e2e4'], True, 7, {'e7e5': 3})
        self.assertEqual(r['riposte'], 'e7e5')
        travail, efforts = self.recherches[-1][0], []
        etape = travail.send(None)
        while etape.demande:
            efforts.append(etape.demande[1])
            etape = travail.send(suites((20, 'a7a6 b2b3'), (10, 'a7a5 b2b3')))
        travail.close()
        self.assertEqual(efforts, [variante.RAPIDE, variante.NORMAL, variante.NORMAL])      # juste de quoi noter ton coup

    def test_il_punit_les_grosses_fautes_et_joue_souvent_autre_chose(self):
        def frequence(coup, *trouvees):
            poids = variante.affaiblir(suites(*trouvees), 600)
            return poids[coup] / sum(poids.values())
        self.assertGreater(frequence('a', (600, 'a'), (20, 'b'), (0, 'c')), .97)
        self.assertGreater(frequence('a', ('1', 'a'), (1400, 'b')), .9)
        self.assertLess(frequence('b', (-900, 'a'), ('-1', 'b')), .05)      # il ne se laisse pas mater tout de suite
        self.assertTrue(.2 < frequence('a', (30, 'a'), (20, 'b'), (10, 'c')) < .6)
        self.assertEqual(frequence('a', ('-1', 'a')), 1)

    def test_il_joue_comme_un_adversaire_de_ce_niveau(self):
        def frequence(elo, *trouvees):
            poids = variante.affaiblir(suites(*trouvees), elo)
            return poids['a'] / sum(poids.values())
        a_egalite, perdue = [(20, 'a'), (-60, 'b'), (-130, 'c')], [(-900, 'a'), (-980, 'b'), (-1050, 'c')]
        frequences = [frequence(elo, *a_egalite) for elo in (200, 600, 1200, 1800, 2400)]
        self.assertEqual(frequences, sorted(set(frequences)))      # plus ton adversaire est fort, plus souvent il trouve le meilleur coup
        self.assertLess(frequences[0], .55)
        self.assertGreater(frequences[-1], .95)
        self.assertAlmostEqual(frequence(200, *perdue), frequence(2400, *perdue))      # dans une position perdue, tout le monde se trompe autant
        self.assertGreater(frequence(2400, *perdue), .5)
        self.assertEqual(frequence(None, *a_egalite), frequence(1000, *a_egalite))
        self.assertEqual(frequence(3300, *a_egalite), frequence(2800, *a_egalite))      # au-delà des niveaux mesurés, il ne change plus

    def test_c_est_l_elo_de_ton_adversaire_qui_compte(self):
        self.partie['moi']['elo'], self.partie['lui']['elo'] = 600, 2300
        self.coach.essayer('1858', 0, ['e2e4'], True, 7)
        travail = self.recherches[-1][0]
        self.addCleanup(travail.close)
        etape = travail.send(None)
        while etape.demande:
            etape = travail.send(suites((20, 'a7a6 b2b3'), (-80, 'a7a5 b2b3')))
        self.assertEqual(self.coach.variante.ripostes['e2e4',], variante.affaiblir(suites((20, 'a7a6'), (-80, 'a7a5')), 2300))

    def test_les_nulles(self):
        cavaliers = 'g1f3 g8f6 f3g1 f6g8 '
        for coups, attendu in ((cavaliers, None), (cavaliers * 2, 'repetition'), (PAT, 'pat')):
            with self.subTest(coups=coups):
                self.assertEqual(self.coach.essayer('1858', 0, coups.split(), True, 7)['fin'], attendu)
        self.assertIsNone(self.montrer(cavaliers * 2)['fin'])      # quand tu essaies des coups dans une partie, tu peux revenir en arrière
        for fen, attendu in (('8/8/4k3/8/8/3K4/8/8 w - - 0 1', 'materiel'), ('8/8/4k3/8/8/3KN3/8/8 w - - 0 1', 'materiel'), ('8/8/4k3/8/8/3KP3/8/8 w - - 0 1', None),
                             ('8/8/4k3/8/8/3KR3/8/8 w - - 100 90', 'cinquante'), ('8/8/3bk3/8/8/3KN3/8/8 w - - 0 1', None)):
            with self.subTest(fen=fen):
                self.assertEqual(variante.nulle([Position(fen)]), attendu)

    def test_la_suite_prevue(self):
        self.derouler(lambda *_: suites((50, 'g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1'), (30, 'd2d4 e5d4')), k=2)
        self.assertEqual(self.montrer(k=2)['suite'], ['g1f3', 'b8c6', 'f1b5', 'a7a6', 'b5a4'])
        self.assertEqual(self.montrer('a2a3', k=2)['suite'], [])


class ParLaPage(AvecUnePartie):
    def demander(self, corps):
        return demandes.repondre(self.coach, '/api/variante', json.dumps(corps))

    def test_les_reponses(self):
        code, r = self.demander({'id': '1858', 'k': 2, 'coups': ['d2d4'], 'evaluer': True})
        self.assertEqual((code, r['m'][0]['s'], r['fini'], json.loads(json.dumps(r))), (200, 'd4', False, r))
        self.assertEqual(self.demander({'id': '1858', 'k': 2, 'coups': ['d2d5']}), (400, {'erreur': 'Ce coup n’est pas permis.'}))
        self.assertEqual(self.demander({'id': '999', 'k': 2, 'coups': []}), (400, {'erreur': 'Cette partie est introuvable.'}))
        self.assertEqual(self.demander({'id': ['1858'], 'k': 2, 'coups': []})[0], 400)
        self.assertEqual(self.demander({}), (200, {}))      # tu quittes la partie
        self.assertIsNone(self.coach.variante.affichee)


class FausseEquipe:
    """Un moteur lent : il cherche jusqu'à ce qu'on l'interrompe, sauf si « rapide » est donné. Il note ce qu'on lui demande."""
    lancees = []

    def __init__(self, nombre):
        self.demandes, self.nombre, self.fermee, self.stop, self.rapide = [], nombre, False, threading.Event(), threading.Event()
        self.lancees.append(self)

    def fermer(self):
        self.fermee = True

    def evaluer(self, coups, noeuds, variantes):
        self.demandes.append(coups)
        while not self.rapide.is_set() and not self.stop.wait(.005):
            pass
        self.stop.clear()
        return suites((20, Position().uci(Position().legaux()[0]) if not coups else 'a7a6 b2b3'))

    def interrompre(self):
        self.stop.set()


class LeMoteurEntreDeuxCoups(AvecUnCoach):
    """Avec de vrais fils : Stockfish reste prêt, change de position sans finir la précédente, et ne survit pas à la partie."""

    def setUp(self):
        super().setUp()
        self.coach.parties['1858'] = fiche()
        FausseEquipe.lancees = self.lancees = []
        remplacement = mock.patch.object(outils, 'Equipe', FausseEquipe)
        remplacement.start()
        self.addCleanup(remplacement.stop)
        self.addCleanup(self.coach.variante.quitter)

    def montrer(self, *coups):
        return self.coach.essayer('1858', 0, list(coups), True)

    def test_une_nouvelle_position_remplace_la_recherche(self):
        self.montrer('e2e4')
        attendre(lambda: self.lancees and self.lancees[0].demandes)
        self.montrer('d2d4')
        attendre(lambda: self.lancees[0].demandes[-1] == ('d2d4',))
        self.assertEqual(self.lancees[0].demandes, [('e2e4',), ('d2d4',)])
        self.lancees[0].rapide.set()
        attendre(lambda: self.montrer('d2d4')['fini'])
        self.assertNotIn(('e2e4',), self.coach.variante.avis)
        self.assertEqual([(e.nombre, e.fermee) for e in self.lancees], [(1, False)])      # le même, encore prêt

    def test_il_s_arrete_quand_tu_quittes_la_partie(self):
        self.montrer('e2e4')
        attendre(lambda: self.lancees and self.lancees[0].demandes)
        self.coach.variante.quitter()
        attendre(lambda: self.lancees[0].fermee)
        self.assertFalse(self.coach.variante.occupe)

    def test_il_s_arrete_seul_apres_un_moment(self):
        with mock.patch.object(variante, 'REPOS', .05):
            self.montrer('e2e4')
            attendre(lambda: self.lancees)
            self.lancees[0].rapide.set()
            attendre(lambda: self.lancees[0].fermee)
            self.assertTrue(self.montrer('e2e4')['fini'])      # ce qu'il a dit reste connu
            self.assertEqual(len(self.lancees), 1)
        self.montrer('d2d4')      # et il revient si tu joues encore
        attendre(lambda: len(self.lancees) == 2 and self.lancees[1].demandes)

    def test_les_analyses_ne_l_attendent_pas(self):
        self.inscrire()
        self.coach.parties['1858'] = fiche()
        self.montrer('e2e4')
        attendre(lambda: self.lancees and self.lancees[0].demandes)      # il cherche sans fin
        with mock.patch.object(analyse, 'analyser', side_effect=lambda *_: iter([moteur.PAUSE])):      # une partie sans résultat : seul compte le fait qu'elle passe
            self.coach.demander(['4'])
            attendre(lambda: not self.coach.occupe)
        self.assertFalse(self.lancees[0].fermee)


if __name__ == '__main__':
    unittest.main()
