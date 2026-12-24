"""Les pannes et les données inattendues : le coach doit continuer, ou dire clairement ce qui ne va pas."""
import contextlib
import gzip
import http.client
import io
import json
import os
import socket
import ssl
import threading
import time
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from src import analyse, chesscom, serveur, stats
from src.suivi import Coach

from .outils import JOUR, LIVRE, fiche
from .test_suivi import AvecUnCoach, attendre

FINALE = '[Event "Live Chess"]\n[SetUp "1"]\n[FEN "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"]\n\n1. Kd2 Kd7 2. Kd3 Kd6 3. Kd4 Ke6 1-0'


class DonneesDeChessCom(AvecUnCoach):
    def test_une_position_de_depart_speciale_est_laissee_de_cote(self):
        normale = self.client.ajouter(10, self.maintenant)
        speciale = dict(normale, pgn=FINALE)
        with mock.patch.object(chesscom, 'demander', return_value={'games': [normale, speciale]}):
            self.assertEqual(chesscom.parties('joueur', 2025, 1), [normale])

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
        self.client.demandes.clear()
        self.assertEqual(self.coach.actualiser(), 1)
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


class LaConnexion(unittest.TestCase):
    def refus(self, erreur):
        with mock.patch('urllib.request.urlopen', side_effect=erreur), self.assertRaises(chesscom.Injoignable) as c:
            chesscom.demander('joueur')
        return str(c.exception)

    def test_certificats_absents(self):
        self.assertIn('certificats', self.refus(urllib.error.URLError(ssl.SSLCertVerificationError('échec'))))
        self.assertNotIn('certificats', self.refus(urllib.error.URLError('hors ligne')))

    def test_reponse_coupee(self):
        self.assertIn('connexion', self.refus(http.client.IncompleteRead(b'{')))


class ReponseCompressee(unittest.TestCase):
    def test_elle_se_lit(self):
        for corps, entetes in ((gzip.compress(b'{"a": 1}'), {'Content-Encoding': 'gzip'}), (b'{"a": 1}', {})):
            reponse = mock.MagicMock(headers=entetes)
            reponse.__enter__.return_value = reponse
            reponse.read.return_value = corps
            with self.subTest(entetes=entetes), mock.patch('urllib.request.urlopen', return_value=reponse):
                self.assertEqual(chesscom.demander('joueur'), {'a': 1})

    def test_adresses_directes(self):
        with mock.patch.object(chesscom, 'demander', return_value=None) as demander:
            self.assertEqual(chesscom.directes('Joueur', '180+2'), [])
            self.assertEqual(chesscom.directes('Joueur', '600'), [])
            self.assertEqual(chesscom.directes('Joueur', '1/86400'), [])
        self.assertEqual([a[0][0] for a in demander.call_args_list], ['joueur/games/live/180/2', 'joueur/games/live/600/0'])


class LeServeur(unittest.TestCase):
    def servir(self, classe, gestionnaire):
        s = classe(('127.0.0.1', 0), gestionnaire)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return s.server_address[1]

    def test_une_erreur_imprevue_s_affiche(self):
        coach = mock.Mock()
        coach.etat.side_effect = coach.choisir.side_effect = PermissionError('dossier protégé')
        port = self.servir(serveur.Serveur, type('Essai', (serveur.Reponse,), {'coach': coach}))
        for methode, chemin in (('GET', '/api/etat'), ('POST', '/api/joueur')):
            with self.subTest(methode=methode), mock.patch('sys.stderr', io.StringIO()) as journal:
                lien = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
                self.addCleanup(lien.close)
                lien.request(methode, chemin, b'{}' if methode == 'POST' else None)
                reponse = lien.getresponse()
                self.assertEqual(reponse.status, 500)
                self.assertRegex(json.loads(reponse.read())['erreur'], r'dossier protégé\. Le détail est dans la fenêtre')
                self.assertIn('Traceback', journal.getvalue())

    def test_une_page_qui_se_ferme_ne_laisse_pas_de_trace(self):
        """Chaque système le signale à sa façon, à la lecture de la demande ou à l'envoi de la réponse. Une vraie erreur, elle, reste visible."""
        port = self.servir(serveur.Serveur, type('Essai', (serveur.Reponse,), {'coach': mock.Mock()}))
        for moment in ('handle_one_request', 'end_headers'):
            for erreur in (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, ZeroDivisionError):
                with self.subTest(moment=moment, erreur=erreur), mock.patch('sys.stderr', io.StringIO()) as journal, \
                        mock.patch.object(serveur.Reponse, moment, side_effect=erreur):
                    with socket.create_connection(('127.0.0.1', port), timeout=5) as lien:
                        lien.sendall(b'GET /api/ping HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nConnection: close\r\n\r\n' % port)
                        with contextlib.suppress(ConnectionError):
                            self.assertEqual(lien.recv(100), b'')
                    self.assertEqual('Traceback' in journal.getvalue(), erreur is ZeroDivisionError)

    def test_un_autre_programme_sur_le_port(self):
        for corps in (b'[]', b'null', b'"coach"'):
            class Autre(BaseHTTPRequestHandler):
                def do_GET(self):
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(corps)

                def log_message(self, *details):
                    pass
            with self.subTest(corps=corps):
                self.assertFalse(serveur.deja_lance(self.servir(HTTPServer, Autre)))
        with mock.patch('urllib.request.urlopen', side_effect=http.client.BadStatusLine('SSH-2.0')):
            self.assertFalse(serveur.deja_lance(8765))

    def test_le_coach_est_retrouve_sur_le_port_suivant(self):
        with mock.patch('sys.argv', ['coach.py', '--sans-ouvrir']), mock.patch.object(serveur, 'Coach', return_value=mock.Mock(reglages={})), \
                mock.patch.object(serveur, 'Serveur', side_effect=OSError), mock.patch.object(serveur, 'deja_lance', side_effect=lambda port: port == 8766), \
                contextlib.redirect_stdout(io.StringIO()) as sortie:
            serveur.main()
        self.assertIn('tourne déjà : http://localhost:8766', sortie.getvalue())


if __name__ == '__main__':
    unittest.main()
