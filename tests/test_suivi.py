"""Le coach au quotidien : premier lancement, nouvelles parties, file d'analyses et pannes. chess.com et Stockfish sont remplacés."""
import itertools
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from unittest import mock

from src import analyse, chesscom, demandes, moteur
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
        self.decalage, vraie = 0, time.time
        horloge = mock.patch('time.time', lambda: vraie() + self.decalage)
        horloge.start()
        self.addCleanup(horloge.stop)

    def passer(self, secondes):
        self.decalage += secondes

    def chercher(self, motif='clic'):
        """Ce que fait la page : elle appelle le serveur, puis le rappelle à l'heure qu'il annonce, tant que c'est bientôt. Rend les parties arrivées et l'état final."""
        avant, r = {h['id'] for h in self.coach.historique}, self.coach.actualiser(motif)
        while r['dans'] and r['dans'] <= 60:
            self.passer(r['dans'])
            r = self.coach.actualiser('rappel')
        return [h['id'] for h in self.coach.historique if h['id'] not in avant], r['etat']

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

    def test_sa_premiere_partie_arrive_en_reessayant(self):
        self.client.parties_du_mois = {chesscom.mois_de(time.time()): []}      # il n'a joué que par correspondance
        self.coach.choisir('joueur')
        attendre(lambda: self.coach.lecture.get('erreur'))
        self.client.ajouter(5, int(time.time()))
        self.passer(3600)
        self.coach.premiere_lecture()
        attendre(lambda: self.coach.lecture is None)
        self.assertEqual([h['id'] for h in self.coach.historique], ['5'])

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
    """chess.com publie vite une partie, mais redonne ensuite la même réponse pendant une demi-heure : tout dépend du moment où on la demande."""

    def setUp(self):
        super().setUp()
        self.inscrire()
        self.passer(3600)      # la première lecture est loin
        self.client.demandes.clear()

    def finir(self, numero, **autres):
        """Une partie se termine à l'instant."""
        self.client.ajouter(numero, int(time.time()), **autres)

    def jouer(self, numero, **autres):
        """Cinq minutes de jeu, puis retour sur la page deux secondes après la fin."""
        self.passer(300)
        self.finir(numero, **autres)
        self.passer(2)
        return self.chercher('retour')

    def test_une_partie_a_peine_finie_s_affiche_en_dix_secondes(self):
        self.finir(5, gagnant='black')
        debut = time.time()
        self.assertEqual(self.chercher('retour'), (['5'], 'a_jour'))
        self.assertLess(time.time() - debut, 10)
        self.assertEqual([p['id'] for p in self.coach.etat()['liste']], ['5', '4', '3', '2', '1'])
        self.assertEqual(self.coach.etat()['liste'][0]['r'], 'D')

    def test_ouvrir_la_page_pour_rien_garde_les_listes_en_reserve(self):
        self.assertEqual(self.chercher('retour'), ([], 'a_jour'))
        self.assertEqual(self.client.demandes, ['joueur elo'])
        self.assertEqual(self.jouer(5), (['5'], 'a_jour'))
        self.assertEqual(self.jouer(6), (['pgn6'], 'a_jour'))      # la première liste est en copie : l'autre prend le relais

    def test_quand_tout_est_en_copie_l_heure_est_annoncee_et_rien_n_est_redemande(self):
        self.jouer(5), self.jouer(6)
        self.assertEqual(self.jouer(7), ([], 'copies'))
        self.client.demandes.clear()
        attente = self.coach.actualiser('clic')['dans']
        self.assertTrue(60 < attente < 1800, attente)
        for _ in range(20):
            self.passer(3)
            self.assertEqual(self.coach.actualiser('clic')['etat'], 'copies')
        self.assertEqual(self.client.demandes, [])
        self.passer(attente - 60)
        self.assertEqual(self.chercher('rappel'), (['7'], 'a_jour'))

    def test_l_attente_est_expliquee(self):
        self.chercher('retour')      # une ouverture pour rien : elle n'use que l'heure de la dernière partie classée
        self.jouer(5), self.passer(300), self.jouer(6)
        lue = time.time()
        self.assertEqual(self.jouer(7), ([], 'copies'))
        r = self.coach.actualiser('clic')
        self.assertAlmostEqual(r['jusqua'], lue, delta=2)      # toutes les parties finies avant cette heure sont là
        self.assertIsNone(r['finie'])
        self.passer(400)      # chess.com redonne de nouveau l'heure de la dernière partie, mais pas encore les listes
        self.assertEqual(self.jouer(8), ([], 'copies'))
        r = self.coach.actualiser('clic')
        self.assertEqual(r['finie'], next(g['end_time'] for m in self.client.parties_du_mois.values() for g in m if g['url'].endswith('/8')))
        self.assertAlmostEqual(r['jusqua'], lue, delta=2)

    def test_la_liste_de_l_adversaire_la_montre_tout_de_suite(self):
        self.jouer(5), self.jouer(6), self.jouer(7, noirs='Autre')
        self.passer(5)
        self.assertEqual(self.coach.contre(' https://www.chess.com/member/Autre '), 1)
        self.assertEqual(self.coach.historique[-1]['id'], '7')
        self.assertEqual(self.coach.actualiser('rappel'), {'etat': 'a_jour', 'dans': None})      # rien d'autre à attendre
        self.assertEqual(self.coach.contre('adversaire'), 0)
        for pseudo, refus in (('', 'valide'), (None, 'valide'), ('pas valide !', 'valide'), ('joueur', 'ton pseudo'), ('https://www.chess.com/member/Joueur?ref=1', 'ton pseudo')):
            with self.subTest(pseudo=pseudo), self.assertRaisesRegex(Refus, refus):
                self.coach.contre(pseudo)

    def test_les_parties_sautees_entre_temps_arrivent_ensuite(self):
        self.jouer(5), self.jouer(6), self.jouer(7), self.jouer(8), self.jouer(9, noirs='Autre')
        self.passer(5)
        self.coach.contre('autre')
        self.passer(1800)
        self.assertEqual(self.chercher('retour'), (['7', '8'], 'a_jour'))      # la dernière est connue, mais pas celles d'avant

    def test_cliquer_sans_arret_n_use_pas_la_reserve(self):
        self.finir(5)
        self.coach.actualiser('retour')
        for _ in range(50):
            self.coach.actualiser('clic')
            self.passer(1)
        self.assertEqual(self.client.demandes, ['joueur %d-%02d' % chesscom.mois_de(time.time())])
        self.assertEqual(self.coach.historique[-1]['id'], '5')

    def test_rouvrir_la_page_aussitot_ne_relance_rien(self):
        self.jouer(5)
        self.client.demandes.clear()
        self.passer(20)
        self.assertEqual(self.coach.actualiser('retour'), {'etat': 'a_jour', 'dans': None})      # aucune partie ne se joue en vingt secondes
        self.assertEqual(self.jouer(6), (['pgn6'], 'a_jour'))
        self.assertEqual(self.client.demandes, ['joueur %d-%02d pgn' % chesscom.mois_de(time.time())])

    def test_une_partie_amicale_se_voit_en_cliquant(self):
        self.assertEqual(self.jouer(5, classee=False), ([], 'a_jour'))      # l'Elo n'a pas bougé
        self.assertEqual(self.chercher('clic'), (['5'], 'a_jour'))

    def test_un_clic_pendant_l_attente_fait_lire_les_listes(self):
        self.chercher('clic')
        self.passer(50)
        self.finir(5, classee=False)
        self.passer(2)
        self.assertEqual(self.coach.actualiser('retour')['etat'], 'attente')
        self.assertEqual(self.chercher('clic'), (['pgn5'], 'a_jour'))      # l'Elo n'aurait rien dit de cette partie amicale

    def test_l_affichage_promis_a_lieu_meme_apres_une_absence(self):
        self.chercher('retour')      # une ouverture pour rien
        self.jouer(5), self.passer(300), self.jouer(6), self.passer(300)
        self.assertEqual(self.jouer(7, classee=False), ([], 'copies'))
        self.passer(400)      # l'heure de la dernière partie classée se redemande, et elle n'a pas changé
        self.assertEqual(self.chercher('retour'), ([], 'copies'))
        self.passer(self.coach.actualiser('rappel')['dans'])
        self.assertEqual(self.chercher('rappel'), (['7'], 'a_jour'))

    def test_une_coupure_n_use_rien(self):
        self.finir(5)
        self.client.pannes = 2
        self.passer(self.coach.actualiser('retour')['dans'])
        for _ in range(2):
            with self.assertRaises(chesscom.Injoignable):
                self.coach.actualiser('rappel')
        self.assertEqual(self.chercher('rappel'), (['5'], 'a_jour'))

    def test_apres_un_redemarrage_une_copie_se_reconnait(self):
        self.jouer(5)
        self.coach = Coach(self.dossier, self.client)
        self.assertEqual(self.jouer(6), (['pgn6'], 'a_jour'))

    def test_un_redemarrage_n_oublie_pas_les_parties_sautees(self):
        self.jouer(5), self.jouer(6), self.jouer(7), self.jouer(8, noirs='Autre')
        self.passer(5)
        self.coach.contre('autre')
        self.coach = Coach(self.dossier, self.client)
        self.passer(3600)
        self.assertEqual(self.chercher('retour'), (['7'], 'a_jour'))      # la dernière est connue, mais pas celle d'avant

    def test_un_redemarrage_pendant_que_la_page_attend(self):
        self.finir(5)
        self.coach = Coach(self.dossier, self.client)
        self.assertEqual(self.chercher('rappel'), (['5'], 'a_jour'))

    def test_une_partie_trouvee_chez_l_adversaire_s_analyse_meme_apres_un_redemarrage(self):
        self.jouer(5), self.jouer(6), self.jouer(7, noirs='Autre')
        self.passer(5)
        self.coach.contre('autre')
        self.coach = Coach(self.dossier, self.client)
        h = self.coach.historique[-1]
        self.assertEqual(self.coach._retrouver(h)['end_time'], h['fin'])      # elle n'est dans aucune de mes deux listes, en copie

    def test_une_horloge_remise_a_l_heure_ne_bloque_rien(self):
        for numero, (avance, redemarre) in enumerate(itertools.product((1800, 7200, 40 * JOUR), (False, True)), 5):
            with self.subTest(avance=avance, redemarre=redemarre):
                self.passer(avance)      # l'ordinateur se croit plus tard qu'il n'est
                self.chercher('clic')
                self.passer(-avance)
                self.client.gardees.clear()
                if redemarre:
                    self.coach = Coach(self.dossier, self.client)
                self.assertEqual(self.jouer(numero), ([str(numero)], 'a_jour'))

    def test_une_partie_vue_dans_les_deux_listes_n_entre_qu_une_fois(self):
        self.jouer(5), self.jouer(6)
        self.coach.parties['pgn6'] = f = analyse_courte(self.client.parties_du_mois, '6')
        partie = next(g for mois in self.client.parties_du_mois.values() for g in mois if g['url'].endswith('/6'))
        partie.update(rated=False, accuracies={'white': 88.8, 'black': 44.4})
        self.assertTrue(self.coach.historique[-1]['classee'])      # l'une des listes ne le dit pas : on le suppose
        self.passer(1800)
        self.assertEqual(self.jouer(7), (['7'], 'a_jour'))
        self.assertEqual([h['id'] for h in self.coach.historique[-3:]], ['5', 'pgn6', '7'])
        self.assertEqual([h['compte'] for h in self.coach.historique[-3:]], [True, False, True])
        self.assertEqual((f['off'], f['moi']['prec'], f['lui']['prec']), (True, 88.8, 44.4))

    def test_la_fin_de_chaque_partie(self):
        self.jouer(5)
        self.jouer(6, gagnant='black')
        self.assertEqual([(h['resultat'], h['par']) for h in self.coach.historique[-2:]], [('V', 'checkmated'), ('D', 'checkmated')])
        for h in self.coach.historique:      # lues par un ancien coach, qui ne la gardait pas
            del h['par']
        self.passer(1800)
        self.assertEqual(self.jouer(7), (['7'], 'a_jour'))
        self.assertEqual([h.get('par') for h in self.coach.historique[-3:]], ['checkmated'] * 3)
        self.assertEqual([h.get('par') for h in lire(os.path.join(self.dossier, 'joueurs', 'joueur', 'historique.json'))[-3:]], ['checkmated'] * 3)

    def test_une_partie_se_retrouve_pour_etre_analysee(self):
        self.jouer(5), self.jouer(6)
        h = self.coach.historique[-1]
        self.client.demandes.clear()
        self.assertEqual(self.coach._retrouver(h)['end_time'], h['fin'])
        self.assertEqual(self.client.demandes, [])      # déjà en mémoire
        self.coach = Coach(self.dossier, self.client)
        self.assertEqual(self.coach._retrouver(h)['end_time'], h['fin'])      # la première liste, en copie, ne la montre pas encore : elle est dans l'autre

    def test_le_mois_change_a_l_heure_de_californie(self):
        minuit = chesscom.debut_du_mois(*chesscom.mois_suivant(chesscom.mois_de(time.time())))
        self.passer(minuit - 900 - time.time())
        self.assertEqual(self.jouer(5), (['5'], 'a_jour'))
        self.passer(120)
        self.finir(6)
        self.assertLess(time.time(), minuit)
        nouveau = 'joueur %d-%02d' % chesscom.mois_de(minuit)
        self.assertNotIn(nouveau, self.client.demandes)
        self.passer(400)
        self.assertEqual(self.jouer(7), (['pgn6', '7'], 'a_jour'))      # la dernière du vieux mois, et la première du nouveau
        self.client.demandes.clear()
        self.passer(3600)
        self.assertEqual(self.jouer(8), (['8'], 'a_jour'))
        self.assertEqual(self.client.demandes, ['joueur elo', nouveau])      # le vieux mois est clos

    def aller_au_bord_du_mois(self, avant):
        """Avance jusqu'à quelques secondes avant le changement de mois. Rend l'heure de ce changement."""
        minuit = chesscom.debut_du_mois(*chesscom.mois_suivant(chesscom.mois_de(time.time())))
        self.passer(minuit - avant - time.time())
        return minuit

    def test_une_partie_amicale_de_fin_de_mois_n_est_pas_perdue(self):
        self.aller_au_bord_du_mois(avant=7200)
        self.finir(5, classee=False)
        self.passer(3)
        self.assertEqual(self.chercher('retour'), ([], 'a_jour'))      # l'Elo n'a pas bougé
        self.passer(4 * 3600)
        self.assertEqual(self.chercher('retour'), ([], 'a_jour'))      # nous voilà au mois suivant
        self.passer(120)
        self.assertEqual(self.chercher('clic'), (['5'], 'a_jour'))

    def test_un_clic_montre_aussi_la_partie_finie_pendant_une_attente(self):
        minuit = self.aller_au_bord_du_mois(avant=1200)
        self.jouer(5), self.jouer(6)      # les deux listes du vieux mois sont en copie
        self.passer(minuit + 60 - time.time())
        self.assertEqual(self.jouer(7), (['7'], 'copies'))      # il faut encore une fois lire le vieux mois
        self.passer(300)
        self.finir(8)
        self.passer(5)
        self.assertEqual(self.chercher('clic'), (['pgn8'], 'copies'))

    def test_une_recherche_reprise_au_mois_suivant_ne_saute_rien(self):
        self.aller_au_bord_du_mois(avant=4 * 3600)
        self.jouer(5)
        self.coach = Coach(self.dossier, self.client)
        self.passer(1900)
        self.coach.actualiser('clic')      # une recherche commence, puis l'ordinateur s'endort
        self.passer(60)
        self.coach._retrouver(self.coach.historique[-1])      # une analyse a eu le temps de lire la liste du mois
        self.passer(60)
        self.finir(6)
        self.passer(6 * 3600)
        self.chercher('rappel')      # au réveil, le mois a changé
        self.passer(3600)
        self.chercher('clic')
        self.assertEqual(self.coach.historique[-1]['id'], '6')

    def test_une_coupure_entre_deux_mois_ne_perd_rien(self):
        minuit = self.aller_au_bord_du_mois(avant=JOUR)
        self.finir(5)
        self.passer(minuit + JOUR - time.time())
        self.finir(6)
        self.passer(3600)
        ancien, vraie = 'joueur %d-%02d' % chesscom.mois_de(minuit - 1), self.client._servir

        def coupee(adresse, preparer):
            if adresse.startswith(ancien):
                raise chesscom.Injoignable()
            return vraie(adresse, preparer)
        self.passer(self.coach.actualiser('retour')['dans'])
        with mock.patch.object(self.client, '_servir', coupee), self.assertRaises(chesscom.Injoignable):
            self.coach.actualiser('rappel')
        self.assertEqual(self.coach.historique[-1]['id'], '6')      # le nouveau mois est lu, pas l'ancien
        self.coach = Coach(self.dossier, self.client)      # le coach s'arrête là
        self.passer(3600)
        self.assertEqual(self.chercher('retour'), (['5'], 'a_jour'))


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

    def analyser(self, partie, pseudo, livre, progres):
        self.commencees.append(partie['url'].split('/')[-1])
        while not self.feu_vert.wait(.005):
            progres(1, 2)
            yield moteur.PAUSE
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

    def test_un_bon_coup_retrouve_est_garde_avec_les_donnees_du_joueur(self):
        self.feu_vert.set()
        self.coach.demander(['4'])
        attendre(lambda: not self.coach.occupe)
        for k in (3, 5, 3):
            self.assertEqual(demandes.repondre(self.coach, '/api/trouve', json.dumps({'id': '4', 'k': k})), (200, {}))
        for id, k in (('3', 3), ('4', 9999), ('4', -1), ('4', '3'), ('4', True), (None, 3)):      # pas analysée, ou aucun coup à cet endroit
            with self.subTest(id=id, k=k):
                self.assertEqual(demandes.repondre(self.coach, '/api/trouve', json.dumps({'id': id, 'k': k}))[0], 400)
        self.assertEqual(Coach(self.dossier, self.client).etat()['trouves'], ['4-3', '4-5'])      # comme après avoir fermé puis rouvert
        self.coach.choisir('autre')
        attendre(lambda: (self.coach.lecture or {}).get('erreur'))
        self.assertEqual(self.coach.trouves, [])      # chaque joueur a les siens

    def test_une_partie_notee_avec_d_anciennes_regles_se_refait(self):
        self.feu_vert.set()
        self.coach.demander(['4', '3'])
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(self.coach.dernieres(), ['2', '1'])
        self.coach.parties['4']['regles'] -= 1
        del self.coach.parties['3']['regles']      # les toutes premières versions ne notaient pas le numéro de leurs règles
        e = self.coach.etat()
        self.assertEqual([p['id'] for p in e['liste'] if p.get('vieille')], ['4', '3'])
        self.assertEqual((e['disc']['blitz']['a_analyser'], e['disc']['blitz']['a_refaire'], e['disc']['blitz']['n']), (4, 2, 2))      # elles comptent encore en attendant
        self.coach.demander(['4', '3'])
        attendre(lambda: not self.coach.occupe)
        e = self.coach.etat()
        self.assertEqual(self.commencees, ['4', '3'] * 2)
        self.assertEqual((e['disc']['blitz']['a_analyser'], e['disc']['blitz']['a_refaire'], e['disc']['blitz']['n']), (2, 0, 2))
        self.assertFalse(any(p.get('vieille') for p in e['liste']))

    def test_refaire_une_partie_garde_le_commentaire_ecrit_a_la_main(self):
        self.feu_vert.set()
        self.coach.demander(['4', '3'])
        attendre(lambda: not self.coach.occupe)
        ecrit = {'dec': 7, 'resume': 'Mon résumé.', 'lecon': 'Ma leçon.', 'lu': True}
        self.coach.parties['4'].update(ecrit, regles=analyse.REGLES - 1)
        self.coach.parties['3'].update(regles=analyse.REGLES - 1)
        automatique = {c: self.coach.parties['3'][c] for c in ecrit}
        self.coach.demander(['4', '3'])
        attendre(lambda: not self.coach.occupe)
        for i, attendu in (('4', ecrit), ('3', automatique)):
            refaite = lire(os.path.join(self.coach._du_joueur('parties'), i + '.json'))
            self.assertEqual({c: refaite[c] for c in ecrit}, attendu)
            self.assertEqual(refaite['regles'], analyse.REGLES)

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

    def test_une_partie_illisible_se_dit_quand_elle_est_seule(self):
        self.feu_vert.set()
        self.coach.demander(['2'])
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(self.coach.avancement()['erreur'], 'partie illisible')

    def test_une_partie_illisible_est_sautee_au_milieu_des_autres(self):
        self.feu_vert.set()
        self.coach.demander(['2', '1'])
        attendre(lambda: not self.coach.occupe)
        fin = self.coach.avancement()
        self.assertNotIn('erreur', fin)
        self.assertEqual((fin['faites'], fin['sautees'], list(self.coach.parties)), (1, 1, ['1']))
        self.assertEqual(self.coach.a_faire(), ['4', '3'])      # elle n'est plus proposée

    def test_choisir_combien_de_parties(self):
        def demander(**q):
            return demandes.repondre(self.coach, '/api/analyser', json.dumps(q))
        self.feu_vert.set()
        self.coach.demander(['4'])
        attendre(lambda: not self.coach.occupe)
        for nombre in (0, -5, 'dix', 2.5, True, None):
            with self.subTest(nombre=nombre):
                self.assertEqual(demander(nombre=nombre)[0], 400)
        self.feu_vert.clear()
        self.assertEqual(demander(nombre=1)[1]['file'], ['3'])      # les plus récentes qui ne sont pas encore analysées
        self.coach.arreter()
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(demander(nombre=1000, cadence='blitz')[1]['file'], ['3', '2', '1'])
        d = self.coach.etat()['disc']['blitz']
        self.assertEqual((d['analysees'], d['analysables']), (1, 4))

    def test_fermer_au_milieu_puis_reprendre(self):
        self.coach.demander(['4', '3', '1'])
        attendre(lambda: self.commencees)
        rouvert = Coach(self.dossier, self.client)
        self.addCleanup(rouvert.arreter)
        self.assertEqual(rouvert.etat()['reste'], 3)
        self.assertEqual(demandes.repondre(rouvert, '/api/analyser', '{"reprendre": true}')[1]['file'], ['4', '3', '1'])
        self.assertEqual(rouvert.etat()['reste'], 0)      # elles sont en route
        self.feu_vert.set()
        attendre(lambda: not self.coach.occupe and not rouvert.occupe)
        self.assertEqual(Coach(self.dossier, self.client).etat()['reste'], 0)

    def test_arreter_n_invite_pas_a_reprendre(self):
        self.coach.demander(['4', '3', '1'])
        attendre(lambda: self.commencees)
        self.coach.arreter()
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(Coach(self.dossier, self.client).etat()['reste'], 0)

    def test_une_coupure_fait_patienter_les_longues_analyses(self):
        self.feu_vert.set()
        self.coach.guet.recents.clear()
        self.client.gardees.clear()
        self.client.pannes = 1000
        self.coach.demander(['4', '3'])
        attendre(lambda: self.coach.avancement().get('coupure'))
        self.assertTrue(self.coach.occupe)
        self.client.pannes = 0
        self.coach.reveil.set()      # la fin de l'attente
        attendre(lambda: not self.coach.occupe)
        fin = self.coach.avancement()
        self.assertEqual((fin['faites'], sorted(self.coach.parties)), (2, ['3', '4']))
        self.assertNotIn('coupure', fin)

    def test_arreter_pendant_une_coupure(self):
        self.coach.guet.recents.clear()
        self.client.gardees.clear()
        self.client.pannes = 1000
        self.coach.demander(['4', '3'])
        attendre(lambda: self.coach.avancement().get('coupure'))
        self.coach.arreter()
        attendre(lambda: not self.coach.occupe)
        self.assertEqual(self.coach.parties, {})

    def test_un_stockfish_en_panne_n_ecarte_aucune_partie(self):
        def panne(*tout):
            raise RuntimeError('Stockfish ne démarre pas')
            yield
        with mock.patch.object(analyse, 'analyser', panne):
            self.coach.demander(['4', '3', '2', '1'])
            attendre(lambda: not self.coach.occupe)
        self.assertEqual(self.coach.avancement()['erreur'], 'Stockfish ne démarre pas')
        self.assertEqual((self.coach.a_faire(), self.coach.etat()['reste']), (['4', '3', '2', '1'], 4))

    def test_le_bilan_porte_sur_toutes_les_parties_ou_les_dernieres(self):
        self.feu_vert.set()
        self.coach.demander(['4', '3', '1'])
        attendre(lambda: not self.coach.occupe)
        with mock.patch.dict('src.stats.FENETRE', blitz=2):
            self.coach.oublier_bilans()
            d = self.coach.etat()['disc']['blitz']
            self.assertEqual((d['n'], d['score']['n'], d['toutes']), (3, 4, True))
            demandes.repondre(self.coach, '/api/portee', '{"toutes": false}')
            d = self.coach.etat()['disc']['blitz']
            self.assertEqual((d['n'], d['score']['n'], d['toutes']), (2, 2, False))
            self.assertFalse(Coach(self.dossier, self.client).etat()['disc']['blitz']['toutes'])      # gardé

    def test_pas_de_changement_de_joueur_pendant_une_analyse(self):
        self.coach.demander(['4'])
        with self.assertRaises(Refus):
            self.coach.choisir('autre')

    def test_une_partie_de_l_autre_liste_garde_son_identifiant(self):
        self.client.ajouter(6, self.maintenant - 30)
        self.assertEqual(self.chercher(), (['pgn6'], 'a_jour'))
        self.feu_vert.set()
        self.coach.demander(['pgn6'])
        attendre(lambda: not self.coach.occupe)
        self.assertEqual((self.coach.parties['pgn6']['id'], self.coach.parties['pgn6']['compte']), ('pgn6', True))

    def test_demandes_impossibles(self):
        with self.assertRaises(Refus):
            self.coach.demander(['999'])

    def test_partie_trop_courte(self):
        self.client.ajouter(6, self.maintenant - 30, coups='1. e4 e5 2. Nf3')
        self.chercher()
        self.assertEqual(self.coach.demander(['pgn6'])['file'], [])
        self.assertTrue(self.coach.etat()['liste'][0]['court'])


class UnSeulFil(AvecUnCoach):
    """Dans un navigateur, tout se passe l'un après l'autre : entre deux étapes d'un long travail, le coach doit pouvoir répondre à la page."""

    def setUp(self):
        super().setUp()
        self.travaux = []
        self.coach.lancer = self.travaux.append

    def etapes(self):
        """Déroule le dernier travail lancé, une étape à la fois. Aucun verrou ne doit rester fermé entre deux."""
        for demandes, _ in self.travaux.pop():
            self.assertEqual(len(demandes), 0)
            self.assertFalse(self.coach.reseau.locked())
            yield self.coach.etat()

    def test_la_premiere_lecture(self):
        self.coach.choisir('joueur')
        mois, faits = len(self.client.archives('joueur')), []
        for etat in self.etapes():
            faits.append(etat['lecture']['fait'])
            self.assertNotIn('liste', etat)
            for demande in (self.coach.actualiser, lambda: self.coach.contre('adversaire'), lambda: self.coach.choisir('autre')):
                with self.assertRaises(Refus):      # il manque encore des parties : trop tôt pour en chercher de nouvelles
                    demande()
        self.assertEqual(faits, list(range(1, mois + 1)))
        self.assertEqual((self.coach.lecture, len(self.coach.etat()['liste'])), (None, 4))
        self.assertEqual(self.coach.actualiser('retour')['etat'], 'a_jour')

    def test_les_analyses(self):
        def analyser(partie, pseudo, livre, progres):
            progres(1, 2)
            self.assertEqual((yield moteur.PAUSE), None)
            d = dict(opera(), url=partie['url'], fin=partie['end_time'], genre=partie['time_class'], controle=partie['time_control'])
            analyse.etiqueter(d, livre)
            return d

        self.coach.choisir('joueur')
        list(self.etapes())
        with mock.patch.object(analyse, 'analyser', analyser):
            self.coach.demander(['4', '3', '2'])
            files = []
            for etat in self.etapes():
                files.append(self.coach.avancement()['file'])
                if len(files) == 2:
                    self.coach.arreter()
        self.assertEqual(files, [['4', '3', '2'], ['3', '2']])
        self.assertEqual((sorted(self.coach.parties), self.coach.occupe), (['3', '4'], False))


if __name__ == '__main__':
    unittest.main()
