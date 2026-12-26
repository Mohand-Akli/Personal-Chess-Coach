"""Ce que le coach dit à Stockfish, et ce qu'il comprend de ses réponses (protocole UCI). web.py s'occupe des échanges."""
import collections
import math

PAUSE = (), None      # une étape sans rien à évaluer : elle laisse seulement le coach répondre à la page (voir web.mener)
Veille = collections.namedtuple('Veille', 'demande signal delai')      # une étape qui s'interrompt au premier signal (voir web.veiller)
# Le coach se sert de Stockfish 19 Lite, celui de l'aperçu que chess.com donne en fin de partie. Un Stockfish complet, celui de son bilan, n'annonce pas
# les mêmes avantages. Voici, sur 2 000 positions de vraies parties, ce que dit l'un et ce que dit l'autre (en centipions).
LITE, COMPLET = (0, 50, 352, 712, 930, 1720), (0, 50, 400, 800, 950, 1250)


def vers_complet(v):
    """L'avantage qu'annoncerait un Stockfish complet, quand le Lite annonce v. Après le dernier repère, la pente reste la même."""
    reperes = list(zip(LITE, COMPLET))
    for (x0, y0), (x1, y1) in zip(reperes, reperes[1:]):
        if abs(v) <= x1:
            break
    return round(math.copysign(y0 + (abs(v) - x0) * (y1 - y0) / (x1 - x0), v))


def lire_suites(lignes):
    """Les meilleures suites annoncées par Stockfish, chacune {t: 'cp' ou 'mate', v: valeur, pv: coups}."""
    suites = {}
    for ligne in lignes:
        if ligne.startswith('info') and ' pv ' in ligne and ' score ' in ligne and 'bound' not in ligne:
            mots = ligne.split()
            i = mots.index('score')
            rang = int(mots[mots.index('multipv') + 1]) if 'multipv' in mots else 1
            genre, valeur = mots[i + 1], int(mots[i + 2])
            suites[rang] = {'t': genre, 'v': valeur, 'pv': mots[mots.index('pv') + 1:]}
    return [suites[rang] for rang in sorted(suites)]


def ordres(coups, noeuds, variantes):
    """Ce qu'il faut dire à Stockfish pour évaluer la position après ces coups (UCI). Il finit sa réponse par « bestmove ». Il oublie d'abord tout ce qu'il a
    déjà cherché : sa réponse ne dépend alors ni de l'appareil, ni du nombre de Stockfish. Une partie reçoit donc partout les mêmes étiquettes."""
    return ['ucinewgame', 'setoption name MultiPV value %d' % variantes, 'position startpos' + (' moves ' + ' '.join(coups) if coups else ''), 'go nodes %d' % noeuds]
