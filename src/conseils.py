"""Les conseils que le coach écrit à partir de tes chiffres, sans intelligence artificielle : chaque phrase suit une règle simple.

Un fichier conseils.json écrit à la main, dans le dossier du joueur, passe avant ces textes. Il a la même forme.
"""
import math

from .analyse import DEBUTANT
from .explications import LECONS, maj

FORT = 1600      # au-dessus de cet Elo, les conseils de base ne suffisent plus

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


def nombre(x, decimales=1):
    return ('%.*f' % (decimales, x)).replace('.', ',')


def duree(secondes):
    minutes, reste = divmod(round(secondes), 60)
    return '%d s' % reste if not minutes else '%d min' % minutes if not reste else '%d min %02d' % (minutes, reste)


def pluriel(n, mot):
    return '%d %s%s' % (n, mot, 's' if n > 1 else '')


def niveau(b):
    """Quel texte te convient, parmi les trois."""
    return (b['elo'] >= DEBUTANT) + (b['elo'] >= FORT)


def notable(graves):
    """À partir de quel écart un nombre de fautes graves par partie a vraiment changé. Sur vingt parties, le hasard en donne à peu près autant."""
    return max(.1, min(.3, .21 * math.sqrt(graves)))


def conseils(b, s, cadence):
    """Les textes d'une cadence, refaits à chaque nouvelle partie. b : stats.bilan, s : stats.score."""
    famille = max((f for f in DEFAUT if f != 'position' or b['elo'] >= FORT or b['familles'][f] == b['nfautes']), key=lambda f: b['familles'][f])
    return {'titre': 'En %s, %s' % (cadence, DEFAUT[famille][0]) if b['nfautes'] else 'Ton bilan en %s' % cadence,
            'texte': _constats(b, s, famille), 'forces': _forces(b), 'errTitre': 'Tes fautes graves en %s' % cadence, 'errTexte': _sur_les_fautes(b),
            'plan': {'reglesTitre': 'Les questions à te poser avant chaque coup', 'regles': _regles(b), 'buts': _buts(b), 'cols': _colonnes(b, s, famille)}}


def _progres(b, s):
    """Où tu en es : ton Elo, et ce qui change dans tes dernières parties."""
    t, recent, avant = '', b['recent'], b['avant']
    if s.get('elos') and s['n'] >= 20:
        depart, arrivee = s['elos']
        t = 'En %d parties, ton Elo est passé de <b>%d</b> à <b>%d</b>. ' % (s['n'], depart, arrivee) if depart != arrivee else 'En %d parties, ton Elo n’a pas bougé : <b>%d</b>. ' % (s['n'], arrivee)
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


def _constats(b, s, famille):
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
    if b['nfautes'] >= 5:
        c.append((80, 'La faute à corriger en premier : %s. C’est le cas de <b>%d de tes %d fautes graves</b>.' % (DEFAUT[famille][1], b['familles'][famille], b['nfautes'])))
    if b['gachees'] >= 2:
        c.append((60 + 100 * b['gachees'] / b['n'], '<b>%s</b> t’ont échappé alors que tu avais plus de %d %% de chances de gagner. Reprends-les dans « M’entraîner », et finis-les.' % (pluriel(b['gachees'], 'partie'), b['gagnant'])))
    reste, base = b['pendule_d'][0], b['base']
    if b['au_temps'] >= max(3, .3 * b['d']):
        c.append((85, '<b>%d de tes %d défaites</b> viennent de la pendule. Joue plus vite les coups évidents : reprise, échec à parer, pièce à sauver.' % (b['au_temps'], b['d'])))
    elif reste is not None and base and reste >= .35 * base and b['d'] >= 4:
        c.append((55, 'Quand tu perds, il te reste en général <b>%s</b> sur %s. Tu as le temps de vérifier chaque coup.' % (duree(reste), duree(base))))
    taux = [p[1] for p in b['phases']]
    pire, mieux = taux.index(max(taux)), taux.index(min(taux))
    if taux[mieux] and taux[pire] >= 1.5 * taux[mieux]:
        c.append((50, 'Ton moment fragile, c’est <b>%s</b> : %s %% de tes coups y sont des fautes graves, contre %s %% dans %s.' % (
            PHASES[pire], nombre(taux[pire]), nombre(taux[mieux]), PHASES[mieux])))
    faibles = [(maj(camp), b['sortie'][camp]) for camp, seuil in (('blancs', 44), ('noirs', 40)) if b['sortie'][camp] is not None and b['sortie'][camp] < seuil]
    if faibles and b['n'] >= 10:
        c.append((75, 'Après 10 coups, il ne te reste en moyenne que %s. Regarde « Mon ouverture ».' % ' et '.join(
            ('<b>%d %%</b> de chances de gagner avec les %s' if i == 0 else '<b>%d %%</b> avec les %s') % (v, camp) for i, (camp, v) in enumerate(faibles))))
    w, n = s['blancs'], s['noirs']
    if min(w['n'], n['n']) >= 15 and abs(w['pct'] - n['pct']) >= 12:
        fort, faible = (('Blancs', w), ('Noirs', n)) if w['pct'] > n['pct'] else (('Noirs', n), ('Blancs', w))
        c.append((45, 'Tu gagnes plus souvent avec les %s (%d %%) qu’avec les %s (%d %%).' % (fort[0], fort[1]['pct'], faible[0], faible[1]['pct'])))
    textes = [t for t in [_progres(b, s)] if t] + [phrase for _, phrase in sorted(c, key=lambda t: -t[0])[:3]]
    if b['n'] < 20:
        textes.append('Ces conseils ne portent encore que sur %s. Ils seront plus sûrs à partir de 20.' % pluriel(b['n'], 'partie').replace('parties', 'parties analysées'))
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


def _regles(b):
    """Les quatre questions, celle qui t'aurait le plus aidé en premier."""
    ordre = sorted(range(1, 5), key=lambda i: -b['questions'][i])
    regles = []
    for rang, i in enumerate(ordre):
        aide = 'Elle aurait pu éviter %d de tes %d fautes graves. ' % (b['questions'][i], b['nfautes']) if b['questions'][i] else ''
        regles.append(['%d. %s' % (rang + 1, QUESTIONS[i]), aide + LECONS[i]])
    return regles


def _buts(b):
    """[nom, clé, cible, sens, décimales, unité] : des objectifs fixes, ou réglés sur le niveau de tes adversaires."""
    buts = [['Victoires', 'pct', 55, 'min', 0, ' %'], ['Fautes graves par partie', 'graves', max(.1, round(.8 * b['graves_lui'], 1)), 'max', 1, '']]
    if b['prec_lui'] is not None:
        buts.append(['Précision', 'prec', round(b['prec_lui'] + 3), 'min', 1, ''])
    return buts + [['Chances après 10 coups avec les Blancs', 'sb', 50, 'min', 0, ' %'], ['Chances après 10 coups avec les Noirs', 'sn', 47, 'min', 0, ' %']]


def _colonnes(b, s, famille):
    reste, base, rang = b['pendule_d'][0], b['base'], niveau(b)
    lent = b['au_temps'] >= max(3, .3 * b['d'])
    partie = ['Garde du temps pour la fin : une décision simple ne mérite pas plus de quelques secondes.' if lent
              else 'Tu as encore du temps quand tu perds : utilise-le dès qu’une pièce est attaquée.' if reste and base and reste >= .35 * base
              else 'Prends ton temps sur les prises et les échecs, joue vite les coups évidents.']
    roque = b['roque']['oui']['n'] / b['n']
    partie.append('Roque plus souvent : tu ne le fais que dans %d %% de tes parties.' % round(100 * roque) if roque < .6 else UNE_FOIS_ROQUE[rang])
    if b['gachees'] >= 2:
        partie.append(EN_GAGNANT[rang])
    travail = [EXERCICES[famille][rang]]
    taux = [p[1] for p in b['phases']]
    if taux.index(max(taux)) == 2:
        travail.append(FINALES[rang])
    elif taux.index(max(taux)) == 0:
        travail.append('Tes lignes d’ouverture, cinq minutes avant de jouer : elles sont dans « Mon ouverture ».')
    else:
        travail.append('Tes propres fautes : fais ta dose du jour dans « M’entraîner ».')
    apres, serie = [APRES_UNE_DEFAITE[rang]], s.get('serie')
    if serie and serie[1] - serie[0] >= 8:
        apres.append('Après deux défaites de suite, fais une pause : tu ne gagnes alors que %d %% de tes parties, contre %d %% le reste du temps.' % tuple(serie))
    elif b['gachees'] >= 2:
        apres.append('Si tu menais, rejoue la fin contre l’ordinateur, dans « M’entraîner ».')
    return [['Pendant la partie', partie], ['Après la partie', apres], ['À l’entraînement', travail]]
