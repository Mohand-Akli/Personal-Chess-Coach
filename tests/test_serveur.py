"""Le serveur local : ses pages, ses réponses, et ce qu'il refuse."""
import http.client
import io
import json
import os
import re
import shutil
import socket
import tempfile
import threading
import time
import unittest
import urllib.request
from unittest import mock

from src import serveur
from src.suivi import Coach

from .outils import JOUR, FauxChessCom


class Serveur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dossier = tempfile.mkdtemp()
        cls.client = FauxChessCom()
        for numero in range(1, 4):
            cls.client.ajouter(numero, int(time.time()) - numero * JOUR)
        serveur.Reponse.coach = Coach(cls.dossier, cls.client)
        cls.serveur = serveur.Serveur(('127.0.0.1', 0), serveur.Reponse)
        cls.port = cls.serveur.server_address[1]
        threading.Thread(target=cls.serveur.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.serveur.shutdown()
        cls.serveur.server_close()
        shutil.rmtree(cls.dossier, ignore_errors=True)

    def demander(self, chemin, corps=None, **entetes):
        lien = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        try:
            donnees = corps if corps is None or isinstance(corps, bytes) else json.dumps(corps).encode()
            lien.request('GET' if corps is None else 'POST', chemin, donnees, {nom.capitalize(): valeur for nom, valeur in entetes.items()})
            reponse = lien.getresponse()
            texte = reponse.read().decode('utf-8')
            return reponse.status, json.loads(texte) if 'json' in reponse.getheader('Content-Type') else texte
        finally:
            lien.close()

    def test_1_premier_lancement(self):
        code, etat = self.demander('/api/etat')
        self.assertEqual((code, etat['pseudo']), (200, None))
        self.assertEqual(self.demander('/api/joueur', {'pseudo': 'inconnu'})[0], 400)
        self.assertEqual(self.demander('/api/joueur', {'pseudo': 'joueur', 'exclus': []}), (200, {}))
        fin = time.time() + 10
        while 'liste' not in self.demander('/api/etat')[1] and time.time() < fin:
            time.sleep(.02)
        etat = self.demander('/api/etat')[1]
        self.assertEqual(len(etat['liste']), 3)
        self.assertEqual(self.demander('/api/actualiser', {'motif': 'retour'}), (200, {'etat': 'a_jour', 'dans': None}))      # tout vient d'être lu
        code, reponse = self.demander('/api/actualiser', {'motif': 'clic'})
        self.assertEqual((code, reponse['etat']), (200, 'attente'))
        self.assertGreater(reponse['dans'], 0)
        self.assertEqual(self.demander('/api/contre', {'pseudo': 'adversaire'}), (200, {'nouvelles': 0}))
        self.assertEqual(self.demander('/api/contre', {'pseudo': 'joueur'})[0], 400)

    def test_2_la_page(self):
        code, page = self.demander('/')
        self.assertEqual(code, 200)
        fichiers = re.findall(r'(?:src|href)="([\w.]+)"', page)
        self.assertGreater(len(fichiers), 10)
        for fichier in fichiers:
            self.assertEqual(self.demander('/' + fichier)[0], 200, fichier)
        with urllib.request.urlopen('http://127.0.0.1:%d/' % self.port) as reponse:
            self.assertEqual(reponse.headers['Content-Security-Policy'], serveur.POLITIQUE)

    def test_3_rien_d_autre_n_est_servi(self):
        for chemin in ('/../serveur.py', '/../../coach.py', '/coach.py', '/donnees/reglages.json', '/%2e%2e/coach.py', '/api/partie/../../reglages', '/api/partie/999', '/api/inconnu'):
            with self.subTest(chemin=chemin):
                self.assertEqual(self.demander(chemin)[0], 404)

    def test_4_un_autre_site_est_refuse(self):
        self.assertEqual(self.demander('/api/etat', host='exemple.com')[0], 403)
        self.assertEqual(self.demander('/api/actualiser', {}, origin='https://exemple.com')[0], 403)
        self.assertEqual(self.demander('/api/actualiser', {}, origin='http://localhost:%d' % self.port, host='localhost:%d' % self.port)[0], 200)

    def test_5_demandes_illisibles(self):
        self.assertEqual(self.demander('/api/joueur', b'{'), (400, {'erreur': 'Demande illisible.'}))
        self.assertEqual(self.demander('/api/joueur', [1, 2])[0], 404)
        self.assertEqual(self.demander('/api/inconnu', {})[0], 404)

    def brut(self, demande):
        """Envoie ces octets tels quels, et rend tout ce que le serveur répond avant de raccrocher."""
        with socket.create_connection(('127.0.0.1', self.port), timeout=5) as lien:
            lien.sendall(demande)
            return b''.join(iter(lambda: lien.recv(65536), b''))

    def test_6_une_demande_refusee_n_en_cache_pas_une_autre(self):
        cachee = b'POST /api/arreter HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nConnection: close\r\nContent-Length: 2\r\n\r\n{}' % self.port
        with mock.patch.object(serveur.Reponse.coach, 'arreter', return_value={}) as arreter:
            recu = self.brut(b'POST /api/etat HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nOrigin: https://exemple.com\r\nContent-Length: %d\r\n\r\n%s'
                             % (self.port, len(cachee), cachee))
        self.assertRegex(recu, rb'^HTTP/1\.\d 403 ')
        arreter.assert_not_called()

    def test_7_longueurs_impossibles(self):
        for longueur in (b'-1', b'abc', b'100000'):
            with self.subTest(longueur=longueur):
                recu = self.brut(b'POST /api/actualiser HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nContent-Length: %s\r\n\r\n' % (self.port, longueur))
                self.assertRegex(recu, rb'^HTTP/1\.\d 400 ')


class LaPage(unittest.TestCase):
    def test_elle_ne_contacte_que_les_sites_annonces(self):
        self.assertEqual(set(re.findall(r'https:\S+?(?=[; ])', serveur.POLITIQUE)),
                         {'https://fonts.googleapis.com', 'https://fonts.gstatic.com', 'https://images.chesscomfiles.com'})

    def test_chaque_import_existe(self):
        textes = {}
        for nom in os.listdir(serveur.PAGE):
            with open(os.path.join(serveur.PAGE, nom), encoding='utf-8') as f:
                textes[nom] = f.read()
        exports = {nom: set(re.findall(r'export (?:async )?(?:const|let|function) ([\w$]+)', texte)) for nom, texte in textes.items()}
        imports = [(nom, module, voulu.split(' as ')[0].strip()) for nom, texte in textes.items()
                   for noms, module in re.findall(r"import \{([^}]+)\} from '\./([\w.]+)'", texte) for voulu in noms.split(',') if voulu.strip()]
        self.assertGreater(len(imports), 30)
        self.assertEqual([i for i in imports if i[2] not in exports.get(i[1], ())], [])


class LeLancement(unittest.TestCase):
    def test_port_impossible(self):
        with mock.patch('sys.argv', ['coach.py', '--port', '99999']), mock.patch('sys.stderr', io.StringIO()) as sortie:
            with self.assertRaises(SystemExit):
                serveur.main()
        self.assertIn('entre 1024 et 65525', sortie.getvalue())


if __name__ == '__main__':
    unittest.main()
