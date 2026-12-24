"""L'application Android, essayée sans téléphone : la clé de la page, le nombre de moteurs et le suivi des analyses."""
import http.client
import json
import os
import tempfile
import unittest
from unittest import mock

from src import moteur, serveur, telephone

from .outils import LIVRE


class LeServeurDuTelephone(unittest.TestCase):
    """Les autres applications voient le port du coach : sans la clé, elles n'obtiennent rien."""

    @classmethod
    def setUpClass(cls):
        dossier = tempfile.TemporaryDirectory()
        cls.addClassCleanup(dossier.cleanup)
        cls.stockfish = os.path.join(dossier.name, 'stockfish.exe')
        with open(cls.stockfish, 'w') as f:
            f.write('')
        os.chmod(cls.stockfish, 0o755)
        avant = serveur.Reponse.coach, serveur.Reponse.cle
        cls.addClassCleanup(lambda: (setattr(serveur.Reponse, 'coach', avant[0]), setattr(serveur.Reponse, 'cle', avant[1])))
        for remplacement in (mock.patch('src.suivi.Livre', return_value=LIVRE), mock.patch.dict(os.environ)):
            remplacement.start()
            cls.addClassCleanup(remplacement.stop)
        cls.signaler = mock.Mock()
        cls.port, cls.cle = telephone.demarrer(os.path.join(dossier.name, 'donnees'), cls.stockfish, cls.signaler)

    def demander(self, chemin, cookie=None, corps=None):
        lien = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        try:
            lien.request('GET' if corps is None else 'POST', chemin, corps, {'Cookie': cookie} if cookie else {})
            reponse = lien.getresponse()
            return reponse.status, reponse.read()
        finally:
            lien.close()

    def test_sans_la_cle_rien_ne_repond(self):
        for cookie in (None, 'cle=', 'cle=' + self.cle[:-1], 'autre=' + self.cle):
            for chemin, corps in (('/', None), ('/api/ping', None), ('/api/etat', None), ('/api/arreter', b'{}')):
                with self.subTest(cookie=cookie, chemin=chemin):
                    self.assertEqual(self.demander(chemin, cookie, corps)[0], 403)

    def test_avec_la_cle_tout_repond(self):
        self.assertGreaterEqual(len(self.cle), 32)
        for cookie in ('cle=' + self.cle, 'a=1; cle=%s; b=2' % self.cle):
            self.assertEqual(self.demander('/', cookie)[0], 200)
        code, etat = self.demander('/api/etat', 'cle=' + self.cle)
        self.assertEqual((code, json.loads(etat)['stockfish'], json.loads(etat)['pseudo']), (200, True, None))

    def test_le_stockfish_fourni_est_utilise(self):
        self.assertEqual(serveur.Reponse.coach.stockfish, self.stockfish)
        self.assertIs(serveur.Reponse.coach.signaler, self.signaler)


class NombreDeMoteurs(unittest.TestCase):
    def test_selon_les_coeurs_et_la_memoire(self):
        for coeurs, giga, attendu in ((8, 2.7, 1), (8, 3.6, 2), (8, 5.5, 3), (8, 7.5, 5), (8, 16, 5), (4, 16, 3), (2, 16, 2), (16, 64, 6), (1, .5, 1)):
            with self.subTest(coeurs=coeurs, giga=giga):
                self.assertEqual(moteur.combien(coeurs, giga * 1e9), attendu)

    def test_quand_le_systeme_ne_dit_rien(self):      # Windows ne donne pas sa mémoire
        with mock.patch('os.sysconf', side_effect=ValueError, create=True), mock.patch('os.cpu_count', return_value=None):
            self.assertEqual(moteur.combien(), 3)


if __name__ == '__main__':
    unittest.main()
