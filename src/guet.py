"""Quand demander quoi à chess.com, pour qu'une partie s'affiche dès qu'elle est finie.

chess.com publie une partie en quelques secondes. Mais quand on lui a demandé une adresse, il redonne ensuite la même réponse pendant une demi-heure :
une demande faite trop tôt, ou pour rien, cache donc la partie suivante. D'où ces règles :
- laisser d'abord quelques secondes à chess.com ;
- quand tu reviens sur la page, commencer par l'heure de ta dernière partie classée. Si elle n'a pas changé, les listes restent en réserve ;
- ne lire qu'une liste à la fois. Le mois existe en deux formats, gardés chacun de son côté : cela fait deux regards par demi-heure ;
- ne jamais redemander une adresse avant l'heure où sa réponse peut changer, et annoncer cette heure ;
- d'ici là, ta partie est aussi dans la liste de ton adversaire : il suffit de son pseudo ;
- seules les listes disent tout, car une partie amicale ne change pas ton Elo. Le coach retient jusqu'à quelle heure il les a lues, même s'il s'arrête entre-temps.
"""
import collections
import time

from . import chesscom

ATTENTE = 6       # secondes laissées à chess.com pour publier une partie : il en met une à quatre
REPRISE = 60      # secondes entre deux recherches, même si tu cliques plus vite
ABSENCE = 45      # secondes : la plus courte absence où tu as pu finir une partie. app.js a la même
MARGE = 2         # l'heure où une réponse peut changer est connue à une ou deux secondes près
ELO = 'elo'       # l'adresse des dernières parties classées. Les autres sont des couples (mois, format)


class Guet:
    def __init__(self, coach, complet=None):
        self.coach = coach
        self.complet = min(complet or max((h['fin'] for h in coach.historique), default=time.time()), time.time())      # toutes tes parties finies avant cette heure sont là
        self.cible = None      # il faut un regard postérieur à cette heure. None : aucune recherche en cours
        self.vu = None         # l'heure de la dernière recherche terminée
        self.sonder = False    # commencer par l'heure de la dernière partie classée
        self.promis = False    # il faut lire une liste, même si cette heure n'a pas changé
        self.finie = 0         # l'heure de fin de ta dernière partie classée, d'après chess.com
        self.libres = {}       # adresse -> heure à partir de laquelle sa réponse peut changer
        self.connus = {}       # mois -> heure jusqu'à laquelle toutes ses parties sont connues
        self.joues = None      # les mois où tu as joué, demandés seulement après une longue pause
        self.recents = collections.OrderedDict()      # mois -> {heure de fin: partie}, pour les derniers mois lus

    def actualiser(self, motif):
        """Avance la recherche des nouvelles parties. Rend son état, et dans combien de secondes la page doit rappeler (None : elle est terminée).

        motif : 'retour' (tu ouvres la page, ou tu y reviens), 'clic' (sur « Actualiser ») ou 'rappel' (l'heure annoncée est arrivée).
        état : 'a_jour', 'attente' (un regard est prévu tout de suite) ou 'copies' (chess.com redonnerait encore les mêmes listes).
        Avec 'copies' : jusqu'à quelle heure toutes tes parties sont là, et l'heure de fin de celle qui se fait attendre, si le coach la connaît."""
        maintenant = time.time()
        if maintenant < (self.vu or 0):      # l'horloge était en avance, et on l'a corrigée : les heures retenues sont fausses
            self.vu, self.cible, self.libres, self.connus, self.complet = None, None, {}, {}, min(self.complet, maintenant)
        vu = self.vu or 0
        if motif == 'rappel' and not vu and self.cible is None:      # le coach a redémarré pendant que la page attendait
            motif = 'retour'
        if motif == 'clic':      # tu veux voir toutes tes parties, amicales comprises
            self.sonder, self.promis = False, True
        rechargee = self.cible is None and maintenant - vu < ABSENCE
        if motif == 'retour' and not rechargee or motif == 'clic' and (self.cible or 0) < maintenant - ABSENCE:
            if motif == 'retour':
                derniere = max((h['fin'] for h in self.coach.historique), default=0)      # après l'heure « complet », elle vient d'un adversaire : il peut en manquer avant elle
                self.sonder, self.promis = True, self.promis or derniere > self.complet
            self.cible = max(maintenant + ATTENTE, vu + REPRISE)
            self.joues = None
        while self.cible is not None:
            adresses = self._adresses()
            if not adresses:
                self.finir()
                break
            libre = min(self.libres.get(a, 0) for a in adresses)
            dans = max(self.cible, libre) - time.time()
            if dans > 0 and libre <= self.cible:
                return {'etat': 'attente', 'dans': dans}
            if dans > 0:
                self.promis = True
                derniere = max((h['fin'] for h in self.coach.historique), default=0)
                jusqua = max(self.complet, min(self.connus.get(m, 0) for m, _ in adresses))
                return {'etat': 'copies', 'dans': dans, 'jusqua': jusqua, 'finie': self.finie if self.finie > derniere + 5 else None}
            adresse = next(a for a in adresses if self.libres.get(a, 0) <= time.time())
            if adresse != ELO:
                self.lire(adresse)
            elif self.rien_de_neuf() and not self.promis:
                self.cible, self.vu = None, time.time()      # tes listes restent en réserve
        return {'etat': 'a_jour', 'dans': None}

    def finir(self):
        """Tes listes sont lues : toutes tes parties sont là."""
        self.cible, self.promis, self.vu = None, False, time.time()
        self.complet = max(self.complet, min((self.connus.get(m, 0) for m in self._mois() if not self._clos(m)), default=0))
        self.coach.dater(self.complet)

    def _clos(self, mois):
        """Vrai si la liste de ce mois a été lue après la fin du mois : elle ne changera plus."""
        return self.connus.get(mois, 0) >= chesscom.debut_du_mois(*chesscom.mois_suivant(mois)) + ATTENTE

    def _adresses(self):
        """Les adresses qui peuvent dire s'il manque une partie, la plus utile d'abord. Aucune : il n'en manque pas."""
        listes = [(m, format) for m in self._mois() if self.connus.get(m, 0) < self.cible and not self._clos(m) for format in ('json', 'pgn')]
        if self.sonder and self.libres.get(ELO, 0) <= self.cible and not (self.promis and any(self.libres.get(a, 0) <= self.cible for a in listes)):
            return [ELO]
        return listes

    def _mois(self):
        """Les mois où il peut manquer une partie, du plus récent au plus ancien."""
        mois, present = [chesscom.mois_de(self.complet - ATTENTE)], chesscom.mois_de(time.time())
        while mois[-1] < present:
            mois.append(chesscom.mois_suivant(mois[-1]))
        if len(mois) > 3:      # après une longue pause, on ne lit que les mois où tu as joué
            if self.joues is None:
                self.joues = self.coach.client.archives(self.coach.pseudo)
            mois = [m for m in mois[:-2] if m in self.joues] + mois[-2:]
        return mois[::-1]

    def rien_de_neuf(self):
        """Demande l'heure de ta dernière partie classée. Vrai si le coach a déjà cette partie."""
        r = self.coach.client.dernieres_classees(self.coach.pseudo)
        self.sonder = False      # une seule fois par recherche
        self.libres[ELO] = time.time() + r.reste + MARGE
        self.finie = max(r.contenu.values(), default=0)
        return bool(r.contenu) and not r.age and all(any(h['cadence'] == c and h['fin'] >= fin - 5 for h in self.coach.historique) for c, fin in r.contenu.items())

    def lire(self, liste):
        """Demande une liste à chess.com et range ses nouvelles parties."""
        return self.coach.ajouter(self.recevoir(liste))

    def recevoir(self, liste, garder=3):
        """Demande une liste à chess.com, retient jusqu'à quand elle dit tout et quand elle pourra changer. Rend ses parties."""
        debut, (mois, format) = time.time(), liste
        r = self._demander(self.coach.pseudo, mois, format)
        self.connus[mois] = max(self.connus.get(mois, 0), debut - r.age)
        self.libres[liste] = time.time() + r.reste + MARGE
        return self.retenir(mois, r.contenu, garder)

    def _demander(self, pseudo, mois, format):
        client = self.coach.client
        return (client.parties if format == 'json' else client.parties_pgn)(pseudo, *mois)

    def retenir(self, mois, parties, garder=3):
        """Garde en mémoire les parties des derniers mois lus : elles serviront à l'analyse."""
        connues = self.recents.setdefault(mois, {})
        for g in parties:
            if g.get('rated') is not None or g['end_time'] not in connues:      # le format PGN en dit moins : il ne remplace rien
                connues[g['end_time']] = g
        self.recents.move_to_end(mois)
        self.oublier(garder)
        return parties

    def oublier(self, garder=3):
        while len(self.recents) > garder:
            self.recents.popitem(last=False)

    def chez(self, adversaire, mois, format):
        """Lit tes parties de ce mois dans la liste de cet adversaire. Rend le nombre de nouvelles, et l'âge de sa liste."""
        r, moi = self._demander(adversaire, mois, format), self.coach.pseudo.lower()
        return self.coach.ajouter(self.retenir(mois, [g for g in r.contenu if moi in (g['white']['username'].lower(), g['black']['username'].lower())])), r.age

    def contre(self, pseudo):
        """Cherche ta partie dans la liste de cet adversaire. Rend le nombre de nouvelles parties."""
        maintenant = time.time()
        for mois in sorted({chesscom.mois_de(maintenant - 3600), chesscom.mois_de(maintenant)}, reverse=True):
            for format in ('json', 'pgn'):
                nouvelles, age = self.chez(pseudo, mois, format)
                if nouvelles:
                    self.cible, self.promis = None, False      # tes listes restent en réserve pour les parties suivantes
                    return nouvelles
                if not age:
                    break
        return 0
