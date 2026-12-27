"""« Mon ouverture » : ce que tu joues vraiment, ce que ça donne, et ce qui revient trop souvent. Tout est déduit de tes parties.

Un répertoire écrit à la main (clé « ouv » de conseils.json) passe avant celui-ci. Il a la même forme.
"""
import collections

from .analyse import DEBUTANT
from .echecs import Position
from .explications import fr
from .stats import moyenne, niveau_de, pourcent

RECENTES = 100      # parties étudiées, par couleur : assez pour être sûr, assez peu pour suivre tes changements
MINIMUM = 5         # en dessous, on ne peut rien dire d'une couleur
OUVERTURE = 20      # demi-coups où l'on cherche les fautes qui reviennent


def repertoire(historique, parties, livre):
    """Le répertoire complet, ou None s'il n'y a pas assez de parties."""
    camps = {}
    for camp, couleur in (('blancs', 'w'), ('noirs', 'b')):
        jouees = [h for h in historique if h['couleur'] == couleur and not h['exclu'] and len(h['debut'].split()) >= 4][-RECENTES:]
        jouees = [h for h in jouees if len(livre.noms_en_route(h['debut'].split())) == len(h['debut'].split())]      # sans les coups injouables
        if len(jouees) >= MINIMUM:
            recentes = {h['id'] for h in jouees}
            camps[camp] = _camp(jouees, [p for p in parties if p['id'] in recentes], livre, couleur == 'w')
    if not camps:
        return None
    noms = list(dict.fromkeys(c['nom'].split(',')[0] for c in camps.values()))
    return dict(camps, titre='Ton ouverture : ' + ' et '.join(noms), depuis='Dernières parties classées',
                groupes={'deja': 'Les lignes que tu joues déjà', 'apprendre': 'Les lignes à apprendre', 'piege': 'Les fautes de tes adversaires'},
                texte=['Voici ce que tu joues vraiment, d’après tes parties les plus récentes. Les fautes qui reviennent et les bons coups viennent de celles que Stockfish a analysées.'])


def _camp(jouees, analysees, livre, blancs):
    debuts = [h['debut'].split() for h in jouees]
    fautes, cadeaux = _recurrences(analysees, blancs)
    nom = _nom(debuts, livre, blancs)
    camp = 'les Blancs' if blancs else 'les Noirs'
    return {'nom': nom, 'nomLong': 'Avec %s : %s' % (camp, nom[:1].lower() + nom[1:]), 'texte': _presentation(debuts, analysees, livre, blancs),
            'placeTitre': 'Tes premiers coups' if blancs else 'Tes premiers coups contre 1.%s' % fr(_principal(debuts)), 'place': _habitudes(debuts, blancs),
            'lignes': _connues(jouees, debuts, livre, blancs) + _a_apprendre(fautes) + _cadeaux(cadeaux),
            'errTitre': 'À corriger avec ' + camp, 'err': _a_corriger(analysees, fautes)}


def reponses(historique, parties, couleur, sans, coups):
    """Ce que tes adversaires ont joué dans la position où mènent ces coups, quand tu avais cette couleur : {coup en SAN ou en UCI: nombre de fois}.
    Les mêmes coups sont donnés deux fois : en SAN pour l'historique, qui ne garde que les dix premiers, et en UCI pour les parties analysées."""
    return _suites(_debuts(historique, couleur, len(sans)), sans, Position.lire_san) or _suites(
        ([x['u'] for x in p['m'][:len(coups) + 1]] for p in parties.values() if p.get('compte', True) and p['moi']['c'] == couleur and len(p['m']) > len(coups)),
        coups, Position.lire_uci)


def voisines(historique, couleur, sans):
    """Ce qu'ils ont joué quand ils avaient fait les mêmes coups, et toi aussi, sauf un. De quoi leur ressembler dans une position que tu n'as jamais eue."""
    moi, n, suites = 'wb'.index(couleur), len(sans), collections.Counter()
    miens, siens = [collections.Counter(map(_nu, sans[i::2])) for i in (moi, 1 - moi)]
    for debut in _debuts(historique, couleur, n):
        if collections.Counter(map(_nu, debut[1 - moi:n:2])) == siens and sum((miens - collections.Counter(map(_nu, debut[moi:n:2]))).values()) <= 1:
            suites[debut[n]] += 1
    return suites


def _debuts(historique, couleur, n):
    """Tes débuts de partie avec cette couleur, s'ils comptent plus de n demi-coups."""
    return [debut for debut in (h['debut'].split() for h in historique if h['couleur'] == couleur and not h['exclu']) if len(debut) > n]


def _nu(coup):
    """Le nom d'un coup change avec l'ordre : Cge2 ou Ce2, Fb5 ou Fb5+. Ici, non."""
    return coup[0] + coup.rstrip('+#')[-2:] if coup[0] in 'NBRQK' else coup.rstrip('+#')


def _suites(debuts, coups, lire):
    """Compte ce qui a été joué juste après ces coups, ou après les mêmes dans un autre ordre, quand il mène à la même position."""
    def position(ordre):
        p = Position()
        for coup in ordre:
            p = p.jouer(lire(p, coup))
        return p.cle()

    n, camps, suites, meme = len(coups), [sorted(map(_nu, coups[i::2])) for i in (0, 1)], collections.Counter(), {tuple(coups): True}
    for debut in debuts:
        ordre = tuple(debut[:n])
        if ordre not in meme:
            possible = all(_nu(coup) in camps[i % 2] for i, coup in enumerate(ordre)) and [sorted(map(_nu, ordre[i::2])) for i in (0, 1)] == camps
            try:
                meme[ordre] = possible and position(ordre) == position(coups)
            except ValueError:      # une partie illisible
                meme[ordre] = False
        if meme[ordre]:
            suites[debut[n]] += 1
    return suites


# ---------------------------------------------------------------- ce que tu joues
def _nom(debuts, livre, blancs):
    """Le nom le plus précis que porte au moins une partie sur quatre, juste après un de tes coups."""
    nombre, rang = collections.Counter(), {}
    for debut in debuts:
        noms = livre.noms_en_route(debut)[0 if blancs else 1::2]
        for i, nom in enumerate(dict.fromkeys(n for n in noms if n)):
            nombre[nom] += 1
            rang[nom] = max(i, rang.get(nom, 0))
    frequents = [n for n in nombre if nombre[n] >= .25 * len(debuts)]
    return max(frequents, key=lambda n: (rang[n], nombre[n])) if frequents else 'Plusieurs débuts'


def _principal(debuts):
    """Le premier coup le plus fréquent."""
    return collections.Counter(d[0] for d in debuts).most_common(1)[0][0]


def _presentation(debuts, analysees, livre, blancs):
    if blancs:
        premiers = collections.Counter(d[0] for d in debuts).most_common(2)
        t = ['Tu commences par <b>1.%s</b> dans %d %% de tes parties%s.' % (
            fr(premiers[0][0]), pourcent(premiers[0][1], len(debuts)),
            ', et par 1.%s dans %d %%' % (fr(premiers[1][0]), pourcent(premiers[1][1], len(debuts))) if len(premiers) > 1 and premiers[1][1] >= .1 * len(debuts) else '')]
    else:
        t = []
        for premier, _ in collections.Counter(d[0] for d in debuts).most_common(2):
            reponses = collections.Counter(d[1] for d in debuts if d[0] == premier)
            total = sum(reponses.values())
            if total >= MINIMUM:
                san, n = reponses.most_common(1)[0]
                nom = livre.nom([premier, san])
                t.append('Contre 1.%s, tu réponds <b>1...%s</b> dans %d %% des cas%s.' % (fr(premier), fr(san), pourcent(n, total), ' (%s)' % nom if nom else ''))
    chances = [p['m'][min(19, len(p['m']) - 1)]['v'] for p in analysees if p['m']]
    if len(chances) >= MINIMUM:
        t.append('Après 10 coups, il te reste en moyenne <b>%d %%</b> de chances de gagner.' % moyenne(chances, 0))
    return t


def _habitudes(debuts, blancs):
    """Tes cinq premiers coups les plus fréquents, dans ta suite principale."""
    if not blancs:
        principal = _principal(debuts)
        debuts = [d for d in debuts if d[0] == principal]
    etapes = []
    for i in range(0 if blancs else 1, 10, 2):
        joues = collections.Counter(d[i] for d in debuts if len(d) > i)
        if sum(joues.values()) < MINIMUM:
            break
        choix = ['%s (%d %%)' % (fr(san), pourcent(n, sum(joues.values()))) for san, n in joues.most_common(3) if n >= .1 * sum(joues.values())]
        etapes.append(['%s coup' % ('%de' % (i // 2 + 1) if i > 1 else '1er'), ', '.join(choix) or 'Jamais deux fois le même.'])
    return etapes


def _connues(jouees, debuts, livre, blancs):
    """Tes suites les plus fréquentes, une par réponse courante de l'adversaire."""
    arbre = collections.Counter(tuple(d[:n]) for d in debuts for n in range(1, len(d) + 1))
    if blancs:
        tien = max((s for s in arbre if len(s) == 1), key=arbre.get)
        branches = [s for s in arbre if len(s) == 2 and s[:1] == tien]
    else:
        branches = []
        for premier in (s for s in arbre if len(s) == 1):
            branches.append(max((s for s in arbre if len(s) == 2 and s[:1] == premier), key=arbre.get))
    lignes = []
    for branche in sorted(branches, key=lambda s: -arbre[s])[:4]:
        if arbre[branche] < max(3, .04 * len(debuts)):
            continue
        suite = branche
        while True:
            enfants = [s for s in arbre if len(s) == len(suite) + 1 and s[:-1] == suite and arbre[s] >= 3]
            if not enfants:
                break
            suite = max(enfants, key=arbre.get)
        resultats = [h['resultat'] for h, d in zip(jouees, debuts) if tuple(d[:2]) == branche]
        lignes.append({'k': 'deja', 't': 'Contre 1%s%s' % ('...' if blancs else '.', fr(branche[1 if blancs else 0])),
                       'f': '%d parties, %d %% de victoires' % (len(resultats), pourcent(resultats.count('V'), len(resultats))),
                       'm': _commenter(suite, arbre, livre, blancs, len(debuts)), 'p': 'Au-delà, tes parties se séparent.'})
    return lignes


def _commenter(suite, arbre, livre, blancs, total):
    p, coups, dernier, noms = Position(), [], None, livre.noms_en_route(suite)
    for i, san in enumerate(suite):
        coup = p.lire_san(san)
        ici, avant = arbre[suite[:i + 1]], arbre[suite[:i]] if i else total
        texte = ('Tu joues ce coup dans %d %% des cas.' if (i % 2 == 0) == blancs else 'Il joue ce coup dans %d %% des cas.') % pourcent(ici, avant)
        if noms[i] and noms[i] != dernier:
            texte += ' %s.' % noms[i]
            dernier = noms[i]
        coups.append([p.uci(coup), fr(san), texte])
        p = p.jouer(coup)
    return coups


# ---------------------------------------------------------------- ce qui revient dans les parties analysées
def _recurrences(parties, blancs):
    """Les fautes de l'ouverture vues au moins deux fois dans la même position : les tiennes, puis celles de tes adversaires.
    Chaque groupe : [(partie, indice du coup)], la plus récente en dernier."""
    fautes, cadeaux = collections.defaultdict(list), collections.defaultdict(list)
    for partie in sorted(parties, key=lambda q: q['fin']):
        p = Position()
        for k, x in enumerate(partie['m'][:OUVERTURE]):
            if (k % 2 == 0) == blancs:
                if x['p'] >= 5 and 'b' in x and x['c'] != 'theorique':
                    fautes[p.cle(), x['u']].append((partie, k))
            elif x['p'] >= 10 and x['c'] != 'theorique' and k + 1 < len(partie['m']):
                cadeaux[p.cle(), x['u']].append((partie, k))
            p = p.jouer(p.lire_uci(x['u']))

    def triees(groupes):
        repetees = [g for g in groupes.values() if len(g) >= 2]
        return sorted(repetees, key=lambda g: -sum(q['m'][k]['p'] for q, k in g))[:5]

    return triees(fautes), triees(cadeaux)


def _moyenne_perdue(groupe):
    return round(moyenne([q['m'][k]['p'] for q, k in groupe]))


def _numero(k):
    return '%d%s' % (k // 2 + 1, '...' if k % 2 else '.')


def _debut(partie, k):
    return [[x['u'], x['s'], x['x']] for x in partie['m'][:k]]


def _a_apprendre(fautes):
    lignes = []
    for groupe in fautes:
        partie, k = groupe[-1]
        x = partie['m'][k]
        lignes.append({'k': 'apprendre', 't': 'Joue %s%s, pas %s' % (_numero(k), x['bs'], x['s']),
                       'f': 'Vu %d fois, %d points perdus en moyenne' % (len(groupe), _moyenne_perdue(groupe)),
                       'm': _debut(partie, k) + [[x['b'], x['bs'], 'Le meilleur coup selon Stockfish. D’habitude, tu joues %s ici.' % x['s'], 'meilleur']],
                       'p': 'Pourquoi pas %s ? %s' % (x['s'], x['x'])})
    return lignes


def _cadeaux(groupes):
    lignes = []
    for groupe in groupes:
        partie, k = groupe[-1]
        x, y = partie['m'][k], partie['m'][k + 1]
        coup, san = (y['b'], y['bs']) if 'b' in y else (y['u'], y['s'])
        lignes.append({'k': 'piege', 't': 'Il joue %s%s ? Réponds %s' % (_numero(k), x['s'], san), 'f': 'Vu %d fois' % len(groupe),
                       'm': _debut(partie, k) + [[x['u'], x['s'], x['x'], x['c']], [coup, san, 'La meilleure réponse selon Stockfish.', 'meilleur']],
                       'p': 'Sa faute lui coûte %d points de chances de gagner en moyenne.' % _moyenne_perdue(groupe)})
    return lignes


def _a_corriger(parties, fautes):
    """Les habitudes à changer : [titre, explication]"""
    liste = []
    for groupe in fautes[:3]:
        partie, k = groupe[-1]
        x = partie['m'][k]
        liste.append(['Évite %s%s' % (_numero(k), x['s']), 'Vu %d fois. %s' % (len(groupe), x['x'])])
    if len(parties) >= 10:
        debutant = niveau_de(parties) < DEBUTANT

        def tes_coups(p, n):
            return [x for x in p['m'][0 if p['moi']['c'] == 'w' else 1::2]][:n]

        tests = (('Ton roi reste au centre', 'Tu n’as pas roqué au 12e coup dans %d %% de tes parties.', .5, lambda p: not any(x['s'].startswith('O-O') for x in tes_coups(p, 12))),
                 ('Ta dame sort trop tôt', 'Elle bouge avant ton 6e coup dans %d %% de tes parties. Il la chasse en développant ses pièces.', .4, lambda p: any(x['s'][0] == 'D' for x in tes_coups(p, 5))),
                 ('Un pion du bord avance trop tôt', 'Tu joues un pion a ou h avant ton 6e coup dans %d %% de tes parties. Sors d’abord tes pièces.', .5, lambda p: any(x['s'][0] in 'ah' for x in tes_coups(p, 5))))
        for titre, texte, seuil, test in tests:
            longues = [p for p in parties if len(p['m']) >= 24]
            touchees = [p for p in longues if test(p)]
            if longues and len(touchees) >= seuil * len(longues):
                reste = [p for p in longues if p not in touchees]
                gagne, autrement = (pourcent(sum(p['r'] == 'V' for p in l), len(l)) if l else 0 for l in (touchees, reste))
                if not debutant and not (len(reste) >= 5 and gagne <= autrement - 10):
                    continue      # plus haut, de bonnes ouvertures font exprès de ne pas suivre ces principes : seul le résultat compte
                texte = texte % pourcent(len(touchees), len(longues))
                if len(reste) >= 5:
                    texte += ' Tu gagnes alors %d %% de tes parties, contre %d %% autrement.' % (gagne, autrement)
                liste.append([titre, texte])
    return liste


