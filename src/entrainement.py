"""« M'entraîner » : ta dose du jour, et les parties presque gagnées qui t'ont échappé. Tout vient de tes parties analysées.

Une position ratée revient le lendemain, puis de plus en plus tard tant que tu la trouves. Trouvée du premier coup la première fois, elle ne revient plus.
Celles que tu as trouvées, ici ou parmi toutes tes erreurs, sont retenues à part (voir suivi.Coach.retenir).
« revisions » : {'cartes': {clé: [rang dans RYTHME, jour où elle revient]}, 'doses': {cadence: {'jour': …, 'cles': […], 'notes': {clé: trouvée du premier coup ?}}}}.
Une clé est « partie-coup », un jour est un nombre (datetime.date.toordinal).
"""
import collections

from . import stats
from .analyse import DEBUTANT

PAR_JOUR = 5
LEGERE = 10      # points de chances perdus : quand tes fautes graves manquent, celles-ci complètent la dose
DIFFICILES = 'gain_rate', 'double_attaque', 'tactique_subie', 'roi_expose', 'positionnel'      # il faut y voir plusieurs coups d'avance
RYTHME = 1, 3, 7, 21      # en jours


def positions(parties, cadence):
    """Toutes tes fautes à rejouer dans une cadence, les plus récentes d'abord : tes fautes graves et les mats que tu as laissés passer en restant gagnant, puis les plus légères.
    {clé: (partie, demi-coup, coup)}, de quoi en faire un exemple (stats.exemple)."""
    choisies = [(p, k, x) for p in parties if p['disc'] == cadence for k, x in stats.coups_de(p, True) if 'k' in x and (x['p'] >= LEGERE or _grave(x))]
    return {'%s-%d' % (p['id'], k): (p, k, x) for p, k, x in sorted(choisies, key=lambda c: (_grave(c[2]), c[0]['fin'], c[1]), reverse=True)}


def _grave(x):
    return x['p'] >= stats.FAUTE_GRAVE or x['k'] == 'mat_rate'


def _nouvelles(toutes, *vues):
    """Celles que tu n'as pas encore vues : tes fautes graves seulement, tant qu'il en reste assez pour une dose. Un joueur qui en fait peu continue avec les plus légères."""
    neuves = [c for c in toutes if not any(c in v for v in vues)]
    graves = [c for c in neuves if _grave(toutes[c][2])]
    return graves if len(graves) >= PAR_JOUR else neuves


def dose(revisions, toutes, cadence, jour, connues=(), encore=False):
    """Les positions du jour, parmi « toutes » celles de cette cadence. Elles restent les mêmes jusqu'au lendemain, sauf si tu en demandes « encore ».
    D'abord celles qui reviennent, puis des nouvelles de types différents, à ta portée. « connues » : les clés de celles que tu as déjà trouvées ailleurs."""
    cartes, doses = revisions.setdefault('cartes', {}), revisions.setdefault('doses', {})
    d = doses.get(cadence)
    if not d or d['jour'] != jour or encore:
        faites = d['notes'] if d and d['jour'] == jour else {}
        prevues = sorted((c for c in cartes if c in toutes and cartes[c][1] <= jour and c not in faites), key=lambda c: cartes[c][1])[:PAR_JOUR]
        d = doses[cadence] = {'jour': jour, 'cles': prevues + _varier(_nouvelles(toutes, cartes, faites, connues), toutes, PAR_JOUR - len(prevues)), 'notes': {}}
    d['cles'] = [c for c in d['cles'] if c in toutes]      # une partie refaite n'a pas forcément les mêmes fautes
    attente = [cartes[c][1] for c in cartes if c in toutes]
    return {'positions': [stats.exemple(*toutes[c]) for c in d['cles']], 'notes': d['notes'], 'demain': sum(j <= jour + 1 for j in attente), 'attente': len(attente),
            'neuves': len(_nouvelles(toutes, cartes, connues, d['cles']))}


def _varier(cles, toutes, nombre):
    """Les plus récentes, mais pas plus de deux du même type, sauf s'il n'y a rien d'autre. À un débutant, une seule difficile, en dernier."""
    debutant = bool(cles) and stats.niveau_de([toutes[c][0] for c in cles]) < DEBUTANT
    difficile = lambda c: debutant and toutes[c][2]['k'] in DIFFICILES
    choisies, vus = [], collections.Counter()
    for c in cles:
        famille = stats.FAMILLE[toutes[c][2]['k']]
        if len(choisies) < nombre and vus[famille] < 2 and not (difficile(c) and any(map(difficile, choisies))):
            choisies.append(c)
            vus[famille] += 1
    return sorted((choisies + [c for c in cles if c not in choisies])[:max(0, nombre)], key=difficile)


def noter(revisions, c, juste, jour):
    """Retient ta première réponse du jour à cette position. Rend vrai si tu la connais maintenant pour de bon."""
    for d in revisions.get('doses', {}).values():
        if d['jour'] == jour and c in d['cles']:
            if c in d['notes']:
                return False
            d['notes'][c] = bool(juste)
    cartes = revisions.setdefault('cartes', {})
    if not juste:
        cartes[c] = [0, jour + RYTHME[0]]
        return False
    rang = cartes[c][0] + 1 if c in cartes else len(RYTHME)
    if rang == len(RYTHME):
        cartes.pop(c, None)
        return True
    cartes[c] = [rang, jour + RYTHME[rang]]
    return False


def a_finir(parties):
    """Les parties presque gagnées qui t'ont échappé, les plus récentes d'abord. k : combien de coups ont été joués avant la position à reprendre."""
    trouvees, seuil = [], parties and stats.gagnant(stats.niveau_de(parties))
    for p in sorted(parties, key=lambda p: p['fin'], reverse=True):
        k = stats.echappee(p, seuil)
        if k:
            trouvees.append({'g': p['id'], 'k': k, 'n': p['moi']['c'] == 'b', 'av': round(p['m'][k - 1]['v']), 'adv': p['lui']['elo'], 'fin': p['fin'], 'no': k // 2 + 1, 'r': p['r']})
    return trouvees
