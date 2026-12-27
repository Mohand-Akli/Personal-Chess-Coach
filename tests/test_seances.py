"""Ce que la page demande pour s'entraîner : la dose du jour, les parties à finir, l'ouverture à rejouer. Et les textes qui suivent tes parties."""
import json
import os
import unittest
from unittest import mock

from src import conseils, demandes, repertoire, stats
from src.suivi import Refus, lire

from .outils import JOUR, fiche, ligne
from .test_suivi import AvecUnCoach
from .test_variante import suites


class AvecDesFautes(AvecUnCoach):
    """Le coach suit un joueur qui a perdu quatre fois la partie de l'Opéra, avec les Noirs. Deux fautes graves à chaque fois."""

    def setUp(self):
        super().setUp()
        self.inscrire()
        self.coach.lancer = lambda travail, nombre=None: self.addCleanup(travail.close)
        for h in self.coach.historique:
            self.analyser(h)

    def analyser(self, h, **autres):
        p = self.coach.parties[h['id']] = dict(dict(fiche(moi='black'), id=h['id'], fin=h['fin'], disc='blitz', compte=True), **autres)
        for k, genre in (5, 'gain_rate'), (9, 'pose_en_prise'):
            p['m'][k].update(p=30.0, k=genre, q=2)
        self.coach.oublier_bilans()

    def demander(self, chemin, **corps):
        code, r = demandes.repondre(self.coach, '/api/' + chemin, json.dumps(corps))
        self.assertEqual(json.loads(json.dumps(r)), r)
        return code, r

    def rouvrir(self):
        """Le coach se ferme, puis se rouvre : seul ce qui est écrit reste."""
        parties = self.coach.parties
        self.coach._charger(self.coach.pseudo)
        self.coach.parties = parties
        self.coach._trier()


class LaDoseDuJour(AvecDesFautes):
    def test_elle_se_garde_et_se_note(self):
        code, d = self.demander('dose', cadence='blitz')
        self.assertEqual((code, len(d['positions']), d['notes']), (200, 5, {}))
        x, y = d['positions'][:2]
        self.assertEqual(self.demander('reviser', id=x['g'], k=x['k'], juste=True), (200, {'acquise': True}))
        self.assertEqual(self.demander('reviser', id=y['g'], k=y['k'], juste=False), (200, {'acquise': False}))
        self.rouvrir()
        r = self.demander('dose', cadence='blitz')[1]
        self.assertEqual((r['positions'], r['notes'], r['demain']), (d['positions'], {'%s-%d' % (x['g'], x['k']): True, '%s-%d' % (y['g'], y['k']): False}, 1))
        self.assertEqual(self.coach.etat()['trouves'], ['%s-%d' % (x['g'], x['k'])])      # trouvée ici, elle l'est aussi dans « Toutes tes erreurs »

    def test_le_lendemain(self):
        d = self.demander('dose', cadence='blitz')[1]
        rate, *autres = d['positions']
        self.demander('reviser', id=rate['g'], k=rate['k'], juste=False)
        for x in autres:
            self.demander('reviser', id=x['g'], k=x['k'], juste=True)
        self.passer(JOUR)
        r = self.demander('dose', cadence='blitz')[1]
        self.assertEqual((r['positions'][0], r['notes']), (rate, {}))
        self.assertFalse([x for x in autres if x in r['positions']])
        self.assertEqual([x['av'] - x['ap'] >= 20 for x in r['positions']], [True] * 4 + [False])      # il ne restait que trois nouvelles fautes graves : une plus légère complète la dose

    def test_une_faute_punie_se_retient_a_part(self):
        x = self.demander('dose', cadence='blitz')[1]['positions'][0]
        self.demander('trouve', id=x['g'], k=x['k'], punie=True)
        self.assertEqual(self.coach.trouves, ['%s-%d!' % (x['g'], x['k'])])
        self.passer(JOUR)
        self.assertIn(x, self.demander('dose', cadence='blitz')[1]['positions'])      # tu n'as pas encore trouvé ton propre coup

    def test_une_autre_cadence_est_vide(self):
        self.assertEqual(self.demander('dose', cadence='rapide')[1]['positions'], [])

    def test_demandes_impossibles(self):
        for chemin, corps in (('dose', {}), ('dose', {'cadence': 'lent'}), ('dose', {'cadence': []}), ('reviser', {'id': '999', 'k': 1}), ('reviser', {'id': '1', 'k': 99}), ('reviser', {'id': '1'})):
            with self.subTest(corps=corps):
                self.assertEqual(self.demander(chemin, **corps)[0], 400)


class LesPartiesAFinir(AvecDesFautes):
    def test_elles_restent_avec_leur_marque(self):
        h = self.coach.historique[1]
        self.analyser(h, r='D')
        for x in self.coach.parties[h['id']]['m'][20:26]:
            x['v'] = 90.0
        e = self.coach.etat()
        self.assertEqual([(x['g'], x['faite']) for x in e['finir']['blitz']], [(h['id'], False)])
        self.assertEqual(self.demander('finie', id=h['id']), (200, {}))
        self.demander('finie', id=h['id'])
        self.rouvrir()
        self.assertEqual([(x['g'], x['faite']) for x in self.coach.etat()['finir']['blitz']], [(h['id'], True)])
        self.assertEqual(self.coach.finies, [h['id']])
        self.assertEqual(self.demander('finie', id='999')[0], 400)

    def test_le_bilan_en_compte_autant(self):
        """Il annonce combien de parties t'ont échappé : ce sont celles que l'exercice propose."""
        for h, resultat, chances in zip(self.coach.historique, 'DNDV', ([90, 40, 40, 40, 40, 40], [90] * 6, [82] * 6, [90] * 6)):
            self.analyser(h, r=resultat)
            for x, v in zip(self.coach.parties[h['id']]['m'][20:26], chances):
                x['v'] = v
        for elo, seuil, attendu in ((600, 85, 2), (1000, 80, 3)):      # plus tu es fort, moins il te faut d'avance pour gagner
            with self.subTest(elo=elo):
                for p in self.coach.parties.values():
                    p['moi']['elo'] = elo
                self.coach.oublier_bilans()
                e = self.coach.etat()
                self.assertEqual((e['disc']['blitz']['gagnant'], len(e['finir']['blitz']), e['disc']['blitz']['gachees']), (seuil, attendu, attendu))

    def test_l_ordinateur_y_joue(self):
        self.demander('variante', id='1', k=20, coups=[], evaluer=True, riposte=7)
        self.assertTrue(self.coach.variante.affichee[2])


class RejouerSonOuverture(AvecDesFautes):
    def test_il_joue_ce_que_tu_rencontres(self):
        """Les parties de ce joueur commencent toutes par 1.e4 e5 2.Cf3 d6 : avec les Blancs, il les a toutes vues."""
        with mock.patch.object(repertoire, 'reponses', wraps=repertoire.reponses) as reponses:
            code, r = self.demander('ouverture', couleur='w', coups=['e2e4'], riposte=7, evaluer=True)
        self.assertEqual((code, r['riposte'], r['vues']), (200, 'e7e5', [4, 4]))
        self.assertEqual(reponses.call_count, 1)
        self.assertEqual(self.demander('ouverture', couleur='w', coups=['e2e4', 'e7e5', 'g1f3'], riposte=7)[1]['riposte'], 'd7d6')

    def test_avec_les_noirs_il_commence(self):
        for h in self.coach.historique:
            h['couleur'] = 'b'
        r = self.demander('ouverture', couleur='b', coups=[], riposte=7)[1]
        self.assertEqual((r['riposte'], r['vues'], r['m']), ('e2e4', [4, 4], []))

    def test_une_autre_partie_donne_d_autres_reponses(self):
        for h, reponse in zip(self.coach.historique, ('e5', 'c5', 'e6', 'd5')):
            h['debut'] = 'e4 ' + reponse
        ripostes = [self.demander('ouverture', couleur='w', coups=['e2e4'], riposte=graine)[1]['riposte'] for graine in range(1, 40)]
        self.assertEqual(set(ripostes), {'e7e5', 'c7c5', 'e7e6', 'd7d5'})

    def test_les_plus_frequents_reviennent_plus_souvent(self):
        historique = [ligne(2 * n, 600, debut='e4 ' + coup) for n, coup in enumerate(['e5'] * 6 + ['c5'] * 3 + ['d5'])] + [ligne(1, 600, debut='e4 a6'), ligne(100, 600, debut='d4 d5')]
        self.assertEqual(repertoire.reponses(historique, {}, 'w', ['e4'], ['e2e4']), {'e5': 6, 'c5': 3, 'd5': 1})      # pas celles où tu avais les Noirs
        self.assertEqual(repertoire.reponses(historique, {}, 'w', ['e4', 'e5'], ['e2e4', 'e7e5']), {})

    def test_plus_loin_que_l_historique(self):
        """L'historique ne garde que dix demi-coups : au-delà, ce sont les parties analysées."""
        partie = fiche(moi='black')
        joues, sans = [x['u'] for x in partie['m']], ['e4', 'e5', 'Nf3', 'd6', 'd4', 'Bg4', 'dxe5', 'Bxf3', 'Qxf3', 'dxe5', 'Bc4', 'Nf6']
        self.assertEqual(repertoire.reponses([], {'1': partie}, 'b', sans, joues[:12]), {'f3b3': 1})
        self.assertEqual(repertoire.reponses([], {'1': partie}, 'w', sans[:11], joues[:11]), {})

    def test_la_meme_position_dans_un_autre_ordre(self):
        """1.d4 d6 2.Cf3 e5 3.e4 mène à la même position que 1.e4 e5 2.Cf3 d6 3.d4."""
        r = self.demander('ouverture', couleur='w', coups=['d2d4', 'd7d6', 'g1f3', 'e7e5', 'e2e4'], riposte=7)[1]
        self.assertEqual((r['riposte'], r['vues']), ('c8g4', [4, 4]))
        partie = fiche(moi='black')
        sans, coups = 'Nf3 d6 e4 e5 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6'.split(), ['g1f3', 'd7d6', 'e2e4', 'e7e5'] + [x['u'] for x in partie['m'][4:12]]
        self.assertEqual(repertoire.reponses([], {'1': partie}, 'b', sans, coups), {'f3b3': 1})

    def test_le_nom_d_un_coup_depend_de_l_ordre(self):
        """2.Fb5 fait échec si le pion d a bougé, pas si c'est le pion c. Et 3.Cge2 s'écrit Ce2 si l'autre cavalier n'est pas encore en c3."""
        historique = [ligne(2, 600, debut='e4 d6 Bb5+ c6 Bc4 Nf6'), ligne(4, 600, debut='e4 e5 Ne2 d5 Nbc3 d4')]
        self.assertEqual(repertoire.reponses(historique, {}, 'w', ['e4', 'c6', 'Bb5', 'd6', 'Bc4'], ['e2e4', 'c7c6', 'f1b5', 'd7d6', 'b5c4']), {'Nf6': 1})
        self.assertEqual(repertoire.reponses(historique, {}, 'w', ['e4', 'e5', 'Nc3', 'd5', 'Nge2'], ['e2e4', 'e7e5', 'b1c3', 'd7d5', 'g1e2']), {'d4': 1})

    def test_les_memes_coups_ne_menent_pas_toujours_a_la_meme_position(self):
        historique = [ligne(2, 600, debut='e4 e5 Bc4 a6 Bb5 axb5')]
        self.assertEqual(repertoire.reponses(historique, {}, 'w', ['e4', 'e5', 'Bb5', 'a6', 'Bc4'], ['e2e4', 'e7e5', 'f1b5', 'a7a6', 'b5c4']), {})

    def test_les_parties_ne_sont_relues_qu_une_fois_par_position(self):
        """La page redemande jusqu'à la réponse de Stockfish."""
        with mock.patch.object(repertoire, 'reponses', wraps=repertoire.reponses) as reponses:
            for _ in range(3):
                self.demander('ouverture', couleur='w', coups=['a2a3'], riposte=7, evaluer=True)
            self.assertEqual(reponses.call_count, 1)
        self.coach.historique.append(ligne(100, 600, couleur='w', debut='a3 c5'))
        self.assertEqual(self.demander('ouverture', couleur='w', coups=['a2a3'], riposte=7)[1]['riposte'], 'c7c5')

    def test_les_parties_d_un_joueur_ignore_ne_servent_plus(self):
        self.assertEqual(self.demander('ouverture', couleur='w', coups=['e2e4'], riposte=7)[1]['vues'], [4, 4])
        self.coach.choisir(self.coach.pseudo, [self.coach.historique[0]['adversaire']])
        restantes = sum(h['compte'] for h in self.coach.historique)
        self.assertLess(restantes, 4)
        vues = self.demander('ouverture', couleur='w', coups=['e2e4'], riposte=7)[1]['vues']
        self.assertEqual(vues, [restantes, restantes] if restantes else None)
        sans, coups = 'e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6'.split(), [x['u'] for x in fiche(moi='black')['m'][:12]]
        self.assertEqual(repertoire.reponses([], {'1': dict(fiche(moi='black'), compte=False)}, 'b', sans, coups), {})      # ni dans ses parties analysées

    def test_apres_un_coup_jamais_vu_l_ordinateur_prend_la_suite(self):
        r = self.demander('ouverture', couleur='w', coups=['a2a3', 'e7e5', 'h2h3'], riposte=7, evaluer=True)[1]
        self.assertEqual((r['riposte'], r['vues'], self.coach.variante.affichee[2]), (None, None, True))

    def test_a_defaut_il_joue_comme_dans_une_position_voisine(self):
        """Un seul de tes coups change : 2.Fc4 au lieu de 2.Cf3. Il répond 2...d6, comme tes adversaires, et ne dit pas que tu as déjà eu cette position."""
        r = self.demander('ouverture', couleur='w', coups=['e2e4', 'e7e5', 'f1c4'], riposte=7, evaluer=True)[1]
        self.assertEqual((r['riposte'], r['vues']), ('d7d6', None))
        r = self.demander('ouverture', couleur='w', coups=['e2e4', 'c7c5', 'g1f3'], riposte=7, evaluer=True)[1]      # là, c'est lui qui a joué autre chose
        self.assertEqual((r['riposte'], r['vues']), (None, None))

    def test_une_reponse_impossible_n_est_pas_jouee(self):
        for h in self.coach.historique:
            h['debut'] = 'e4 d5 exd5 Qxd5'
        r = self.demander('ouverture', couleur='w', coups=['e2e4', 'd7d5', 'd2d3'], riposte=7, evaluer=True)[1]
        self.assertEqual((r['riposte'], r['vues']), (None, None))

    def test_tes_coups_sont_juges_comme_en_partie(self):
        self.assertEqual(self.demander('ouverture', couleur='w', coups=['e2e5'])[0], 400)
        self.assertEqual(self.demander('ouverture', couleur='x', coups=[])[0], 400)
        self.assertEqual(self.demander('ouverture', couleur='w')[0], 400)
        debut = self.demander('ouverture', couleur='w', coups=[])[1]
        self.assertEqual((len(debut['permis']), debut['riposte']), (20, None))
        self.demander('ouverture', couleur='w', coups=['e2e4'], evaluer=True)
        self.coach.variante.avis.update({('e2e4',): (60000, suites((-20, 'e7e5 g1f3'), (-30, 'c7c5'))), (): (60000, suites((20, 'e2e4 e7e5'), (10, 'd2d4')))})
        x, = self.demander('ouverture', couleur='w', coups=['e2e4'], evaluer=True)[1]['m']
        self.assertEqual((x['c'], x['s']), ('theorique', 'e4'))

    def test_les_debuts_que_chesscom_dit_theoriques(self):
        """Le livre du coach ne les contient pas tous. Tes parties analysées complètent : chess.com y dit où s'arrête la théorie."""
        debut = ('b1c3', 'e7e5', 'b2b3')
        avis = {debut[:n]: (60000, suites((-20 if n % 2 else 20, coup), (0, 'a2a3' if n % 2 == 0 else 'a7a6'))) for n, coup in enumerate(debut + ('d7d5',))}

        def etiquettes():
            self.demander('ouverture', couleur='w', coups=list(debut), evaluer=True)
            self.coach.variante.avis.update(avis)
            return [x['c'] for x in self.demander('ouverture', couleur='w', coups=list(debut), evaluer=True)[1]['m']]
        self.assertEqual(etiquettes()[0], 'theorique')
        self.assertNotEqual(etiquettes()[2], 'theorique')
        partie = self.coach.parties['1']
        m = [dict(x, u=u, c='theorique') for x, u in zip(partie['m'], debut)] + partie['m'][3:]
        self.coach.parties['99'] = dict(partie, id='99', m=m)
        self.coach.variante.quitter()
        self.assertEqual(etiquettes(), ['theorique'] * 3)


class LesReglages(AvecDesFautes):
    def test_l_analyse_automatique(self):
        self.assertTrue(self.coach.etat()['auto'])
        self.assertEqual(self.demander('regler', auto=False), (200, {}))
        self.assertFalse(self.coach.etat()['auto'])
        self.assertIs(lire(os.path.join(self.dossier, 'reglages.json'))['auto'], False)


class LesTextes(AvecDesFautes):
    def ecrire(self, joues):
        """Un texte écrit à la main, puis ce nombre de parties."""
        self.coach.historique = [ligne(n, 600) for n in range(joues + 5)]
        self.coach.ecrits = {'date': self.coach.historique[4]['fin'], 'disc': {'blitz': {'titre': 'Écrit à la main', 'plan': {}}}}
        return self.coach.etat()['conseils']['blitz']

    def test_ils_s_effacent_quand_tu_as_trop_joue(self):
        self.assertEqual(self.ecrire(9)['titre'], 'Écrit à la main')
        self.assertTrue(self.ecrire(9)['main'])
        apres = self.ecrire(10)
        self.assertNotIn('main', apres)
        self.assertEqual(apres['titre'], 'Ton bilan en blitz')

    def test_sans_analyse_ils_restent(self):
        self.coach.parties = {}
        self.coach.oublier_bilans()
        self.assertEqual(self.ecrire(50)['titre'], 'Écrit à la main')

    def test_le_chemin_du_palier_suit_toujours_tes_parties(self):
        self.assertIn('Dans tes 13 dernières parties', self.ecrire(9)['plan']['moment'][0])

    def test_une_premiere_visite_a_deja_ses_textes(self):
        self.coach.parties, self.coach.ecrits = {}, {}
        self.coach.oublier_bilans()
        self.coach.historique = [ligne(n, 600 + n) for n in range(30)]
        textes = self.coach.etat()['conseils']['blitz']
        self.assertIn('de <b>600</b> à <b>629</b>', textes['texte'][0])
        self.assertIn('Dans tes 20 dernières parties : <b>20 victoires</b>, et 20 points de plus.', textes['plan']['moment'])

    def test_ce_qu_ils_disent_de_tes_progres(self):
        """Seulement ce qui dépasse le hasard : des chiffres un peu différents ne disent rien."""
        b = stats.bilan([p for p in self.coach.parties.values()], 'blitz')
        s = stats.score([ligne(n, 500 + 2 * n) for n in range(60)], 'blitz')
        self.assertEqual(s['elos'], [520, 618])
        b['recent'], b['avant'] = dict(b['recent'], n=20, prec=68.9, graves=2.1), dict(b['avant'], n=40, prec=61.4, graves=2.6)

        def dit(prec, graves):
            return conseils.conseils(dict(b, evolution={'prec': prec, 'graves': graves}), s, 'blitz')['texte'][0]
        self.assertTrue(dit(0, 0).endswith('est passé de <b>520</b> à <b>618</b>.'), dit(0, 0))
        self.assertIn('Dans les 20 dernières, tu joues plus juste : précision 68,9, contre 61,4 avant.', dit(1, 0))
        self.assertIn('tu joues moins juste', dit(-1, 0))
        self.assertIn('tu fais moins de fautes graves : 2,1 par partie, contre 2,6.', dit(0, -1))
        self.assertIn('tu fais plus de fautes graves', dit(0, 1))

    def test_prises_et_echecs(self):
        b = dict(stats.bilan([p for p in self.coach.parties.values()], 'blitz'), punitions=[131, 219], nfautes=219)
        self.assertIn('<b>131 fois sur 219</b>', ' '.join(conseils.conseils(b, stats.score(self.coach.historique, 'blitz'), 'blitz')['errTexte']))
        b['punitions'] = [50, 219]
        self.assertNotIn('50 fois', ' '.join(conseils.conseils(b, stats.score(self.coach.historique, 'blitz'), 'blitz')['errTexte']))

    def test_la_pause_seulement_si_elle_te_sert(self):
        """Après deux défaites de suite, l'un perd toujours, et l'autre gagne."""
        def historique(*series):
            """Une partie toutes les demi-heures, et un jour entre deux séries."""
            return [dict(ligne(0, 600, resultat=r), id='%d-%d' % (jour, n), fin=1700000000 + JOUR * jour + 1800 * n) for jour, serie in enumerate(series) for n, r in enumerate(serie)]
        fatigue, solide = historique(*['DDD', 'VVVVV'] * 30), historique(*['DDVVDV'] * 40)
        self.assertEqual(stats.score(fatigue, 'blitz')['serie'][0], 0)
        b = stats.bilan([p for p in self.coach.parties.values()], 'blitz')
        def apres(h):
            return ' '.join(dict(conseils.conseils(b, stats.score(h, 'blitz'), 'blitz')['plan']['cols'])['Après la partie'])
        self.assertIn('fais une pause', apres(fatigue))
        self.assertNotIn('fais une pause', apres(solide))
        self.assertNotIn('fais une pause', apres(historique('DDD')))

    def test_une_nuit_n_est_pas_une_serie(self):
        historique = [dict(ligne(n, 600, resultat=r), fin=1700000000 + JOUR * n) for n, r in enumerate('DDD' * 30)]
        self.assertIsNone(stats.score(historique, 'blitz')['serie'])


if __name__ == '__main__':
    unittest.main()
