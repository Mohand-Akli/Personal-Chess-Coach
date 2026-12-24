"""Des vies de joueur tirées au hasard : parties classées ou amicales, clics, coupures, redémarrages, changement de mois.
À la fin, un clic et l'attente annoncée doivent suffire : aucune partie ne manque, aucune n'est comptée deux fois."""
import calendar
import random
import shutil
import tempfile
import unittest
from unittest import mock

from src import chesscom
from src.suivi import Coach

from .outils import JOUR, LIVRE, FauxChessCom

NOUVEL_AN = calendar.timegm((2027, 1, 1, 8, 0, 0))      # minuit en Californie : chess.com change de mois
EVENEMENTS = ('partie',) * 9 + ('clic', 'clic', 'redemarrage', 'coupure', 'autre_appareil', 'adversaire', 'pause', 'pause')


class Vie:
    def __init__(self, graine, dossier):
        self.hasard, self.dossier, self.client = random.Random(graine), dossier, FauxChessCom()
        self.heure = NOUVEL_AN - self.hasard.choice((30 * JOUR, 2 * JOUR, 12 * 3600, 3 * 3600, 3600))
        self.rappel, self.parties = None, {}      # l'heure annoncée à la page, et les parties jouées : fin -> (numéro, adversaire)
        for numero in (1, 2):
            self.client.ajouter(numero, int(self.heure) - numero * 3 * JOUR)

    def commencer(self):
        self.redemarrage()
        with mock.patch('threading.Thread', lambda target, args, daemon: mock.Mock(start=lambda: target(*args))):      # la première lecture se fait sur place
            self.coach.choisir('joueur')

    def page(self, motif):
        """Ce que fait la page : elle rappelle le coach à l'heure qu'il annonce. Rend l'état final, ou None si la connexion est coupée."""
        try:
            r = self.coach.actualiser(motif)
            while r['etat'] == 'attente':
                self.heure += r['dans']
                r = self.coach.actualiser('rappel')
        except chesscom.Injoignable:
            self.rappel = self.heure + 30
            return None
        self.rappel = r['dans'] and self.heure + r['dans']
        return r['etat']

    def partie(self):
        self.heure += self.hasard.uniform(30, 1800)
        numero, adversaire = len(self.parties) + 3, self.hasard.choice(('Autre', 'Adversaire'))
        self.parties[int(self.heure)] = numero, adversaire
        self.client.ajouter(numero, int(self.heure), noirs=adversaire, classee=self.hasard.random() > .25, genre=self.hasard.choice(('bullet', 'blitz')))
        self.heure += self.hasard.choice((1, 2, 8, 60))
        if self.hasard.random() < .75:
            self.page('retour')

    def clic(self):
        self.page('clic')

    def redemarrage(self):
        self.coach = Coach(self.dossier, self.client)

    def coupure(self):
        self.client.pannes = self.hasard.randint(1, 3)

    def autre_appareil(self):
        """Quelqu'un d'autre lit la même liste : chess.com la garde, et le coach n'en sait rien."""
        self.client.pannes = 0
        self.hasard.choice((self.client.parties, self.client.parties_pgn))('joueur', *chesscom.mois_de(self.heure))

    def adversaire(self):
        self.client.pannes = 0
        for _, adversaire in list(self.parties.values())[-1:]:
            self.coach.contre(adversaire)

    def pause(self):
        self.heure += self.hasard.choice((900, 1900, 7200, 30000, 2 * JOUR))

    def vivre(self):
        for evenement in self.hasard.choices(EVENEMENTS, k=self.hasard.randint(5, 40)):
            getattr(self, evenement)()
            if self.rappel and self.heure >= self.rappel and self.hasard.random() < .7:
                self.page('rappel')
        self.client.pannes = 0
        self.heure += 60
        etat = self.page('clic')
        while etat == 'copies':
            self.heure = self.rappel
            etat = self.page('rappel')


class Hasard(unittest.TestCase):
    def test_aucune_partie_ne_manque(self):
        for graine in range(60):
            with self.subTest(graine=graine):
                dossier = tempfile.mkdtemp()
                self.addCleanup(shutil.rmtree, dossier, ignore_errors=True)
                vie = Vie(graine, dossier)
                with mock.patch('time.time', lambda: vie.heure), mock.patch('src.suivi.Livre', return_value=LIVRE):
                    vie.commencer()
                    vie.vivre()
                self.assertEqual([h['fin'] for h in vie.coach.historique][2:], sorted(vie.parties))


if __name__ == '__main__':
    unittest.main()
