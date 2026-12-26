"""La version pour navigateur, essayée sans navigateur : ce que travail.js donne à Python est remplacé ici par des doublures."""
import asyncio
import json
import shutil
import tempfile
import time
import unittest
from unittest import mock

from src import chesscom, variante, web
from src.echecs import Position

from .outils import JOUR, LIVRE, FauxChessCom


class Octets:
    """Ce qu'est un contenu reçu par JavaScript, vu de Python."""
    def __init__(self, contenu):
        self.contenu = contenu

    def to_bytes(self):
        return self.contenu


def date(secondes, forme='%a, %d %b %Y %H:%M:%S'):
    return time.strftime(forme, time.gmtime(secondes))


class LaFraicheur(unittest.TestCase):
    """Une page n'a le droit de lire que trois dates de chess.com. Elles suffisent."""
    T = 1798148566

    def test_d_apres_les_dates(self):
        def il_y_a(expire, modifie, garde='public, max-age=5'):
            return {'expires': expire if expire is None else date(self.T - expire + 5),
                    'last-modified': modifie if modifie is None else date(self.T - modifie, '%A, %d-%b-%Y %H:%M:%S GMT+0000'), 'cache-control': garde}
        for entetes, attendu in ((il_y_a(0, 0), (0, 1800)), (il_y_a(2, 2), (0, 1800)),      # préparée à l'instant, aux arrondis près
                                 (il_y_a(0, 3000), (0, 1800)),                              # vérifiée à l'instant, inchangée depuis longtemps
                                 (il_y_a(726, 726), (726, 1074)), (il_y_a(1700, 1700), (1700, 300)),
                                 (il_y_a(None, 600), (600, 1200)),                          # un relais répond : il ne dit plus quand chess.com a vérifié
                                 (il_y_a(2400, 600), (600, 1200)),                          # le navigateur a gardé l'ancienne date d'une réponse inchangée
                                 (il_y_a(None, 9000), (2100, 300)), (il_y_a(None, None), (2100, 300)), (il_y_a(None, None, None), (2100, 300)),
                                 (dict(il_y_a(0, 0), expires=date(self.T + 30), **{'cache-control': 'public, max-age=30'}), (0, 1800)),
                                 (il_y_a(-3, -3), (0, 1800))):                              # l'horloge retarde un peu
            with self.subTest(entetes=entetes):
                self.assertEqual(web.fraicheur(entetes, self.T), attendu)


class LesEchanges(unittest.TestCase):
    def demander(self, *reponses, decalage=0):
        self.recues = mock.Mock(side_effect=reponses)
        with mock.patch.object(chesscom, 'recevoir', web.recevoir(self.recues, lambda: decalage)), mock.patch('time.sleep') as self.dormir:
            return chesscom.demander('joueur/games/2026/12')

    def test_une_reponse(self):
        r = self.demander([200, Octets(b'{"games": []}'), date(time.time() - 595), None, 'public, max-age=5'])
        self.assertEqual(r.contenu, {'games': []})
        self.assertAlmostEqual(r.age, 600, delta=2)
        self.assertEqual(self.recues.call_args[0][0], 'https://api.chess.com/pub/player/joueur/games/2026/12')

    def test_une_horloge_fausse_ne_trompe_pas_le_coach(self):
        for decalage in (-400, 400):      # l'horloge de l'ordinateur retarde, ou avance
            with self.subTest(decalage=decalage):
                fraiche = date(time.time() - decalage + 5)
                self.assertEqual(self.demander([200, Octets(b'{}'), fraiche, None, 'public, max-age=5'], decalage=decalage).age, 0)

    def test_un_joueur_inconnu(self):
        self.assertIsNone(self.demander([404, Octets(b'{"code": 0}'), None, None, None]).contenu)

    def test_hors_ligne(self):
        for reponse in ([0], [500, Octets(b''), None, None, None], [200, Octets(b'<html>'), None, None, None]):
            with self.subTest(reponse=reponse[0]), self.assertRaises(chesscom.Injoignable):
                self.demander(reponse)

    def test_trop_de_demandes(self):
        self.assertEqual(self.demander([429, None, None, None, None], [200, Octets(b'[1]'), None, None, None]).contenu, [1])
        self.dormir.assert_called_once_with(2)


class FauxStockfish:
    """Trouve toujours la position égale, et propose le premier coup possible. Il note ce qu'on lui demande, et peut tomber en panne."""
    lances, panne = [], False

    def __init__(self):
        self.demandes, self.ferme = [], False
        self.lances.append(self)

    async def demander(self, ordres):
        self.demandes.append(ordres)
        await asyncio.sleep(0)
        if self.panne:
            raise RuntimeError('Error: ce que dit JavaScript')
        p = Position()
        for uci in next(ordre for ordre in ordres.split('\n') if ordre.startswith('position')).split()[3:]:
            p = p.jouer(p.lire_uci(uci))
        coup = p.uci(p.legaux()[0])
        return 'info depth 1 multipv 1 score cp 20 nodes 9 pv %s\nbestmove %s' % (coup, coup)

    def interrompre(self):
        self.interrompu = True

    def fermer(self):
        self.ferme = True


class LeCoachDansLaPage(unittest.IsolatedAsyncioTestCase):
    """Un joueur s'inscrit, ses parties sont lues, il en fait analyser, il arrête : tout dans un seul fil."""

    async def asyncSetUp(self):
        self.dossier = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dossier, True)
        self.client = FauxChessCom()
        for numero in range(1, 5):
            self.client.ajouter(numero, int(time.time()) - numero * 40 * JOUR)      # une par mois, ou presque
        FauxStockfish.lances, FauxStockfish.panne = [], False
        self.demarrer()

    def demarrer(self):
        with mock.patch('src.suivi.Livre', return_value=LIVRE):
            web.demarrer(self.dossier, None, None, FauxStockfish, 4, client=self.client)

    def demander(self, chemin, corps=None):
        code, _, texte = web.repondre(chemin, None if corps is None else json.dumps(corps)).partition(' ')
        return int(code), json.loads(texte)

    async def attendre(self, fini, tours=20000):
        for _ in range(tours):
            if fini():
                return
            await asyncio.sleep(0)
        self.fail('le coach n’a pas fini')

    async def inscrire(self):
        self.assertEqual(self.demander('/api/joueur', {'pseudo': 'joueur', 'exclus': []}), (200, {}))
        await self.attendre(lambda: 'liste' in self.demander('/api/etat')[1])

    async def test_le_premier_lancement(self):
        code, etat = self.demander('/api/etat')
        self.assertEqual((code, etat['pseudo']), (200, None))
        self.assertEqual(self.demander('/api/joueur', {'pseudo': 'inconnu'})[0], 400)
        self.assertEqual(self.demander('/api/joueur', {'pseudo': 'joueur'}), (200, {}))
        avancees = set()      # la page suit la lecture, mois par mois
        while 'liste' not in (etat := self.demander('/api/etat')[1]):
            avancees.add(etat['lecture']['fait'])
            await asyncio.sleep(0)
        self.assertGreaterEqual(len(avancees), 3)
        self.assertEqual(len(etat['liste']), 4)
        self.demarrer()      # la page se recharge : tout est encore là
        self.assertEqual(len(self.demander('/api/etat')[1]['liste']), 4)

    async def test_les_analyses(self):
        await self.inscrire()
        code, tache = self.demander('/api/analyser', {})
        self.assertEqual((code, len(tache['file'])), (200, 4))
        await self.attendre(lambda: not self.demander('/api/tache')[1]['file'])
        await self.attendre(lambda: all(m.ferme for m in FauxStockfish.lances))
        self.assertEqual([self.demander('/api/partie/%d' % n)[0] for n in range(1, 5)], [200] * 4)
        self.assertEqual(len(FauxStockfish.lances), 3)      # quatre cœurs : trois moteurs, les mêmes d'un bout à l'autre
        self.assertTrue(all(m.demandes for m in FauxStockfish.lances))
        demandes = [demande for m in FauxStockfish.lances for demande in m.demandes]
        self.assertIn('ucinewgame\nsetoption name MultiPV value 2\nposition startpos\ngo nodes 60000', demandes)      # l'évaluation d'une position, sans rien garder d'avant
        self.assertIn('position startpos\ngo depth 8', demandes)      # la fin d'un regard, qui remonte la partie en gardant la mémoire de Stockfish

    async def test_arreter(self):
        await self.inscrire()
        self.demander('/api/analyser', {})
        await self.attendre(lambda: self.demander('/api/tache')[1].get('fait'))
        self.assertEqual(self.demander('/api/arreter', {})[1]['file'], [])
        await self.attendre(lambda: FauxStockfish.lances[0].ferme)
        faites = sum(len(m.demandes) for m in FauxStockfish.lances)
        for _ in range(50):
            await asyncio.sleep(0)
        self.assertEqual(sum(len(m.demandes) for m in FauxStockfish.lances), faites)      # plus personne ne calcule
        self.assertEqual(self.demander('/api/partie/1')[0], 404)
        self.demander('/api/analyser', {'id': '1'})      # et le coach repart
        await self.attendre(lambda: self.demander('/api/partie/1')[0] == 200)

    async def test_stockfish_tombe_en_panne(self):
        await self.inscrire()
        FauxStockfish.panne = True
        self.demander('/api/analyser', {'id': '1'})
        await self.attendre(lambda: not self.demander('/api/tache')[1]['file'])
        self.assertEqual(self.demander('/api/tache')[1]['erreur'], 'Stockfish ne démarre pas. Vérifie ta connexion, puis réessaie.')

    def essayer(self, *coups):
        return self.demander('/api/variante', {'id': '1', 'k': 0, 'coups': coups, 'evaluer': True})[1]

    async def ouvrir_une_partie(self):
        await self.inscrire()
        self.demander('/api/analyser', {'id': '1'})
        await self.attendre(lambda: self.demander('/api/partie/1')[0] == 200 and all(m.ferme for m in FauxStockfish.lances))
        FauxStockfish.lances.clear()

    async def test_un_coup_essaye_sur_l_echiquier(self):
        await self.ouvrir_une_partie()
        r = self.essayer('e2e4', 'a7a6')
        self.assertEqual(([x['s'] for x in r['m']], 'g1f3' in r['permis'], r['fini']), (['e4', 'a6'], True, False))      # tout de suite
        while not r['fini']:
            await asyncio.sleep(0)
            r = self.essayer('e2e4', 'a7a6')
        self.assertEqual((r['m'][1]['e'], 'c' in r['m'][1], r['mieux']), ('+0,2', True, {'u': 'b1c3', 's': 'Cc3'}))
        await asyncio.sleep(.01)
        self.assertEqual([m.ferme for m in FauxStockfish.lances], [False])      # un seul Stockfish, prêt pour le coup suivant
        self.assertEqual(self.demander('/api/variante', {}), (200, {}))
        await self.attendre(lambda: FauxStockfish.lances[0].ferme)

    async def test_le_stockfish_des_essais_s_arrete_seul(self):
        await self.ouvrir_une_partie()
        with mock.patch.object(variante, 'REPOS', .01):
            self.essayer('e2e4')
            while not (FauxStockfish.lances and FauxStockfish.lances[0].ferme):
                await asyncio.sleep(.005)
        self.assertTrue(self.essayer('e2e4')['fini'])      # ce qu'il a dit reste connu
        self.assertEqual(len(FauxStockfish.lances), 1)

    async def test_un_nouveau_coup_interrompt_la_recherche(self):
        await self.ouvrir_une_partie()
        vraie, arret = FauxStockfish.demander, asyncio.Event()

        async def sans_fin(moteur, ordres):
            reponse = await vraie(moteur, ordres)
            if ordres.endswith('moves e2e4\ngo nodes 10000'):
                await arret.wait()
            return reponse
        with mock.patch.object(FauxStockfish, 'demander', sans_fin), mock.patch.object(FauxStockfish, 'interrompre', lambda moteur: arret.set()):
            self.essayer('e2e4')
            await self.attendre(lambda: FauxStockfish.lances and FauxStockfish.lances[0].demandes)
            self.assertFalse(self.essayer('d2d4')['fini'])
            await self.attendre(lambda: arret.is_set())
            while not self.essayer('d2d4')['fini']:
                await asyncio.sleep(0)
        self.assertEqual([d.split('\n')[2:] for d in FauxStockfish.lances[0].demandes[:2]], [['position startpos moves %s' % c, 'go nodes 10000'] for c in ('e2e4', 'd2d4')])
        self.assertNotIn(('e2e4',), web.coach.variante.avis)
        self.demander('/api/variante', {})

    async def test_une_erreur_imprevue_a_une_reponse(self):
        with mock.patch.object(web.coach, 'etat', side_effect=PermissionError('stockage plein')), mock.patch('traceback.print_exc') as journal:
            code, reponse = self.demander('/api/etat')
        self.assertEqual((code, reponse), (500, {'erreur': 'Le coach a rencontré un problème : stockage plein.'}))
        journal.assert_called_once()

    async def test_une_demande_inconnue(self):
        self.assertEqual([self.demander(*x)[0] for x in (('/api/inconnu',), ('/api/inconnu', {}), ('/style.css',), ('/api/joueur', [1]))], [404] * 4)


class LAnalyse(unittest.IsolatedAsyncioTestCase):
    async def test_un_travail_garde_son_ordre(self):
        """Les positions finissent dans le désordre, les réponses restent dans l'ordre."""
        class Lent(FauxStockfish):
            async def demander(self, ordres):
                coups = ordres.split('\n')[2].split()[3:]
                for _ in range(10 - len(coups)):
                    await asyncio.sleep(0)
                return 'info depth 1 score cp %d pv e2e4' % len(coups)
        vues = []

        def travail():
            vues.append((yield [(['e2e4'] * n, 100, 1) for n in range(8)], lambda demande: vues.append('.')))
        await web.mener(travail(), Lent, 3)
        self.assertEqual(vues[:8], ['.'] * 8)
        self.assertEqual([suites[0]['v'] for suites in vues[8]], list(range(8)))


if __name__ == '__main__':
    unittest.main()
