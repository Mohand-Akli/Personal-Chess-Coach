"""Ce que la page peut demander au coach, et comment il répond. serveur.py reçoit ses demandes sur un ordinateur ou un téléphone, web.py dans un navigateur."""
import json
import re
import traceback

from .chesscom import Injoignable
from .suivi import Refus

ILLISIBLE = 400, {'erreur': 'Demande illisible.'}
INTROUVABLE = 404, {'erreur': 'Introuvable.'}


def repondre(coach, chemin, contenu=None, detail=''):
    """La réponse à une demande : son code, et un objet. contenu : le JSON envoyé par la page, ou None quand elle veut seulement lire.
    Une demande refusée ou une erreur imprévue donne toujours une réponse lisible sur la page."""
    try:
        return _donner(coach, chemin) if contenu is None else _agir(coach, chemin, contenu)
    except Refus as e:
        return 400, {'erreur': str(e)}
    except Injoignable as e:
        return 502, {'erreur': str(e)}
    except Exception as e:
        traceback.print_exc()
        return 500, {'erreur': 'Le coach a rencontré un problème : %s.%s' % (str(e) or repr(e), detail)}


def _donner(coach, chemin):
    if chemin == '/api/ping':
        return 200, {'coach': True}
    if chemin == '/api/etat':
        return 200, coach.etat()
    if chemin == '/api/tache':
        return 200, dict(coach.avancement(), lecture=coach.lecture)
    demande = re.fullmatch(r'/api/(partie|photos)/(\w+)', chemin)
    partie = coach.parties.get(demande[2]) if demande else None
    if not partie:
        return INTROUVABLE
    return 200, partie if demande[1] == 'partie' else {q: coach.photo(partie[q]['nom']) for q in ('moi', 'lui')}


def _agir(coach, chemin, contenu):
    try:
        q = json.loads(contenu or '{}')
    except ValueError:
        return ILLISIBLE
    action = ACTIONS.get(chemin)
    return (200, action(coach, q)) if action and isinstance(q, dict) else INTROUVABLE


def _joueur(coach, q):
    exclus = q.get('exclus')
    coach.choisir(q.get('pseudo'), exclus if isinstance(exclus, list) else [])
    return {}


def _lire(coach, q):
    coach.premiere_lecture()
    return {}


def _analyser(coach, q):
    return coach.demander([str(q['id'])] if 'id' in q else coach.dernieres(q.get('cadence')))


def _essayer(coach, q):
    if 'id' in q:
        return coach.essayer(q['id'], q.get('k'), q.get('coups'), q.get('evaluer'))
    coach.variante.quitter()      # tu ne regardes plus de partie
    return {}


ACTIONS = {
    '/api/joueur': _joueur,
    '/api/lire': _lire,
    '/api/actualiser': lambda coach, q: coach.actualiser(q.get('motif', 'clic')),
    '/api/contre': lambda coach, q: {'nouvelles': coach.contre(q.get('pseudo'))},
    '/api/analyser': _analyser,
    '/api/arreter': lambda coach, q: coach.arreter(),
    '/api/variante': _essayer,
    '/api/stockfish': lambda coach, q: {'stockfish': bool(coach.chercher_stockfish())},
}
