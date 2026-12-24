"""Lecture de l'API publique de chess.com : profil, archives et parties d'un joueur. Aucun mot de passe n'est nécessaire."""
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

CERTIFICATS = ('Python ne trouve pas les certificats qui sécurisent la connexion à chess.com. Sur Mac, ouvre le dossier « Python » dans Applications '
               'et lance « Install Certificates.command ». Ailleurs, vérifie la date de ton appareil.')


class Injoignable(RuntimeError):
    """chess.com ne répond pas, ou pas comme prévu."""

    def __init__(self, message='Impossible de joindre chess.com. Vérifie ta connexion, puis réessaie.'):
        super().__init__(message)


def pseudo_valide(pseudo):
    """Un pseudo chess.com : 3 à 25 lettres, chiffres, tirets ou soulignés. Il sert aussi de nom de dossier."""
    return isinstance(pseudo, str) and re.fullmatch(r'[A-Za-z0-9_-]{3,25}', pseudo) is not None


def demander(chemin, delai=20):
    """La réponse de l'API, ou None si elle n'existe pas (404)."""
    import ssl, urllib.error, urllib.request      # ici, et pas plus haut : longs à charger sur un téléphone, ils feraient attendre la page
    requete = urllib.request.Request(API + chemin, headers=ENTETES)
    for attente in ATTENTES + (None,):
        try:
            with urllib.request.urlopen(requete, timeout=delai) as reponse:
                corps = reponse.read()
                return json.loads(gzip.decompress(corps) if reponse.headers.get('Content-Encoding') == 'gzip' else corps)
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
            if e.code != 429 or attente is None:
                raise Injoignable() from e
        except (OSError, ValueError, EOFError, zlib.error, http.client.HTTPException) as e:
            if isinstance(getattr(e, 'reason', e), ssl.SSLCertVerificationError):
                raise Injoignable(CERTIFICATS) from e
            raise Injoignable() from e
        time.sleep(attente)


def profil(pseudo):
    """Le profil public d'un joueur, ou None s'il n'existe pas."""
    return demander(pseudo.lower(), delai=10)


def archives(pseudo):
    """Les mois où le joueur a joué : [(année, mois)], du plus ancien au plus récent."""
    adresses = (demander(pseudo.lower() + '/games/archives') or {}).get('archives', [])
    return sorted(tuple(map(int, a.split('/')[-2:])) for a in adresses)


def parties(pseudo, annee, mois):
    """Les parties d'un mois : échecs classiques, en bullet, blitz ou rapide."""
    recues = (demander('%s/games/%04d/%02d' % (pseudo.lower(), annee, mois)) or {}).get('games', [])
    return _utiles(recues)


def dernieres_classees(pseudo):
    """L'heure de la dernière partie classée de chaque cadence. Contrairement à la liste du mois, elle est à jour dès la fin de la partie."""
    elos = demander(pseudo.lower() + '/stats') or {}
    dates = {nom: elos.get('chess_' + nom, {}).get('last', {}).get('date') for nom in CADENCES}
    return {nom: date for nom, date in dates.items() if date}


def directes(pseudo, controle):
    """Toutes les parties jouées avec ce temps (« 180 » ou « 180+2 »). Une réponse plus lourde que la liste du mois, mais sans son retard."""
    base, _, ajout = controle.partition('+')
    if not base.isdigit():
        return []
    return _utiles((demander('%s/games/live/%s/%s' % (pseudo.lower(), base, ajout or 0)) or {}).get('games', []))


def _utiles(recues):
    return [g for g in recues if g.get('rules') == 'chess' and g.get('time_class') in CADENCES and g.get('url') and g.get('pgn') and depart_normal(g['pgn'])]


def depart_normal(pgn):
    """Faux pour une partie commencée depuis une position choisie."""
    depart = re.search(r'(?m)^\[FEN "([^" ]*)', pgn)
    return not depart or depart[1] == DEPART.split()[0]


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
