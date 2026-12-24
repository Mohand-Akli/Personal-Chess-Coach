"""Le livre des ouvertures et le répertoire automatique."""
import unittest

from src.echecs import Position
from src.repertoire import repertoire

from .outils import LIVRE, fiche, ligne

ESPAGNOLE = 'e4 e5 Nf3 Nc6 Bb5'.split()


class LeLivre(unittest.TestCase):
    def test_toutes_les_lignes_se_jouent(self):
        self.assertGreater(len(LIVRE.noms), 400)      # une ligne illégale aurait empêché de lire le livre
        self.assertTrue(all(LIVRE.noms.values()))

    def test_nom_le_plus_precis(self):
        self.assertEqual(LIVRE.nom(ESPAGNOLE), 'Partie espagnole')
        self.assertEqual(LIVRE.nom(ESPAGNOLE + ['h6', 'a3']), 'Partie espagnole')      # hors du livre, le dernier nom connu reste

    def test_nombre_de_coups_theoriques(self):
        self.assertEqual(LIVRE.longueur('Undefined', ESPAGNOLE), 0)
        self.assertEqual(LIVRE.longueur('Van-Geet-Opening-1...d5-2.e3', ['Nc3', 'd5', 'e3', 'Nf6']), 3)
        self.assertGreaterEqual(LIVRE.longueur('Nom-Inconnu', ESPAGNOLE), 5)


class LeNomAffiche(unittest.TestCase):
    def test_il_est_en_francais(self):
        self.assertEqual(fiche()['nom'], 'Défense Philidor')      # pour chess.com : « Philidor-Defense-3.d4-Bg4-4.dxe5 »

    def test_chaque_premier_coup_a_un_nom(self):
        p = Position()
        for coup in p.legaux():
            with self.subTest(coup=p.san(coup)):
                self.assertTrue(LIVRE.nom([p.san(coup)]))


class LeRepertoire(unittest.TestCase):
    def test_couleur_trop_peu_jouee(self):
        historique = [ligne(2 * i, 800, debut='e4 e5 Nf3 Nc6 Bb5') for i in range(6)] + [ligne(2 * i + 1, 800) for i in range(3)]
        o = repertoire(historique, [], LIVRE)
        self.assertIn('blancs', o)
        self.assertNotIn('noirs', o)
        self.assertEqual(o['blancs']['nom'], 'Partie espagnole')
        self.assertIsNone(repertoire(historique[:3], [], LIVRE))

    def test_faute_repetee(self):
        historique = [ligne(2 * i, 800, debut='e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5') for i in range(6)]
        parties = [dict(fiche(), id=h['id'], fin=h['fin']) for h in historique]
        lignes = repertoire(historique, parties, LIVRE)['blancs']['lignes']
        deja, apprendre, pieges = ([l for l in lignes if l['k'] == k] for k in ('deja', 'apprendre', 'piege'))
        self.assertEqual(deja[0]['t'], 'Contre 1...e5')
        self.assertTrue(pieges)      # l'adversaire se trompe toujours au même endroit
        for l in lignes:      # chaque ligne se joue sur l'échiquier
            p = Position()
            for uci, *_ in l['m']:
                coup = p.lire_uci(uci)
                self.assertIn(coup, p.legaux())
                p = p.jouer(coup)


if __name__ == '__main__':
    unittest.main()
