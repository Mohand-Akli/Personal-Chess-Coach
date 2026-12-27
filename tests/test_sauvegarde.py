"""Le fichier de sauvegarde : tout y est, et le relire n'efface jamais rien."""
import base64
import copy
import gzip
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from src import analyse, demandes, sauvegarde
from src.suivi import Coach, Refus, lire

from .outils import LIVRE, FauxChessCom, fiche, ligne


class DeuxAppareils(unittest.TestCase):
    """Un ordinateur avec trois parties, dont deux analysées, et un téléphone tout neuf."""

    def setUp(self):
        livre = mock.patch('src.suivi.Livre', return_value=LIVRE)
        livre.start()
        self.addCleanup(livre.stop)
        self.ordinateur, self.telephone = self.appareil(), self.appareil()
        self.remplir(self.ordinateur, 3, parties=(0, 1))

    def appareil(self):
        dossier = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, dossier, ignore_errors=True)
        return Coach(dossier, FauxChessCom())

    def remplir(self, coach, nombre, parties, pseudo='Joueur'):
        dossier = os.path.join(coach.donnees, 'joueurs', pseudo.lower())
        os.makedirs(os.path.join(dossier, 'parties'))
        contenus = {'historique.json': [{c: v for c, v in ligne(n, 600 + n).items() if c not in ('exclu', 'compte')} for n in range(nombre)], 'guet.json': {'complet': 1000 + nombre},
                    'trouves.json': ['0-3'], 'finies.json': ['0'], 'revisions.json': {'cartes': {'0-5': [0, 101]}, 'doses': {'blitz': {'jour': 100, 'cles': ['0-3'], 'notes': {'0-3': True}}}},
                    'conseils.json': {'date': 5, 'disc': {}}}
        contenus.update({'parties/%d.json' % n: dict(fiche(moi='black'), id=str(n), disc='blitz') for n in parties})
        for nom, contenu in contenus.items():
            self.ecrire(os.path.join(dossier, nom), contenu)
        self.ecrire(os.path.join(coach.donnees, 'reglages.json'), {'pseudo': pseudo, 'exclus': ['Intrus'], 'duree': 12, 'auto': False})
        coach.reglages = lire(os.path.join(coach.donnees, 'reglages.json'))
        coach._charger(pseudo)

    @staticmethod
    def ecrire(chemin, contenu):
        with open(chemin, 'w', encoding='utf-8') as f:
            json.dump(contenu, f)

    def passer(self, de, vers):
        """Le fichier fait sur un appareil, puis relu sur l'autre, par les demandes de la page."""
        for i, p in vers.parties.items():      # l'essai a pu les changer en mémoire : le coach, lui, écrit toujours les siennes
            self.ecrire(vers._du_joueur('parties', i + '.json'), p)
        code, r = demandes.repondre(de, '/api/sauvegarde', '{}')
        self.assertEqual(code, 200)
        return demandes.repondre(vers, '/api/restaurer', json.dumps({'contenu': r['contenu']}))

    def fichiers(self, coach):
        return {os.path.relpath(os.path.join(d, f), coach.donnees): lire(os.path.join(d, f)) for d, _, noms in os.walk(coach.donnees) for f in noms}


class Passer(DeuxAppareils):
    def test_sur_un_telephone_neuf_tout_arrive(self):
        self.assertEqual(self.passer(self.ordinateur, self.telephone), (200, {'parties': 3, 'analyses': 2}))
        attendu, recu = self.fichiers(self.ordinateur), self.fichiers(self.telephone)
        attendu['reglages.json'].pop('duree')      # la vitesse de cet ordinateur ne dit rien du téléphone
        self.assertEqual(recu, attendu)
        e = self.telephone.etat()
        self.assertEqual((e['pseudo'], e['exclus'], len(e['liste']), e['disc']['blitz']['n'], e['auto']), ('Joueur', ['Intrus'], 3, 2, False))
        self.assertIsNone(self.telephone.lecture)      # rien à relire sur chess.com

    def test_la_fin_de_chaque_partie_voyage_aussi(self):
        self.ordinateur.historique[0]['par'], self.ordinateur.historique[1]['par'] = 'timeout', 3      # la deuxième est abîmée, la troisième vient d'un ancien coach
        self.passer(self.ordinateur, self.telephone)
        self.assertEqual([h.get('par') for h in self.telephone.historique], ['timeout', None, None])

    def test_un_nom_clair_et_un_petit_fichier(self):
        r = self.ordinateur.sauvegarder()
        self.assertRegex(r['nom'], r'^Coach échecs, Joueur, \d{4}-\d\d-\d\d\.coach$')
        self.assertLess(len(r['contenu']), 20000)

    def test_deux_fois_ne_change_rien(self):
        self.passer(self.ordinateur, self.telephone)
        avant = self.fichiers(self.telephone)
        self.assertEqual(self.passer(self.ordinateur, self.telephone), (200, {'parties': 0, 'analyses': 0}))
        self.assertEqual(self.fichiers(self.telephone), avant)


class Fusionner(DeuxAppareils):
    def setUp(self):
        super().setUp()
        self.passer(self.ordinateur, self.telephone)

    def test_chacun_garde_ce_que_l_autre_n_a_pas(self):
        t = self.telephone
        t.historique.append(dict(ligne(7, 640), exclu=False, compte=True))
        t.parties['7'] = dict(fiche(moi='black'), id='7')
        t.trouves, t.finies, t.reglages['exclus'] = ['7-3'], ['7'], ['Autre']
        t.guet.complet = 5000
        self.ecrire(t._du_joueur('guet.json'), {'complet': 5000})
        self.assertEqual(self.passer(self.ordinateur, t), (200, {'parties': 0, 'analyses': 0}))
        self.assertEqual([h['id'] for h in t.historique], ['0', '1', '2', '7'])
        self.assertEqual((sorted(t.parties), t.trouves, t.finies, t.reglages['exclus'], t.guet.complet), (['0', '1', '7'], ['7-3', '0-3'], ['7', '0'], ['Autre', 'Intrus'], 5000))
        self.assertEqual(lire(t._du_joueur('parties', '7.json'))['id'], '7')

    def test_la_meilleure_analyse_gagne(self):
        """Celle faite avec les règles les plus récentes. À règles égales, celle de l'appareil."""
        for ici, la, garde in ((analyse.REGLES, 1, 'ici'), (1, analyse.REGLES, 'là'), (2, 2, 'ici')):
            with self.subTest(ici=ici, la=la):
                self.telephone.parties['0'].update(regles=ici, nom='ici')
                self.ordinateur.parties['0'].update(regles=la, nom='là')
                self.passer(self.ordinateur, self.telephone)
                self.assertEqual(self.telephone.parties['0']['nom'], garde)

    def test_un_commentaire_ecrit_a_la_main_survit_toujours(self):
        main = {'lu': True, 'dec': 4, 'resume': 'À la main', 'lecon': 'Retiens ça', 'fen': 'x'}
        for la_bas in (True, False):
            for regles in (1, 9):
                with self.subTest(la_bas=la_bas, regles=regles):
                    ici, la = self.telephone.parties['0'], self.ordinateur.parties['0']
                    for p in (ici, la):
                        p.update(lu=False, dec=2, resume='', lecon='', fen='y', regles=5)
                    (la if la_bas else ici).update(main)
                    la['regles'] = regles
                    self.passer(self.ordinateur, self.telephone)
                    p = self.telephone.parties['0']
                    self.assertEqual({c: p[c] for c in main}, main)
                    self.assertEqual(p['regles'], max(5, regles))

    def test_les_revisions_les_plus_recentes(self):
        self.telephone.revisions = {'cartes': {'0-5': [1, 106], '1-1': [0, 90]}, 'doses': {'blitz': {'jour': 99, 'cles': ['9-9'], 'notes': {}}, 'bullet': {'jour': 1, 'cles': [], 'notes': {}}}}
        self.ordinateur.revisions['cartes']['1-1'] = [2, 105]
        self.passer(self.ordinateur, self.telephone)
        r = self.telephone.revisions
        self.assertEqual(r['cartes'], {'0-5': [1, 106], '1-1': [2, 105]})      # vues le jour 103 plutôt que 100, et le jour 98 plutôt que 89
        self.assertEqual((r['doses']['blitz']['jour'], r['doses']['bullet']['jour']), (100, 1))

    def test_les_conseils_les_plus_recents(self):
        for date, attendu in ((9, 9), (2, 5)):
            self.ecrire(self.telephone._du_joueur('conseils.json'), {'date': 5, 'disc': {}})
            self.telephone._charger('Joueur')
            self.ordinateur.ecrits = {'date': date, 'disc': {}}
            self.passer(self.ordinateur, self.telephone)
            self.assertEqual(self.telephone.ecrits['date'], attendu)

    def test_le_fichier_d_un_autre_joueur(self):
        """Il s'ajoute à côté, et le coach passe à ce joueur."""
        autre = self.appareil()
        self.remplir(autre, 2, parties=(1,), pseudo='Autre')
        self.assertEqual(self.passer(autre, self.telephone), (200, {'parties': 2, 'analyses': 1}))
        self.assertEqual((self.telephone.pseudo, len(self.telephone.historique)), ('Autre', 2))
        self.assertEqual(len(lire(os.path.join(self.telephone.donnees, 'joueurs', 'joueur', 'historique.json'))), 3)


class Refuser(DeuxAppareils):
    def fabriquer(self, **changements):
        contenu = json.loads(gzip.decompress(base64.b64decode(self.ordinateur.sauvegarder()['contenu'])))
        return base64.b64encode(gzip.compress(json.dumps(dict(contenu, **changements)).encode())).decode()

    def test_ce_qui_n_en_est_pas_une(self):
        bonne = self.fabriquer()
        mauvaises = [None, '', 'bonjour', 5, bonne[:200], base64.b64encode(b'{}').decode(), base64.b64encode(gzip.compress(b'{}')).decode(), base64.b64encode(gzip.compress(b'[1]')).decode(),
                     self.fabriquer(pseudo='../..'), self.fabriquer(parties={'../../x': {}}), self.fabriquer(parties=[]), self.fabriquer(historique=[{'id': 1}]), self.fabriquer(historique={}),
                     self.fabriquer(parties={'0': {'m': 3}}), self.fabriquer(trouves={}), self.fabriquer(revisions=[])]
        for n, contenu in enumerate(mauvaises):
            with self.subTest(n=n), self.assertRaises(Refus):
                self.telephone.restaurer(contenu)
        self.assertEqual((self.fichiers(self.telephone), self.telephone.pseudo), ({}, None))      # rien n'est écrit à moitié
        self.telephone.restaurer(bonne)

    def test_celle_d_un_coach_plus_recent(self):
        with self.assertRaisesRegex(Refus, 'plus récente'):
            self.telephone.restaurer(self.fabriquer(coach=sauvegarde.FORME + 1))

    def test_pas_pendant_une_analyse(self):
        contenu = self.ordinateur.sauvegarder()['contenu']
        self.telephone.occupe = True
        with self.assertRaises(Refus):
            self.telephone.restaurer(contenu)

    def test_sans_joueur_rien_a_garder(self):
        with self.assertRaises(Refus):
            self.telephone.sauvegarder()

    def test_une_sauvegarde_ne_change_pas_le_coach(self):
        avant = copy.deepcopy((self.ordinateur.historique, self.ordinateur.parties))
        self.ordinateur.sauvegarder()
        self.assertEqual((self.ordinateur.historique, self.ordinateur.parties), avant)


if __name__ == '__main__':
    unittest.main()
