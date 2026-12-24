"""Règles des échecs : positions FEN, coups légaux, notation SAN et échanges de pièces.

Bibliothèque autonome, sans dépendance.
- Une case est un entier, de 0 (a1) à 63 (h8).
- Une pièce est une lettre, majuscule pour les Blancs, minuscule pour les Noirs. '.' est une case vide.
- Un coup est un triplet (départ, arrivée, promotion). La promotion vaut 'q', 'r', 'b', 'n' ou None.
"""
import re

DEPART = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
VALEURS = {'P': 1, 'N': 3, 'B': 3, 'R': 5, 'Q': 9, 'K': 100}


def case(nom):
    """'e4' -> 28"""
    return ord(nom[0]) - ord('a') + 8 * (int(nom[1]) - 1)


def nom_case(c):
    """28 -> 'e4'"""
    return 'abcdefgh'[c & 7] + str((c >> 3) + 1)


def _sauts(directions):
    """Pour chaque case, celles qu'on atteint en un seul pas (cavalier et roi)."""
    table = []
    for c in range(64):
        colonne, rangee = c & 7, c >> 3
        table.append([(rangee + dr) * 8 + colonne + dc for dc, dr in directions
                      if 0 <= colonne + dc < 8 and 0 <= rangee + dr < 8])
    return table


def _lignes(directions):
    """Pour chaque case, les lignes que suit une pièce à longue portée (fou, tour, dame)."""
    table = []
    for c in range(64):
        lignes = []
        for dc, dr in directions:
            colonne, rangee, ligne = (c & 7) + dc, (c >> 3) + dr, []
            while 0 <= colonne < 8 and 0 <= rangee < 8:
                ligne.append(rangee * 8 + colonne)
                colonne += dc
                rangee += dr
            if ligne:
                lignes.append(ligne)
        table.append(lignes)
    return table


CAVALIER = _sauts([(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)])
ROI = _sauts([(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)])
FOU = _lignes([(1, 1), (1, -1), (-1, 1), (-1, -1)])
TOUR = _lignes([(1, 0), (-1, 0), (0, 1), (0, -1)])
DAME = [f + t for f, t in zip(FOU, TOUR)]
SAN = re.compile(r'([NBRQK]?)([a-h]?)([1-8]?)x?([a-h][1-8])')


class Position:
    """Une position. Jouer un coup en crée une nouvelle, l'ancienne ne change pas."""
    __slots__ = ('cases', 'blancs', 'roques', 'passant', 'demi_coups', 'numero')

    def __init__(self, fen=DEPART):
        champs = fen.split()
        self.cases = ['.'] * 64
        for i, rangee in enumerate(champs[0].split('/')):
            c = 8 * (7 - i)
            for signe in rangee:
                if signe.isdigit():
                    c += int(signe)
                else:
                    self.cases[c] = signe
                    c += 1
        self.blancs = champs[1] == 'w'      # le trait est-il aux Blancs ?
        self.roques = '' if champs[2] == '-' else champs[2]
        self.passant = None if champs[3] == '-' else case(champs[3])
        self.demi_coups = int(champs[4]) if len(champs) > 4 else 0
        self.numero = int(champs[5]) if len(champs) > 5 else 1

    def copie(self):
        n = Position.__new__(Position)
        n.cases = self.cases[:]
        n.blancs, n.roques, n.passant = self.blancs, self.roques, self.passant
        n.demi_coups, n.numero = self.demi_coups, self.numero
        return n

    def fen(self):
        rangees = []
        for r in range(7, -1, -1):
            rangee = ''.join(self.cases[8 * r:8 * r + 8])
            rangees.append(re.sub(r'\.+', lambda vides: str(len(vides[0])), rangee))
        return '%s %s %s %s %d %d' % ('/'.join(rangees), 'w' if self.blancs else 'b', self.roques or '-',
                                      '-' if self.passant is None else nom_case(self.passant), self.demi_coups, self.numero)

    def cle(self):
        """La position sans les compteurs : deux ordres de coups différents donnent la même clé."""
        return ''.join(self.cases) + ('w' if self.blancs else 'b') + self.roques

    # ---- attaques et échecs
    def attaquants(self, c, blancs):
        """Cases des pièces d'un camp qui attaquent la case c."""
        cases, trouves = self.cases, []
        pion, cavalier, fou, tour, dame, roi = 'PNBRQK' if blancs else 'pnbrqk'
        colonne, rangee = c & 7, (c >> 3) + (-1 if blancs else 1)
        if 0 <= rangee < 8:
            trouves += [8 * rangee + x for x in (colonne - 1, colonne + 1) if 0 <= x < 8 and cases[8 * rangee + x] == pion]
        trouves += [t for t in CAVALIER[c] if cases[t] == cavalier]
        trouves += [t for t in ROI[c] if cases[t] == roi]
        for lignes, piece in ((FOU[c], fou), (TOUR[c], tour)):
            for ligne in lignes:
                for t in ligne:
                    if cases[t] != '.':
                        if cases[t] in (piece, dame):
                            trouves.append(t)
                        break
        return trouves

    def roi(self, blancs):
        return self.cases.index('K' if blancs else 'k')

    def en_echec(self):
        """Le camp au trait est-il en échec ?"""
        return bool(self.attaquants(self.roi(self.blancs), not self.blancs))

    # ---- coups
    def _pseudo_legaux(self, seulement=None):
        """Tous les coups du camp au trait, ou d'une seule sorte de pièce, sans vérifier que son roi reste à l'abri."""
        cases, blancs, coups = self.cases, self.blancs, []
        for s, piece in enumerate(cases):
            if piece == '.' or piece.isupper() != blancs or seulement and piece != seulement:
                continue
            genre = piece.upper()
            if genre == 'P':
                coups += self._coups_de_pion(s)
            elif genre in 'NK':
                coups += [(s, t, None) for t in (CAVALIER if genre == 'N' else ROI)[s] if cases[t] == '.' or cases[t].isupper() != blancs]
                if genre == 'K':
                    coups += self._coups_de_roque(s)
            else:
                for ligne in {'B': FOU, 'R': TOUR, 'Q': DAME}[genre][s]:
                    for t in ligne:
                        if cases[t] == '.' or cases[t].isupper() != blancs:
                            coups.append((s, t, None))
                        if cases[t] != '.':
                            break
        return coups

    def _coups_de_pion(self, s):
        cases, blancs = self.cases, self.blancs
        sens, depart, arrivee = (8, 1, 7) if blancs else (-8, 6, 0)
        cibles = []
        if cases[s + sens] == '.':
            cibles.append(s + sens)
            if s >> 3 == depart and cases[s + 2 * sens] == '.':
                cibles.append(s + 2 * sens)
        for dc in (-1, 1):
            if 0 <= (s & 7) + dc < 8:
                t = s + sens + dc
                if t == self.passant or cases[t] != '.' and cases[t].isupper() != blancs:
                    cibles.append(t)
        return [(s, t, p) for t in cibles for p in ('qrbn' if t >> 3 == arrivee else (None,))]

    def _coups_de_roque(self, s):
        cases, blancs = self.cases, self.blancs
        base = 0 if blancs else 56
        roi, dame, tour = ('K', 'Q', 'R') if blancs else ('k', 'q', 'r')
        coups = []
        if s != base + 4 or self.attaquants(s, not blancs):
            return coups
        if roi in self.roques and cases[base + 5:base + 7] == ['.', '.'] and cases[base + 7] == tour and not self.attaquants(base + 5, not blancs):
            coups.append((s, base + 6, None))
        if dame in self.roques and cases[base + 1:base + 4] == ['.', '.', '.'] and cases[base] == tour and not self.attaquants(base + 3, not blancs):
            coups.append((s, base + 2, None))
        return coups

    def _legal(self, coup):
        n = self.jouer(coup)
        return not n.attaquants(n.roi(self.blancs), not self.blancs)

    def legaux(self):
        return [c for c in self._pseudo_legaux() if self._legal(c)]

    def jouer(self, coup):
        """La position après le coup."""
        s, t, promotion = coup
        n = self.copie()
        cases, blancs, piece = n.cases, self.blancs, self.cases[s]
        genre, prise = piece.upper(), cases[t] != '.'
        cases[s] = '.'
        cases[t] = piece if not promotion else promotion.upper() if blancs else promotion
        if genre == 'P' and t == self.passant and not prise and (s & 7) != (t & 7):      # prise en passant
            cases[t - 8 if blancs else t + 8] = '.'
            prise = True
        if genre == 'K' and abs(s - t) == 2:      # roque : la tour suit
            de, vers = (t + 1, t - 1) if t > s else (t - 2, t + 1)
            cases[vers], cases[de] = cases[de], '.'
        if n.roques:
            if genre == 'K':
                n.roques = ''.join(x for x in n.roques if x.isupper() != blancs)
            for coin, droit in ((0, 'Q'), (7, 'K'), (56, 'q'), (63, 'k')):
                if coin in (s, t):
                    n.roques = n.roques.replace(droit, '')
        n.passant = (s + t) // 2 if genre == 'P' and abs(s - t) == 16 else None
        n.demi_coups = 0 if prise or genre == 'P' else n.demi_coups + 1
        n.numero += not blancs
        n.blancs = not blancs
        return n

    def passer(self):
        """La même position, avec le trait à l'autre camp."""
        n = self.copie()
        n.blancs, n.passant = not n.blancs, None
        return n

    # ---- notations
    def uci(self, coup):
        return nom_case(coup[0]) + nom_case(coup[1]) + (coup[2] or '')

    def lire_uci(self, uci):
        return case(uci[:2]), case(uci[2:4]), uci[4:] or None

    def san(self, coup):
        s, t, promotion = coup
        piece, n = self.cases[s], self.jouer(coup)
        genre = piece.upper()
        if genre == 'K' and abs(s - t) == 2:
            texte = 'O-O' if t > s else 'O-O-O'
        elif genre == 'P':
            prise = (s & 7) != (t & 7)
            texte = (nom_case(s)[0] + 'x' if prise else '') + nom_case(t) + ('=' + promotion.upper() if promotion else '')
        else:
            jumelles = [c[0] for c in self._pseudo_legaux(piece) if c[1] == t and c[0] != s and self._legal(c)]
            precision = ''
            if jumelles:      # deux pièces identiques peuvent venir là : on précise laquelle
                if all((j & 7) != (s & 7) for j in jumelles):
                    precision = nom_case(s)[0]
                elif all((j >> 3) != (s >> 3) for j in jumelles):
                    precision = nom_case(s)[1]
                else:
                    precision = nom_case(s)
            texte = genre + precision + ('x' if self.cases[t] != '.' else '') + nom_case(t)
        if n.en_echec():
            texte += '+' if n.legaux() else '#'
        return texte

    def lire_san(self, san):
        """'Nbxd7+' -> le coup correspondant. ValueError s'il est illisible, illégal ou ambigu."""
        texte = san.rstrip('+#!?')
        if texte in ('O-O', 'O-O-O'):
            base = 0 if self.blancs else 56
            coup = (base + 4, base + 6 if texte == 'O-O' else base + 2, None)
            if coup not in self._coups_de_roque(base + 4) or self.cases[base + 4] != ('K' if self.blancs else 'k'):
                raise ValueError('roque illégal : ' + self.fen())
            return coup
        texte, _, promotion = texte.partition('=')
        lu = SAN.fullmatch(texte)
        if not lu:
            raise ValueError('coup illisible : ' + san)
        genre, colonne, rangee, arrivee = lu.groups()
        piece, t = genre or 'P', case(arrivee)
        piece = piece if self.blancs else piece.lower()
        possibles = [c for c in self._pseudo_legaux(piece)
                     if c[1] == t and c[2] == (promotion.lower() or None)
                     and colonne in ('', nom_case(c[0])[0]) and rangee in ('', nom_case(c[0])[1]) and self._legal(c)]
        if len(possibles) != 1:
            raise ValueError('coup illégal ou ambigu : %s dans %s' % (san, self.fen()))
        return possibles[0]

    # ---- matériel
    def echange(self, c):
        """Points gagnés par le camp au trait s'il commence les prises sur la case c."""
        if self.cases[c] == '.' or self.cases[c].isupper() == self.blancs:
            return 0
        for a in sorted(self.attaquants(c, self.blancs), key=lambda a: VALEURS[self.cases[a].upper()]):
            promotion = 'q' if self.cases[a].upper() == 'P' and c >> 3 in (0, 7) else None
            coup = (a, c, promotion)
            if self._legal(coup):
                gain = VALEURS[self.cases[c].upper()] + (8 if promotion else 0)
                return max(0, gain - self.jouer(coup).echange(c))
        return 0

    def en_prise(self, blancs):
        """Pièces d'un camp que l'autre gagne par un simple échange : [(case, pièce, points)]. Le roi n'en fait pas partie."""
        p = self if self.blancs != blancs else self.passer()
        gains = [(c, p.echange(c)) for c in range(64) if p.cases[c] != '.' and p.cases[c].isupper() == blancs and p.cases[c].upper() != 'K']
        return [(nom_case(c), p.cases[c].upper(), g) for c, g in gains if g > 0]

    def materiel(self, blancs):
        """Points d'un camp, sans compter le roi."""
        return sum(VALEURS[p.upper()] for p in self.cases if p != '.' and p.isupper() == blancs and p.upper() != 'K')


def lire_pgn(pgn, limite=None):
    """Les coups d'une partie : [(coup en SAN, secondes restantes à la pendule ou None)]. limite : nombre de demi-coups à lire."""
    corps, coups = re.sub(r'(?m)^\[.*$', '', pgn), []      # sans les en-têtes [Event "…"]
    for mot in re.finditer(r'\{([^}]*)\}|\([^()]*\)|[^\s{}()]+', corps):
        pendule = re.search(r'%clk (\d+):(\d+):([\d.]+)', mot[1] or '')
        if pendule and coups:
            h, m, s = pendule.groups()
            coups[-1] = (coups[-1][0], int(h) * 3600 + int(m) * 60 + float(s))
        elif mot[0][0] not in '{(':
            san = re.sub(r'^\d+\.+', '', mot[0])      # « 1.e4 » ou « 1. e4 »
            if re.match('[a-hKQRBNO]', san):
                if limite and len(coups) >= limite:
                    break
                coups.append((san, None))
    return coups
