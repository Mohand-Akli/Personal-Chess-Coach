"""Le coach au quotidien : premier lancement, nouvelles parties, file d'analyses et pannes. chess.com et Stockfish sont remplacés."""
import os
import shutil
import tempfile
import threading
import time
import unittest
from unittest import mock

from src import analyse, moteur
from src.suivi import Coach, Refus, lire

from .outils import JOUR, LIVRE, FauxChessCom, opera


def attendre(condition, secondes=10):
    fin = time.time() + secondes
    while not condition():
        if time.time() > fin:
            raise AssertionError('trop long')
        time.sleep(.01)


class AvecUnCoach(unittest.TestCase):
    """Un dossier de données vide et un chess.com de rechange, avec quatre parties sur deux mois."""

    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dossier, ignore_errors=True)
        livre = mock.patch('src.suivi.Livre', return_value=LIVRE)      # déjà lu une fois : inutile de le relire à chaque test
        livre.start()
        self.addCleanup(livre.stop)
        self.client, maintenant = FauxChessCom(), int(time.time())
        for numero, jours in ((1, 40), (2, 39), (3, 3), (4, 2)):
            self.client.ajouter(numero, maintenant - jours * JOUR)
        self.maintenant = maintenant
        self.coach = Coach(self.dossier, self.client)
        self.coach.stockfish = 'stockfish'

    def inscrire(self, **options):
        self.coach.choisir('joueur', **options)
        attendre(lambda: self.coach.lecture is None)


class Inscription(AvecUnCoach):
    def test_premier_lancement(self):
        self.assertIsNone(self.coach.etat()['pseudo'])
        self.inscrire()
        e = self.coach.etat()
        self.assertEqual((e['pseudo'], len(e['liste'])), ('Joueur', 4))      # avec ses majuscules, comme sur chess.com
        self.assertEqual(e['disc']['blitz']['a_analyser'], 4)
        self.assertEqual(e['disc']['blitz']['n'], 0)

    def test_pseudos_refuses(self):
        for pseudo in ('', '../..', 'x' * 30, 'inconnu'):
            with self.subTest(pseudo=pseudo), self.assertRaises(Refus):
                self.coach.choisir(pseudo)
        with self.assertRaises(Refus):
            self.coach.choisir('joueur', exclus=['pas valide !'])
        self.assertEqual(os.listdir(self.dossier), [])

    def test_une_coupure_pendant_la_lecture_se_rattrape(self):
        self.client.pannes = 1
        self.coach.choisir('joueur')
        attendre(lambda: (self.coach.lecture or {}).get('erreur'))
        self.assertIn('chess.com', self.coach.lecture['erreur'])
        self.assertNotIn('liste', self.coach.etat())
        self.coach.premiere_lecture()
        attendre(lambda: self.coach.lecture is None)
        self.assertEqual(len(self.coach.historique), 4)

    def test_joueur_sans_partie(self):
        self.coach.choisir('autre')
        attendre(lambda: (self.coach.lecture or {}).get('erreur'))
        self.inscrire()      # on peut alors choisir un autre pseudo
        self.assertEqual(len(self.coach.historique), 4)

    def test_tout_est_garde_sur_le_disque(self):
        self.inscrire(exclus=['Adversaire'])
        relu = Coach(self.dossier, self.client).etat()
        self.assertEqual((relu['pseudo'], relu['exclus'], len(relu['liste'])), ('Joueur', ['Adversaire'], 4))
        self.assertTrue(all(p['hors'] for p in relu['liste']))      # contre un joueur ignoré : visible, mais pas comptée

    def test_changer_de_joueur_puis_revenir(self):
        self.inscrire()
        self.coach.choisir('adversaire')
        attendre(lambda: self.coach.lecture is None)
        self.assertEqual({p['r'] for p in self.coach.etat()['liste']}, {'D'})
        self.client.demandes.clear()
        self.coach.choisir('joueur')
        self.assertEqual({p['r'] for p in self.coach.etat()['liste']}, {'V'})
        self.assertEqual(self.client.demandes, ['profil joueur'])      # rien à relire


class NouvellesParties(AvecUnCoach):
    def test_chaque_partie_entre_une_seule_fois(self):
        self.inscrire()
        self.assertEqual(self.coach.actualiser(), 0)
        self.client.ajouter(5, self.maintenant - 60, gagnant='black')
        self.assertEqual(self.coach.actualiser(), 1)
        self.assertEqual(self.coach.actualiser(), 0)
        self.assertEqual([p['id'] for p in self.coach.etat()['liste']], ['5', '4', '3', '2', '1'])
        self.assertEqual(self.coach.etat()['liste'][0]['r'], 'D')

    def test_une_partie_que_le_mois_ne_montre_pas_encore(self):
        self.inscrire()
        self.client.ajouter(5, self.maintenant - 60)
        self.client.en_retard.add('5')
        self.client.demandes.clear()
        self.assertEqual(self.coach.actualiser(), 1)
        self.assertIn('direct 180', self.client.demandes)
        self.assertEqual(self.coach._retrouver(self.coach.historique[-1])['end_time'], self.maintenant - 60)      # on peut l'analyser aussitôt
        self.client.demandes.clear()
        self.assertEqual(self.coach.actualiser(), 0)
        self.assertNotIn('direct 180', self.client.demandes)      # rien ne manque : pas de demande inutile

    def test_un_temps_jamais_joue_attend_la_liste_du_mois(self):
        self.inscrire()
        self.client.ajouter(5, self.maintenant - 60, genre='rapid')
        self.client.en_retard.add('5')
        self.assertEqual((self.coach.actualiser(), self.coach.attendue), (0, True))
        self.client.en_retard.clear()
        self.assertEqual((self.coach.actualiser(), self.coach.attendue), (1, False))

    def test_la_precision_officielle_arrive_plus_tard(self):
        self.inscrire()
        self.coach.parties['4'] = f = analyse_courte(self.client.parties_du_mois, '4')
        self.assertFalse(f['off'])
        partie = next(g for mois in self.client.parties_du_mois.values() for g in mois if g['url'].endswith('/4'))
        partie['accuracies'] = {'white': 88.8, 'black': 44.4}
        self.coach.actualiser()
        self.assertEqual((f['off'], f['moi']['prec'], f['lui']['prec']), (True, 88.8, 44.4))


def analyse_courte(mois, numero):
    """Une fiche pour cette partie, sans lancer Stockfish."""
    g = next(g for parties in mois.values() for g in parties if g['url'].endswith('/' + numero))
    d = dict(opera(), url=g['url'], fin=g['end_time'], genre=g['time_class'], controle=g['time_control'])
    analyse.etiqueter(d, LIVRE)
    return dict(analyse.fiche(d, 'Joueur'), compte=True)


class FileDAnalyses(AvecUnCoach):
    def setUp(self):
        super().setUp()
        self.inscrire()
        self.feu_vert, self.commencees = threading.Event(), []
        remplacement = mock.patch.object(analyse, 'analyser', self.analyser)
        remplacement.start()
        self.addCleanup(remplacement.stop)
        self.addCleanup(self.feu_vert.set)

    def analyser(self, partie, pseudo, livre, stockfish, progres, moteurs):
        self.commencees.append(partie['url'].split('/')[-1])
        while not self.feu_vert.wait(.005):
            progres(1, 2)
        progres(2, 2)
        if partie['url'].endswith('/2'):
            raise RuntimeError('partie illisible')
        d = dict(opera(), url=partie['url'], fin=partie['end_time'], genre=partie['time_class'], controle=partie['time_control'])
        analyse.etiqueter(d, livre)
        return d

    def test_dans_l_ordre_et_une_seule_fois(self):
        self.coach.demander(['4', '3', '4'])
        self.assertEqual(self.coach.demander(['3'])['file'], ['4', '3'])
        self.feu_vert.set()
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(self.commencees, ['4', '3'])
        self.assertEqual(self.coach.avancement()['faites'], 2)
        self.assertEqual(self.coach.etat()['disc']['blitz']['n'], 2)
        self.assertTrue(lire(os.path.join(self.dossier, 'joueurs', 'joueur', 'parties', '4.json'))['m'])

    def test_l_avancement_est_signale_a_l_application(self):
        signaux = []
        self.coach.signaler = lambda faites, restantes: signaux.append((faites, restantes))
        self.feu_vert.set()
        self.coach.demander(['4', '3'])
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(signaux, [(0, 2), (1, 1), (2, 0)])

    def test_arreter_puis_reprendre(self):
        self.coach.demander(['4', '3'])
        attendre(lambda: self.commencees)
        self.assertEqual(self.coach.arreter()['file'], [])
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(self.coach.parties, {})
        self.feu_vert.set()
        self.coach.demander(['3'])
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(list(self.coach.parties), ['3'])

    def test_une_partie_illisible_ne_bloque_pas_la_suite(self):
        self.feu_vert.set()
        self.coach.demander(['2', '1'])
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(self.coach.avancement()['erreur'], 'partie illisible')
        self.coach.demander(['1'])
        attendre(lambda: not self.coach.occupe)
        self.assertNotIn('erreur', self.coach.avancement())
        self.assertIn('1', self.coach.parties)

    def test_pas_de_changement_de_joueur_pendant_une_analyse(self):
        self.coach.demander(['4'])
        with self.assertRaises(Refus):
            self.coach.choisir('autre')

    def test_demandes_impossibles(self):
        with self.assertRaises(Refus):
            self.coach.demander(['999'])
        self.coach.stockfish = None
        with mock.patch.object(moteur, 'trouver', return_value=None), self.assertRaises(Refus):
            self.coach.demander(['4'])

    def test_partie_trop_courte(self):
        self.client.ajouter(6, self.maintenant - 30, coups='1. e4 e5 2. Nf3')
        self.coach.actualiser()
        self.assertEqual(self.coach.demander(['6'])['file'], [])
        self.assertTrue(self.coach.etat()['liste'][0]['court'])


if __name__ == '__main__':
    unittest.main()
