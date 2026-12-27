"""« M'entraîner » : la dose du jour, ses révisions, et les parties à finir."""
import unittest

from src import entrainement as e
from src import stats
from src.echecs import Position

from .outils import fiche


def partie(numero, *fautes, cadence='blitz', **autres):
    """Une partie des Blancs où chaque faute est (demi-coup, type, points perdus)."""
    coups = [{'u': u, 's': u, 'c': 'bon', 'v': 50.0, 'p': 0, 'x': ''} for u in 'e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 b1c3 f8c5 d2d3 d7d6 c1g5 h7h6 g5h4 c8g4 e1g1 e8g8'.split()]
    for k, genre, points in fautes:
        coups[k].update(k=genre, p=points, q=1, r='a7a6', rs='a6', b='a2a3', bs='a3')
    return dict({'id': 'p%d' % numero, 'fin': numero, 'disc': cadence, 'compte': True, 'r': 'D', 'moi': {'c': 'w', 'elo': 600}, 'lui': {'elo': 600}, 'm': coups}, **autres)


def cles(dose):
    return ['%s-%d' % (x['g'], x['k']) for x in dose['positions']]


class LesPositions(unittest.TestCase):
    def test_les_plus_recentes_d_abord_et_une_seule_cadence(self):
        parties = [partie(1, (2, 'pose_en_prise', 30)), partie(3, (4, 'mat_permis', 60), (8, 'gain_rate', 25)), partie(2, (2, 'gain_rate', 40), cadence='bullet')]
        self.assertEqual(list(e.positions(parties, 'blitz')), ['p3-8', 'p3-4', 'p1-2'])

    def test_un_mat_rate_compte_meme_s_il_ne_coute_rien(self):
        x, = [stats.exemple(*c) for c in e.positions([partie(1, (6, 'mat_rate', 2), (8, 'gain_rate', 8))], 'blitz').values()]
        p = Position()
        for u in 'e2e4 e7e5 g1f3 b8c6 f1c4 g8f6'.split():
            p = p.jouer(p.lire_uci(u))
        self.assertEqual((x['k'], x['f'], x['fam'], x['t']), (6, p.fen(), 'cadeau', 'Mat raté'))      # la fiche ne garde pas cette position : elle est rejouée

    def test_les_fautes_plus_legeres_viennent_apres(self):
        parties = [partie(1, (2, 'pose_en_prise', 30), (4, 'positionnel', 12)), partie(2, (2, 'gain_rate', 10), (4, 'gain_rate', 9), (6, 'mat_rate', 0))]
        self.assertEqual(list(e.positions(parties, 'blitz')), ['p2-6', 'p1-2', 'p2-2', 'p1-4'])

    def test_seulement_tes_coups(self):
        self.assertEqual(e.positions([partie(1, (3, 'pose_en_prise', 50))], 'blitz'), {})

    def test_une_vraie_fiche(self):
        p = fiche(moi='black')
        p['m'][9].update(p=30.0, k='pose_en_prise', q=2)
        x, *legeres = [stats.exemple(*c) for c in e.positions([p], 'rapide').values()]
        self.assertTrue(legeres and all(10 <= p['m'][y['k']]['p'] < 20 for y in legeres))
        self.assertIn(p['m'][9]['u'], [Position(x['f']).uci(c) for c in Position(x['f']).legaux()])
        self.assertTrue(x['x'] and x['t'])


class LaDose(unittest.TestCase):
    def setUp(self):
        self.r = {}
        self.toutes = e.positions([partie(n, (2, genre, 30)) for n, genre in enumerate(['gain_rate'] * 4 + ['pose_en_prise'] * 4 + ['menace_ignoree'] * 4)], 'blitz')

    def dose(self, jour, **autres):
        return e.dose(self.r, self.toutes, 'blitz', jour, **autres)

    def test_cinq_positions_de_types_varies(self):
        d = self.dose(100)
        self.assertEqual(cles(d), ['p11-2', 'p10-2', 'p7-2', 'p6-2', 'p3-2'])      # deux du même type au plus
        self.assertEqual((d['notes'], d['demain'], d['attente'], d['neuves']), ({}, 0, 0, 7))

    def test_des_fautes_plus_legeres_quand_les_graves_manquent(self):
        legeres = [partie(n, (2, 'positionnel', 12)) for n in range(20, 26)]
        self.toutes = e.positions([partie(n, (2, genre, 30)) for n, genre in enumerate(['gain_rate', 'pose_en_prise', 'menace_ignoree'])] + legeres, 'blitz')
        d = self.dose(100)
        self.assertEqual((cles(d), d['neuves']), (['p2-2', 'p1-2', 'p0-2', 'p25-2', 'p24-2'], 4))      # un joueur qui fait peu de fautes graves a quand même sa dose
        self.toutes = e.positions([partie(n, (2, 'pose_en_prise', 30)) for n in range(12)] + legeres, 'blitz')
        d = e.dose({}, self.toutes, 'blitz', 100)
        self.assertEqual((cles(d), d['neuves']), (['p11-2', 'p10-2', 'p9-2', 'p8-2', 'p7-2'], 7))

    def test_un_debutant_commence_par_les_plus_simples(self):
        for elo, attendu in ((600, ['p7-2', 'p6-2', 'p3-2', 'p2-2', 'p11-2']), (1500, ['p11-2', 'p10-2', 'p7-2', 'p6-2', 'p3-2'])):
            with self.subTest(elo=elo):
                genres = ['menace_ignoree'] * 4 + ['pose_en_prise'] * 4 + ['double_attaque'] * 4
                toutes = e.positions([partie(n, (2, genre, 30), moi={'c': 'w', 'elo': elo}) for n, genre in enumerate(genres)], 'blitz')
                self.assertEqual(cles(e.dose({}, toutes, 'blitz', 100)), attendu)

    def test_un_debutant_qui_n_a_que_des_difficiles_en_a_cinq(self):
        self.toutes = e.positions([partie(n, (2, 'double_attaque', 30)) for n in range(6)], 'blitz')
        self.assertEqual(cles(self.dose(100)), ['p5-2', 'p4-2', 'p3-2', 'p2-2', 'p1-2'])

    def test_la_meme_jusqu_au_lendemain(self):
        avant = cles(self.dose(100))
        e.noter(self.r, avant[0], True, 100)
        d = self.dose(100)
        self.assertEqual((cles(d), d['notes']), (avant, {avant[0]: True}))

    def test_encore_en_donne_d_autres(self):
        avant = cles(self.dose(100))
        for c in avant:
            e.noter(self.r, c, c != avant[1], 100)
        apres = cles(self.dose(100, encore=True))
        self.assertEqual(len(apres), 5)
        self.assertFalse(set(avant) & set(apres))

    def test_une_dose_faite_ne_revient_pas_en_double(self):
        """Deux fois « encore » le même jour : les premières ne reviennent pas non plus."""
        vues = []
        for encore in (False, True, True):
            d = cles(self.dose(100, encore=encore))
            for c in d:
                e.noter(self.r, c, False, 100)
            vues += d
        self.assertEqual((len(vues), len(set(vues))), (12, 12))

    def test_les_ratees_reviennent_le_lendemain_en_premier(self):
        avant = cles(self.dose(100))
        for c in avant:
            e.noter(self.r, c, c not in avant[1:3], 100)
        self.assertEqual((self.dose(100)['demain'], self.dose(100)['attente']), (2, 2))
        trouvees = [avant[0], *avant[3:]]      # le coach les retient à part (suivi.retenir) : elles ne reviennent plus
        d = cles(self.dose(101, connues=trouvees))
        self.assertEqual(d[:2], avant[1:3])
        self.assertFalse(set(trouvees) & set(d))

    def test_elles_s_espacent_puis_disparaissent(self):
        c, jour, ecarts = cles(self.dose(100))[0], 100, []
        self.assertFalse(e.noter(self.r, c, False, jour))
        while c in self.r['cartes']:
            ecarts.append(self.r['cartes'][c][1] - jour)
            jour = self.r['cartes'][c][1]
            self.assertIn(c, cles(self.dose(jour)))
            acquise = e.noter(self.r, c, True, jour)
        self.assertEqual((ecarts, acquise), ([1, 3, 7, 21], True))

    def test_ratee_a_nouveau_elle_repart_du_debut(self):
        c = cles(self.dose(100))[0]
        for jour, juste in ((100, False), (101, True), (104, False)):
            self.dose(jour)
            e.noter(self.r, c, juste, jour)
        self.assertEqual(self.r['cartes'][c], [0, 105])

    def test_seule_la_premiere_reponse_du_jour_compte(self):
        c = cles(self.dose(100))[0]
        e.noter(self.r, c, False, 100)
        self.assertFalse(e.noter(self.r, c, True, 100))
        self.assertEqual(self.r['cartes'][c], [0, 101])

    def test_sans_celles_deja_trouvees_ailleurs(self):
        d = self.dose(100, connues=['p11-2', 'p10-2'])
        self.assertFalse({'p11-2', 'p10-2'} & set(cles(d)))
        self.assertEqual(d['neuves'], 5)

    def test_une_position_disparue(self):
        """Refaire l'analyse d'une partie peut changer ses fautes : ce qui n'existe plus s'oublie sans erreur."""
        c = cles(self.dose(100))[0]
        e.noter(self.r, c, False, 100)
        self.toutes.pop(c)
        self.assertNotIn(c, cles(self.dose(100)))
        self.assertNotIn(c, cles(self.dose(101)))
        self.assertEqual(self.dose(101)['attente'], 0)

    def test_rien_a_revoir(self):
        self.toutes = {}
        self.assertEqual(self.dose(100), {'positions': [], 'notes': {}, 'demain': 0, 'attente': 0, 'neuves': 0})


class LesPartiesAFinir(unittest.TestCase):
    def longue(self, chances, couleur='w', resultat='D', **autres):
        return dict({'id': 'x', 'fin': 1, 'disc': 'blitz', 'r': resultat, 'moi': {'c': couleur, 'elo': 600}, 'lui': {'elo': 640}, 'm': [{'v': v} for v in chances]}, **autres)

    def test_la_derniere_position_gagnante_ou_c_est_a_toi(self):
        x, = e.a_finir([self.longue([50] * 21 + [90, 92, 88, 30, 20])])
        self.assertEqual((x['k'], x['av'], x['no'], x['n'], x['adv']), (24, 88, 13, False, 640))
        x, = e.a_finir([self.longue([50] * 20 + [90, 92, 88, 30, 20], 'b')])
        self.assertEqual((x['k'], x['no'], x['n']), (23, 12, True))

    def test_pas_les_victoires_ni_les_debuts(self):
        self.assertEqual(e.a_finir([self.longue([95] * 30, resultat='V'), self.longue([95] * 15 + [40] * 20), self.longue([84] * 30)]), [])

    def test_plus_tu_es_fort_moins_il_faut_d_avance(self):
        self.assertEqual([stats.gagnant(elo) for elo in (200, 600, 1000, 1500, 2000, 2500, 3200)], [90, 85, 80, 75, 70, 65, 65])
        ancienne, recente = (self.longue([78] * 30, id=str(n), fin=n, moi={'c': 'w', 'elo': elo}) for n, elo in ((1, 600), (2, 1800)))
        self.assertEqual(e.a_finir([ancienne]), [])
        self.assertEqual([x['g'] for x in e.a_finir([ancienne, recente])], ['2', '1'])      # le même seuil pour toutes : celui de ton Elo d'aujourd'hui

    def test_une_nulle_compte_et_les_plus_recentes_d_abord(self):
        trouvees = e.a_finir([self.longue([90] * 30, id=str(n), fin=n, resultat='DN'[n % 2]) for n in range(3)])
        self.assertEqual([(x['g'], x['r']) for x in trouvees], [('2', 'D'), ('1', 'N'), ('0', 'D')])


if __name__ == '__main__':
    unittest.main()
