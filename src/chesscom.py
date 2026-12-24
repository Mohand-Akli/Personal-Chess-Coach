"""Lecture de l'API publique de chess.com : profil, archives et parties d'un joueur. Aucun mot de passe n'est nécessaire."""
import calendar
import collections
import datetime
import gzip
import http.client
import json
import re
import time
import zlib

from .echecs import DEPART

API = 'https://api.chess.com/pub/player/'
ENTETES = {'User-Agent': 'Personal-Chess-Coach/1.0', 'Accept': 'application/json', 'Accept-Encoding': 'gzip'}
CADENCES = {'rapid': 'rapide', 'blitz': 'blitz', 'bullet': 'bullet'}
ATTENTES = (2, 6, 15)      # secondes avant de redemander, quand chess.com répond « trop de demandes »
VIE = 1800        # secondes pendant lesquelles chess.com redonne la même réponse, quoi qu'il se passe entre-temps
RELAIS = 300      # un relais, devant, garde lui aussi chaque réponse : redemander trop tôt prolonge donc l'ancienne d'autant
# Comment une partie s'est finie : le format PGN le dit en toutes lettres, le format habituel d'un mot.
FINS = {'won by checkmate': 'checkmated', 'won by resignation': 'resigned', 'won on time': 'timeout', 'won - game abandoned': 'abandoned',
        'drawn by agreement': 'agreed', 'drawn by repetition': 'repetition', 'drawn by stalemate': 'stalemate', 'drawn by 50-move rule': '50move',
        'drawn by insufficient material': 'insufficient', 'drawn by timeout vs insufficient material': 'timevsinsufficient'}

CERTIFICATS = ('Python ne trouve pas les certificats qui sécurisent la connexion à chess.com. Sur Mac, ouvre le dossier « Python » dans Applications '
               'et lance « Install Certificates.command ». Ailleurs, vérifie la date de ton appareil.')


class Reponse(collections.namedtuple('Reponse', 'contenu age reste')):
    """age : depuis combien de secondes chess.com a préparé cette réponse. reste : pendant combien de secondes il redonnera la même."""


class Injoignable(RuntimeError):
    """chess.com ne répond pas, ou pas comme prévu."""

    def __init__(self, message='Impossible de joindre chess.com. Vérifie ta connexion, puis réessaie.'):
        super().__init__(message)


def pseudo_valide(pseudo):
    """Un pseudo chess.com : 3 à 25 lettres, chiffres, tirets ou soulignés. Il sert aussi de nom de dossier."""
    return isinstance(pseudo, str) and re.fullmatch(r'[A-Za-z0-9_-]{3,25}', pseudo) is not None


def fraicheur(entetes):
    """(âge d'une réponse, temps pendant lequel son adresse redonnera la même), d'après ses en-têtes."""
    etat, relais, age = entetes.get('cf-cache-status'), entetes.get('x-snippet-cache'), entetes.get('Age') or ''
    age = int(age) if age.isdigit() else None
    if etat not in ('HIT', 'STALE', 'UPDATING'):      # préparée à l'instant. Sans ces mots-là, chess.com ne la garde pas
        return 0, VIE if etat in ('MISS', 'EXPIRED', 'REVALIDATED') else 0
    if relais == 'HIT' or age is None:      # l'âge annoncé est alors celui du relais, et le vrai reste inconnu
        return VIE + RELAIS, max(10, RELAIS - (age or 0))
    return age, max(RELAIS if relais == 'MISS' else 10, VIE - age)


def recevoir(adresse, delai):
    """Un échange avec chess.com : le code de sa réponse, son contenu et sa fraîcheur. Dans un navigateur, web.py met le sien à la place."""
    import ssl, urllib.error, urllib.request      # ici, et pas plus haut : longs à charger sur un téléphone, ils feraient attendre la page
    try:
        with urllib.request.urlopen(urllib.request.Request(adresse, headers=ENTETES), timeout=delai) as reponse:
            corps = reponse.read()
            return 200, gzip.decompress(corps) if reponse.headers.get('Content-Encoding') == 'gzip' else corps, fraicheur(reponse.headers)
    except urllib.error.HTTPError as e:
        return e.code, b'', (0, 0)
    except (OSError, ValueError, EOFError, zlib.error, http.client.HTTPException) as e:
        if isinstance(getattr(e, 'reason', e), ssl.SSLCertVerificationError):
            raise Injoignable(CERTIFICATS) from e
        raise Injoignable() from e


def demander(chemin, delai=20, lire=json.loads):
    """La réponse de l'API. Son contenu est None si l'adresse n'existe pas (404)."""
    for attente in ATTENTES + (None,):
        code, corps, dates = recevoir(API + chemin, delai)
        if code == 200:
            try:
                return Reponse(lire(corps), *dates)
            except ValueError as e:
                raise Injoignable() from e
        if code in (404, 410):
            return Reponse(None, 0, RELAIS)
        if code != 429 or attente is None:
            raise Injoignable()
        time.sleep(attente)


def profil(pseudo):
    """Le profil public d'un joueur, ou None s'il n'existe pas."""
    return demander(pseudo.lower(), delai=10).contenu


def archives(pseudo):
    """Les mois où le joueur a joué : [(année, mois)], du plus ancien au plus récent."""
    adresses = (demander(pseudo.lower() + '/games/archives').contenu or {}).get('archives', [])
    return sorted(tuple(map(int, a.split('/')[-2:])) for a in adresses)


def parties(pseudo, annee, mois):
    """Les parties d'un mois : échecs classiques, en bullet, blitz ou rapide."""
    r = demander('%s/games/%04d/%02d' % (pseudo.lower(), annee, mois))
    return r._replace(contenu=_utiles((r.contenu or {}).get('games', [])))


def parties_pgn(pseudo, annee, mois):
    """Les mêmes, lues dans l'autre format de la liste, que chess.com garde à part. « rated » y vaut None : ce format ne dit pas si une partie est classée."""
    r = demander('%s/games/%04d/%02d/pgn' % (pseudo.lower(), annee, mois), lire=_texte_pgn)
    return r._replace(contenu=_utiles(filter(None, map(_depuis_pgn, re.split(r'\n\n+(?=\[Event )', r.contenu or '')))))


def dernieres_classees(pseudo):
    """L'heure de la dernière partie classée de chaque cadence. Une petite réponse, elle aussi gardée à part."""
    r = demander(pseudo.lower() + '/stats')
    dates = {cadence: (r.contenu or {}).get('chess_' + nom, {}).get('last', {}).get('date') for nom, cadence in CADENCES.items()}
    return r._replace(contenu={cadence: date for cadence, date in dates.items() if date})


def _texte_pgn(corps):
    texte = corps.decode().strip()
    if texte and not texte.startswith('['):      # une page web, par exemple : mieux vaut une erreur qu'une liste vide
        raise ValueError('ce n’est pas du PGN')
    return texte


def _depuis_pgn(pgn):
    """Une partie du format PGN, sous la forme que donne le format habituel, ou None s'il manque une information."""
    e = dict(re.findall(r'(?m)^\[(\w+) "(.*)"\]\r?$', pgn))
    try:
        base, _, ajout = e['TimeControl'].partition('+')
        duree = int(base) + 40 * int(ajout or 0) if base.isdigit() else None
        fin = FINS.get(e.get('Termination', '').partition(' ')[2], 'aborted' if e['Result'] == '*' else 'agreed' if e['Result'] == '1/2-1/2' else 'resigned')

        def joueur(nom, gagne):
            return {'username': e[nom], 'rating': int(e[nom + 'Elo']), 'result': 'win' if e['Result'] == gagne else fin}
        return {'url': e['Link'], 'pgn': pgn, 'time_control': e['TimeControl'], 'rated': None, 'rules': e.get('Variant', 'chess'), 'eco': e.get('ECOUrl', ''),
                'end_time': calendar.timegm(time.strptime(e['EndDate'] + ' ' + e['EndTime'], '%Y.%m.%d %H:%M:%S')),
                'time_class': 'daily' if duree is None else 'bullet' if duree < 180 else 'blitz' if duree < 600 else 'rapid',
                'white': joueur('White', '1-0'), 'black': joueur('Black', '0-1')}
    except (KeyError, ValueError):
        return None


def _utiles(recues):
    """Sans les autres jeux (Chess960…), ni les parties par correspondance, ni celles que chess.com a annulées : personne ne les a gagnées ni perdues."""
    return [g for g in recues if g.get('rules') == 'chess' and g.get('time_class') in CADENCES and all(map(g.get, ('url', 'pgn', 'end_time', 'white', 'black')))
            and g['white'].get('result') != 'aborted' and depart_normal(g['pgn'])]


def depart_normal(pgn):
    """Faux pour une partie commencée depuis une position choisie."""
    depart = re.search(r'(?m)^\[FEN "([^" ]*)', pgn)
    return not depart or depart[1] == DEPART.split()[0]


def debut_du_mois(annee, mois):
    """chess.com range les parties par mois, à l'heure de Californie : 7 heures de moins que le temps universel quand un mois d'été y commence, 8 en hiver."""
    return calendar.timegm((annee, mois, 1, 7 if 4 <= mois <= 11 else 8, 0, 0))


def mois_de(secondes):
    """Le mois où chess.com range une partie finie à cette heure."""
    d = datetime.datetime.fromtimestamp(secondes, datetime.timezone.utc)
    if secondes >= debut_du_mois(d.year, d.month):
        return d.year, d.month
    return (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)


def mois_suivant(mois):
    return (mois[0], mois[1] + 1) if mois[1] < 12 else (mois[0] + 1, 1)


def identifiant(partie):
    """https://www.chess.com/game/live/123 -> '123'"""
    return re.sub(r'\W', '', partie['url'].rstrip('/').split('/')[-1])


def cadence(controle):
    """'600' -> '10 min', '180+2' -> '3 min + 2 s'"""
    base, _, ajout = controle.partition('+')
    if not base.isdigit():
        return controle
    base = int(base)
    minutes = '%d min' % (base // 60) if base % 60 == 0 else '%d min %d s' % divmod(base, 60) if base > 60 else '%d s' % base
    return minutes + (' + %s s' % ajout if ajout else '')
