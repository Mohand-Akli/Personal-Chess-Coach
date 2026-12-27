"""Les conseils s'écrivent pour chacun : dès la première visite, à son niveau, à partir de ses chiffres et dans ses cadences."""
import functools
import re
import unittest

from src import explications, stats
from src.conseils import QUESTIONS, conseils

from .outils import fiche, ligne


def nu(morceaux):
    return re.sub('<[^>]+>', '', ' '.join(morceaux))


@functools.lru_cache()
def vrai_bilan():
    fiches = fiche(moi='white'), fiche(moi='black')
    return stats.bilan([dict(fiches[i % 2], id=str(i), fin=i) for i in range(24)], 'rapide')


def bilan(**changements):
    """Un vrai bilan, avec les chiffres de quelqu'un d'autre."""
    b = vrai_bilan()
    return dict(b, etude=dict(b['etude'], **changements.pop('etude', {})), **changements)


def fautes(**vues):
    """Tant de fautes de chaque sorte."""
    return {'n': sum(vues.values()), 'familles': dict(dict.fromkeys(stats.FAMILLES, 0), **vues)}


def score(resultats='VD', nombre=60, elos=lambda i: 600, cadence='blitz', **autres):
    return stats.score([ligne(i, elos(i), cadence, resultats[i % len(resultats)], **autres) for i in range(nombre)], cadence)


class AvantTouteAnalyse(unittest.TestCase):
    def test_le_bilan_parle_deja_de_toi(self):
        c = conseils(None, score(elos=lambda i: 600 + i), 'blitz')      # avec les Blancs, tout est gagné. Avec les Noirs, rien
        t = nu(c['texte'])
        self.assertIn('En 50 parties, ton Elo est passé de 610 à 659.', t)
        self.assertIn('avec les Blancs (100 %) qu’avec les Noirs (0 %)', t)
        self.assertEqual((c['titre'], c['plan']['regles'], c['plan']['buts'], c['plan']['cols']), ('Ton bilan en blitz', [], [], []))

    def test_comment_tu_perds(self):
        def dit(*raisons, elo=600, b=None):
            h = [ligne(i, elo, resultat='VD'[i % 2], **({'par': raisons[i // 2 % len(raisons)]} if raisons else {})) for i in range(48)]
            return nu(conseils(b, stats.score(h, 'blitz'), 'blitz')['texte'])
        self.assertIn('Tes 24 dernières défaites : 12 par échec et mat, 6 au temps et 6 par abandon. Avant de jouer, cherche quel échec', dit('checkmated', 'resigned', 'checkmated', 'timeout'))
        self.assertIn('Tes 24 dernières défaites : 24 par échec et mat. Avant de jouer', dit('checkmated'))
        self.assertIn('Joue plus vite', dit('checkmated', 'timeout'))
        self.assertIn('12 en quittant la partie et 12 par échec et mat. Reste jusqu’au bout', dit('checkmated', 'abandoned'))
        self.assertIn('N’abandonne pas trop tôt', dit('checkmated', 'resigned', 'resigned'))
        self.assertNotIn('N’abandonne pas trop tôt', dit('checkmated', 'resigned', 'resigned', elo=2000))      # à ce niveau, une position perdue l'est vraiment
        self.assertNotIn('défaites :', dit())      # les parties lues par une version plus ancienne ne le disent pas
        self.assertIn('12 de tes 24 dernières défaites viennent d’une partie que tu as quittée.', dit('checkmated', 'abandoned', b=bilan()))

    def test_avec_tres_peu_de_parties(self):
        for nombre in (1, 2, 5, 19):
            with self.subTest(nombre=nombre):
                c = conseils(None, score('D', nombre, lambda i: 1200 - 80 * i), 'blitz')
                self.assertTrue(c['texte'])
                self.assertEqual('ton Elo est passé de 1200 à' in nu(c['texte']), nombre > 1)
                self.assertNotIn('None', str(c['texte']) + str(c['plan']['moment']))


class PremieresAnalyses(unittest.TestCase):
    """Un nouveau venu a une partie analysée, puis deux, puis trois : le bilan s'enrichit, et ne perd rien."""
    def score(self):
        return stats.score([ligne(i, 600, 'blitz', 'VDD'[i % 3], par='checkmated') for i in range(60)], 'blitz')

    def test_une_ou_deux_parties_ne_disent_encore_rien(self):
        s = self.score()
        sans = conseils(None, s, 'blitz')
        for n in (1, 2):
            with self.subTest(n=n):
                c = conseils(bilan(n=n), s, 'blitz')
                self.assertEqual((c['titre'], c['texte'], c['forces'], c['plan']), (sans['titre'], sans['texte'], [], sans['plan']))
                self.assertIn('Tes fautes graves en blitz', c['errTitre'])      # « M'entraîner » montre déjà ses erreurs
        self.assertIn('arrivent à partir de 3 parties analysées', nu(sans['texte']))

    def test_a_partir_de_trois_les_fautes_s_ajoutent(self):
        c = conseils(bilan(n=3, gachees=0, au_temps=0, selon=[], pendule_d=(None, None), etude=fautes(prise=5, roi=3)), self.score(), 'blitz')
        t = nu(c['texte'])
        self.assertIn('La faute à corriger en premier', t)
        self.assertIn('par échec et mat. Avant de jouer, cherche quel échec', t)      # ce que tes résultats disaient déjà
        self.assertEqual((c['titre'], c['forces']), ('Ton bilan en blitz', []))      # trop tôt pour un grand titre ou une force
        self.assertTrue(c['plan']['regles'] and c['plan']['buts'])
        self.assertNotEqual(conseils(bilan(n=10, etude=fautes(prise=5, roi=3)), self.score(), 'blitz')['titre'], 'Ton bilan en blitz')

    def test_ton_moment_fragile_attend_dix_parties(self):
        etude = {'n': 8, 'familles': dict(dict.fromkeys(stats.FAMILLES, 0), position=8), 'fragile': [2, 9, 3.2]}
        for n, dit in ((3, False), (10, True)):
            with self.subTest(n=n):
                b = bilan(n=n, elo=2200, gachees=0, au_temps=0, selon=[], etude=etude, pendule_d=(None, None), sortie={'blancs': 55, 'noirs': 52})
                t = nu(conseils(b, self.score(), 'blitz')['texte'])
                self.assertEqual(('Ton moment fragile, c’est la finale : 9,0 % de tes coups y sont des fautes graves, contre 3,2 % dans le reste de la partie.' in t, 'surtout en finale' in t), (dit, dit))

    def test_une_faute_se_detache_ou_ne_s_annonce_pas(self):
        """Deux contre deux, elle changerait à la partie suivante. Sous 1600, une position qui s'abîme ne compte pas : une pièce perdue passe avant."""
        def dit(n=5, elo=600, **vues):
            c = conseils(bilan(n=n, elo=elo, gachees=0, au_temps=0, selon=[], etude=dict(fautes(**vues), fragile=None), pendule_d=(None, None)), self.score(), 'blitz')
            return ['à corriger en premier' in nu(textes) for textes in (c['texte'], c['plan']['moment'])] + [c['titre'] != 'Ton bilan en blitz']
        for vues, attendu in (({'prise': 2, 'tactique': 2, 'cadeau': 1, 'roi': 2}, False), ({'prise': 2, 'tactique': 1, 'cadeau': 1, 'roi': 1}, False), ({'prise': 3, 'tactique': 3}, False),
                              ({'prise': 3, 'tactique': 2}, True), ({'prise': 3, 'position': 3}, True), ({'prise': 3, 'position': 3, 'elo': 2200}, False), ({'prise': 4, 'position': 3, 'elo': 2200}, True)):
            with self.subTest(vues=vues):
                self.assertEqual(dit(**vues), [attendu, attendu, False])
                self.assertEqual(dit(n=12, **vues), [attendu] * 3)

    def test_l_entrainement_suit_ce_qui_est_sur(self):
        def travail(n, **vues):
            etude = dict(fautes(**vues), fragile=[2, 9, 3.2])
            return dict(conseils(bilan(n=n, elo=600, etude=etude), self.score(), 'blitz')['plan']['cols'])['À l’entraînement']
        dose = 'Tes propres fautes : fais ta dose du jour dans « M’entraîner ».'
        self.assertEqual(travail(5, prise=2, tactique=2, roi=1), [dose])      # aucune faute ne domine, et c'est trop tôt pour parler de tes finales
        self.assertIn('pièces sans défense', travail(5, prise=4, roi=1)[0])
        self.assertEqual(travail(5, prise=4, roi=1)[1], dose)
        self.assertEqual([len(travail(12, prise=4, roi=1)), 'finale' in travail(12, prise=4, roi=1)[1]], [2, True])
        self.assertEqual([travail(12, prise=2, roi=2)[0], 'finale' in travail(12, prise=2, roi=2)[1]], [dose, True])

    def test_ta_facon_de_perdre_passe_avant_ta_couleur(self):
        """Seulement si l'une domine : c'est elle qu'il faut corriger."""
        def dit(*raisons):
            h = [ligne(i, 600, 'blitz', 'VD'[i % 2], par=raisons[i // 2 % len(raisons)]) for i in range(60)]      # tout est gagné avec les Blancs, tout est perdu avec les Noirs
            t = nu(conseils(bilan(n=3, gachees=2, au_temps=0, selon=[], etude=fautes(prise=5, roi=3), pendule_d=(None, None)), stats.score(h, 'blitz'), 'blitz')['texte'])
            return 'dernières défaites :' in t, 'Tu gagnes plus souvent avec les Blancs' in t
        self.assertEqual(dit('checkmated'), (True, False))
        self.assertEqual(dit(*['checkmated'] * 4 + ['resigned'] * 3 + ['timeout'] * 2 + ['abandoned']), (False, True))

    def test_chaque_chose_dite_une_fois(self):
        h = [ligne(i, 600, 'blitz', 'VD'[i % 2], par=('timeout', 'abandoned')[i // 2 % 2]) for i in range(60)]
        for changements in ({'au_temps': 9, 'd': 20}, {'au_temps': 0}):
            t = nu(conseils(bilan(n=24, gachees=0, selon=[], etude={'n': 0}, sortie={'blancs': 55, 'noirs': 52}, **changements), stats.score(h, 'blitz'), 'blitz')['texte'])
            self.assertEqual(t.count('en quittant la partie') + t.count('que tu as quittée'), 1, t)

    def test_pas_d_objectif_sans_chiffre(self):
        buts = conseils(bilan(n=3, sortie={'blancs': None, 'noirs': 30}), self.score(), 'blitz')['plan']['buts']
        self.assertEqual([but[1] for but in buts], ['pct', 'graves', 'prec', 'sn'])

    def test_l_avertissement_quand_il_n_y_a_plus_rien_a_analyser(self):
        """Sinon, la page le dit déjà à côté du bouton qui en analyse d'autres."""
        def dit(jouees, analysees):
            return 'plus sûrs à partir de 20' in nu(conseils(bilan(n=analysees), score(nombre=jouees), 'blitz')['texte'])
        self.assertEqual([dit(8, 8), dit(50, 8), dit(50, 15), dit(50, 24)], [True, False, False, False])


class AuPalier(unittest.TestCase):
    def moment(self, b=None, **s):
        return nu(conseils(b, score(**s), 'blitz')['plan']['moment'])

    def test_ta_forme_avec_peu_de_parties(self):
        """L'Elo d'avant ta toute première partie est inconnu : elle ne compte pas."""
        self.assertEqual(self.moment(resultats='DVVD', nombre=8, elos=lambda i: 1200 + 10 * i), 'Dans tes 7 dernières parties : 4 victoires, et 70 points de plus.')
        self.assertEqual([self.moment(nombre=n) for n in (1, 2, 3)], ['', '', ''])

    def test_ta_forme(self):
        self.assertIn('Dans tes 20 dernières parties : 13 victoires, et 40 points de plus.', self.moment(resultats='VVD', elos=lambda i: 600 + 2 * i))
        self.assertIn('Dans tes 20 dernières parties : 1 victoire, et 60 points de moins.', self.moment(resultats='D' * 45 + 'V' + 'D' * 14, elos=lambda i: 900 - 3 * i))
        self.assertIn('Dans tes 20 dernières parties : 10 victoires, et toujours le même Elo.', self.moment())

    def test_ce_que_valent_tes_parties_echappees(self):
        b = bilan(n=100, v=48, nul=4, d=48, gachees=21, rendus=21, gagnant=75)
        t = self.moment(b)
        self.assertIn('sur 100 parties analysées, 21 t’ont échappé alors que tu avais plus de 75 % de chances de gagner', t)
        self.assertIn('En sauver une sur trois vaudrait environ 50 points d’Elo.', t)      # de 50 à 57 points sur 100
        self.assertNotIn('vaudrait', self.moment(dict(b, n=12, v=5, nul=0, d=7, gachees=3, rendus=3)))      # trop peu de parties pour le dire

    def test_ta_reserve_est_ailleurs(self):
        familles = dict.fromkeys(stats.FAMILLES, 0)
        fautes = {'n': 9, 'familles': dict(familles, cadeau=6, roi=3)}
        self.assertIn('8 de tes 20 défaites viennent de la pendule', self.moment(bilan(gachees=0, au_temps=8, d=20)))
        self.assertIn('une pièce, une combinaison ou un mat était là', self.moment(bilan(gachees=0, au_temps=0, etude=fautes)))
        self.assertEqual(self.moment(bilan(gachees=0, au_temps=0, etude={'n': 2})), self.moment())      # rien de sûr à en dire

    def test_ce_que_rapporte_une_victoire(self):
        """8 points pour un joueur installé, bien plus pour un compte récent."""
        def pas(elos):
            h = [ligne(i, elo) for i, elo in enumerate(elos)]
            return stats.niveau(h, 'blitz', stats.paliers(h))['pas']
        self.assertEqual(pas([600 + 8 * (i % 2) for i in range(40)]), 8)
        self.assertEqual(pas([1200, 1100, 1010, 1090, 1030]), 85)
        self.assertEqual(pas([600, 600, 600, 700, 700]), 8)      # une seule partie qui compte : on ne sait pas encore
        self.assertEqual(pas([600]), 8)


class SelonLaCadence(unittest.TestCase):
    def test_moins_de_questions_quand_tout_va_vite(self):
        b = bilan(etude={'questions': [0, 3, 5, 2, 4], 'n': 14})
        for cadence, nombre, mot in (('bullet', 2, 'deux'), ('blitz', 3, 'trois'), ('rapide', 4, 'quatre')):
            with self.subTest(cadence=cadence):
                plan = conseils(b, score(), cadence)['plan']
                self.assertEqual(len(plan['regles']), nombre)
                self.assertIn(QUESTIONS[2], plan['regles'][0][0])      # celle qui t'aurait le plus aidé
                self.assertEqual(plan['reglesTitre'], 'Les %s questions qui t’auraient évité le plus de fautes' % mot)

    def test_une_question_qui_n_aurait_rien_evite_disparait(self):
        plan = conseils(bilan(etude={'questions': [4, 0, 3, 0, 0], 'n': 7}), score(), 'rapide')['plan']
        self.assertEqual((len(plan['regles']), plan['reglesTitre']), (1, 'La question qui t’aurait évité le plus de fautes'))
        plan = conseils(bilan(etude={'questions': [0] * 5, 'n': 0}), score(), 'blitz')['plan']
        self.assertEqual((len(plan['regles']), plan['reglesTitre']), (3, 'Les questions à te poser avant chaque coup'))


class SelonTonNiveau(unittest.TestCase):
    def buts(self, pct, graves, prec, blancs, noirs):
        """[le tien, celui de tes adversaires] pour les fautes graves et la précision."""
        b = bilan(graves=graves[0], graves_lui=graves[1], prec=prec[0], prec_lui=prec[1], sortie={'blancs': blancs, 'noirs': noirs})
        return {but[1]: but[2] for but in conseils(b, dict(score(), pct=pct), 'blitz')['plan']['buts']}

    def test_les_objectifs_partent_de_tes_chiffres(self):
        self.assertEqual(self.buts(28, (5, 2), (52, 70), 38, 27), {'pct': 50, 'graves': 3, 'prec': 58, 'sb': 48, 'sn': 37})      # une marche, pas une falaise
        self.assertEqual(self.buts(48, (2, 2.1), (66, 65), 49, 45), {'pct': 55, 'graves': 1.6, 'prec': 69, 'sb': 50, 'sn': 47})
        self.assertEqual(self.buts(60, (.3, .9), (86, 77), 59, 50), {'pct': 60, 'graves': .2, 'prec': 89, 'sb': 50, 'sn': 47})      # il reste de quoi progresser

    def test_un_joueur_fort_apprend_aussi_de_ses_petites_fautes(self):
        def etude(elo):
            f = fiche(moi='black', elo=elo)
            return stats.bilan([dict(f, id=str(i), fin=i) for i in range(6)], 'rapide')
        moyen, fort = etude(1500), etude(1600)
        self.assertEqual((moyen['etude']['seuil'], fort['etude']['seuil']), (20, 10))
        self.assertEqual((moyen['etude']['n'], moyen['etude']['familles']), (moyen['nfautes'], moyen['familles']))
        self.assertGreater(fort['etude']['n'], fort['nfautes'])
        self.assertEqual(fort['nfautes'], moyen['nfautes'])      # une faute grave reste une faute grave
        self.assertIn('petites et grandes', nu(conseils(fort, score(), 'rapide')['texte']))
        self.assertNotIn('petites et grandes', nu(conseils(moyen, score(), 'rapide')['texte']))

    def test_ou_la_position_s_abime(self):
        """Presque tous les joueurs forts ont ce défaut : ce qui les distingue, c'est le moment."""
        def fort(fragile):
            etude = {'seuil': 10, 'n': 12, 'familles': dict(dict.fromkeys(stats.FAMILLES, 0), position=9, cadeau=3), 'fragile': fragile}
            c = conseils(bilan(elo=2200, gachees=0, au_temps=0, etude=etude), score(), 'blitz')
            return c['titre'], nu(c['texte']), nu(c['plan']['moment'])
        for fragile, titre, ou in (([2, 8, 2.6], 'En blitz, ta position s’abîme en finale', 'surtout en finale'), ([0, 9, 2], 'En blitz, ta position s’abîme dans l’ouverture', 'surtout dans l’ouverture'),
                                   (None, 'En blitz, ta position s’abîme peu à peu', 'tes chances chutent. C’est le cas de 9 de tes 12 fautes, petites et grandes.')):
            with self.subTest(fragile=fragile):
                vu = fort(fragile)
                self.assertEqual(vu[0], titre)
                self.assertIn(ou, vu[1])
                self.assertIn('La faute à corriger en premier : rien ne tombe tout de suite', vu[2])
                self.assertIn(ou, vu[2])

    def test_le_defaut_annonce_compte_vraiment(self):
        """Sous 1600, une pièce perdue passe avant une position qui s'abîme, sauf si elle est l'exception."""
        def titre(cadeau, position):
            familles = dict(dict.fromkeys(stats.FAMILLES, 0), cadeau=cadeau, position=position)
            return conseils(bilan(elo=1200, etude={'n': cadeau + position, 'familles': familles, 'fragile': None}), score(), 'blitz')['titre']
        self.assertEqual(titre(3, 6), 'En blitz, tu passes à côté de gains')
        self.assertEqual(titre(1, 6), 'En blitz, ta position s’abîme peu à peu')
        self.assertEqual(titre(0, 6), 'En blitz, ta position s’abîme peu à peu')

    def test_une_force_se_detache_ou_ne_s_annonce_pas(self):
        def forces(prec, graves):
            b = bilan(n=20, prec=75, prec_lui=70, graves=1, graves_lui=2, punies=(0, 0), sauvees=0, sortie={'blancs': 45, 'noirs': 45}, pendule_v=(None, None), face_a_lui={'prec': prec, 'graves': graves})
            return [titre for titre, _ in conseils(b, score(), 'blitz')['forces']]
        self.assertEqual(forces(0, 0), [])
        self.assertEqual(forces(1, -1), ['Tu joues plus juste que tes adversaires.', 'Tu fais moins de fautes graves qu’eux.'])

    def test_le_roque(self):
        def dit(fois):
            return nu(dict(conseils(bilan(n=20, roque={'oui': {'n': fois}}), score(), 'blitz')['plan']['cols'])['Pendant la partie'])
        self.assertIn('Roque avant le dixième coup : tu ne l’as fait dans aucune de tes parties analysées.', dit(0))
        self.assertIn('Roque plus souvent : tu ne le fais que dans 25 % de tes parties.', dit(5))
        self.assertNotIn('tu ne l', dit(15))

    def test_pas_de_defaut_annonce_sans_preuve(self):
        self.assertEqual(conseils(bilan(etude=fautes(prise=4)), score(), 'blitz')['titre'], 'Ton bilan en blitz')
        self.assertNotEqual(conseils(bilan(etude=fautes(prise=5)), score(), 'blitz')['titre'], 'Ton bilan en blitz')

    def test_la_lecon_d_une_partie(self):
        for question, textes in explications.LECONS.items():
            self.assertEqual(len(set(textes)), 3, question)
        lecons = [fiche(moi='black', elo=elo)['lecon'] for elo in (400, 999, 1000, 1599, 1600, 2700)]
        self.assertEqual((lecons[0], lecons[2], lecons[4]), (lecons[1], lecons[3], lecons[5]))
        self.assertEqual(len(set(lecons)), 3)


if __name__ == '__main__':
    unittest.main()
