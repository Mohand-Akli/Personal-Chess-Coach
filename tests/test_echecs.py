"""Les règles du jeu : nombre de coups légaux, notations, lecture des parties et échanges."""
import unittest

from src.echecs import DEPART, Position, case, lire_pgn

ROQUES = 'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1'
FINALE = '8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1'
PROMOTIONS = 'r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1'
CLOUAGES = 'rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8'


def compter(position, profondeur):
    """Nombre de suites de coups légaux : ces totaux sont connus pour des positions de référence (« perft »)."""
    coups = position.legaux()
    return len(coups) if profondeur == 1 else sum(compter(position.jouer(c), profondeur - 1) for c in coups)


class Coups(unittest.TestCase):
    def test_nombre_de_coups_legaux(self):
        for fen, profondeur, attendu in ((DEPART, 3, 8902), (ROQUES, 2, 2039), (FINALE, 3, 2812), (PROMOTIONS, 2, 264), (CLOUAGES, 2, 1486)):
            with self.subTest(fen=fen):
                self.assertEqual(compter(Position(fen), profondeur), attendu)

    def test_chaque_coup_s_ecrit_et_se_relit(self):
        for fen in (DEPART, ROQUES, FINALE, PROMOTIONS, CLOUAGES):
            p = Position(fen)
            for coup in p.legaux():
                self.assertEqual(p.lire_san(p.san(coup)), coup)
                self.assertEqual(p.lire_uci(p.uci(coup)), coup)

    def test_une_position_s_ecrit_et_se_relit(self):
        for fen in (DEPART, ROQUES, FINALE, PROMOTIONS, CLOUAGES):
            self.assertEqual(Position(fen).fen(), fen)

    def test_un_coup_illegal_est_refuse(self):
        for san in ('e5', 'Nf6', 'O-O', 'Qh5', 'n’importe quoi'):
            with self.subTest(san=san), self.assertRaises(ValueError):
                Position().lire_san(san)

    def test_prise_en_passant(self):
        p = Position()
        for san in ('e4', 'a6', 'e5', 'd5', 'exd6'):
            p = p.jouer(p.lire_san(san))
        self.assertEqual(p.cases[case('d5')], '.')
        self.assertEqual(p.cases[case('d6')], 'P')

    def test_deux_ordres_de_coups_donnent_la_meme_position(self):
        def cle(coups):
            p = Position()
            for san in coups.split():
                p = p.jouer(p.lire_san(san))
            return p.cle()

        self.assertEqual(cle('d4 d5 c4 e6 Nc3'), cle('c4 e6 Nc3 d5 d4'))

    def test_le_trait_et_les_roques_distinguent_deux_positions(self):
        self.assertEqual(len({Position(ROQUES.replace('w KQkq', suite)).cle() for suite in ('w KQkq', 'b KQkq', 'w Kkq', 'w -')}), 4)


class Parties(unittest.TestCase):
    def test_partie_avec_pendule(self):
        pgn = '[Event "Live Chess"]\n[Termination "Joueur won by resignation"]\n\n1. e4 {[%clk 0:02:59.9]} 1... e5 {[%clk 0:03:00]} 2. Nf3 {[%clk 0:00:00]} 1-0\n'
        self.assertEqual(lire_pgn(pgn), [('e4', 179.9), ('e5', 180), ('Nf3', 0)])

    def test_partie_sans_pendule_avec_variantes_et_commentaires(self):
        pgn = '[Event "Tournoi"]\r\n\r\n1.e4 e5 2. Nf3 (2. f4 exf4) 2... Nc6 $1 {un bon coup} 3. O-O 1/2-1/2'
        self.assertEqual([san for san, _ in lire_pgn(pgn)], ['e4', 'e5', 'Nf3', 'Nc6', 'O-O'])
        self.assertEqual(len(lire_pgn(pgn, limite=3)), 3)

    def test_partie_sans_coup(self):
        self.assertEqual(lire_pgn('[Event "Live Chess"]\n\n0-1'), [])


class Echanges(unittest.TestCase):
    def test_piece_sans_defense(self):
        p = Position('4k3/8/8/3n4/8/8/8/3RK3 w - - 0 1')
        self.assertEqual(p.en_prise(False), [('d5', 'N', 3)])

    def test_piece_defendue(self):
        p = Position('4k3/8/4p3/3n4/8/8/8/3RK3 w - - 0 1')      # une tour contre un cavalier défendu : mauvaise affaire
        self.assertEqual(p.en_prise(False), [])


if __name__ == '__main__':
    unittest.main()
