"""Analyse d'une partie avec Stockfish : évaluations, étiquettes et précision, sur le modèle de chess.com.

« analyser » rend une analyse complète, coup par coup. « fiche » en tire la forme compacte que la page affiche
et que le disque garde. Les phrases viennent d'explications.py.
"""
import collections
import itertools
import math
import re
import statistics

from . import chesscom, explications, moteur
from .echecs import VALEURS, Position, lire_pgn, nom_case
from .explications import bilan_materiel, fr

NULLES = ('agreed', 'repetition', 'stalemate', 'insufficient', '50move', 'timevsinsufficient')
# Dans l'ordre du tableau de chess.com : Brillant, Excellent, Délicat, Théorique, Meilleur, Très bien, Bon, Imprécision, Erreur, Manqué, Gaffe
ETIQUETTES = ('brillant', 'excellent', 'delicat', 'theorique', 'meilleur', 'tres_bien', 'bon', 'imprecision', 'erreur', 'manque', 'gaffe')      # et « force »
GRAVITE = {'brillant': 0, 'excellent': 0, 'meilleur': 0, 'tres_bien': 1, 'bon': 2, 'imprecision': 3, 'erreur': 4, 'manque': 4.5, 'gaffe': 5}
REGLES = 4      # à augmenter quand la façon de donner les étiquettes change : les parties analysées avant sont alors proposées à refaire
# Les regards qui donnent les étiquettes : l'effort par position, le nombre de variantes, et le sens (-1 : de la fin de la partie vers le début).
# L'aperçu de chess.com cherche très peu, et change d'une ouverture à l'autre de la même partie. Une recherche profonde s'en éloigne ; plusieurs recherches
# légères et différentes, qui votent, s'en approchent autant qu'il se ressemble à lui-même.
REGARDS = ('depth 8', 3, -1), ('nodes 5000', 3, 1), ('depth 7', 3, -1), ('depth 8', 2, 1), ('nodes 3000', 2, -1), ('depth 7', 2, -1)
FAUTE_GRAVE = 20      # points de chances de gagner perdus en un seul coup
DEBUTANT = 1000       # sous cet Elo, chess.com est plus généreux : un fou contre deux pions compte déjà comme un sacrifice
FINS = {'checkmated': 'par échec et mat', 'resigned': 'par abandon', 'timeout': 'au temps', 'abandoned': 'par abandon de partie',
        'stalemate': 'par pat', 'repetition': 'par répétition', 'agreed': 'par accord', 'insufficient': 'faute de matériel',
        '50move': 'par la règle des 50 coups', 'timevsinsufficient': 'au temps, sans matériel pour mater'}


# ---------------------------------------------------------------- évaluations
def chances(e):
    """Chances de gagner (%) du camp au trait. Formule publique de Lichess."""
    return 100 * points(e, .00368208, 1500)


def points(e, raideur, plafond=math.inf):
    """Points attendus (de 0 à 1) du camp au trait. Plus la raideur est grande, plus un même avantage pèse. Au-delà du plafond, il ne pèse pas davantage."""
    if e['t'] == 'mate':
        return 1.0 if e['v'] > 0 else 0.0
    return 1 / (1 + math.exp(-raideur * max(-plafond, min(plafond, e['v']))))


def points_perdus(x, raideur, plafond=math.inf):
    """Points attendus que le coup fait perdre."""
    return max(0, points(x['avant'], raideur, plafond) - 1 + points(x['apres'], raideur, plafond))


def raideur_de(elo):
    """chess.com adapte cette courbe au niveau du joueur, sans la publier : plus il est fort, plus un même avantage pèse.
    Réglée sur 421 aperçus de 260 parties autour de 600 Elo. Plus haut, c'est une estimation."""
    return .0023 * 1.05 ** (((elo or 1000) - 600) / 100)


def resultat(d):
    """V, N ou D : le résultat du joueur suivi."""
    return 'V' if d['resultat'] == 'win' else 'N' if d['resultat'] in NULLES else 'D'


# ---------------------------------------------------------------- analyse
def analyser(partie, pseudo, livre, progres=lambda fait, total: None, noeuds=(60000, 250000)):
    """Analyse une partie telle que chess.com la donne, par étapes : web.mener évalue les positions qu'elle demande, et rend l'analyse.
    « noeuds » : effort par position, puis pour les coups qui semblent mauvais. Cette évaluation sert aux explications et à la précision, et les regards aux étiquettes."""
    moi = 'white' if partie['white']['username'].lower() == pseudo.lower() else 'black'
    lui = 'black' if moi == 'white' else 'white'
    positions, joues = [Position()], []
    for san, pendule in lire_pgn(partie['pgn']):
        coup = positions[-1].lire_san(san)
        joues.append((san, positions[-1].uci(coup), pendule))
        positions.append(positions[-1].jouer(coup))
    ucis, n = [uci for _, uci, _ in joues], len(positions)
    regard = 1 + n // 12      # le temps que prend un regard : celui d'une douzième des évaluations
    avance = {'fait': 0, 'total': int(n * 1.35) + regard * len(REGARDS)}

    def avancer(demande):
        avance['fait'] += regard if isinstance(demande, moteur.Parcours) else 1
        progres(min(avance['fait'], avance['total'] - 1), avance['total'])

    def evaluer(lesquelles, effort, variantes, regards=()):
        """Ce que voit chaque regard, puis les évaluations de ces positions, par numéro. Stockfish n'a rien à dire de la dernière si c'est un mat ou un pat."""
        utiles = [k for k in lesquelles if k < n - 1 or positions[k].legaux()]
        parcours = [moteur.Parcours([ucis[:k] for k in utiles[::sens]], limite, nombre) for limite, nombre, sens in regards]
        recues = yield parcours + [(ucis[:k], effort, variantes) for k in utiles], avancer
        vues = [dict(zip(utiles[::sens], recue)) for (_, _, sens), recue in zip(regards, recues)] + [dict(zip(utiles, recues[len(regards):]))]
        return [{k: vue.get(k) or [{'t': 'mate' if positions[k].en_echec() else 'cp', 'v': 0, 'pv': []}] for k in lesquelles} for vue in vues]

    *regards, rapide = yield from evaluer(range(n), noeuds[0], 2, REGARDS)
    # Un coup qui semble perdre au moins 7 points est vérifié plus en profondeur, avant et après.
    doutes = [k for k in range(n - 1) if chances(rapide[k][0]) - (100 - chances(rapide[k + 1][0])) >= 7]
    avance['total'] = avance['fait'] + 2 * len(doutes) + 1
    avant, = yield from evaluer(doutes, noeuds[1], 2)
    apres, = yield from evaluer([k + 1 for k in doutes], noeuds[1], 1)

    base, _, ajout = partie['time_control'].partition('+')
    base, ajout = float(base) if base.isdigit() else 0, float(ajout or 0)
    pendules, coups = {True: base, False: base}, []
    for k, (san, uci, pendule) in enumerate(joues):
        blancs = k % 2 == 0
        duree = None
        if pendule is not None and base:
            duree = round(max(0, pendules[blancs] - pendule + ajout), 1)
            pendules[blancs] = pendule
        coups.append(dict(decrire(k, blancs == (moi == 'white'), san, uci, positions[k], avant.get(k, rapide[k]), positions[k + 1], apres.get(k + 1, rapide[k + 1])),
                          pendule=pendule, duree=duree, regards=[voir(r[k], r[k + 1]) for r in regards]))
    d = {'url': partie['url'], 'fin': partie['end_time'], 'controle': partie['time_control'], 'genre': partie['time_class'], 'classee': partie['rated'],
         'moi': moi, 'elo': partie[moi]['rating'], 'elo_lui': partie[lui]['rating'], 'lui': partie[lui]['username'],
         'resultat': partie[moi]['result'], 'resultat_lui': partie[lui]['result'], 'ouverture': partie.get('eco', '').split('/')[-1], 'coups': coups}
    etiqueter(d, livre)
    progres(avance['total'], avance['total'])
    return d


def voir(suites, reponses):
    """Ce qu'un regard retient d'un coup : ce que Stockfish dit de la position où il est joué, puis de celle d'après."""
    return {'avant': suites[0], 'second': suites[1] if len(suites) > 1 else None, 'apres': reponses[0], 'meilleur_uci': (suites[0]['pv'] or [None])[0]}


def decrire(k, mien, san, uci, p, suites, n, reponses):
    """Le demi-coup numéro k : p est la position où il est joué, n celle d'après, « suites » et « reponses » ce que Stockfish dit des deux."""
    e0, e1, second = suites[0], reponses[0], suites[1] if len(suites) > 1 else None
    w0, w1 = chances(e0), 100 - chances(e1)
    return {'no': k // 2 + 1, 'blancs': k % 2 == 0, 'moi': mien, 'san': san, 'uci': uci, 'fen': p.fen(), 'pendule': None, 'duree': None,
            'avant': {'t': e0['t'], 'v': e0['v']}, 'apres': {'t': e1['t'], 'v': e1['v']},      # évaluations, pour le camp au trait
            'chances0': round(w0, 1), 'chances1': round(w1, 1), 'perte': round(max(0, w0 - w1), 1),
            'meilleur': (en_san(p, e0['pv'], 1) or [None])[0], 'meilleur_uci': (e0['pv'] or [None])[0], 'suite': en_san(p, e0['pv']),
            'reponse': en_san(n, e1['pv']), 'reponse_uci': e1['pv'][:8],
            'second': {'t': second['t'], 'v': second['v']} if second else None, 'second_san': (en_san(p, second['pv'], 1) or [None])[0] if second else None}


def en_san(p, ucis, n=8):
    sans = []
    for uci in ucis[:n]:
        coup = p.lire_uci(uci)
        sans.append(p.san(coup))
        p = p.jouer(coup)
    return sans


# ---------------------------------------------------------------- étiquettes
def etiqueter(d, livre):
    """Donne son étiquette à chaque coup, comme l'aperçu que chess.com montre en fin de partie. Chaque regard juge le coup, puis ils votent (voir « repartir »).
    Un coup essayé sur l'échiquier n'a pas de regards : son évaluation décide seule."""
    coups, votes, profondes = d['coups'], {}, {}
    sans = [x['san'] for x in coups]
    theorie, d['nom'] = livre.longueur(d['ouverture'], sans), livre.nom(sans)
    for k, x in enumerate(coups):
        p, prec = Position(x['fen']), coups[k - 1] if k else None
        coup = p.lire_uci(x['uci'])
        if x['uci'] == x['meilleur_uci']:
            x['perte'] = 0      # le premier choix de Stockfish n'est jamais une faute
        x['seul'] = len(p.legaux()) == 1
        if k < theorie or x['seul']:
            x['etiquette'] = 'theorique' if k < theorie else 'force'
            continue
        elo, sien = (d['elo' if x['moi'] == mien else 'elo_lui'] or 1000 for mien in (True, False))
        reprise = bool(prec and p.cases[coup[1]] != '.' and prec['uci'][2:4] == x['uci'][2:4] and 'x' in prec['san'])
        offre = sacrifice(p, coup, 1 if elo < DEBUTANT else 2)

        def juge(vu, avant):
            return juger(vu, x['uci'], raideur_de(elo), points_perdus(avant, raideur_de(sien)) if avant else 0, reprise, offre)
        profondes[k] = juge(x, prec)
        votes[k] = collections.Counter(map(juge, x['regards'], prec['regards'] if prec else itertools.repeat(None)) if 'regards' in x else [profondes[k]])
    for mien in (True, False):
        siens = [k for k in votes if coups[k]['moi'] == mien]
        for k, e in zip(siens, repartir([votes[k] for k in siens], [profondes[k] for k in siens])):
            coups[k]['etiquette'] = 'delicat' if e in ('bon', 'imprecision') and delicat(coups, k) else e
            coups[k]['seul_bon'] = coups[k]['uci'] == coups[k]['meilleur_uci'] and seul_bon(coups[k], raideur_de(1000))


def repartir(votes, profondes):
    """L'étiquette de chaque coup d'un joueur. Les regards votent : le nombre de chacune est celui qu'ils comptent en moyenne, arrondi. Donner à chaque coup
    sa plus votée les pencherait tous du même côté. Reste à choisir les coups qui la reçoivent : ceux où elle a le plus de voix, et où elle est la plus proche
    de l'avis de la recherche profonde."""
    total, nombre = sum(votes, collections.Counter()), sum(votes[0].values()) if votes else 1
    places = {e: n // nombre for e, n in total.items()}
    for e in sorted(total, key=lambda e: (-(total[e] % nombre), ETIQUETTES.index(e)))[:len(votes) - sum(places.values())]:
        places[e] += 1
    valeur = [{e: (v[e] / nombre or -1) - abs(GRAVITE[e] - GRAVITE[profonde]) / 2 for e in places} for v, profonde in zip(votes, profondes)]
    donnees = [None] * len(votes)
    du_meilleur_au_pire = sorted(range(len(votes)), key=lambda k: sum(GRAVITE[e] * n for e, n in votes[k].items()))
    for k, e in zip(du_meilleur_au_pire, (e for e in sorted(places, key=GRAVITE.get) for _ in range(places[e]))):
        donnees[k] = e
    encore = True
    while encore:      # deux coups échangent leurs étiquettes, tant que l'ensemble y gagne
        encore = False
        for i, j in itertools.combinations(range(len(votes)), 2):
            a, b = donnees[i], donnees[j]
            if valeur[i][b] + valeur[j][a] > valeur[i][a] + valeur[j][b] + 1e-9:
                donnees[i], donnees[j], encore = b, a, True
    return donnees


def juger(vu, uci, raideur, cadeau, reprise, offre):
    """L'étiquette qu'un regard donne à un coup. « cadeau » : les points attendus que l'adversaire vient de perdre. « reprise » : le coup reprend la pièce
    qui vient de prendre. « offre » : il donne une pièce."""
    premier = uci == vu['meilleur_uci']
    e = 'meilleur' if premier else face_au_mat(vu) or selon_la_perte(vu, points_perdus(vu, raideur), cadeau)
    if e in ('meilleur', 'tres_bien') and offre and brille(vu, premier):
        return 'brillant'
    if premier and not reprise and vu['second'] and (seul_bon(vu, raideur) or cadeau >= .15 and points(vu['avant'], raideur) >= .5):
        return 'excellent'
    return e


def seul_bon(vu, raideur):
    """Le deuxième choix de Stockfish est-il bien moins fort que le premier, dans une position qui se joue encore ?"""
    ici = points(vu['avant'], raideur)
    return bool(vu['second']) and ici >= .4 and ici - points(vu['second'], raideur) >= .12


def selon_la_perte(vu, perdus, cadeau):
    """Les règles que publie chess.com, en points attendus perdus : très bien sous 0,02, bon sous 0,05, imprécision sous 0,10, erreur sous 0,20, gaffe au-delà.
    « Manqué » : l'adversaire vient de se tromper, et le coup laisse passer cette chance."""
    avant, apres = vu['avant'], vu['apres']
    if perdus >= .1 and cadeau >= .12:
        return 'manque'
    if perdus >= .1:
        return 'gaffe' if perdus >= .2 else 'erreur'
    if avant['t'] == apres['t'] == 'cp' and -2000 <= avant['v'] <= -400 and avant['v'] + apres['v'] >= 200:
        return 'erreur'      # déjà perdu, et le coup coûte encore l'équivalent de deux pions
    return 'imprecision' if perdus >= .05 else 'bon' if perdus >= .02 else 'tres_bien'


def face_au_mat(vu):
    """L'étiquette d'un coup que Stockfish ne joue pas en premier, quand un mat forcé est en vue, ou None. C'est alors la distance du mat qui compte :
    mater au plus vite, ou être maté le plus tard possible, vaut le premier choix. Laisser passer un mat en 1, ou filer un mat en 3 ou moins, est manqué."""
    avant, apres = (e['v'] if e['t'] == 'mate' else None for e in (vu['avant'], vu['apres']))      # positif : le camp au trait mate, 0 : il est mat
    if avant and avant > 0:
        if apres is not None and apres <= 0:
            return 'meilleur' if -apres < avant else 'manque' if avant == 1 else 'bon'
        return 'manque' if avant <= 3 else None
    if avant and apres and apres > 0:
        return 'meilleur' if apres >= -avant else 'tres_bien' if apres == -avant - 1 else 'bon'
    return None


def brille(vu, premier):
    """Un sacrifice est brillant si la position reste jouable après lui, et si la partie n'était pas déjà gagnée sans lui."""
    autre = vu['second'] if premier else vu['avant']
    return bool(autre) and 100 - chances(vu['apres']) >= 45 and not deja_gagne(chances(autre) / 100, chances(vu['avant']) / 100)


def coute(x):
    """Le coup perd-il du matériel, ou laisse-t-il un mat, une fois la suite de Stockfish jouée ?"""
    if x['apres']['t'] == 'mate' and x['apres']['v'] > 0:
        return True
    return bilan_materiel(x['fen'], [x['uci']] + x['reponse_uci'][:5], x['blancs'], 6) <= -1


def deja_gagne(sans_lui, avec_lui):
    """La partie était-elle gagnée même sans ce coup ? Dès 0,91 point attendu, oui, sauf si le coup réduit encore de moitié ce qui restait à craindre."""
    return sans_lui >= .955 or sans_lui >= .91 and 1 - avec_lui > (1 - sans_lui) / 2


def sacrifice(p, coup, cout=2):
    """La pièce jouée (pas un pion) peut être prise, et l'échange coûte au moins ce nombre de points."""
    n = p.jouer(coup)
    prise = VALEURS[p.cases[coup[1]].upper()] if p.cases[coup[1]] != '.' else 0
    return coup[2] is None and bool(n.legaux()) and any(
        c == nom_case(coup[1]) and genre != 'P' and gain - prise >= cout for c, genre, gain in n.en_prise(p.blancs))


def mat_en_un(p):
    return any(n.en_echec() and not n.legaux() for n in map(p.jouer, p.legaux()))


def menace(p, coup):
    """Le piège que tend un coup : 'sacrifice', 'mat' (au coup suivant), 'fourchette' (deux cibles à la fois), ou '' s'il n'en tend pas."""
    if sacrifice(p, coup):
        return 'sacrifice'
    n, arrivee = p.jouer(coup), coup[1]
    if not n.en_echec() and mat_en_un(n.passer()) and not mat_en_un(p):
        return 'mat'
    piece, cibles = n.cases[arrivee], 0
    if not any(c == nom_case(arrivee) for c, _, _ in n.en_prise(p.blancs)):
        for c in range(64):
            cible = n.cases[c]
            if cible == '.' or cible.isupper() == p.blancs or cible.upper() == 'P' or arrivee not in n.attaquants(c, p.blancs):
                continue
            if cible.upper() == 'K' or VALEURS[cible.upper()] > VALEURS[piece.upper()] or not n.attaquants(c, not p.blancs):
                cibles += 1
    return 'fourchette' if cibles >= 2 else ''


def delicat(coups, k):
    """« Délicat » : pas le meilleur coup, mais un vrai piège. Soit l'adversaire n'a qu'une bonne réponse, soit il a tort de prendre la pièce offerte.
    Ni un recul, ni la même idée que le meilleur coup. Très rare, comme sur chess.com."""
    x = coups[k]
    p = Position(x['fen'])
    coup = p.lire_uci(x['uci'])
    avance, prec = (coup[1] >> 3) - (coup[0] >> 3), coups[k - 1] if k else None
    if 100 - chances(x['apres']) < 30 or prec and p.cases[coup[1]] != '.' and prec['uci'][2:4] == x['uci'][2:4] and 'x' in prec['san']:
        return False
    if p.en_echec() or (avance if p.blancs else -avance) < 0 or k + 1 >= len(coups) or not coups[k + 1]['second']:
        return False
    piege, reponse = menace(p, coup), coups[k + 1]
    if not piege or menace(p, p.lire_uci(x['meilleur_uci'])):
        return False
    seule = chances(reponse['avant']) - chances(reponse['second']) >= 15
    prises = (reponse['meilleur_uci'][2:4], (reponse['second_san'] or '').rstrip('+#')[-2:])
    refus = piege == 'sacrifice' and nom_case(coup[1]) not in prises
    if not seule and not refus:
        return False
    x['piege'], x['refus'] = piege, refus
    return True


# ---------------------------------------------------------------- précision et notes
def grande_echelle(e):
    """L'évaluation telle qu'un Stockfish complet la donnerait : chess.com s'en sert pour la précision, et du Lite pour l'aperçu de fin de partie."""
    return e if e['t'] == 'mate' else {'t': 'cp', 'v': moteur.vers_complet(e['v'])}


def exactitude(coups):
    """Précision d'une liste de coups, de 0 à 100. chess.com garde sa formule secrète : celle-ci est réglée sur ses précisions officielles,
    de 100 à 3400 Elo (209 parties, 4 points d'écart en moyenne). Un coup forcé ne compte pas."""
    entiers = [dict(x, avant=grande_echelle(x['avant']), apres=grande_echelle(x['apres'])) for x in coups if not x['seul']]
    notes = [math.exp(-7 * (0 if x['uci'] == x['meilleur_uci'] else points_perdus(x, .0016, 1500))) for x in entiers]
    return round(max(0, 100 - 198 * (1 - statistics.mean(notes))), 1) if notes else None


def precision(d):
    """La précision des deux joueurs. Rien pour une partie de moins de deux coups chacun."""
    return {q: exactitude([x for x in d['coups'] if x['moi'] == mien]) if len(d['coups']) >= 4 else None for q, mien in (('moi', True), ('lui', False))}


def classement(prec, elo, autre):
    """Niveau montré dans la partie. Estimation : chess.com ne publie pas son calcul. On part du niveau moyen des deux joueurs,
    et chaque point de précision au-dessus de l'habitude à ce niveau vaut 30 points d'Elo."""
    if prec is None:
        return None
    niveau = (elo + autre) / 2
    return max(100, round((niveau + 30 * (prec - 52.1 - .0138 * niveau)) / 50) * 50)


RUBRIQUES = ('ouverture', 'tactique', 'strategie', 'finale')
NOTES = ((91, 'excellent'), (86, 'meilleur'), (82, 'tres_bien'), (55, 'bon'), (41, 'imprecision'), (24, 'erreur'), (0, 'gaffe'))


def rubriques(coups):
    """Une étiquette par rubrique, d'après la précision des coups concernés. Estimation, là aussi."""
    groupes = {r: [] for r in RUBRIQUES}
    for x in coups:
        if phase(x) != 'milieu':
            groupes[phase(x)].append(x)
        if x['etiquette'] != 'theorique':
            groupes['tactique' if re.search('[x+#=]', x['meilleur'] or '') or coute(x) else 'strategie'].append(x)
    notes = {r: exactitude(l) for r, l in groupes.items()}
    return {r: None if n is None else next(e for seuil, e in NOTES if n >= seuil) for r, n in notes.items()}


def phase(x):
    """'ouverture' (10 premiers coups), 'milieu' ou 'finale' (peu de pièces)."""
    reste = sum(VALEURS[c.upper()] for c in Position(x['fen']).cases if c.upper() in 'NBRQ')
    return 'finale' if reste <= 26 else 'ouverture' if x['no'] <= 10 else 'milieu'


# ---------------------------------------------------------------- moment décisif
def vue_joueur(d):
    """Chances de gagner du joueur suivi, après chaque demi-coup."""
    return [x['chances1'] if x['moi'] else 100 - x['chances1'] for x in d['coups']]


def moment_decisif(d):
    """L'indice du coup qui a fait basculer la partie : la dernière fois où elle a changé de camp pour de bon."""
    coups, r, vue = d['coups'], resultat(d), vue_joueur(d)
    if not coups:
        return None
    indices = range(len(coups))
    if r == 'N':
        return max(indices, key=lambda k: coups[k]['perte'])
    contraire = explications.fin_contraire(d, vue)
    if contraire and r == 'D':      # la pendule ou un abandon trop rapide ont décidé, pas l'échiquier
        return max((k for k in indices if coups[k]['moi']), key=lambda k: (coups[k]['duree'] or 0) if d['resultat'] == 'timeout' else k, default=None)
    fautif = (r == 'D') != bool(contraire)      # le camp dont la position a craqué : True pour le joueur suivi
    tenait = [k for k in indices if (vue[k] if fautif else 100 - vue[k]) >= 40]
    apres = [k for k in indices[tenait[-1] + 1 if tenait else 0:] if coups[k]['moi'] == fautif]
    grosses = [k for k in apres if coups[k]['perte'] >= 10]
    if grosses:
        return grosses[0]
    return max((k for k in indices if coups[k]['moi'] == fautif), key=lambda k: coups[k]['perte'], default=None)


# ---------------------------------------------------------------- mise en forme
def note(x):
    """Évaluation après le coup, du point de vue des Blancs, comme sur chess.com : '+1,3', '-0,4', 'M2', '#'."""
    e, signe = x['apres'], -1 if x['blancs'] else 1
    if e['t'] == 'mate':
        return '#' if e['v'] == 0 else ('' if e['v'] * signe > 0 else '-') + 'M%d' % abs(e['v'])
    valeur = e['v'] * signe / 100
    return ('%+.1f' % valeur).replace('.', ',') if abs(valeur) >= .05 else '0,0'


def ligne(d, k):
    """Un coup, tel que la page l'affiche : ses champs sont décrits dans « fiche »."""
    x, e = d['coups'][k], explications.expliquer(d, k)
    c = {'u': x['uci'], 's': fr(x['san']), 'c': x['etiquette'], 'v': round(vue_joueur(d)[k], 1), 'e': note(x), 'p': x['perte'],
         'h': x['pendule'], 't': x['duree'], 'x': e['texte'], 'a': phase(x)[0]}
    if 'type' in e:
        c['k'], c['q'] = e['type'], explications.QUESTION[e['type']]
    if x['meilleur_uci'] and x['meilleur_uci'] != x['uci'] and (x['perte'] >= 5 or x['etiquette'] not in ('brillant', 'excellent', 'meilleur')):
        c['b'], c['bs'] = x['meilleur_uci'], fr(x['meilleur'])
    if x['reponse_uci'] and x['perte'] >= 5:
        c['r'], c['rs'] = x['reponse_uci'][0], fr(x['reponse'][0])
    if x['perte'] >= FAUTE_GRAVE:
        c['f'] = x['fen']
    return c


def fiche(d, pseudo, compte=True, lecture=None, officiel=None):
    """La partie analysée, sous la forme que la page affiche.
    lecture : commentaire écrit à la main {k, resume, lecon} (facultatif). officiel : précisions de chess.com, si la partie y a été analysée.

    Chaque coup est un petit dictionnaire : u coup (UCI), s coup en français, c étiquette, v chances du joueur suivi après le coup, e évaluation,
    p points de chances perdus, h pendule, t durée, x explication, a phase (o, m, f), k type de faute, q question à se poser, b et bs meilleur coup,
    r et rs réponse de l'adversaire, f position avant une faute grave."""
    coups, vue, r = d['coups'], vue_joueur(d), resultat(d)
    prec = precision(d)
    if officiel:
        prec = {'moi': officiel[d['moi']], 'lui': officiel['black' if d['moi'] == 'white' else 'white']}
    lignes = [ligne(d, k) for k in range(len(coups))]

    def camp(q, mien):
        siens = [x for x in coups if x['moi'] == mien]
        return {'prec': prec[q], 'lab': dict(collections.Counter(x['etiquette'] for x in siens if x['etiquette'] != 'force')), 'clas': classement(prec[q], d['elo'], d['elo_lui']),
                'rub': rubriques(siens), 'nom': pseudo if mien else d['lui'], 'elo': d['elo'] if mien else d['elo_lui']}

    base = d['controle'].split('+')[0]
    f = {'regles': REGLES, 'id': chesscom.identifiant(d), 'url': d['url'], 'fin': d['fin'], 'disc': chesscom.CADENCES[d['genre']],
         'cadence': chesscom.cadence(d['controle']), 'base': int(base) if base.isdigit() else 0, 'compte': bool(compte and d['classee']), 'lu': bool(lecture),
         'moi': dict(camp('moi', True), c=d['moi'][0]), 'lui': camp('lui', False), 'off': bool(officiel), 'r': r,
         'comment': FINS.get(d['resultat_lui'] if r == 'V' else d['resultat'], ''), 'nom': d['nom'], 'm': lignes}
    k = moment_decisif(d)
    if lecture:
        k = lecture.get('k', k)
    if k is not None:
        f['dec'], f['fen'] = k, coups[k]['fen']
        f.update({'resume': lecture['resume'], 'lecon': lecture['lecon']} if lecture else explications.bilan(d, k, vue, lignes[k]))
    return f
