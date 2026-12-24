"""Les conseils que le coach écrit à partir de tes chiffres, sans intelligence artificielle : chaque phrase suit une règle simple.

Un fichier conseils.json écrit à la main, dans le dossier du joueur, passe avant ces textes. Il a la même forme.
"""
from .explications import LECONS, maj

QUESTIONS = {1: 'Que vient d’attaquer son dernier coup ?', 2: 'Est-ce que j’ai un échec ou une prise ?',
             3: 'Qui peut prendre ma pièce, et que protégeait-elle ?', 4: 'Quel échec ou quelle prise aura-t-il après mon coup ?'}
DEFAUT = {'menace': ('regarde d’abord ses menaces', 'tu ne vois pas la menace de son dernier coup'),
          'cadeau': ('tu passes à côté de gains', 'une pièce, une combinaison ou un mat était là, et tu joues autre chose'),
          'prise': ('tu donnes trop de pièces', 'tu poses une pièce sur une case attaquée, ou tu retires ce qui la protégeait'),
          'tactique': ('ses tactiques te coûtent cher', 'une fourchette, une attaque double ou une suite forcée te prend du matériel'),
          'roi': ('ton roi reste trop exposé', 'tu laisses un mat court ou une attaque directe contre ton roi'),
          'position': ('ta position s’abîme peu à peu', 'rien ne tombe tout de suite, mais tes chances chutent')}
EXERCICES = {'menace': 'Des exercices de défense : avant de chercher ton coup, dis à voix haute ce que son dernier coup menace.',
             'cadeau': 'Dix exercices tactiques par jour, sur le thème des pièces sans défense et des mats en un ou deux coups.',
             'prise': 'Dix exercices tactiques par jour, sur le thème des pièces sans défense et de la défense détournée.',
             'tactique': 'Dix exercices tactiques par jour, sur le thème de la fourchette, du clouage et de l’attaque double.',
             'roi': 'Dix exercices tactiques par jour, sur le thème des mats en un, deux et trois coups.',
             'position': 'Une partie commentée par semaine, dans ton ouverture, pour voir où vont les pièces.'}
PHASES = ('l’ouverture', 'le milieu de partie', 'la finale')


def nombre(x, decimales=1):
    return ('%.*f' % (decimales, x)).replace('.', ',')


def duree(secondes):
    minutes, reste = divmod(round(secondes), 60)
    return '%d s' % reste if not minutes else '%d min' % minutes if not reste else '%d min %02d' % (minutes, reste)


def pluriel(n, mot):
    return '%d %s%s' % (n, mot, 's' if n > 1 else '')


def conseils(b, s, cadence):
    """Les textes d'une cadence. b : stats.bilan, s : stats.score."""
    famille = max((f for f in DEFAUT if f != 'position' or b['familles'][f] == b['nfautes']), key=lambda f: b['familles'][f])
    return {'titre': 'En %s, %s' % (cadence, DEFAUT[famille][0]) if b['nfautes'] else 'Ton bilan en %s' % cadence,
            'texte': _constats(b, s, famille), 'forces': _forces(b), 'errTitre': 'Tes fautes graves en %s' % cadence, 'errTexte': _sur_les_fautes(b),
            'plan': {'reglesTitre': 'Les questions à te poser avant chaque coup', 'regles': _regles(b), 'buts': _buts(b), 'cols': _colonnes(b, famille)}}


def _constats(b, s, famille):
    """Les trois constats qui pèsent le plus : [(poids, phrase)], puis on trie."""
    c = []
    peu, trop = [g for g in b['selon'] if g[0] in ('Aucune', '1 faute')], [g for g in b['selon'] if g[0] == '3 ou plus']
    n_peu, n_trop = sum(sum(g[1:]) for g in peu), sum(sum(g[1:]) for g in trop)
    if n_peu >= 4 and n_trop >= 4:
        gagne, perd = round(100 * sum(g[1] for g in peu) / n_peu), round(100 * trop[0][1] / n_trop)
        if gagne - perd >= 15:
            c.append((90, 'Avec zéro ou une faute grave, tu gagnes <b>%d %%</b> de tes parties. Avec trois ou plus, <b>%d %%</b>. C’est là que se trouvent tes points.' % (gagne, perd)))
    if b['nfautes'] >= 5:
        c.append((80, 'La faute à corriger en premier : %s. C’est le cas de <b>%d de tes %d fautes graves</b>.' % (DEFAUT[famille][1], b['familles'][famille], b['nfautes'])))
    if b['gachees'] >= 2:
        c.append((60 + 100 * b['gachees'] / b['n'], 'Tu as perdu <b>%s</b> où tu avais plus de 80 %% de chances de gagner.' % pluriel(b['gachees'], 'partie')))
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
    textes = [phrase for _, phrase in sorted(c, key=lambda t: -t[0])[:3]]
    if b['n'] < 20:
        textes.append('Ces conseils ne portent encore que sur %s. Ils seront plus sûrs à partir de 20.' % pluriel(b['n'], 'partie').replace('parties', 'parties analysées'))
    return textes


def _forces(b):
    c, moi, lui = [], b['prec'], b['prec_lui']
    if moi is not None and lui is not None and moi - lui >= 1.5:
        c.append(['Tu joues plus juste que tes adversaires.', 'Ta précision moyenne est de %s, contre %s pour eux.' % (nombre(moi), nombre(lui))])
    if b['graves_lui'] - b['graves'] >= .3:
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
    q = max(range(1, 5), key=lambda i: b['questions'][i])
    textes = ['Une seule question aurait pu en éviter <b>%d sur %d</b> : « %s »' % (b['questions'][q], b['nfautes'], QUESTIONS[q])] if b['questions'][q] else []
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
    buts = [['Victoires', 'pct', 55, 'min', 0, ' %'], ['Fautes graves par partie', 'graves', max(.5, round(.8 * b['graves_lui'], 1)), 'max', 1, '']]
    if b['prec_lui'] is not None:
        buts.append(['Précision', 'prec', round(b['prec_lui'] + 3), 'min', 1, ''])
    return buts + [['Chances après 10 coups avec les Blancs', 'sb', 50, 'min', 0, ' %'], ['Chances après 10 coups avec les Noirs', 'sn', 47, 'min', 0, ' %']]


def _colonnes(b, famille):
    reste, base = b['pendule_d'][0], b['base']
    lent = b['au_temps'] >= max(3, .3 * b['d'])
    partie = ['Garde du temps pour la fin : une décision simple ne mérite pas plus de quelques secondes.' if lent
              else 'Tu as encore du temps quand tu perds : utilise-le dès qu’une pièce est attaquée.' if reste and base and reste >= .35 * base
              else 'Prends ton temps sur les prises et les échecs, joue vite les coups évidents.']
    roque = b['roque']['oui']['n'] / b['n']
    partie.append('Roque plus souvent : tu ne le fais que dans %d %% de tes parties.' % round(100 * roque) if roque < .6 else 'Roque avant le dixième coup, puis attaque.')
    if b['gachees'] >= 2:
        partie.append('Quand tu gagnes, échange les pièces et vérifie que toutes les tiennes sont défendues.')
    travail = [EXERCICES[famille]]
    taux = [p[1] for p in b['phases']]
    if taux.index(max(taux)) == 2:
        travail.append('Les finales de base : roi et pion contre roi, puis les finales de tours.')
    elif taux.index(max(taux)) == 0:
        travail.append('Tes lignes d’ouverture, cinq minutes avant de jouer : elles sont dans « Mon ouverture ».')
    else:
        travail.append('Tes propres fautes : rejoue les exemples de « Mes erreurs » en cherchant le meilleur coup.')
    return [['Pendant la partie', partie],
            ['Après la partie', ['Ouvre chaque défaite ici, et lis son moment décisif avant de relancer.', 'Après deux défaites de suite, fais une pause.']],
            ['À l’entraînement', travail]]
