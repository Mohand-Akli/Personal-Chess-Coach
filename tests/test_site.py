"""Ce que fabrique web/construire.py. L'essai dans de vrais navigateurs se lance à part : web/essayer.py."""
import base64
import hashlib
import json
import re
import unittest
from unittest import mock

from web import construire


def pages(site):
    """Les textes que le navigateur lit, sauf les composants, les fichiers de Python et la liste de sw.js."""
    return {nom: contenu.decode() for nom, contenu in site.items() if re.fullmatch(r'\w+\.(js|html|webmanifest)', nom) and nom != 'sw.js'}


def versions(site):
    return {v for texte in pages(site).values() for v in re.findall(r'''["'](?:\./)?\w+\.(?:js|css|json)(?:\?(\w+))?["']''', texte)}


class LeSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = construire.fabriquer({nom: b'' for nom in construire.COMPOSANTS})

    def test_chaque_fichier_demande_existe(self):
        demandes = [(nom, cite) for nom, texte in pages(self.site).items()
                    for cite in re.findall(r'''["'](?:\./)?([\w./-]+\.(?:m?js|css|json|png|txt|webmanifest))(?:\?\w+)?["']''', texte)]
        self.assertGreater(len(demandes), 40)
        self.assertEqual([d for d in demandes if d[1] not in self.site], [])

    def test_deux_versions_ne_se_melangent_pas(self):
        """Chaque fichier de la page est demandé avec la version du site, et cette version change avec lui. Seul sw.js garde son adresse."""
        (version,) = versions(self.site) - {''}
        for retouche in (('commun.js', 'Le coach tourne', 'Le coach marche'), ('suivi.py', 'class Coach', 'class  Coach')):
            with self.subTest(retouche[0]):
                (nouvelle,) = versions(construire.fabriquer({}, [retouche])) - {''}
                self.assertNotEqual(nouvelle, version)
        self.assertEqual([nom for nom, texte in pages(self.site).items() if re.search(r'''["'](\./)?\w+\.(js|css|json)["']''', texte.replace("'sw.js'", ''))], [])

    def test_l_appareil_garde_tout(self):
        liste = json.loads(re.search(r'const FICHIERS = (\{.*?\});', self.site['sw.js'].decode(), re.S)[1])
        self.assertEqual(liste, {nom: base64.b64encode(hashlib.sha256(contenu).digest()).decode() for nom, contenu in self.site.items() if nom != 'sw.js'})

    def test_python_a_tout_ce_qu_il_lui_faut(self):
        fichiers = json.loads(self.site['coach.json'])
        importes = {nom for texte in fichiers.values() for noms in re.findall(r'(?m)^from \. import (.+)$', texte) for nom in noms.split(', ')}
        importes |= {nom for texte in fichiers.values() for nom in re.findall(r'(?m)^from \.(\w+) import', texte)}
        self.assertGreater(len(importes), 8)
        self.assertEqual({nom for nom in importes if nom + '.py' not in fichiers}, set())
        self.assertIn('ouvertures.txt', fichiers)

    def test_les_licences(self):
        texte = self.site['licences.txt'].decode()
        for attendu in ('GNU GENERAL PUBLIC LICENSE', 'END OF TERMS AND CONDITIONS', 'PYTHON SOFTWARE FOUNDATION LICENSE', 'nmrugg/stockfish.js/archive', 'pyodide/pyodide/tree'):
            self.assertIn(attendu, texte)
        self.assertNotIn('Chaquopy', texte)

    def test_un_composant_inattendu_est_refuse(self):
        with mock.patch('os.path.exists', return_value=True), mock.patch('builtins.open', mock.mock_open(read_data=b'autre chose')), self.assertRaises(SystemExit):
            construire.composants()


if __name__ == '__main__':
    unittest.main()
