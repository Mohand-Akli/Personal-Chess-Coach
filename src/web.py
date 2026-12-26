"""Le coach dans un navigateur, sans rien installer. Python y tourne grâce à Pyodide : web/travail.js appelle demarrer(), puis repondre() à chaque demande de la page.

Il n'y a ici ni serveur, ni programme à lancer, et un seul fil fait tout : les longs travaux avancent par étapes, et le coach répond à la page entre deux."""
import asyncio
import calendar
import contextlib
import functools
import json
import re
import time

from . import chesscom, demandes, moteur
from .suivi import Coach

coach = None
travaux = set()      # ceux en cours : sans cela, Python pourrait les oublier en route


def demarrer(donnees, echange, avance, stockfish, coeurs, client=chesscom):
    """Prépare le coach avec ce que donne travail.js : le dossier des données, de quoi interroger chess.com, l'avance de l'horloge en secondes,
    de quoi lancer un Stockfish, et le nombre de cœurs de l'ordinateur."""
    global coach
    chesscom.recevoir = recevoir(echange, avance)
    coach = Coach(donnees, client)

    def lancer(travail, nombre=min(6, int(coeurs) // 2 + 1)):
        tache = asyncio.ensure_future(mener(travail, stockfish, nombre))
        travaux.add(tache)
        tache.add_done_callback(travaux.discard)
    coach.lancer, coach.variante.reveil, coach.reveil = lancer, asyncio.Event(), asyncio.Event()


def repondre(chemin, contenu=None):
    """La réponse à une demande de la page : son code, une espace, puis le JSON."""
    code, reponse = demandes.repondre(coach, chemin, contenu)
    return '%d %s' % (code, json.dumps(reponse, ensure_ascii=False, separators=(',', ':')))


# ---------------------------------------------------------------- chess.com
def recevoir(echange, avance):
    """De quoi échanger avec chess.com : le code de sa réponse, son contenu et sa fraîcheur. echange(adresse, délai) rend le code de la réponse (0 tout seul hors ligne), le contenu, et les trois en-têtes qu'une page a le droit de lire."""
    def recevoir(adresse, delai):
        code, *reste = echange(adresse, delai)
        if not code:
            raise chesscom.Injoignable()
        contenu, *entetes = reste
        return code, contenu.to_bytes() if contenu else b'', fraicheur(dict(zip(('expires', 'last-modified', 'cache-control'), entetes)), time.time() - avance())
    return recevoir


def fraicheur(entetes, maintenant):
    """(âge d'une réponse, temps pendant lequel son adresse redonnera la même), d'après ses en-têtes. « Expires » suit de quelques secondes (max-age) l'heure où chess.com a préparé sa réponse. Il manque
    quand un relais la donne, ou reste celui d'une réponse plus ancienne : la dernière modification, jamais trop récente, peut alors en dire plus."""
    duree = re.search(r'max-age=(\d+)', entetes.get('cache-control') or '')
    expire, modifiee = _date(entetes.get('expires')), _date(entetes.get('last-modified'))
    age = round(maintenant - max(expire - int(duree[1]) if expire and duree else 0, modifiee))
    if age <= 2:      # les dates sont arrondies à la seconde
        return 0, chesscom.VIE
    return min(age, chesscom.VIE + chesscom.RELAIS), max(chesscom.RELAIS, chesscom.VIE - age)


def _date(texte):
    """« Thu, 24 Dec 2026 21:42:50 » ou « Thursday, 24-Dec-2026 21:42:50 GMT+0000 », en secondes. 0 si elle manque."""
    d = re.search(r'(\d\d?)[ -](\w{3})[ -](\d{4} \d\d:\d\d:\d\d)', texte or '')
    return calendar.timegm(time.strptime(' '.join(d.groups()), '%d %b %Y %H:%M:%S')) if d else 0


# ---------------------------------------------------------------- Stockfish
class Equipe:
    """Plusieurs Stockfish qui se partagent le travail. Chacun calcule dans son propre fil du navigateur, et répond aux demandes dans l'ordre."""

    def __init__(self, stockfish, nombre):
        self.moteurs, self.libres = [stockfish() for _ in range(nombre)], asyncio.Queue()
        for m in self.moteurs:
            self.libres.put_nowait(m)

    async def evaluer(self, coups, noeuds, variantes):
        lignes, = await self._demander([moteur.ordres(coups, noeuds, variantes)])
        return moteur.lire_suites(lignes)

    async def parcourir(self, *parcours):
        return [moteur.lire_finies(lignes) for lignes in await self._demander(moteur.etapes(moteur.Parcours(*parcours)))]

    async def _demander(self, dialogues):
        """Un seul Stockfish mène ces dialogues, l'un après l'autre. Rend les lignes de chaque réponse."""
        m = await self.libres.get()
        try:
            return [(await m.demander('\n'.join(ordres))).split('\n') for ordres in dialogues]
        except Exception as e:
            raise RuntimeError('Stockfish ne démarre pas. Vérifie ta connexion, puis réessaie.') from e
        finally:
            self.libres.put_nowait(m)

    async def evaluer_tout(self, demandes, apres_chacune):
        async def une(demande):
            reponse = await (self.parcourir if isinstance(demande, moteur.Parcours) else self.evaluer)(*demande)
            apres_chacune(demande)
            return reponse

        taches = [asyncio.ensure_future(une(d)) for d in demandes]
        try:
            return await asyncio.gather(*taches)
        finally:
            for tache in taches:      # après une erreur ou un arrêt, les autres positions n'intéressent plus personne
                tache.cancel()

    def interrompre(self):
        for m in self.moteurs:
            m.interrompre()

    def fermer(self):
        for m in self.moteurs:
            m.fermer()


async def veiller(equipe, demande, signal, delai):
    """Évalue une position, mais rend None dès que « signal » est donné. Sans demande : attend ce signal, au plus « delai » secondes."""
    if not demande:
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(signal.wait(), delai)
        return None
    recherche = asyncio.ensure_future(equipe.evaluer(*demande))
    recherche.add_done_callback(lambda _: signal.set())
    await signal.wait()
    finie = recherche.done()
    while not recherche.done():
        equipe.interrompre()
        await asyncio.wait([recherche], timeout=.05)
    return recherche.result() if finie else None


async def mener(travail, stockfish, nombre):
    """Mène un long travail jusqu'à son résultat. À chaque étape, il donne des positions à évaluer (coups, nœuds, variantes), ou des parcours, et de quoi
    suivre leur avancement, puis reçoit leurs évaluations, ou l'erreur qui les a empêchées."""
    equipe, suite = None, functools.partial(next, travail)
    try:
        while True:
            await asyncio.sleep(0)      # la page a peut-être une question
            try:
                etape = suite()
            except StopIteration as fin:
                return fin.value
            try:
                if etape[0] and not equipe:
                    equipe = Equipe(stockfish, nombre)
                if isinstance(etape, moteur.Veille):
                    reponse = await veiller(equipe, *etape)
                else:
                    reponse = await equipe.evaluer_tout(*etape) if etape[0] else []
                suite = functools.partial(travail.send, reponse)
            except Exception as e:
                if equipe:      # l'un d'eux est peut-être en panne : la suite aura une équipe neuve
                    equipe.fermer()
                    equipe = None
                suite = functools.partial(travail.throw, e)
    finally:
        if equipe:
            equipe.fermer()
