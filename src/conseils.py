"""Les conseils que le coach écrit à partir de tes chiffres, sans intelligence artificielle : chaque phrase suit une règle simple.
Dès ta première visite, ils partent de tes résultats. Tes parties analysées y ajoutent tes fautes, tes questions et tes objectifs.

Un fichier conseils.json écrit à la main, dans le dossier du joueur, passe avant ces textes. Il a la même forme.
"""
import math

from .analyse import FAUTE_GRAVE
from .explications import DEBUTANT, FORT, LECONS, maj, rang

SURES, NETTE = 5, 3      # fautes à partir desquelles un défaut se confirme : en tout, et de cette sorte
PREMIERES, ASSEZ = 3, 10      # parties analysées avant de parler de tes fautes, puis avant d'en tirer un grand titre ou une force
COMBIEN = {'bullet': 2, 'blitz': 3, 'rapide': 4}      # questions à te poser avant chaque coup : le temps manque en bullet
EN_LETTRES = {2: 'deux', 3: 'trois', 4: 'quatre'}
PLUS_VITE = 'Joue plus vite les coups évidents : reprise, échec à parer, pièce à sauver.'
JUSQU_AU_BOUT = 'Reste jusqu’au bout : il peut encore se tromper.'
# Comment tu perds, avec les mots de chess.com : le nôtre, la part de tes défaites qui mérite un conseil, et ce conseil.
FINS = {'abandoned': ('en quittant la partie', .2, JUSQU_AU_BOUT), 'timeout': ('au temps', .3, PLUS_VITE),
        'checkmated': ('par échec et mat', .5, 'Avant de jouer, cherche quel échec il pourra te faire.'),
        'resigned': ('par abandon', .4, 'N’abandonne pas trop tôt : à ce niveau, on se trompe jusqu’à la fin.')}

QUESTIONS = {1: 'Que vient d’attaquer son dernier coup ?', 2: 'Est-ce que j’ai un échec ou une prise ?',
             3: 'Qui peut prendre ma pièce, et que protégeait-elle ?', 4: 'Quel échec ou quelle prise aura-t-il après mon coup ?'}
DEFAUT = {'menace': ('regarde d’abord ses menaces', 'tu ne vois pas la menace de son dernier coup'),
          'cadeau': ('tu passes à côté de gains', 'une pièce, une combinaison ou un mat était là, et tu joues autre chose'),
          'prise': ('tu donnes trop de pièces', 'tu poses une pièce sur une case attaquée, ou tu retires ce qui la protégeait'),
          'tactique': ('ses tactiques te coûtent cher', 'une fourchette, une attaque double ou une suite forcée te prend du matériel'),
          'roi': ('ton roi reste trop exposé', 'tu laisses un mat court ou une attaque directe contre ton roi'),
          'position': ('ta position s’abîme peu à peu', 'rien ne tombe tout de suite, mais tes chances chutent')}
# Trois textes à chaque fois : pour un débutant (sous 1000), au-dessus, et pour un joueur fort (à partir de 1600).
EXERCICES = {'menace': ('Des exercices de défense : avant de chercher ton coup, dis à voix haute ce que son dernier coup menace.',
                        'Des exercices de défense : trouve d’abord sa menace, puis compare deux façons d’y répondre.',
                        'Des exercices de défense dans des positions difficiles : trouve sa menace, puis la réponse qui te laisse le plus de jeu.'),
             'cadeau': ('Dix exercices tactiques par jour, sur le thème des pièces sans défense et des mats en un ou deux coups.',
                        'Dix exercices tactiques par jour, avec des combinaisons de deux ou trois coups.',
                        'Cinq exercices tactiques difficiles par jour : calcule toute la suite avant de jouer le premier coup.'),
             'prise': ('Dix exercices tactiques par jour, sur le thème des pièces sans défense et de la défense détournée.',
                       'Dix exercices tactiques par jour, sur le thème du clouage et de la défense qu’on échange ou qu’on chasse.',
                       'Cinq exercices tactiques difficiles par jour, avec plusieurs prises de suite : compte-les jusqu’à la dernière.'),
             'tactique': ('Dix exercices tactiques par jour, sur le thème de la fourchette, du clouage et de l’attaque double.',
                          'Dix exercices tactiques par jour, sur le thème de l’enfilade, de l’attaque à la découverte et de l’échec double.',
                          'Cinq exercices tactiques difficiles par jour, à la place de celui qui se défend : trouve ce que l’autre prépare.'),
             'roi': ('Dix exercices tactiques par jour, sur le thème des mats en un, deux et trois coups.',
                     'Dix exercices tactiques par jour, sur le thème des mats en deux, trois et quatre coups.',
                     'Cinq attaques sur le roi par jour, avec un sacrifice à calculer jusqu’au mat.'),
             'position': ('Une partie commentée par semaine, dans ton ouverture, pour voir où vont les pièces.',
                          'Une partie commentée par semaine, dans ton ouverture : à chaque coup, cherche quelle pièce est la moins bien placée.',
                          'Une partie de grand maître par semaine, dans ton ouverture : devine chaque coup avant de le voir.')}
FINALES = ('Les mats de base, avec la dame puis avec la tour, et la finale de roi et pion contre roi.',
           'Les finales de base : roi et pion contre roi, puis les finales de tours.',
           'Les finales de tours avec un pion de plus, et les finales de pions où chaque coup se compte.')
UNE_FOIS_ROQUE = ('Roque avant le dixième coup, puis attaque.', 'Roque avant le dixième coup, puis choisis où attaquer.', 'Quand rien ne presse, améliore ta pièce la moins bien placée.')
EN_GAGNANT = ('Quand tu gagnes, échange les pièces et vérifie que toutes les tiennes sont défendues.',) * 2 + ('Quand tu gagnes, échange les pièces et ne lui laisse aucune attaque.',)
APRES_UNE_DEFAITE = ('Ouvre chaque défaite ici, et lis son moment décisif avant de relancer.',) * 2 + ('Cherche toi-même où chaque défaite s’est jouée, puis compare avec son moment décisif ici.',)
PHASES = ('l’ouverture', 'le milieu de partie', 'la finale')
EN = ('dans l’ouverture', 'en milieu de partie', 'en finale')


def nombre(x, decimales=1):
    return ('%.*f' % (decimales, x)).replace('.', ',')


def duree(secondes):
    minutes, reste = divmod(round(secondes), 60)
    return '%d s' % reste if not minutes else '%d min' % minutes if not reste else '%d min %02d' % (minutes, reste)


def pluriel(n, mot):
    return '%d %s%s' % (n, mot, 's' if n > 1 else '')


def notable(graves):
    """À partir de quel écart un nombre de fautes graves par partie a vraiment changé. Sur vingt parties, le hasard en donne à peu près autant."""
    return max(.1, min(.3, .21 * math.sqrt(graves)))


def conseils(b, s, cadence):
    """Les textes d'une cadence, refaits à chaque nouvelle partie. b : stats.bilan, ou None tant que rien n'est analysé. s : stats.score."""
    titre, fautes = 'Ton bilan en %s' % cadence, {}
    if b:
        fautes = {'errTitre': 'Tes fautes graves en %s' % cadence, 'errTexte': _sur_les_fautes(b)}
    if not b or b['n'] < PREMIERES:
        return dict(fautes, titre=titre, texte=_sans_analyse(s, cadence), forces=[], plan={'moment': _moment(None, s), 'regles': [], 'buts': [], 'cols': []})
    famille = _principale(b)
    court, faute = _defaut(b, famille) if famille else (None, None)
    regles = _regles(b, COMBIEN[cadence])
    return dict(fautes, titre='En %s, %s' % (cadence, court) if court and b['n'] >= ASSEZ else titre, texte=_constats(b, s, faute), forces=_forces(b) if b['n'] >= ASSEZ else [],
                plan=dict(regles, moment=_moment(b, s, faute), buts=_buts(b, s), cols=_colonnes(b, s, famille)))


def _principale(b):
    """La sorte de faute à corriger en premier, si l'une se détache : trois au moins, et plus que toute autre. Sinon rien : elle changerait à la partie suivante."""
    vues, fort = b['etude']['familles'], b['elo'] >= FORT
    premiere, seconde = sorted((f for f in DEFAUT if f != 'position'), key=lambda f: -vues[f])[:2]
    if vues['position'] > vues[premiere] * (1 if fort else 3):      # sous 1600, une pièce perdue se corrige d'abord
        premiere = 'position'
    elif vues[premiere] == vues[seconde] or fort and vues[premiere] == vues['position']:
        return None
    return premiere if vues[premiere] >= NETTE and b['etude']['n'] >= SURES else None


def _defaut(b, famille):
    """Ta faute à corriger en premier : un titre, et une phrase avec ses chiffres. Un joueur fort fait trop peu de fautes graves : les plus légères comptent aussi.
    Presque tous laissent leur position s'abîmer : ce qui les distingue, c'est le moment."""
    e, (titre, phrase) = b['etude'], DEFAUT[famille]
    taux = [p[1] for p in e['phases']]
    if famille == 'position' and b['n'] >= ASSEZ and max(taux) >= 1.3 * sorted(taux)[-2]:
        ou = EN[taux.index(max(taux))]
        titre, phrase = 'ta position s’abîme ' + ou, '%s, surtout %s' % (phrase, ou)
    return titre, '%s. C’est le cas de <b>%d de tes %d fautes%s.' % (phrase, e['familles'][famille], e['n'], ' graves</b>' if e['seuil'] == FAUTE_GRAVE else '</b>, petites et grandes')


def _chemin(s):
    """Le chemin de ton Elo sur tes dernières parties."""
    if not s['n']:
        return ''
    depart, arrivee = s['elos']
    if s['n'] == 1:
        return 'Une seule partie classée pour l’instant : ton Elo est de <b>%d</b>.' % arrivee
    return 'En %d parties, ton Elo %s.' % (s['n'], 'est passé de <b>%d</b> à <b>%d</b>' % (depart, arrivee) if depart != arrivee else 'n’a pas bougé : <b>%d</b>' % arrivee)


def _selon_la_couleur(s):
    """La couleur qui te réussit le mieux, si l'écart est net."""
    w, n = s['blancs'], s['noirs']
    if min(w['n'], n['n']) < 15 or abs(w['pct'] - n['pct']) < 12:
        return None
    fort, faible = (('Blancs', w), ('Noirs', n)) if w['pct'] > n['pct'] else (('Noirs', n), ('Blancs', w))
    return 'Tu gagnes plus souvent avec les %s (%d %%) qu’avec les %s (%d %%).' % (fort[0], fort[1]['pct'], faible[0], faible[1]['pct'])


def _serie_noire(s):
    """La pause après deux défaites de suite, seulement si elle te sert."""
    serie = s.get('serie')
    if serie and serie[1] - serie[0] >= 8:
        return 'Après deux défaites de suite, fais une pause : tu ne gagnes alors que %d %% de tes parties, contre %d %% le reste du temps.' % tuple(serie)


def _defaites(s):
    """Comment tu perds, puis le conseil qui va avec si une façon domine. Rien tant qu'il y a trop peu de défaites pour le dire."""
    fins = {c: s['fins'][c] for c in FINS if s['fins'][c]}
    total = sum(fins.values())
    if total < 10:
        return '', ''
    *autres, derniere = ['%d %s' % (fins[c], FINS[c][0]) for c in sorted(fins, key=lambda c: -fins[c])]
    conseil = next((FINS[c][2] for c in fins if fins[c] >= FINS[c][1] * total and (c != 'resigned' or s['elos'][1] < DEBUTANT)), '')
    return 'Tes %d dernières défaites : %s.' % (total, ' et '.join(filter(None, [', '.join(autres), derniere]))), conseil


def _sans_analyse(s, cadence):
    """Ce que tes résultats disent déjà, avant les premières analyses."""
    textes = [_chemin(s), ' '.join(_defaites(s)).strip(), _selon_la_couleur(s), _serie_noire(s),
              'Tes erreurs, tes questions à te poser et tes objectifs en %s arrivent à partir de %d parties analysées.' % (cadence, PREMIERES)]
    return [t for t in textes if t]


def _moment(b, s, faute=None):
    """Sur le chemin du prochain palier : ta forme, puis ce qui te rapporterait le plus."""
    r, textes = s['forme'], []
    if r['n'] >= 3:
        textes.append('Dans tes %d dernières parties : <b>%s</b>, et %s.' % (
            r['n'], pluriel(r['v'], 'victoire'), '%s de %s' % (pluriel(abs(r['points']), 'point'), 'plus' if r['points'] > 0 else 'moins') if r['points'] else 'toujours le même Elo'))
    if not b:
        return textes
    if b['gachees'] >= 2:
        textes.append('Ta réserve est là : sur %d parties analysées, <b>%d t’ont échappé</b> alors que tu avais plus de %d %% de chances de gagner.%s' % (
            b['n'], b['gachees'], b['gagnant'], _valeur(b)))
    elif b['au_temps'] >= max(3, .3 * b['d']):
        textes.append('Ta réserve est là : <b>%d de tes %d défaites</b> viennent de la pendule. %s' % (b['au_temps'], b['d'], PLUS_VITE))
    elif faute:
        textes.append('La faute à corriger en premier : ' + faute)
    return textes


def _valeur(b):
    """Ce que vaudrait en Elo une partie échappée sauvée sur trois. Rien tant que tes parties sont trop peu nombreuses pour le dire."""
    avant = (b['v'] + b['nul'] / 2) / b['n']
    apres = avant + b['rendus'] / 3 / b['n']
    if b['n'] < 20 or b['gachees'] < 3 or not 0 < avant < apres < 1:
        return ''
    points = 10 * round(40 * math.log10(apres / (1 - apres) * (1 - avant) / avant))
    return ' En sauver une sur trois vaudrait environ %d points d’Elo.' % points if points >= 10 else ''


def _progres(b, s):
    """Où tu en es : ton Elo, et ce qui change dans tes dernières parties."""
    t, recent, avant = _chemin(s) + ' ', b['recent'], b['avant']
    if avant['n'] < 10 or None in (recent['prec'], avant['prec']):
        return t.strip()
    precision, fautes, ecart = recent['prec'] - avant['prec'], recent['graves'] - avant['graves'], notable(avant['graves'])
    chiffres = 'précision %s, contre %s avant' % (nombre(recent['prec']), nombre(avant['prec']))
    graves = '%s par partie, contre %s' % (nombre(recent['graves']), nombre(avant['graves']))
    if precision >= 2 and fautes <= ecart:
        t += 'Dans les %d dernières, tu joues plus juste : %s.' % (recent['n'], chiffres)
    elif fautes <= -ecart:
        t += 'Dans les %d dernières, tu fais moins de fautes graves : %s.' % (recent['n'], graves)
    elif precision <= -2:
        t += 'Dans les %d dernières, tu joues moins juste : %s.' % (recent['n'], chiffres)
    elif fautes >= ecart:
        t += 'Dans les %d dernières, tu fais plus de fautes graves : %s.' % (recent['n'], graves)
    return t.strip()


def _constats(b, s, faute):
    """Où tu en es, puis les trois constats qui pèsent le plus : [(poids, phrase)], puis on trie."""
    c = []
    # Un joueur fort ne fait presque jamais trois fautes graves : une seule compte déjà.
    for legeres, lourdes, sans, avec in ((('Aucune', '1 faute'), ('3 ou plus',), 'Avec zéro ou une faute grave', 'trois ou plus'),
                                         (('Aucune',), ('1 faute', '2 fautes', '3 ou plus'), 'Sans faute grave', 'une ou plus')):
        peu, trop = ([g for g in b['selon'] if g[0] in noms] for noms in (legeres, lourdes))
        n_peu, n_trop = sum(sum(g[1:]) for g in peu), sum(sum(g[1:]) for g in trop)
        if n_peu >= 4 and n_trop >= 4:
            gagne, perd = round(100 * sum(g[1] for g in peu) / n_peu), round(100 * sum(g[1] for g in trop) / n_trop)
            if gagne - perd >= 15:
                c.append((90, '%s, tu gagnes <b>%d %%</b> de tes parties. Avec %s, <b>%d %%</b>. C’est là que se trouvent tes points.' % (
                    sans, gagne, avec, perd)))
            break
    if faute:
        c.append((80, 'La faute à corriger en premier : ' + faute))
    if b['gachees'] >= 2:
        c.append((60 + 100 * b['gachees'] / b['n'], '<b>%s</b> t’ont échappé alors que tu avais plus de %d %% de chances de gagner. Reprends-les dans « M’entraîner », et finis-les.' % (pluriel(b['gachees'], 'partie'), b['gagnant'])))
    reste, base, perdues = b['pendule_d'][0], b['base'], []
    if b['au_temps'] >= max(3, .3 * b['d']):
        perdues.append((85, '<b>%d de tes %d défaites</b> viennent de la pendule. %s' % (b['au_temps'], b['d'], PLUS_VITE)))
    elif reste is not None and base and reste >= .35 * base and b['d'] >= 4:
        c.append((55, 'Quand tu perds, il te reste en général <b>%s</b> sur %s. Tu as le temps de vérifier chaque coup.' % (duree(reste), duree(base))))
    quittees, connues = s['fins']['abandoned'], sum(s['fins'].values())
    if connues >= 10 and quittees >= FINS['abandoned'][1] * connues:
        perdues.append((70, '<b>%d de tes %d dernières défaites</b> viennent d’une partie que tu as quittée. %s' % (quittees, connues, JUSQU_AU_BOUT)))
    comment, remede = _defaites(s)
    c += perdues or [(65 if remede else 40, (comment + ' ' + remede).strip())]
    taux = [p[1] for p in b['etude']['phases']]
    pire, mieux = taux.index(max(taux)), taux.index(min(taux))
    if b['n'] >= ASSEZ and taux[mieux] and taux[pire] >= 1.5 * taux[mieux]:
        c.append((50, 'Ton moment fragile, c’est <b>%s</b> : %s %% de tes coups y sont des fautes%s, contre %s %% dans %s.' % (
            PHASES[pire], nombre(taux[pire]), ' graves' if b['etude']['seuil'] == FAUTE_GRAVE else '', nombre(taux[mieux]), PHASES[mieux])))
    faibles = [(maj(camp), b['sortie'][camp]) for camp, seuil in (('blancs', 44), ('noirs', 40)) if b['sortie'][camp] is not None and b['sortie'][camp] < seuil]
    if b['n'] >= ASSEZ and faibles:
        c.append((75, 'Après 10 coups, il ne te reste en moyenne que %s. Regarde « Mon ouverture ».' % ' et '.join(
            ('<b>%d %%</b> de chances de gagner avec les %s' if i == 0 else '<b>%d %%</b> avec les %s') % (v, camp) for i, (camp, v) in enumerate(faibles))))
    c += [(45, _selon_la_couleur(s)), (35, _serie_noire(s))]
    textes = [t for t in [_progres(b, s)] if t] + [phrase for _, phrase in sorted([t for t in c if t[1]], key=lambda t: -t[0])[:3]]
    if s['n'] <= b['n'] < 20:      # tant qu'il en reste à analyser, la page le dit à côté du bouton
        textes.append('Ces conseils ne portent encore que sur %d parties. Ils seront plus sûrs à partir de 20.' % b['n'])
    return textes


def _forces(b):
    c, moi, lui = [], b['prec'], b['prec_lui']
    if moi is not None and lui is not None and moi - lui >= 1.5:
        c.append(['Tu joues plus juste que tes adversaires.', 'Ta précision moyenne est de %s, contre %s pour eux.' % (nombre(moi), nombre(lui))])
    if b['graves_lui'] - b['graves'] >= notable(b['graves_lui']):
        c.append(['Tu fais moins de fautes graves qu’eux.', '%s par partie, contre %s.' % (nombre(b['graves']), nombre(b['graves_lui']))])
    if b['punies'][1] >= 10 and b['punies'][0] >= .65 * b['punies'][1]:
        c.append(['Tu punis ses erreurs.', 'Tu gardes l’avantage après %d %% de ses fautes graves.' % round(100 * b['punies'][0] / b['punies'][1])])
    if b['sauvees'] >= max(2, .15 * b['v']):
        c.append(['Tu te bats jusqu’au bout.', 'Tu as gagné %s où il te restait moins de 20 %% de chances.' % pluriel(b['sauvees'], 'partie')])
    toi, eux = b['pendule_v']
    if toi is not None and eux is not None and b['base'] and toi - eux >= .1 * b['base']:
        c.append(['Tu gères bien ta pendule.', 'À la fin de tes victoires, il te reste %s, contre %s pour l’adversaire.' % (duree(toi), duree(eux))])
    if min(b['sortie']['blancs'] or 0, b['sortie']['noirs'] or 0) >= 50:
        c.append(['Tu sors bien de l’ouverture.', 'Après 10 coups, tu as au moins une chance sur deux de gagner, avec les deux couleurs.'])
    return c[:3]


def _sur_les_fautes(b):
    if not b['nfautes']:
        return []
    q, (visibles, punies) = max(range(1, 5), key=lambda i: b['questions'][i]), b['punitions']
    textes = ['Une seule question aurait pu en éviter <b>%d sur %d</b> : « %s »' % (b['questions'][q], b['nfautes'], QUESTIONS[q])] if b['questions'][q] else []
    if punies >= 10 and visibles >= .5 * punies:
        textes.append('Sa meilleure réponse était une prise ou un échec <b>%d fois sur %d</b>. Avant de jouer, regarde donc ce qu’il pourra prendre, et par où il pourra te faire échec.' % (visibles, punies))
    if b['tcoup'] and b['tfaute'] is not None:
        if b['tfaute'] <= 1.3 * b['tcoup']:
            textes.append('Tu joues tes fautes aussi vite que tes autres coups, en %s s environ. Ralentis quand une pièce est attaquée.' % nombre(b['tfaute'], 0))
        else:
            textes.append('Tu réfléchis plus longtemps sur tes fautes (%s s) que sur tes autres coups (%s s). Il te manque la bonne question, pas du temps.' % (
                nombre(b['tfaute'], 0), nombre(b['tcoup'], 0)))
    return textes


def _regles(b, combien):
    """Les questions qui t'auraient le plus aidé, la meilleure en premier. Celles qui n'auraient rien évité disparaissent, sauf si aucune n'aurait rien évité."""
    e, niveau = b['etude'], rang(b['elo'])
    ordre = sorted(range(1, 5), key=lambda i: -e['questions'][i])[:combien]
    utiles = [i for i in ordre if e['questions'][i]]
    regles = []
    for n, i in enumerate(utiles or ordre):
        aide = 'Elle aurait pu éviter %d de tes %d fautes%s. ' % (e['questions'][i], e['n'], ' graves' if e['seuil'] == FAUTE_GRAVE else '') if utiles else ''
        regles.append(['%d. %s' % (n + 1, QUESTIONS[i]) if len(utiles or ordre) > 1 else QUESTIONS[i], aide + LECONS[i][niveau]])
    titre = ('Les questions à te poser avant chaque coup' if not utiles else 'La question qui t’aurait évité le plus de fautes' if len(utiles) == 1
             else 'Les %s questions qui t’auraient évité le plus de fautes' % EN_LETTRES[len(utiles)])
    return {'reglesTitre': titre, 'regles': regles}


def _buts(b, s):
    """[nom, clé, cible, sens, décimales, unité] : une marche au-dessus de tes chiffres, sans dépasser d'un coup ce que fait un joueur qui progresse."""

    pct, moi, lui = s['pct'] or 0, b['prec'], b['prec_lui']
    buts = [['Victoires', 'pct', 50 if pct < 45 else 55 if pct < 55 else 60, 'min', 0, ' %'],
            ['Fautes graves par partie', 'graves', max(.1, round(min(max(.8 * b['graves_lui'], .6 * b['graves']), .8 * b['graves']), 1)), 'max', 1, '']]
    if None not in (moi, lui):
        buts.append(['Précision', 'prec', round(min(max(lui, moi) + 3, moi + 6, 99)), 'min', 1, ''])
    return buts + [['Chances après 10 coups avec les %s' % maj(camp), cle, min(but, round(b['sortie'][camp] + 10)), 'min', 0, ' %']
                   for camp, cle, but in (('blancs', 'sb', 50), ('noirs', 'sn', 47)) if b['sortie'][camp] is not None]


def _colonnes(b, s, famille):
    reste, base, niveau = b['pendule_d'][0], b['base'], rang(b['elo'])
    lent = b['au_temps'] >= max(3, .3 * b['d'])
    partie = ['Garde du temps pour la fin : une décision simple ne mérite pas plus de quelques secondes.' if lent
              else 'Tu as encore du temps quand tu perds : utilise-le dès qu’une pièce est attaquée.' if reste and base and reste >= .35 * base
              else 'Prends ton temps sur les prises et les échecs, joue vite les coups évidents.']
    roque = b['roque']['oui']['n'] / b['n']
    partie.append('Roque avant le dixième coup : tu ne l’as fait dans aucune de tes parties analysées.' if not roque
                  else 'Roque plus souvent : tu ne le fais que dans %d %% de tes parties.' % round(100 * roque) if roque < .6 else UNE_FOIS_ROQUE[niveau])
    if b['gachees'] >= 2:
        partie.append(EN_GAGNANT[niveau])
    dose = 'Tes propres fautes : fais ta dose du jour dans « M’entraîner ».'
    travail = [EXERCICES[famille][niveau]] if famille else [dose]
    taux = [p[1] for p in b['etude']['phases']]
    fragile = taux.index(max(taux)) if b['n'] >= ASSEZ else 1
    if fragile == 2:
        travail.append(FINALES[niveau])
    elif fragile == 0:
        travail.append('Tes lignes d’ouverture, cinq minutes avant de jouer : elles sont dans « Mon ouverture ».')
    elif famille:
        travail.append(dose)
    apres = [APRES_UNE_DEFAITE[niveau]]
    if _serie_noire(s):
        apres.append(_serie_noire(s))
    elif b['gachees'] >= 2:
        apres.append('Si tu menais, rejoue la fin contre l’ordinateur, dans « M’entraîner ».')
    return [['Pendant la partie', partie], ['Après la partie', apres], ['À l’entraînement', travail]]
