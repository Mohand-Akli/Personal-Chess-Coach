"""Le livre des ouvertures : les débuts de partie connus, avec leur nom français."""
import functools
import os
import re

from .echecs import Position

FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ouvertures.txt')


class Livre:
    """Les débuts de partie connus, lus dans ouvertures.txt."""

    def __init__(self, fichier=FICHIER):
        self.longueurs = {}      # nom chess.com -> nombre de demi-coups
        self.noms = {}           # position -> nom français
        self.positions = set()   # toutes les positions traversées
        deja = {(): Position()}  # début de partie -> position, pour ne pas rejouer deux fois les mêmes coups
        with open(fichier, encoding='utf-8') as f:
            for ligne in f:
                if not ligne.strip() or ligne.startswith('#'):
                    continue
                coups, nom, chesscom = (ligne.strip() + '|').split('|')[:3]
                coups = tuple(coups.split())
                for n in range(1, len(coups) + 1):
                    if coups[:n] not in deja:
                        avant = deja[coups[:n - 1]]
                        deja[coups[:n]] = avant.jouer(avant.lire_san(coups[n - 1]))
                        self.positions.add(deja[coups[:n]].cle())
                self.noms.setdefault(deja[coups].cle(), nom.strip())
                if chesscom.strip():
                    self.longueurs[chesscom.strip().replace(' ', '-')] = len(coups)

    def longueur(self, nom, sans):
        """Nombre de demi-coups « théoriques » au début d'une partie, d'après le nom que chess.com donne à l'ouverture."""
        if nom in ('', 'Undefined'):
            return 0
        nus, n = [re.sub('[+#]', '', s) for s in sans[:16]], 0
        for i, san in enumerate(nus):      # les coups écrits dans le nom : « Van-Geet-Opening-1...d5-2.e3 »
            no = i // 2 + 1
            ecrits = ['%d.%s' % (no, san)] if i % 2 == 0 else ['%d...%s' % (no, san), '%d.%s-%s' % (no, nus[i - 1], san)]
            if any(e in nom for e in ecrits):
                n = i + 1
        if n or nom in self.longueurs:
            return n or self.longueurs[nom]
        numeros = re.findall(r'(\d+)\.', nom)      # nom inconnu : ses coups ont pu être joués dans un autre ordre
        dernier = int(numeros[-1]) if numeros else 0
        return max(self.profondeur(sans), min(len(sans), 2 * dernier - 2) if dernier > 2 else 1)

    def profondeur(self, sans):
        """Le rang du dernier demi-coup qui mène à une position connue."""
        p, n = Position(), 0
        for i, san in enumerate(sans[:30]):
            try:
                p = p.jouer(p.lire_san(san))
            except ValueError:      # coup injouable : la suite n'est pas lisible
                break
            if p.cle() in self.positions:
                n = i + 1
        return n

    def noms_en_route(self, sans):
        """Le nom français de l'ouverture après chaque demi-coup : le plus précis connu jusque-là, ou None."""
        noms = []
        for n in range(1, len(sans) + 1):
            try:
                noms.append(self._apres(tuple(sans[:n]))[1])
            except ValueError:
                break
        return noms

    @functools.lru_cache(4096)      # tes parties commencent souvent de la même façon : on ne rejoue pas ce qu'on a déjà vu
    def _apres(self, coups):
        """La position et le nom de l'ouverture après ces coups."""
        if not coups:
            return Position(), None
        p, nom = self._apres(coups[:-1])
        p = p.jouer(p.lire_san(coups[-1]))
        return p, self.noms.get(p.cle(), nom)

    def nom(self, sans):
        return (self.noms_en_route(sans) or [None])[-1]
