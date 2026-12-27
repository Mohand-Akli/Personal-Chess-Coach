"""Les phrases du coach : pourquoi un coup est bon ou mauvais, et quel était le meilleur."""
import re

from .echecs import VALEURS, Position, case, nom_case

FAUTES = ('imprecision', 'erreur', 'manque', 'gaffe')
NOMS = {'P': ('pion', False), 'N': ('cavalier', False), 'B': ('fou', False), 'R': ('tour', True), 'Q': ('dame', True), 'K': ('roi', False)}      # nom, féminin
LETTRES = {'N': 'C', 'B': 'F', 'R': 'T', 'Q': 'D', 'K': 'R'}

# Les étiquettes viennent de regards rapides, et ces phrases d'une recherche plus longue. Quand elles se contredisent, la phrase le dit.
AU_PREMIER_REGARD = {'imprecision': 'une imprécision', 'erreur': 'une erreur', 'manque': 'une occasion manquée', 'gaffe': 'une gaffe'}

# La question à se poser avant de jouer, selon le type de faute
QUESTION = {'menace_ignoree': 1, 'capture_ratee': 2, 'mat_rate': 2, 'gain_rate': 2, 'pose_en_prise': 3, 'mauvais_echange': 3, 'defense_oubliee': 3,
            'mat_permis': 4, 'double_attaque': 4, 'tactique_subie': 4, 'roi_expose': 4, 'positionnel': 0}
# À chaque question, trois leçons : pour un débutant (sous 1000), au-dessus, et pour un joueur fort (à partir de 1600).
DEBUTANT, FORT = 1000, 1600
LECONS = {0: ('Quand tu hésites, compare deux coups avant de choisir.',
              'Quand rien n’est attaqué, améliore ta pièce la moins bien placée, et compare deux coups avant de choisir.',
              'Quand rien ne se passe, trouve d’abord ce qu’il veut jouer, puis compare deux plans.'),
          1: ('Avant de jouer, demande-toi ce que son dernier coup attaque.',
              'Avant de jouer, cherche tout ce que son dernier coup change : une attaque, une ligne ouverte, une case abandonnée.',
              'Son dernier coup avait un but : trouve-le avant de revenir à ton plan.'),
          2: ('Avant de jouer, passe en revue tes échecs et tes prises.',
              'Avant de jouer, passe en revue tes échecs, tes prises et tes menaces, et calcule chacun deux coups plus loin.',
              'Calcule tes coups forcés jusqu’au bout, même ceux qui ont l’air de donner une pièce.'),
          3: ('Avant de lâcher la pièce, regarde qui peut la prendre et ce qu’elle protégeait.',
              'Avant de lâcher la pièce, compte ceux qui attaquent et ceux qui défendent, sur sa nouvelle case et sur l’ancienne.',
              'Recompte chaque échange jusqu’à la dernière prise, et vérifie ce que ta pièce défendait.'),
          4: ('Avant de jouer, cherche son meilleur échec et sa meilleure prise après ton coup.',
              'Avant de jouer, cherche sa réponse la plus gênante, et ce que tu joueras ensuite.',
              'Avant de jouer, cherche sa meilleure ressource contre ton idée, pas seulement la réponse que tu attends.')}


def rang(elo):
    """Le texte à choisir parmi les trois : 0 pour un débutant, 1 au-dessus, 2 pour un joueur fort."""
    return (elo >= DEBUTANT) + (elo >= FORT)


# ---------------------------------------------------------------- petits outils de langue
def fr(san):
    """Notation française : C cavalier, F fou, T tour, D dame, R roi."""
    return re.sub('[NBRQK]', lambda m: LETTRES[m[0]], san or '')


def piece(p, qui):
    """piece('Q', 'ton') -> 'ta dame'"""
    nom, feminin = NOMS[p.upper()]
    return ({'ton': 'ta', 'son': 'sa'}[qui] if feminin else qui) + ' ' + nom


def accord(p, mot):
    return mot + 'e' * NOMS[p.upper()][1]


def le(p):
    return 'la' if NOMS[p.upper()][1] else 'le'


def elle(p):
    return 'elle' if NOMS[p.upper()][1] else 'il'


def maj(phrase):
    return phrase[:1].upper() + phrase[1:]


def numero(x):
    return '%d%s' % (x['no'], '.' if x['blancs'] else '...')


def suite(no, blancs, sans):
    """'12.Fxf7+ Rxf7 13.Cg5+'"""
    mots = []
    for i, san in enumerate(sans):
        mots.append('%d.%s' % (no, fr(san)) if blancs else '%d...%s' % (no, fr(san)) if i == 0 else fr(san))
        no += not blancs
        blancs = not blancs
    return ' '.join(mots)


def suite_adverse(x, n):
    """Les n premiers coups qui répondent au coup x."""
    return suite(x['no'] + (not x['blancs']), not x['blancs'], x['reponse'][:n])


# ---------------------------------------------------------------- matériel
def bilan_materiel(fen, ucis, blancs, n):
    """Points gagnés (ou perdus) par un camp après ces coups."""
    p = Position(fen)
    avant = p.materiel(blancs) - p.materiel(not blancs)
    for uci in ucis[:n]:
        p = p.jouer(p.lire_uci(uci))
    return p.materiel(blancs) - p.materiel(not blancs) - avant


def bilan_san(p, sans, blancs):
    avant = p.materiel(blancs) - p.materiel(not blancs)
    for san in sans:
        p = p.jouer(p.lire_san(san))
    return p.materiel(blancs) - p.materiel(not blancs) - avant


def entre(a, b):
    """Les cases strictement entre a et b, si elles sont sur une même ligne."""
    dc, dr = (b & 7) - (a & 7), (b >> 3) - (a >> 3)
    if dc and dr and abs(dc) != abs(dr):
        return []
    n = max(abs(dc), abs(dr))
    pas = ((dc > 0) - (dc < 0)) + 8 * ((dr > 0) - (dr < 0))
    return [a + i * pas for i in range(1, n)]


# ---------------------------------------------------------------- pourquoi ce coup perd des chances
def causes(d, k):
    """Les raisons, de la plus parlante à la moins parlante : [{c: type, p: pièce, s: case, ...}]"""
    x = d['coups'][k]
    blancs, p = x['blancs'], Position(x['fen'])
    coup = p.lire_uci(x['uci'])
    n = p.jouer(coup)
    ici, prise = nom_case(coup[1]), p.cases[coup[1]]
    avant, apres = x['avant'], x['apres']
    trouvees = []

    if apres['t'] == 'mate' and 0 < apres['v'] <= 3 and not (avant['t'] == 'mate' and avant['v'] < 0):
        trouvees.append({'c': 'mat_permis', 'n': apres['v']})
    if avant['t'] == 'mate' and 0 < avant['v'] <= 3 and (avant['v'] == 1 or not (apres['t'] == 'mate' and apres['v'] <= 0)):
        trouvees.append({'c': 'mat_rate', 'n': avant['v']})

    if x['reponse_uci']:
        perdue = _piece_perdue(d, k, p, n, coup)
        if perdue:
            trouvees.append(perdue)
        else:
            cibles = _cibles(n, n.lire_uci(x['reponse_uci'][0]), blancs)
            if len(cibles) >= 2:
                trouvees.append({'c': 'double_attaque', 'cibles': cibles[:2]})

    mieux = x['meilleur_uci']
    if mieux and mieux != x['uci'] and p.cases[case(mieux[2:4])] != '.' and p.echange(case(mieux[2:4])) >= 2:
        trouvees.append({'c': 'capture_ratee', 'p': p.cases[case(mieux[2:4])].upper(), 's': mieux[2:4]})
    if not trouvees and x['reponse_uci'] and -bilan_materiel(n.fen(), x['reponse_uci'], blancs, 6) >= 2:
        trouvees.append({'c': 'tactique_subie'})
    if not trouvees and bilan_san(p, x['suite'][:6], blancs) >= 2:
        trouvees.append({'c': 'gain_rate'})
    if not trouvees and (apres['t'] == 'mate' and apres['v'] > 0 or sum('+' in san for san in x['reponse'][:5:2]) >= 2):
        trouvees.append({'c': 'roi_expose'})
    return trouvees or [{'c': 'positionnel'}]


def _piece_perdue(d, k, p, n, coup):
    """La réponse de l'adversaire prend une pièce mal défendue : laquelle, et par quelle inattention ?"""
    x, blancs = d['coups'][k], d['coups'][k]['blancs']
    reponse = x['reponse_uci'][0]
    cible, ici, prise = reponse[2:4], nom_case(coup[1]), p.cases[coup[1]]
    perdue = next(((genre, gain) for c, genre, gain in n.en_prise(blancs) if c == cible), None)
    if not perdue or perdue[1] - (VALEURS[prise.upper()] if prise != '.' else 0) < 2:
        return None
    genre = perdue[0]
    if cible == ici:
        return {'c': 'pose_en_prise' if prise == '.' else 'mauvais_echange', 'p': genre, 's': cible, 'pris': prise}
    if any(c == cible for c, _, _ in p.en_prise(blancs)):      # elle était déjà attaquée avant ce coup
        neuf = ''
        if k:
            avant = Position(d['coups'][k - 1]['fen'])
            if not any(c == cible and gain >= 2 for c, _, gain in avant.en_prise(blancs)):
                nouveaux = set(p.attaquants(case(cible), not blancs)) - set(avant.attaquants(case(cible), not blancs))
                neuf = 'attaque' if nouveaux else 'defenseur'
        return {'c': 'menace_ignoree', 'p': genre, 's': cible, 'neuf': neuf}
    role = ''
    if coup[0] in p.attaquants(case(cible), blancs):
        role = 'protegeait'
    elif coup[0] in entre(case(reponse[:2]), case(cible)):
        role = 'cachait'
    return {'c': 'defense_oubliee', 'p': genre, 's': cible, 'bouge': p.cases[coup[0]], 'role': role}


def _cibles(p, coup, blancs):
    """Les pièces d'un camp que ce coup attaque vraiment, de la plus chère à la moins chère : [(pièce, case)]"""
    n, arrivee, cibles = p.jouer(coup), coup[1], []
    for c in range(64):
        cible = n.cases[c]
        if cible == '.' or cible.isupper() != blancs or arrivee not in n.attaquants(c, not blancs):
            continue
        genre = cible.upper()
        if genre == 'K' or VALEURS[genre] > VALEURS[n.cases[arrivee].upper()] or genre != 'P' and not n.attaquants(c, blancs):
            cibles.append((genre, nom_case(c)))
    return sorted(cibles, key=lambda t: -VALEURS[t[0]])


def raison(d, k, a_sauver=None):
    """Ce que fait le meilleur coup, en quelques mots."""
    x = d['coups'][k]
    if not x['meilleur_uci']:
        return ''
    p, blancs = Position(x['fen']), x['blancs']
    ton, son = ('ton', 'son') if x['moi'] else ('son', 'ton')
    coup = p.lire_uci(x['meilleur_uci'])
    n, jouee, prise = p.jouer(coup), p.cases[coup[0]], p.cases[coup[1]]
    if x['avant']['t'] == 'mate' and x['avant']['v'] > 0:
        return ', mat en %d' % x['avant']['v']
    if prise != '.' and p.echange(coup[1]) >= 2:
        return ', qui gagne %s' % piece(prise, son)
    if jouee.upper() == 'K' and abs(coup[0] - coup[1]) == 2:
        return ', pour mettre %s roi à l’abri' % ton
    menacee = any(c == nom_case(coup[0]) and gain >= 2 for c, _, gain in p.en_prise(blancs))
    if menacee and not any(c == nom_case(coup[1]) for c, _, _ in n.en_prise(blancs)):
        return ', qui sauve %s' % piece(jouee, ton)
    if n.en_echec():
        return ', avec échec'
    if a_sauver and nom_case(coup[0]) != a_sauver[1] and not any(c == a_sauver[1] and gain >= 2 for c, _, gain in n.en_prise(blancs)):
        return ', qui protège %s' % piece(a_sauver[0], ton)
    return ''


# ---------------------------------------------------------------- la phrase affichée sous l'échiquier
def expliquer(d, k):
    """{'texte': la phrase, 'type': le type de faute s'il y en a une}"""
    x = d['coups'][k]
    return {'texte': _bon_coup(d, k)} if x['etiquette'] not in FAUTES else _mauvais_coup(d, k)


def _bon_coup(d, k):
    x, prec = d['coups'][k], d['coups'][k - 1] if k else None
    moi, e = x['moi'], x['etiquette']
    p = Position(x['fen'])
    jouee = piece(p.cases[p.lire_uci(x['uci'])[0]], 'ton' if moi else 'son')
    premier = x['uci'] == x['meilleur_uci']
    if x['san'].endswith('#'):
        return 'Échec et mat.' if moi else 'Il te met échec et mat.'
    if e not in ('theorique', 'force', 'delicat') and x['perte'] >= (10 if e == 'bon' else 5):
        return 'Un bon coup au premier regard, moins bon quand Stockfish cherche plus longtemps. ' + _mauvais_coup(d, k)['texte']
    if e == 'theorique':
        t = 'Coup connu de l’ouverture.'
    elif e == 'force':
        t = 'Le seul coup possible.'
    elif e == 'brillant':
        t = '%s donne%s %s, et c’est %s coup.' % ('Tu' if moi else 'Il', 's' if moi else '', jouee, 'le meilleur' if premier else 'un très bon')
    elif e == 'delicat':
        t = _piege(x, jouee)
    elif e == 'excellent' and x['seul_bon']:
        t = 'Le seul bon coup de la position.' + (' Le suivant, %s, était bien moins fort.' % fr(x['second_san']) if x['second_san'] else '')
    elif e == 'excellent' and prec and prec['perte'] >= 10:
        return 'Le meilleur coup, juste au bon moment : %s.' % ('il vient de se tromper, et tu en profites' if moi else 'tu viens de te tromper, et il en profite')
    elif e == 'excellent':
        t = 'Un très bon coup, au bon moment.'
    elif e == 'meilleur':
        t = ('Le premier choix' if premier else 'Aussi fort que le premier choix') + ' de Stockfish.'
    elif premier:
        t = '%s. En cherchant plus longtemps, Stockfish en fait même son premier choix.' % ('Très bien' if e == 'tres_bien' else 'Correct')
    elif e == 'tres_bien':
        t = 'Aussi bon que le premier choix de Stockfish, ou presque.'
    else:
        t = 'Correct, mais il y avait un peu plus précis.'
    if moi and prec and prec['perte'] >= 20 and e in ('brillant', 'excellent', 'meilleur', 'tres_bien'):
        t += ' Tu punis bien sa faute.'
    return t


def _piege(x, jouee):
    moi, reponse = x['moi'], fr(x['reponse'][0])
    if x['piege'] == 'sacrifice':
        t = ('Tu donnes %s pour lui poser un problème.' if moi else 'Il donne %s pour te poser un problème.') % jouee
    elif x['piege'] == 'mat':
        t = '%s mat au coup suivant.' % ('Tu menaces' if moi else 'Il menace')
    else:
        t = '%s deux pièces à la fois.' % ('Tu attaques' if moi else 'Il attaque')
    if x['refus']:
        t += (' S’il la prend, il se trompe : il doit jouer %s.' if moi else ' Ne la prends pas : il faut jouer %s.') % reponse
    else:
        t += (' Il n’a qu’une bonne réponse : %s.' if moi else ' Tu n’as qu’une bonne réponse : %s.') % reponse
    return t + ' Sans ce piège, %s restait un peu plus précis.' % fr(x['meilleur'])


def _mauvais_coup(d, k):
    x, prec = d['coups'][k], d['coups'][k - 1] if k else None
    moi = x['moi']
    ton, son = ('ton', 'son') if moi else ('son', 'ton')
    mieux, reponse = fr(x['meilleur']), fr(x['reponse'][0]) if x['reponse'] else ''
    regard = 'Au premier regard, %s. En cherchant plus longtemps, Stockfish ' % AU_PREMIER_REGARD.get(x['etiquette'])
    if x['uci'] == x['meilleur_uci']:
        return {'texte': regard + 'ne trouve pas mieux.', 'type': 'positionnel'}
    z = causes(d, k)[0]
    genre, perdue = z['c'], None
    if genre != 'mat_rate' and x['avant']['t'] == x['apres']['t'] == 'mate' and x['avant']['v'] > 0 >= x['apres']['v']:
        return {'texte': '%s un mat, mais plus lent : %s matait en %d.' % ('Tu gardes' if moi else 'Il garde', mieux, x['avant']['v']), 'type': 'mat_rate'}

    if genre == 'mat_permis':
        t = '%s un mat en %d%s %s.' % ('Tu laisses' if moi else 'Il te laisse', z['n'], ' :' if z['n'] == 1 else ', qui commence par', reponse)
    elif genre == 'mat_rate':
        t = '%s un mat en %d : %s.' % ('Tu rates' if moi else 'Il rate', z['n'], suite(x['no'], x['blancs'], x['suite'][:min(5, 2 * z['n'] - 1)]))
    elif genre == 'pose_en_prise':
        p = Position(x['fen'])
        preneur = p.jouer(p.lire_uci(x['uci'])).cases[case(x['reponse_uci'][0][:2])]
        t = '%s arrive en %s, où %s peut %s prendre : %s.' % (maj(piece(z['p'], ton)), z['s'], piece(preneur, son), le(z['p']), reponse)
    elif genre == 'mauvais_echange':
        t = ('Tu prends %s en %s, mais tu y laisses %s : %s.' if moi else 'Il prend %s en %s, mais il y laisse %s : %s.') % (
            piece(z['pris'], son), z['s'], piece(z['p'], ton), reponse)
    elif genre == 'menace_ignoree':
        perdue = (z['p'], z['s'])
        if z['neuf']:
            t = '%s %s%s' % ('son coup' if moi else 'ton coup', numero(prec), fr(prec['san']))
            if z['neuf'] == 'attaque':
                t = '%s attaquait %s en %s.' % (maj(t), piece(z['p'], ton), z['s'])
            else:
                t = 'Après %s, %s en %s n’était plus %s.' % (t, piece(z['p'], ton), z['s'], accord(z['p'], 'protégé'))
            t += ' %s ne l’a%s pas vu : %s.' % ('Tu' if moi else 'Il', 's' if moi else '', reponse)
        else:
            t = '%s en %s était déjà %s, et %s pas : %s.' % (
                maj(piece(z['p'], ton)), z['s'], accord(z['p'], 'attaqué'), 'tu ne réagis' if moi else 'il ne réagit', reponse)
    elif genre == 'defense_oubliee':
        perdue = (z['p'], z['s'])
        gardien = piece(z['bouge'], ton)
        if z['role'] == 'protegeait':
            t = '%s protégeait %s en %s. En partant, %s %s laisse sans défense : %s.' % (
                maj(gardien), piece(z['p'], ton), z['s'], elle(z['bouge']), le(z['p']), reponse)
        elif z['role'] == 'cachait':
            t = '%s cachait %s en %s. En partant, %s ouvre la ligne : %s.' % (maj(gardien), piece(z['p'], ton), z['s'], elle(z['bouge']), reponse)
        else:
            t = 'Après ce coup, %s en %s se retrouve en prise : %s.' % (piece(z['p'], ton), z['s'], reponse)
    elif genre == 'double_attaque':
        (p1, c1), (p2, c2) = z['cibles']
        if p1 == 'K':
            t = '%s fait échec et attaque aussi %s en %s.' % (reponse, piece(p2, ton), c2)
        else:
            t = '%s attaque en même temps %s en %s et %s en %s.' % (reponse, piece(p1, ton), c1, piece(p2, ton), c2)
    elif genre == 'capture_ratee':
        if moi:
            t = '%s en %s était à prendre : %s.' % (maj(piece(z['p'], 'son')), z['s'], mieux)
        else:
            t = 'Il pouvait prendre %s en %s : %s.' % (piece(z['p'], 'ton'), z['s'], mieux)
    elif genre == 'tactique_subie':
        t = '%s du matériel par force : %s.' % ('Il gagne' if moi else 'Tu peux gagner', suite_adverse(x, 3))
    elif genre == 'gain_rate':
        t = '%s gagner du matériel : %s.' % ('Tu pouvais' if moi else 'Il pouvait', suite(x['no'], x['blancs'], x['suite'][:5]))
    elif genre == 'roi_expose':
        t = '%s roi est trop exposé : %s lance l’attaque (%s).' % (maj(ton), reponse, suite_adverse(x, 5))
    elif x['chances0'] < 20:
        t = '%s position était déjà perdue, et %s l’aggrave encore.' % ('Ta' if moi else 'Sa', suite_adverse(x, 1) or 'ce coup')
    elif x['perte'] < 2 and x['etiquette'] in FAUTES:
        return {'texte': regard + 'le trouve presque aussi bon que %s.' % mieux, 'type': genre}
    else:
        t = 'Après %s, %s chances de gagner tombent de %d %% à %d %%.' % (
            suite_adverse(x, 1) or 'ce coup', 'tes' if moi else 'ses', round(x['chances0']), round(x['chances1']))

    if mieux and genre not in ('capture_ratee', 'mat_rate', 'gain_rate') and x['meilleur_uci'] != x['uci']:
        pourquoi = raison(d, k, perdue)
        t += ' Il fallait jouer %s%s.' % (mieux, pourquoi) if x['etiquette'] in FAUTES[1:] else ' %s%s était plus précis.' % (mieux, pourquoi and pourquoi + ',')
    return {'texte': t, 'type': genre}


# ---------------------------------------------------------------- le résumé de la partie
def fin_contraire(d, vue):
    """Quand le résultat ne vient pas de l'échiquier : la phrase qui l'explique, sinon None."""
    if d['resultat'] == 'win' and vue[-1] <= 35:
        return {'resigned': 'Il a abandonné alors que ta position était perdue.', 'timeout': 'Ta position était perdue quand sa pendule est tombée.',
                'abandoned': 'Ta position était perdue quand il a quitté la partie.'}.get(d['resultat_lui'])
    if vue[-1] >= 65:
        return {'resigned': 'Tu as abandonné alors que tu étais mieux que lui.', 'timeout': 'Tu étais mieux que lui quand ta pendule est tombée.',
                'abandoned': 'La partie s’est arrêtée alors que tu étais mieux que lui.'}.get(d['resultat'])


def bilan(d, k, vue, ligne):
    """Le titre, le résumé et la leçon du moment décisif, joué au coup k. « ligne » : ce coup, dans la fiche."""
    x, gagne, au_temps = d['coups'][k], d['resultat'] == 'win', d['resultat'] == 'timeout'
    contraire, question = fin_contraire(d, vue), ligne.get('q', 0)
    b = {'resume': ligne['x']}
    if contraire and gagne:
        b['tete'], b['resume'] = 'Ta faute à retenir.', contraire + ' ' + ligne['x']
    elif contraire:
        b['tete'], b['resume'] = 'Ce qui a décidé la partie.', contraire
        if au_temps and x['duree']:
            b['resume'] += ' Tu as passé %d secondes sur ce coup, ton plus long de la partie.' % round(x['duree'])
    if contraire and not gagne and not au_temps:
        b['lecon'] = 'N’abandonne pas trop tôt : compte d’abord les pièces des deux camps.'
    elif au_temps and vue[-1] >= 40:
        b['lecon'] = 'Surveille ta pendule : c’est elle qui a décidé la partie.'
    else:
        b['lecon'] = LECONS[question if x['moi'] or question != 1 else 2][rang(d['elo'])]
    return b
