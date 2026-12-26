"""Analyse d'une partie avec Stockfish : évaluations, étiquettes et précision, sur le modèle de chess.com.

« analyser » rend une analyse complète, coup par coup. « fiche » en tire la forme compacte que la page affiche
et que le disque garde. Les phrases viennent d'explications.py.
"""
import collections
import math
import re
import statistics

from . import chesscom, explications, moteur
from .echecs import VALEURS, Position, lire_pgn, nom_case
from .explications import bilan_materiel, fr

NULLES = ('agreed', 'repetition', 'stalemate', 'insufficient', '50move', 'timevsinsufficient')
# Dans l'ordre du tableau de chess.com : Brillant, Excellent, Délicat, Théorique, Meilleur, Très bien, Bon, Imprécision, Erreur, Manqué, Gaffe
ETIQUETTES = ('brillant', 'excellent', 'delicat', 'theorique', 'meilleur', 'tres_bien', 'bon', 'imprecision', 'erreur', 'manque', 'gaffe')      # et « force »
REGLES = 3      # à augmenter quand la façon de donner les étiquettes change : les parties analysées avant sont alors proposées à refaire
FAUTE_GRAVE = 20      # points de chances de gagner perdus en un seul coup
DEBUTANT = 1000       # sous cet Elo, chess.com est plus généreux : un fou contre deux pions compte déjà comme un sacrifice
FINS = {'checkmated': 'par échec et mat', 'resigned': 'par abandon', 'timeout': 'au temps', 'abandoned': 'par abandon de partie',
        'stalemate': 'par pat', 'repetition': 'par répétition', 'agreed': 'par accord', 'insufficient': 'faute de matériel',
        '50move': 'par la règle des 50 coups', 'timevsinsufficient': 'au temps, sans matériel pour mater'}


# ---------------------------------------------------------------- évaluations
def chances(e):
    """Chances de gagner (%) du camp au trait. Formule publique de Lichess."""
    return 100 * points(e, .00368208)


def points(e, raideur):
    """Points attendus (de 0 à 1) du camp au trait. Plus la raideur est grande, plus un même avantage pèse."""
    if e['t'] == 'mate':
        return 1.0 if e['v'] > 0 else 0.0
    return 1 / (1 + math.exp(-raideur * max(-1500, min(1500, e['v']))))


def raideur_de(elo):
    """chess.com adapte cette courbe au niveau du joueur, sans la publier : plus il est fort, plus un même avantage pèse.
    Réglée sur 453 coups qu'il a étiquetés autour de 550 Elo (c'est alors celle de « chances ») et sur le tableau d'une partie entre un 1169 et un 2900."""
    return .0037 + .0033 * max(0, min(1, ((elo or 1000) - 1000) / 2000))


def points_perdus(x, raideur):
    """Points attendus que le coup fait perdre. Le premier choix de Stockfish ne perd jamais rien."""
    if x['uci'] == x['meilleur_uci']:
        return 0
    return max(0, points(x['avant'], raideur) - 1 + points(x['apres'], raideur))


def resultat(d):
    """V, N ou D : le résultat du joueur suivi."""
    return 'V' if d['resultat'] == 'win' else 'N' if d['resultat'] in NULLES else 'D'


# ---------------------------------------------------------------- analyse
def analyser(partie, pseudo, livre, progres=lambda fait, total: None, noeuds=(60000, 250000)):
    """Analyse une partie telle que chess.com la donne, par étapes : web.mener évalue les positions qu'elle demande, et rend l'analyse.
    « noeuds » : effort par position, puis pour les coups qui semblent mauvais."""
    moi = 'white' if partie['white']['username'].lower() == pseudo.lower() else 'black'
    lui = 'black' if moi == 'white' else 'white'
    positions, joues = [Position()], []
    for san, pendule in lire_pgn(partie['pgn']):
        coup = positions[-1].lire_san(san)
        joues.append((san, positions[-1].uci(coup), pendule))
        positions.append(positions[-1].jouer(coup))
    ucis, n = [uci for _, uci, _ in joues], len(positions)
    avance = {'fait': 0, 'total': int(n * 1.35)}

    def avancer():
        avance['fait'] += 1
        progres(min(avance['fait'], avance['total'] - 1), avance['total'])

    def evaluer(lesquelles, effort, variantes):
        """Les évaluations de ces positions, par numéro. Stockfish n'a rien à dire de la dernière si c'est un mat ou un pat."""
        utiles = [k for k in lesquelles if k < n - 1 or positions[k].legaux()]
        recues = dict(zip(utiles, (yield [(ucis[:k], effort, variantes) for k in utiles], avancer)))
        return {k: recues.get(k) or [{'t': 'mate' if positions[k].en_echec() else 'cp', 'v': 0, 'pv': []}] for k in lesquelles}

    rapide = yield from evaluer(range(n), noeuds[0], 2)
    # Un coup qui semble perdre au moins 7 points est vérifié plus en profondeur, avant et après.
    doutes = [k for k in range(n - 1) if chances(rapide[k][0]) - (100 - chances(rapide[k + 1][0])) >= 7]
    avance['total'] = avance['fait'] + 2 * len(doutes) + 1
    avant = yield from evaluer(doutes, noeuds[1], 2)
    apres = yield from evaluer([k + 1 for k in doutes], noeuds[1], 1)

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
                          pendule=pendule, duree=duree))
    d = {'url': partie['url'], 'fin': partie['end_time'], 'controle': partie['time_control'], 'genre': partie['time_class'], 'classee': partie['rated'],
         'moi': moi, 'elo': partie[moi]['rating'], 'elo_lui': partie[lui]['rating'], 'lui': partie[lui]['username'],
         'resultat': partie[moi]['result'], 'resultat_lui': partie[lui]['result'], 'ouverture': partie.get('eco', '').split('/')[-1], 'coups': coups}
    etiqueter(d, livre)
    progres(avance['total'], avance['total'])
    return d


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
    """Donne son étiquette à chaque coup, comme chess.com : d'abord ce qu'il coûte, puis les coups rares qui méritent mieux (ou un regard de plus)."""
    coups = d['coups']
    sans = [x['san'] for x in coups]
    theorie, d['nom'] = livre.longueur(d['ouverture'], sans), livre.nom(sans)
    for k, x in enumerate(coups):
        p = Position(x['fen'])
        coup = p.lire_uci(x['uci'])
        prec = coups[k - 1] if k else None
        premier = x['uci'] == x['meilleur_uci']
        elo = d['elo' if x['moi'] else 'elo_lui'] or 1000
        r = raideur_de(elo)
        if premier:
            x['perte'] = 0      # le premier choix de Stockfish n'est jamais une faute
        x['seul'] = len(p.legaux()) == 1
        if k < theorie or x['seul']:
            x['etiquette'] = 'theorique' if k < theorie else 'force'
            continue

        e = 'meilleur' if premier else face_au_mat(x, r) or selon_la_perte(x, prec, r)
        w0, w1, cadeau = points(x['avant'], r), 1 - points(x['apres'], r), points_perdus(prec, r) if prec else 0
        prise = p.cases[coup[1]] != '.'
        reprise = bool(prec and prise and prec['uci'][2:4] == x['uci'][2:4] and 'x' in prec['san'])
        autre = x['second'] if premier else x['avant']      # ce que valait la position sans ce coup
        if e in ('meilleur', 'tres_bien') and autre:
            sans_lui = points(autre, r)
            x['seul_bon'] = w0 - sans_lui >= .3 and w0 > .1
            punition = cadeau >= .1 and prec['etiquette'] != 'manque' and w1 >= .4      # l'adversaire vient de se tromper, et le coup en profite
            if w1 >= .45 and not deja_gagne(sans_lui, w0) and sacrifice(p, coup, 1 if elo < DEBUTANT else 2):
                e = 'brillant'
            elif premier and not reprise and (x['seul_bon'] or punition):
                e = 'excellent'
        elif e in ('bon', 'imprecision') and not reprise and w1 >= .3 and delicat(coups, k, r):
            e = 'delicat'
        x['etiquette'] = e


def selon_la_perte(x, prec, raideur):
    """Les règles que publie chess.com, en points attendus perdus : très bien sous 0,02, bon sous 0,05, imprécision sous 0,10, erreur sous 0,20, gaffe au-delà.
    Une gaffe perd aussi du matériel ou permet un mat. « Manqué » : l'adversaire vient de se tromper, et le coup laisse passer cette chance sans perdre plus d'un pion.
    Seul le premier choix de Stockfish est « meilleur » : un coup aussi bon est « très bien »."""
    perdus, cadeau = points_perdus(x, raideur), points_perdus(prec, raideur) if prec else 0
    avant, apres = x['avant'], x['apres']
    if avant['t'] != apres['t']:
        perdus = max(perdus, .02)      # un mat apparaît ou disparaît : au mieux, un bon coup
    if perdus >= .1 and cadeau >= .08 and bilan_materiel(x['fen'], [x['uci']] + x['reponse_uci'][:3], x['blancs'], 4) > -2:
        return 'manque'
    if perdus >= .2:
        return 'gaffe' if coute(x) else 'erreur'
    if perdus >= .1:
        return 'erreur'
    if avant['t'] == apres['t'] == 'cp' and -1500 <= avant['v'] <= -200 and avant['v'] + apres['v'] >= 100:
        return 'erreur'      # déjà perdu ou presque, et le coup coûte encore l'équivalent d'un pion
    return 'imprecision' if perdus >= .05 else 'bon' if perdus >= .02 else 'tres_bien'


def face_au_mat(x, raideur):
    """L'étiquette d'un coup que Stockfish ne joue pas en premier, quand un mat forcé est en vue, ou None. C'est la distance du mat qui compte alors : la tenir est très bien,
    mater plus lentement ou être maté plus vite est bon. Laisser filer un mat en 3 ou moins est manqué, le permettre dans une position perdue est une erreur."""
    avant, apres = (e['v'] if e['t'] == 'mate' else None for e in (x['avant'], x['apres']))      # positif : le camp au trait mate, 0 : il est mat
    if avant and apres is not None and (apres <= 0 if avant > 0 else apres > 0):      # le même camp mate, avant comme après
        tenu = -apres < avant if avant > 0 else apres >= -avant
        return 'tres_bien' if tenu else 'manque' if avant == 1 else 'bon'
    if avant and 0 < avant <= 3:
        return 'manque'
    if avant is None and apres and 0 < apres <= 3 and points(x['avant'], raideur) < .2:
        return 'erreur'
    return None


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


def delicat(coups, k, raideur):
    """« Délicat » : pas le meilleur coup, mais un vrai piège. Soit l'adversaire n'a qu'une bonne réponse, soit il a tort de prendre la pièce offerte.
    Ni un recul, ni la même idée que le meilleur coup. Très rare, comme sur chess.com."""
    x = coups[k]
    p = Position(x['fen'])
    coup = p.lire_uci(x['uci'])
    avance = (coup[1] >> 3) - (coup[0] >> 3)
    if p.en_echec() or (avance if p.blancs else -avance) < 0 or k + 1 >= len(coups) or not coups[k + 1]['second']:
        return False
    piege, reponse = menace(p, coup), coups[k + 1]
    if not piege or menace(p, p.lire_uci(x['meilleur_uci'])):
        return False
    seule = points(reponse['avant'], raideur) - points(reponse['second'], raideur) >= .15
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
    notes = [math.exp(-7 * points_perdus(x, .0016)) for x in entiers]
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
    if x['meilleur_uci'] and x['meilleur_uci'] != x['uci'] and x['etiquette'] != 'meilleur':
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
