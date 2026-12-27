"""Tes statistiques, par cadence. Tout est recalculé à chaque nouvelle partie.

« historique » : toutes tes parties, une ligne chacune (voir suivi.py). « parties » : celles que Stockfish a analysées (voir analyse.fiche).
"""
import collections
import datetime
import math
import statistics
import time

from .analyse import FAUTE_GRAVE
from .echecs import Position
from .explications import FORT, fr

CADENCES = ('bullet', 'blitz', 'rapide')      # l'ordre dans lequel on passe les paliers
FENETRE = {'bullet': 50, 'blitz': 50, 'rapide': 100}      # nombre de parties récentes étudiées, quand tu ne les veux pas toutes
EXEMPLES = 100      # fautes à rejouer, par famille : les plus récentes
PROVISOIRES = 15      # tes premières parties ne comptent pas pour les paliers : l'Elo y bouge trop
PAUSE = 180 * 86400      # sans partie depuis six mois, une cadence n'entre plus dans l'ordre des paliers
DIXIEME = 20             # une partie ne t'échappe qu'après dix coups chacun
LEGERE = 10              # points de chances perdus : un joueur qui fait peu de fautes graves apprend aussi de celles-ci
PAS = 8                  # ce que rapporte une victoire à un joueur installé

TITRES = {'menace_ignoree': 'Menace pas vue', 'capture_ratee': 'Prise gratuite ratée', 'gain_rate': 'Combinaison ratée', 'mat_rate': 'Mat raté',
          'pose_en_prise': 'Pièce posée en prise', 'mauvais_echange': 'Mauvais échange', 'defense_oubliee': 'Défense retirée',
          'double_attaque': 'Attaque double subie', 'tactique_subie': 'Combinaison subie', 'mat_permis': 'Mat permis', 'roi_expose': 'Roi exposé',
          'positionnel': 'Position abîmée'}
FAMILLES = {'menace': ('menace_ignoree',), 'cadeau': ('capture_ratee', 'gain_rate', 'mat_rate'), 'prise': ('pose_en_prise', 'mauvais_echange', 'defense_oubliee'),
            'tactique': ('double_attaque', 'tactique_subie'), 'roi': ('mat_permis', 'roi_expose'), 'position': ('positionnel',)}
FAMILLE = {genre: famille for famille, genres in FAMILLES.items() for genre in genres}
PHASES = (('Ouverture (10 premiers coups)', 'o'), ('Milieu de partie', 'm'), ('Finale', 'f'))


# ---------------------------------------------------------------- petits calculs
def mediane(valeurs):
    return round(statistics.median(valeurs), 1) if valeurs else None


def moyenne(valeurs, decimales=1):
    return round(statistics.mean(valeurs), decimales) if valeurs else None


def pourcent(a, b):
    return round(100 * a / b) if b else None


def ecart(avant, apres, surete=1.65):
    """1 si ces chiffres sont vraiment plus hauts dans le second groupe, -1 s'ils sont plus bas, 0 si le hasard peut l'expliquer : il ne fait un tel écart qu'une fois sur dix.
    Tout ce que le coach compare passe par ici. Avec un écart fixe, il annoncerait une différence à presque tous ceux qui ont encore peu de parties."""
    if min(len(avant), len(apres)) < 10:
        return 0
    a, b, n = sum(avant) / len(avant), sum(apres) / len(apres), len(avant) + len(apres)
    variance = (sum((x - a) ** 2 for x in avant) + sum((x - b) ** 2 for x in apres)) / (n - 2)
    return 0 if abs(b - a) <= 1e-9 + surete * math.sqrt(variance * (1 / len(avant) + 1 / len(apres))) else 1 if b > a else -1


def coups_de(partie, moi):
    """[(indice, coup)] d'un des deux joueurs."""
    blancs = (partie['moi']['c'] == 'w') == moi
    return [(k, x) for k, x in enumerate(partie['m']) if (k % 2 == 0) == blancs]


def fautes_graves(partie, moi=True):
    return sum(x['p'] >= FAUTE_GRAVE for _, x in coups_de(partie, moi))


def _resultats(liste):
    """liste : les résultats 'V', 'N' ou 'D'."""
    c = collections.Counter(liste)
    return {'n': len(liste), 'v': c['V'], 'nul': c['N'], 'd': c['D'], 'pct': pourcent(c['V'], len(liste))}


# ---------------------------------------------------------------- à partir de l'historique, analysé ou non
def score(historique, cadence, depuis=math.inf):
    """Les résultats de tes dernières parties classées, ou de toutes celles jouées depuis une date si elles sont plus nombreuses.
    Ils changent dès que tu actualises."""
    toutes = [h for h in historique if h['compte'] and h['cadence'] == cadence]
    recentes = toutes[-max(FENETRE[cadence], sum(h['fin'] >= depuis for h in toutes)):]
    k = 20 if len(recentes) >= 40 else max(1, len(recentes) // 2)
    forme = recentes[1:][-20:]      # sans la toute première : l'Elo d'avant est inconnu

    def tranche(liste):
        return _resultats([h['resultat'] for h in liste])

    return dict(tranche(recentes), elos=[recentes[0]['elo'], recentes[-1]['elo']] if recentes else None, serie=_apres_deux_defaites(toutes[-300:]),
                fins=collections.Counter(h['par'] for h in recentes if h['resultat'] == 'D' and h.get('par')),
                blancs=tranche([h for h in recentes if h['couleur'] == 'w']), noirs=tranche([h for h in recentes if h['couleur'] == 'b']),
                couleur=ecart(*([h['resultat'] == 'V' for h in recentes if h['couleur'] == c] for c in 'bw')),
                recent=dict(tranche(recentes[-k:]), taille=k), avant=tranche(recentes[:-k]),
                forme=dict(tranche(forme), points=forme[-1]['elo'] - recentes[-len(forme) - 1]['elo'] if forme else 0))


def _apres_deux_defaites(parties):
    """[victoires sur 100 juste après deux défaites de suite, le reste du temps], ou None s'il n'y a pas assez de parties pour le dire. Une pause d'une heure remet à zéro."""
    apres, autres = [], []
    for i, h in enumerate(parties):
        suite = parties[max(0, i - 2):i + 1]
        lourde = len(suite) == 3 and suite[0]['resultat'] == suite[1]['resultat'] == 'D' and all(b['fin'] - a['fin'] < 3600 for a, b in zip(suite, suite[1:]))
        (apres if lourde else autres).append(h['resultat'] == 'V')
    return [pourcent(sum(x), len(x)) for x in (apres, autres)] if min(len(apres), len(autres)) >= 25 else None


def classees(historique, cadence):
    return [h for h in historique if h['classee'] and h['cadence'] == cadence]


def paliers(historique):
    """La date où tu as passé chaque palier, de 100 en 100, jusqu'au premier que tu n'as passé nulle part.
    Un palier passé le reste, même si ton Elo redescend."""
    solides = {c: classees(historique, c) for c in CADENCES}
    solides = {c: liste[PROVISOIRES:] or liste for c, liste in solides.items()}
    departs = [liste[0]['elo'] for liste in solides.values() if liste]
    if not departs:
        return []
    niveau, etapes = max(200, min(departs) // 100 * 100 + 100), []
    while not etapes or any(etapes[-1][c] for c in CADENCES):
        etape = {'s': niveau}
        for c in CADENCES:
            etape[c] = next((h['fin'] for h in solides[c] if h['elo'] >= niveau), None)
        etapes.append(etape)
        niveau += 100
    return etapes


def niveau(historique, cadence, etapes):
    """Ton Elo, ton record et ton prochain palier dans une cadence, ou None si tu n'y as jamais joué."""
    liste = classees(historique, cadence)
    if not liste:
        return None
    record = max(liste[PROVISOIRES:] or liste, key=lambda h: h['elo'])
    durees = collections.Counter(h['controle'] for h in liste[-50:])
    elos = [h['elo'] for h in liste[-21:]]
    pas = [abs(b - a) for a, b in zip(elos, elos[1:]) if a != b]      # un compte récent gagne et perd bien plus de points
    return {'elo': liste[-1]['elo'], 'record': record['elo'], 'record_le': record['fin'], 'prochain': next(e['s'] for e in etapes if not e[cadence]),
            'pas': round(statistics.median(pas)) if len(pas) > 2 else PAS, 'controle': durees.most_common(1)[0][0], 'jouees': len(liste), 'derniere': liste[-1]['fin'],
            'actif': len(liste) > PROVISOIRES and time.time() - liste[-1]['fin'] < PAUSE}


def courbes(historique):
    """Ton Elo jour par jour, dans chaque cadence : le premier, les extrêmes et le dernier de la journée, pour garder les records."""
    jours = {c: collections.OrderedDict() for c in CADENCES}
    for h in historique:
        if h['classee'] and h['cadence'] in jours:
            jours[h['cadence']].setdefault(datetime.date.fromtimestamp(h['fin']).toordinal(), []).append(h['elo'])
    tous = [j for journees in jours.values() for j in journees]
    if not tous:
        return None
    debut, series = datetime.date.fromordinal(min(tous)).replace(day=1), {}
    for c, journees in jours.items():
        series[c] = []
        for jour, elos in journees.items():
            rangs = sorted({0, elos.index(max(elos)), elos.index(min(elos)), len(elos) - 1})
            series[c] += [[round(jour - debut.toordinal() + i / len(elos), 2), elos[i]] for i in rangs]
    fin = max(tous) - debut.toordinal()
    return {'base': debut.toordinal() - datetime.date(1970, 1, 1).toordinal(), 'fin': fin + 1, 's': series, 'mois': _graduations(debut, fin)}


def _graduations(debut, fin):
    """Six à dix dates régulières sous la courbe : [jour, texte, assez importante pour un petit écran]"""
    noms = ('janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.')
    pas = next((p for p in (1, 2, 3, 6, 12, 24) if fin / 30.4 / p <= 10), 48)
    dates, annee, mois = [], debut.year, debut.month
    while True:
        jour = datetime.date(annee, mois, 1).toordinal() - debut.toordinal()
        if jour > fin:
            return dates
        dates.append([jour, '%s %d' % (noms[mois - 1], annee), len(dates) % 3 == 0])
        annee, mois = annee + (mois - 1 + pas) // 12, (mois - 1 + pas) % 12 + 1


def premiers_coups(historique, noms=None, depuis=None):
    """Les résultats selon ton premier coup, par couleur et par cadence : {'blancs': {'1.e4': {'blitz': [V, N, D]}}}
    noms : {'blancs': {'e4': 'nom à afficher'}, 'noirs': {...}}. Sans noms, les trois coups les plus fréquents.
    depuis : une date. Sans elle, tes 300 dernières parties classées."""
    comptees, tableau = [h for h in historique if h['compte']], {}
    comptees = comptees[-300:] if depuis is None else [h for h in comptees if h['fin'] >= depuis]
    for camp, couleur, rang, prefixe in (('blancs', 'w', 0, '1.'), ('noirs', 'b', 1, '1...')):
        joues = [(h, h['debut'].split()[rang]) for h in comptees if h['couleur'] == couleur and len(h['debut'].split()) > rang]
        choix = (noms or {}).get(camp) or {san: prefixe + fr(san) for san, n in collections.Counter(san for _, san in joues).most_common(3) if n >= .05 * len(joues)}
        for h, san in joues:
            if san in choix:
                tableau.setdefault(camp, {}).setdefault(choix[san], {}).setdefault(h['cadence'], [0, 0, 0])['VND'.index(h['resultat'])] += 1
    return tableau


# ---------------------------------------------------------------- à partir des parties analysées
def tranche(parties):
    """Les indicateurs de base, sur n'importe quelle liste de parties analysées."""
    return dict(_resultats([p['r'] for p in parties]), prec=moyenne([p['moi']['prec'] for p in parties if p['moi']['prec'] is not None]),
                graves=moyenne([fautes_graves(p) for p in parties]))


def sortie(parties):
    """Tes chances de gagner après 10 coups, en moyenne, selon ta couleur."""
    return {camp: moyenne([p['m'][min(19, len(p['m']) - 1)]['v'] for p in parties if p['moi']['c'] == c and p['m']], 0) for camp, c in (('blancs', 'w'), ('noirs', 'b'))}


def bilan(parties, cadence, toutes=False):
    """Tout ce que montrent « Mon bilan » et « M'entraîner » dans une cadence, sur tes dernières parties analysées ou sur toutes. None si rien n'y est analysé."""
    parties = sorted((p for p in parties if p['disc'] == cadence and p['m']), key=lambda p: p['fin'])[0 if toutes else -FENETRE[cadence]:]
    if not parties:
        return None
    k = 20 if len(parties) >= 40 else max(5, len(parties) // 2)
    b = dict(tranche(parties), du=parties[0]['fin'], au=parties[-1]['fin'], base=parties[-1]['base'], elo=niveau_de(parties))
    b['prec_lui'] = moyenne([p['lui']['prec'] for p in parties if p['lui']['prec'] is not None])
    b['graves_lui'] = moyenne([fautes_graves(p, False) for p in parties])
    b['sortie'] = sortie(parties)
    b['recent'], b['avant'] = dict(tranche(parties[-k:]), taille=min(k, len(parties)), sortie=sortie(parties[-k:])), tranche(parties[:-k])
    b['evolution'] = {'prec': ecart(*([p['moi']['prec'] for p in liste if p['moi']['prec'] is not None] for liste in (parties[:-k], parties[-k:]))),
                      'graves': ecart(*([fautes_graves(p) for p in liste] for liste in (parties[:-k], parties[-k:])))}
    face = {'prec': [p['moi']['prec'] - p['lui']['prec'] for p in parties if None not in (p['moi']['prec'], p['lui']['prec'])], 'graves': [fautes_graves(p) - fautes_graves(p, False) for p in parties]}
    b['face_a_lui'] = {cle: ecart([0] * len(ecarts), ecarts) for cle, ecarts in face.items()}
    b['lab'] = {q: _pour_cent_coups(parties, q) for q in ('moi', 'lui')}
    b['selon'] = _selon_fautes(parties)
    b.update(_fautes(parties))
    b['etude'] = _etude(parties, LEGERE if b['elo'] >= FORT else FAUTE_GRAVE)
    b.update(_occasions(parties))
    b.update(_pendules(parties))
    b['roque'] = {nom: tranche([p for p in parties if any(x['s'].startswith('O-O') for _, x in coups_de(p, True)) == oui]) for nom, oui in (('oui', True), ('non', False))}
    return b


def _pour_cent_coups(parties, qui):
    """Combien de coups de chaque étiquette, sur 100."""
    total = collections.Counter()
    for p in parties:
        total.update(p[qui]['lab'])
    n = sum(total.values())
    return {e: round(100 * v / n, 1) for e, v in total.items()}


def _selon_fautes(parties):
    """[[nom, victoires, nulles, défaites]] selon ton nombre de fautes graves dans la partie."""
    groupes = [[0, 0, 0] for _ in range(4)]
    for p in parties:
        groupes[min(3, fautes_graves(p))]['VND'.index(p['r'])] += 1
    return [[nom] + g for nom, g in zip(('Aucune', '1 faute', '2 fautes', '3 ou plus'), groupes) if sum(g)]


def exemple(p, k, x):
    """Une faute à rejouer : le demi-coup k d'une partie, tel que la page l'affiche."""
    return {'g': p['id'], 'k': k, 'f': x.get('f') or _position(p, k), 'c': x['u'], 's': x['s'], 'l': x['c'], 'r': x.get('r'), 'rs': x.get('rs'), 'b': x.get('b'), 'bs': x.get('bs'),
            'n': p['moi']['c'] == 'b', 'x': x['x'], 'fam': FAMILLE[x['k']], 't': TITRES[x['k']], 'o': p['m'][k - 1]['u'] if k else None,
            'no': k // 2 + 1, 'fin': p['fin'], 'adv': p['lui']['elo'], 'av': round(x['v'] + x['p']), 'ap': round(x['v'])}


def _position(p, k):
    """La position avant ce demi-coup. Une fiche ne la garde que pour les fautes graves."""
    position = Position()
    for x in p['m'][:k]:
        position = position.jouer(position.lire_uci(x['u']))
    return position.fen()


def _etude(parties, seuil):
    """Tes fautes à partir de ce nombre de points perdus : combien, de quel type, à quel moment, et la question qui les aurait évitées."""
    moments, familles, questions = {a: [] for _, a in PHASES}, collections.Counter(), collections.Counter()
    for p in parties:
        for _, x in coups_de(p, True):
            faute = x['p'] >= seuil and 'k' in x      # un coup théorique, ou bon au premier regard, n'est pas une faute
            moments[x['a']].append(faute)
            if faute:
                familles[FAMILLE[x['k']]] += 1
                questions[x['q']] += 1
    return {'seuil': seuil, 'n': sum(map(sum, moments.values())), 'phases': [[nom, round(100 * sum(moments[a]) / len(moments[a]), 1) if moments[a] else 0] for nom, a in PHASES],
            'fragile': _fragile(list(moments.values())), 'familles': {f: familles[f] for f in FAMILLES}, 'questions': [questions[i] for i in range(5)]}


def _fragile(phases):
    """[la phase où tu fautes vraiment plus que dans les deux autres, ton taux, celui du reste de la partie], ou None. phases : pour chacune, chaque coup est-il une faute ?"""
    taux = [sum(coups) / len(coups) if coups else 0 for coups in phases]
    pire = taux.index(max(taux))
    reste = [faute for i, coups in enumerate(phases) if i != pire for faute in coups]
    if ecart(reste, phases[pire], 2.1) > 0:      # la pire des trois s'écarte toujours un peu : il en faut davantage
        return [pire, round(100 * taux[pire], 1), round(100 * sum(reste) / len(reste), 1)]


def _fautes(parties):
    """Tes fautes graves : chaque exemple, sa punition et ton temps de réflexion."""
    graves, exemples = _etude(parties, FAUTE_GRAVE), []
    temps, temps_faute, punitions = [], [], []
    for p in parties:
        for k, x in coups_de(p, True):
            if x['t'] is not None:
                temps.append(x['t'])
            if x['p'] < FAUTE_GRAVE or 'k' not in x:
                continue
            if x['t'] is not None:
                temps_faute.append(x['t'])
            if x.get('rs'):
                punitions.append('x' in x['rs'] or x['rs'][-1] in '+#')
            exemples.append(exemple(p, k, x))
    exemples.sort(key=lambda e: (e['fin'], e['k']), reverse=True)
    vus = collections.Counter()
    gardes = [e for e in exemples if not vus.update([e['fam']]) and vus[e['fam']] <= EXEMPLES]
    return {'phases': graves['phases'], 'familles': graves['familles'], 'questions': graves['questions'], 'nfautes': graves['n'], 'exemples': gardes,
            'punitions': [sum(punitions), len(punitions)], 'tcoup': mediane(temps), 'tfaute': mediane(temps_faute)}


def niveau_de(parties):
    """Ton Elo dans la plus récente de ces parties."""
    return max(parties, key=lambda p: p['fin'])['moi']['elo']


def gagnant(elo):
    """Les chances de gagner à partir desquelles une partie était presque dans ta poche. Plus tu es fort, moins il te faut d'avance pour gagner :
    85 % autour de 600 Elo, 75 % autour de 1500, 65 % au-delà de 2300. Ces chances sont celles de Stockfish, qui ne connaît pas ton niveau."""
    return max(65, min(90, 5 * round((91 - elo / 100) / 5)))


def echappee(p, seuil):
    """Une partie perdue ou nulle que tu avais presque gagnée : combien de coups ont été joués avant la dernière position où tu avais encore toutes ces chances,
    et où c'est à toi de jouer. None si elle ne t'a pas échappé."""
    noir, m = p['moi']['c'] == 'b', p['m']
    return None if p['r'] == 'V' else max((k for k in range(DIXIEME, len(m) + 1) if k % 2 == noir and m[k - 1]['v'] >= seuil), default=None)


def _occasions(parties):
    """Parties presque gagnées qui t'ont échappé, positions perdues gagnées, et fautes graves de l'adversaire bien punies."""
    def creux(p):      # tes moins bonnes chances, deux coups de suite
        return min([max(a['v'], b['v']) for a, b in zip(p['m'], p['m'][1:])] or [100])

    reponses = [x['p'] < 10 for p in parties for k, x in coups_de(p, True) if k and p['m'][k - 1]['p'] >= FAUTE_GRAVE]
    seuil = gagnant(niveau_de(parties))
    gachees = [p['r'] for p in parties if echappee(p, seuil) is not None]
    return {'gagnant': seuil, 'gachees': len(gachees), 'rendus': gachees.count('D') + gachees.count('N') / 2, 'sauvees': sum(creux(p) <= 20 for p in parties if p['r'] == 'V'),
            'punies': [sum(reponses), len(reponses)]}


def _pendules(parties):
    """Ce qui reste aux pendules à la fin (médiane), [toi, lui], dans tes victoires puis dans tes défaites. Et tes défaites au temps."""
    def reste(p, moi):
        return next((x['h'] for _, x in reversed(coups_de(p, moi)) if x['h'] is not None), None)

    def restes(resultat):
        choisies = [p for p in parties if p['r'] == resultat]
        return [mediane([reste(p, moi) for p in choisies if reste(p, moi) is not None]) for moi in (True, False)]

    return {'pendule_v': restes('V'), 'pendule_d': restes('D'), 'au_temps': sum(p['r'] == 'D' and p['comment'] == 'au temps' for p in parties)}
