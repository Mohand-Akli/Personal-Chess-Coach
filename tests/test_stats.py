"""Les paliers, les résultats et les conseils automatiques."""
import time
import unittest

from src import stats
from src.conseils import conseils

from .outils import JOUR, fiche, ligne


def montee(cadence, elos, depuis=0):
    """Quinze parties provisoires à 100, puis une partie par Elo donné."""
    return [ligne(depuis + i, elo, cadence) for i, elo in enumerate([100] * stats.PROVISOIRES + list(elos))]


class Paliers(unittest.TestCase):
    def prochain(self, elos):
        h = montee('blitz', elos)
        return stats.niveau(h, 'blitz', stats.paliers(h))['prochain']

    def test_un_palier_passe_ouvre_le_suivant(self):
        self.assertEqual(self.prochain([640, 690]), 700)
        self.assertEqual(self.prochain([640, 700]), 800)
        self.assertEqual(self.prochain([640, 802]), 900)

    def test_un_palier_passe_reste_acquis(self):
        self.assertEqual(self.prochain([640, 702, 560]), 800)

    def test_aucune_limite_en_haut(self):
        self.assertEqual(self.prochain([2950, 3105]), 3200)

    def test_les_premieres_parties_ne_comptent_pas(self):
        h = [ligne(i, 1200, 'blitz') for i in range(15)] + [ligne(20 + i, 640, 'blitz') for i in range(3)]
        self.assertEqual(stats.niveau(h, 'blitz', stats.paliers(h))['prochain'], 700)

    def test_date_de_passage(self):
        h = montee('blitz', [640, 705, 790])
        passage = {e['s']: e['blitz'] for e in stats.paliers(h)}
        self.assertEqual(passage[700], h[stats.PROVISOIRES + 1]['fin'])
        self.assertIsNone(passage[800])

    def test_une_partie_amicale_ne_fait_pas_passer_de_palier(self):
        h = montee('blitz', [640]) + [ligne(99, 900, 'blitz', classee=False, compte=False)]
        self.assertEqual(stats.niveau(h, 'blitz', stats.paliers(h))['prochain'], 700)

    def test_cadence_delaissee(self):
        jours = int((time.time() - ligne(0, 0)['fin']) / JOUR)
        etat = {nom: stats.niveau(h, 'blitz', stats.paliers(h))['actif'] for nom, h in (('hier', montee('blitz', [640], jours - 16)), ('avant', montee('blitz', [640], jours - 300)))}
        self.assertEqual(etat, {'hier': True, 'avant': False})
        self.assertIsNone(stats.niveau([], 'blitz', []))


class Resultats(unittest.TestCase):
    def test_score(self):
        h = [ligne(i, 600, resultat='VVVD'[i % 4]) for i in range(40)] + [ligne(50, 600, resultat='D', compte=False), ligne(51, 600, 'bullet', 'D')]
        s = stats.score(h, 'blitz')
        self.assertEqual((s['n'], s['v'], s['d'], s['pct']), (40, 30, 10, 75))
        self.assertEqual(s['recent']['taille'], 20)
        self.assertEqual(s['blancs']['n'] + s['noirs']['n'], 40)

    def test_courbe(self):
        c = stats.courbes([ligne(i, 600 + i) for i in range(400)])
        self.assertEqual((c['s']['blitz'][0][1], c['s']['blitz'][-1][1]), (600, 999))
        self.assertLessEqual(len(c['mois']), 11)
        self.assertIsNone(stats.courbes([]))

    def test_premiers_coups(self):
        h = [ligne(i, 600, debut='e4 e5' if i % 4 else 'Nc3 d5', resultat='V') for i in range(40)]
        t = stats.premiers_coups(h)
        self.assertEqual(t['blancs'], {'1.e4': {'blitz': [10, 0, 0]}, '1.Cc3': {'blitz': [10, 0, 0]}})
        self.assertEqual(t['noirs'], {'1...e5': {'blitz': [20, 0, 0]}})


class Conseils(unittest.TestCase):
    def bilan(self, nombre):
        parties = [dict(fiche(moi='black' if i % 2 else 'white'), id=str(i), fin=i) for i in range(nombre)]
        return stats.bilan(parties, 'rapide'), stats.score([ligne(i, 600, 'rapide', 'VD'[i % 2]) for i in range(nombre)], 'rapide')

    def test_rien_d_analyse(self):
        self.assertIsNone(stats.bilan([], 'rapide'))

    def test_textes_complets(self):
        for nombre in (1, 2, 24):
            with self.subTest(nombre=nombre):
                b, s = self.bilan(nombre)
                c = conseils(b, s, 'rapide')
                self.assertTrue(c['titre'] and c['texte'])
                self.assertEqual(len(c['plan']['regles']), 4)
                self.assertEqual(len(c['plan']['cols']), 3)
                self.assertTrue({but[1] for but in c['plan']['buts']} <= {'pct', 'graves', 'prec', 'sb', 'sn'})

    def test_les_parties_echappees_suivent_ton_niveau(self):
        b, s = self.bilan(24)
        self.assertEqual(b['gagnant'], stats.gagnant(fiche(moi='black')['moi']['elo']))      # la dernière partie du bilan
        self.assertIn('plus de 70 % de chances', ' '.join(conseils(dict(b, gachees=6, gagnant=70), s, 'rapide')['texte']))

    def test_l_entrainement_suit_ton_niveau(self):
        b, s = self.bilan(24)
        self.assertEqual(b['elo'], fiche(moi='black')['moi']['elo'])
        for famille in b['familles']:
            seules = dict(b, etude=dict(b['etude'], n=9, familles=dict(dict.fromkeys(b['familles'], 0), **{famille: 9}), phases=[['Ouverture', 0], ['Milieu', 0], ['Finale', 5]]))
            textes = [conseils(dict(seules, elo=elo), s, 'rapide')['plan']['cols'] for elo in (300, 999, 1000, 1599, 1600, 2500)]
            with self.subTest(famille=famille):
                self.assertEqual((textes[0], textes[2], textes[4]), (textes[1], textes[3], textes[5]))
                travaux = [dict((nom, points) for nom, points in t)['À l’entraînement'] for t in textes[::2]]
                self.assertEqual([len(set(points)) for points in zip(*travaux)], [3, 3])      # un exercice et des finales par niveau

    def test_un_joueur_fort_a_aussi_ses_constats(self):
        b, s = self.bilan(24)
        forts = dict(b, elo=2100, graves=.5, graves_lui=.4, selon=[['Aucune', 12, 1, 2], ['1 faute', 3, 1, 5]])
        c = conseils(forts, s, 'rapide')
        self.assertIn('Sans faute grave, tu gagnes <b>80 %</b> de tes parties. Avec une ou plus, <b>33 %</b>.', ' '.join(c['texte']))
        self.assertEqual(next(but[2] for but in c['plan']['buts'] if but[1] == 'graves'), .3)      # un peu mieux que ses adversaires, pas moins bien
        familles = dict.fromkeys(b['familles'], 0)
        familles.update(cadeau=2, position=5)
        for elo, faute in ((1500, 'une pièce, une combinaison ou un mat était là'), (2100, 'rien ne tombe tout de suite')):      # sans pièce perdue, un débutant n'a rien à corriger tout de suite
            self.assertIn(faute, ' '.join(conseils(dict(b, elo=elo, etude=dict(b['etude'], familles=familles, n=7)), s, 'rapide')['texte']))
        debutant = dict(b, elo=500, selon=[['Aucune', 3, 0, 1], ['1 faute', 4, 0, 2], ['2 fautes', 3, 0, 3], ['3 ou plus', 1, 0, 7]])
        self.assertIn('Avec zéro ou une faute grave, tu gagnes <b>70 %</b> de tes parties. Avec trois ou plus, <b>12 %</b>.', ' '.join(conseils(debutant, s, 'rapide')['texte']))

    def test_les_fautes_graves_sont_toutes_rangees(self):
        b, _ = self.bilan(24)
        self.assertEqual(sum(b['familles'].values()), b['nfautes'])
        self.assertEqual(len(b['exemples']), b['nfautes'])
        self.assertEqual(sum(sum(g[1:]) for g in b['selon']), 24)


if __name__ == '__main__':
    unittest.main()
