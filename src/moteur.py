"""Trouve Stockfish sur l'ordinateur et dialogue avec lui (protocole UCI)."""
import os
import queue
import shutil
import subprocess
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOSSIER = os.path.join(RACINE, 'moteur')      # on peut y déposer Stockfish, sans l'installer
HABITUELS = ('/opt/homebrew/bin/stockfish', '/usr/local/bin/stockfish', '/usr/games/stockfish', '/usr/bin/stockfish', '/snap/bin/stockfish')


class StockfishAbsent(RuntimeError):
    """Stockfish n'est pas installé, ou pas à un endroit connu."""


def _executable(chemin):
    if sys.platform == 'win32':
        return chemin.lower().endswith('.exe') and os.path.isfile(chemin)
    return os.path.isfile(chemin) and os.access(chemin, os.X_OK)


def trouver(choix=None):
    """Chemin de Stockfish, ou None. On regarde dans l'ordre : le réglage, la variable STOCKFISH, le dossier « moteur », le système."""
    for chemin in (choix, os.environ.get('STOCKFISH')):
        if chemin and _executable(os.path.expanduser(chemin)):
            return os.path.expanduser(chemin)
    for dossier, _, fichiers in os.walk(DOSSIER):
        for f in sorted(fichiers):
            if f.lower().startswith('stockfish') and _executable(os.path.join(dossier, f)):
                return os.path.join(dossier, f)
    return shutil.which('stockfish') or next((c for c in HABITUELS if _executable(c)), None)


class Moteur:
    """Un Stockfish sur un seul cœur. On en lance plusieurs pour aller plus vite."""

    def __init__(self, chemin):
        options = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}
        self.programme = subprocess.Popen([chemin], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                          universal_newlines=True, bufsize=1, **options)
        self.variantes = 1
        self.dire('uci')
        self.attendre('uciok')
        self.dire('setoption name Threads value 1')
        self.dire('setoption name Hash value 64')
        self.dire('isready')
        self.attendre('readyok')

    def dire(self, ligne):
        self.programme.stdin.write(ligne + '\n')
        self.programme.stdin.flush()

    def attendre(self, debut):
        """Lit les réponses jusqu'à la ligne qui commence par « debut »."""
        lignes = []
        while True:
            ligne = self.programme.stdout.readline()
            if not ligne:
                raise RuntimeError('Stockfish s’est arrêté.')
            lignes.append(ligne.rstrip())
            if ligne.startswith(debut):
                return lignes

    def evaluer(self, coups, noeuds, variantes=1):
        """Évalue la position après ces coups (UCI). Rend les meilleures suites, chacune {t: 'cp' ou 'mate', v: valeur, pv: coups}."""
        if variantes != self.variantes:
            self.dire('setoption name MultiPV value %d' % variantes)
            self.variantes = variantes
        self.dire('position startpos' + (' moves ' + ' '.join(coups) if coups else ''))
        self.dire('go nodes %d' % noeuds)
        suites = {}
        for ligne in self.attendre('bestmove'):
            if ligne.startswith('info') and ' pv ' in ligne and ' score ' in ligne and 'bound' not in ligne:
                mots = ligne.split()
                i = mots.index('score')
                rang = int(mots[mots.index('multipv') + 1]) if 'multipv' in mots else 1
                suites[rang] = {'t': mots[i + 1], 'v': int(mots[i + 2]), 'pv': mots[mots.index('pv') + 1:]}
        return [suites[rang] for rang in sorted(suites)]

    def fermer(self):
        try:
            self.dire('quit')
            self.programme.wait(timeout=2)
        except Exception:
            self.programme.kill()


class Equipe:
    """Plusieurs Stockfish qui se partagent le travail : with Equipe(chemin, 4) as equipe: equipe.evaluer(...)"""

    def __init__(self, chemin, nombre):
        if not chemin:
            raise StockfishAbsent('Stockfish est introuvable sur cet ordinateur.')
        self.chemin, self.nombre, self.moteurs, self.libres = chemin, nombre, [], queue.Queue()

    def __enter__(self):
        try:
            for _ in range(self.nombre):
                self.moteurs.append(Moteur(self.chemin))
                self.libres.put(self.moteurs[-1])
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *erreur):
        for m in self.moteurs:
            m.fermer()

    def evaluer(self, coups, noeuds, variantes=1):
        m = self.libres.get()
        try:
            return m.evaluer(coups, noeuds, variantes)
        finally:
            self.libres.put(m)
