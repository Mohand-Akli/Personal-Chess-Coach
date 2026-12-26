"""Les pannes et les données inattendues : le coach doit continuer, ou dire clairement ce qui ne va pas."""
import calendar
import contextlib
import io
import os
import unittest
from unittest import mock

from src import analyse, chesscom, demandes, stats
from src.echecs import lire_pgn
from src.suivi import Coach

from .outils import JOUR, LIVRE, fiche
from .test_suivi import AvecUnCoach, attendre

FINALE = '[Event "Live Chess"]\n[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"]\n\n1. Kd2 Kd7 2. Kd3 Kd6 3. Kd4 Ke6 1-0'


class DonneesDeChessCom(AvecUnCoach):
    def test_les_parties_a_laisser_de_cote(self):
        normale = self.client.ajouter(10, self.maintenant)
        speciale = dict(normale, pgn=FINALE)      # une autre position de départ
        annulee = dict(normale, white=dict(normale['white'], result='aborted'), black=dict(normale['black'], result='aborted'))      # personne n'a gagné ni perdu
        with mock.patch.object(chesscom, 'demander', return_value=chesscom.Reponse({'games': [normale, speciale, annulee]}, 0, 0)):
            self.assertEqual(chesscom.parties('joueur', 2025, 1).contenu, [normale])

    def test_un_coup_injouable_ne_bloque_pas_la_page(self):
        for numero in range(20, 26):
            self.client.ajouter(numero, self.maintenant - numero, coups='1. Kd2 Kd7 2. Kd3 Kd6 3. Kd4 Ke6')
        self.inscrire()
        self.assertEqual(len(self.coach.etat()['liste']), 10)
        self.assertEqual(LIVRE.longueur('Nom-Inconnu', ['Kd2', 'Kd7']), 1)

    def test_une_partie_incomplete_n_empeche_pas_de_lire_les_autres(self):
        del self.client.ajouter(10, self.maintenant)['white']['rating']
        self.inscrire()
        self.assertEqual(sorted(h['id'] for h in self.coach.historique), ['1', '2', '3', '4'])

    def test_apres_une_longue_pause_seuls_les_mois_joues_sont_lus(self):
        self.client.parties_du_mois.clear()
        self.client.ajouter(1, self.maintenant - 5 * 365 * JOUR)
        self.inscrire()
        self.client.ajouter(2, self.maintenant)
        self.passer(10)
        self.client.demandes.clear()
        self.assertEqual(self.chercher(), (['2'], 'a_jour'))
        self.assertLessEqual(len(self.client.demandes), 3)

    def test_une_partie_jamais_analysable_laisse_passer_les_plus_anciennes(self):
        self.inscrire()
        with mock.patch.object(analyse, 'analyser', side_effect=ValueError('partie illisible')):
            self.coach.demander(['4'])
            attendre(lambda: not self.coach.occupe)
        self.assertEqual(self.coach.dernieres(), ['3', '2', '1'])


class FichiersAbimes(AvecUnCoach):
    def ecrire(self, nom, contenu):
        with open(os.path.join(self.dossier, *nom.split('/')), 'wb') as f:
            f.write(contenu)

    def relancer(self):
        with contextlib.redirect_stdout(io.StringIO()) as sortie:
            return Coach(self.dossier, self.client), sortie.getvalue()

    def test_un_fichier_abime_est_mis_de_cote(self):
        self.inscrire()
        for nom, contenu in (('joueurs/joueur/historique.json', b''), ('joueurs/joueur/photos.json', b'[]'), ('reglages.json', b'{"pseudo":')):
            with self.subTest(nom=nom):
                self.ecrire(nom, contenu)
                _, sortie = self.relancer()
                self.assertIn(os.path.basename(nom), sortie)
                chemin = os.path.join(self.dossier, *nom.split('/'))
                self.assertFalse(os.path.exists(chemin))
                self.assertTrue(os.path.exists(chemin + '.abime'))

    def test_une_analyse_abimee_se_refait(self):
        self.inscrire()
        os.makedirs(os.path.join(self.dossier, 'joueurs', 'joueur', 'parties'))
        self.ecrire('joueurs/joueur/parties/4.json', b'{"id"')
        self.ecrire('joueurs/joueur/parties/._3.json', b'\x00\x05')      # macOS en crée sur les clés USB
        coach, sortie = self.relancer()
        self.assertEqual((coach.parties, '._3' in sortie), ({}, False))
        self.assertIn('4', coach.dernieres())

    def test_tes_conseils_ecrits_a_la_main_ne_sont_jamais_deplaces(self):
        self.inscrire()
        self.ecrire('joueurs/joueur/conseils.json', b'{"date": "24 decembre",}')
        coach, sortie = self.relancer()
        self.assertEqual(coach.ecrits, {})
        self.assertIn('conseils.json', sortie)
        self.assertTrue(os.path.exists(os.path.join(self.dossier, 'joueurs', 'joueur', 'conseils.json')))
        self.ecrire('joueurs/joueur/conseils.json', b'\xef\xbb\xbf{"date": "24"}')      # le Bloc-notes de Windows
        self.assertEqual(self.relancer()[0].ecrits, {'date': '24'})


class CoupTheoriquePerdant(unittest.TestCase):
    def test_il_ne_compte_pas_comme_une_faute(self):
        p = dict(fiche(moi='black'), compte=True)
        avant = stats._fautes([p])['nfautes']
        p['m'][1].update(c='theorique', p=43)
        self.assertNotIn('k', p['m'][1])
        self.assertEqual(stats._fautes([p])['nfautes'], avant)


class LesReponsesDeChessCom(unittest.TestCase):
    def test_une_page_web_a_la_place_de_la_liste(self):
        for corps in (b'<!DOCTYPE html><title>Just a moment...</title>', b'\xff\xfe'):
            with self.subTest(corps=corps), mock.patch.object(chesscom, 'recevoir', return_value=(200, corps, (0, 0))), self.assertRaises(chesscom.Injoignable):
                chesscom.parties_pgn('joueur', 2026, 12)      # sinon, le coach se croirait à jour

    def test_un_joueur_inconnu(self):
        with mock.patch.object(chesscom, 'recevoir', return_value=(404, b'', (0, 0))):
            self.assertIsNone(chesscom.profil('joueur'))
            self.assertEqual((chesscom.parties('joueur', 2026, 12).contenu, chesscom.parties_pgn('joueur', 2026, 12).contenu), ([], []))
            self.assertEqual(chesscom.dernieres_classees('joueur').contenu, {})


class LesDemandesDeLaPage(unittest.TestCase):
    def test_une_erreur_imprevue_s_affiche(self):
        coach = mock.Mock()
        coach.etat.side_effect = coach.choisir.side_effect = PermissionError('dossier protégé')
        for chemin, contenu in (('/api/etat', None), ('/api/joueur', '{}')):
            with self.subTest(chemin=chemin), mock.patch('sys.stderr', io.StringIO()) as journal:
                self.assertEqual(demandes.repondre(coach, chemin, contenu), (500, {'erreur': 'Le coach a rencontré un problème : dossier protégé.'}))
                self.assertIn('Traceback', journal.getvalue())

    def test_une_demande_malformee(self):
        coach = mock.Mock(parties={})
        for chemin, contenu, code in (('/api/joueur', '{', 400), ('/api/joueur', '[1, 2]', 404), ('/api/inconnu', '{}', 404), ('/api/partie/999', None, 404), ('/api/partie/../reglages', None, 404)):
            with self.subTest(chemin=chemin, contenu=contenu):
                self.assertEqual(demandes.repondre(coach, chemin, contenu)[0], code)


class LesMois(unittest.TestCase):
    def test_les_mois_suivent_l_heure_de_californie(self):
        for date, attendu in (((2026, 12, 31, 23, 0), (2026, 12)), ((2027, 1, 1, 7, 59), (2026, 12)), ((2027, 1, 1, 8, 0), (2027, 1)),
                              ((2026, 7, 1, 6, 59), (2026, 6)), ((2026, 7, 1, 7, 0), (2026, 7))):
            with self.subTest(date=date):
                self.assertEqual(chesscom.mois_de(calendar.timegm(date + (0,))), attendu)
        self.assertEqual((chesscom.mois_suivant((2026, 11)), chesscom.mois_suivant((2026, 12))), ((2026, 12), (2027, 1)))


def entete(**valeurs):
    valeurs = dict({'Event': 'Live Chess', 'White': 'Joueur', 'Black': 'won_on_time', 'Result': '1-0', 'ECOUrl': 'https://www.chess.com/openings/Philidor-Defense', 'WhiteElo': '612',
                    'BlackElo': '598', 'TimeControl': '180+2', 'Termination': 'Joueur won by checkmate', 'EndDate': '2026.12.11', 'EndTime': '00:04:10',
                    'Link': 'https://www.chess.com/game/live/e7f22e6c-ffc3-11f1-900f-2915c201000f'}, **valeurs)
    return '\n'.join('[%s "%s"]' % x for x in valeurs.items() if x[1] is not None) + '\n\n1. e4 {[%clk 0:02:59.1]} 1... e5 {[%clk 0:02:58]} ' + valeurs['Result'] + '\n'


class LeFormatPgn(unittest.TestCase):
    """La liste du mois existe aussi en PGN. Le coach en tire les mêmes parties que du format habituel."""

    def lire(self, *parties):
        with mock.patch.object(chesscom, 'demander', return_value=chesscom.Reponse('\n\n'.join(parties), 0, 1800)) as demander:
            r = chesscom.parties_pgn('Joueur', 2026, 12)
        self.assertEqual((demander.call_args[0][0], r.age, r.reste), ('joueur/games/2026/12/pgn', 0, 1800))
        return r.contenu

    def test_une_partie(self):
        g, = self.lire(entete())
        pgn = g.pop('pgn')
        self.assertEqual(g, {'url': 'https://www.chess.com/game/live/e7f22e6c-ffc3-11f1-900f-2915c201000f', 'time_control': '180+2', 'end_time': 1796947450, 'rated': None,
                             'time_class': 'blitz', 'rules': 'chess', 'eco': 'https://www.chess.com/openings/Philidor-Defense',
                             'white': {'username': 'Joueur', 'rating': 612, 'result': 'win'}, 'black': {'username': 'won_on_time', 'rating': 598, 'result': 'checkmated'}})
        self.assertEqual(lire_pgn(pgn), [('e4', 179.1), ('e5', 178.0)])
        self.assertEqual(chesscom.identifiant(g), 'e7f22e6cffc311f1900f2915c201000f')

    def test_les_fins_de_partie(self):
        for fin, resultat, attendu in (('won_on_time won by resignation', '0-1', ('resigned', 'win')), ('Joueur won on time', '1-0', ('win', 'timeout')),
                                       ('Joueur won - game abandoned', '1-0', ('win', 'abandoned')), ('Game drawn by repetition', '1/2-1/2', ('repetition',) * 2),
                                       ('Game drawn by timeout vs insufficient material', '1/2-1/2', ('timevsinsufficient',) * 2),
                                       ('Game drawn by insufficient material', '1/2-1/2', ('insufficient',) * 2), ('Game drawn by stalemate', '1/2-1/2', ('stalemate',) * 2),
                                       ('Game drawn by agreement', '1/2-1/2', ('agreed',) * 2), ('Game drawn by 50-move rule', '1/2-1/2', ('50move',) * 2)):
            with self.subTest(fin=fin):
                g, = self.lire(entete(Termination=fin, Result=resultat))
                self.assertEqual((g['white']['result'], g['black']['result']), attendu)

    def test_les_autres_jeux_sont_laisses_de_cote(self):
        autres = [entete(Variant='Chess960'), entete(TimeControl='1/86400'), entete(EndTime=None), entete(WhiteElo='?'), entete(Result='*', Termination=None), entete(FEN='4k3/8/8/8/8/8/4P3/4K3 w - - 0 1')]
        self.assertEqual([g['time_class'] for g in self.lire(*autres, entete(TimeControl='60'), entete(TimeControl='600'))], ['bullet', 'rapid'])
        self.assertEqual(self.lire(''), [])


if __name__ == '__main__':
    unittest.main()
