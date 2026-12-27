"""Essaie le coach dans un vrai navigateur, comme le ferait un nouvel utilisateur, sans contacter chess.com.

    python3 web/essayer.py chrome        (ou edge, firefox, safari, iphone, android)

Le site est servi comme le fait GitHub, à côté d'un chess.com de rechange. La page essai.html se sert du coach, et raconte ici ce qu'elle voit."""
import argparse
import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(ICI)]
from tests.outils import JOUR, OPERA, FauxChessCom    # noqa: E402
from web import construire                            # noqa: E402

RACINE = '/Personal-Chess-Coach/'
BERGER = '1.e4 e5 2.Qh5 Nc6 3.Bc4 Nf6 4.Qxf7#'      # le mat du berger : une gaffe à rejouer
ABANDON = OPERA.partition(' 16.')[0]                 # la partie de l'Opéra, abandonnée à deux coups du mat : elle est à finir
PARTICULIERES = {2: {'blancs': 'Adversaire', 'noirs': 'Joueur', 'coups': BERGER}, 3: {'gagnant': 'black', 'coups': ABANDON}, 7: {'genre': 'rapid'}}
TYPES = {'html': 'text/html; charset=utf-8', 'js': 'text/javascript; charset=utf-8', 'mjs': 'text/javascript; charset=utf-8', 'css': 'text/css; charset=utf-8',
         'json': 'application/json; charset=utf-8', 'txt': 'text/plain; charset=utf-8', 'wasm': 'application/wasm', 'webmanifest': 'application/manifest+json',
         'png': 'image/png', 'zip': 'application/zip'}
CHROMIUM = ['--headless=new', '--no-first-run', '--no-default-browser-check', '--user-data-dir={profil}']
CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', 'google-chrome'
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.0 Mobile/15E148 Safari/604.1'
ANDROID = 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36'
NAVIGATEURS = {
    'chrome': (CHROMIUM, *CHROME),
    'iphone': (CHROMIUM + ['--user-agent=' + IPHONE], *CHROME),      # Chrome s'y présente comme un iPhone : un vrai iPhone simulé étouffe les Mac de GitHub pendant dix minutes
    'android': (CHROMIUM + ['--user-agent=' + ANDROID], *CHROME),
    'edge': (CHROMIUM, r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge', 'microsoft-edge'),
    'firefox': (['--headless', '--no-remote', '--profile', '{profil}'], r'C:\Program Files\Mozilla Firefox\firefox.exe', '/Applications/Firefox.app/Contents/MacOS/firefox', 'firefox'),
    'safari': (['-a', 'Safari'], '/usr/bin/open'),
}


class Reponse(BaseHTTPRequestHandler):
    def repondre(self, code, contenu=b'', **entetes):
        self.send_response(code)
        for nom, valeur in dict(entetes, content_length=len(contenu)).items():
            self.send_header(nom.replace('_', '-'), str(valeur))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(contenu)

    def handle(self):
        try:
            super().handle()
        except ConnectionError:      # le navigateur a raccroché, par exemple parce que la page se recharge
            pass

    def log_message(self, *details):
        pass


class Site(Reponse):
    """Les fichiers du site, et les ordres de la page d'essai."""
    versions, version, panne, coupures, muets, recits = [], 0, False, [], [], queue.Queue()      # coupures et muets : les fichiers qui n'arrivent pas, et ceux qui se font attendre sans fin, une seule fois

    def do_GET(self):
        chemin = self.path.split('?')[0]
        if chemin == '/essai.html':
            with open(os.path.join(ICI, 'essai.html'), 'rb') as f:
                return self.repondre(200, f.read(), content_type=TYPES['html'])
        nom = chemin[len(RACINE):] or 'index.html'
        if nom in Site.muets:
            Site.muets.remove(nom)
            self.rfile.read(1)      # jusqu'à ce que le navigateur se lasse
            return self.raccrocher()
        if Site.panne or nom in Site.coupures:
            return self.raccrocher()
        contenu = self.versions[Site.version].get(nom) if chemin.startswith(RACINE) else None
        if contenu is None:
            return self.repondre(404)
        # GitHub laisse dix minutes de réserve à chaque fichier. Ici, celle de la page est finie, et pas celle des autres : le pire moment pour une mise à jour.
        entetes = {'etag': '"%s"' % hashlib.md5(contenu).hexdigest(), 'cache_control': 'no-cache' if nom == 'index.html' else 'max-age=600'}
        if self.headers['If-None-Match'] == entetes['etag']:
            return self.repondre(304, **entetes)
        self.repondre(200, contenu, content_type=TYPES[nom.rpartition('.')[2]], **entetes)

    do_HEAD = do_GET

    def do_POST(self):
        recu = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path == '/recit':
            self.recits.put(recu)
        elif self.path == '/ordre':
            Site.version, Site.panne, Site.coupures, Site.muets = [recu.get(nom, getattr(Site, nom)) for nom in ('version', 'panne', 'coupures', 'muets')]
            if recu.get('partie'):
                ChessCom.client.ajouter(99, int(time.time()) - 10)
        self.repondre(200)

    def raccrocher(self):
        self.close_connection = True


class ChessCom(Reponse):
    """L'API de chess.com, avec les seuls en-têtes qu'une page peut lire, écrits comme les siens."""
    client = FauxChessCom()

    def do_GET(self):
        if Site.panne:
            self.close_connection = True
            return
        pseudo, _, suite = self.path[len('/pub/player/'):].partition('/')
        reponse, parties = None, self.client.parties_du_mois
        if self.client.profil(pseudo):
            mois = tuple(map(int, suite.split('/')[1:3])) if suite.count('/') > 1 else None
            reponse = {'': self.client.profil(pseudo), 'games/archives': {'archives': ['games/%d/%02d' % m for m in sorted(parties)]},
                       'stats': {'chess_blitz': {'last': {'date': max(g['end_time'] for liste in parties.values() for g in liste)}}}}.get(suite)
            if mois:
                reponse = '\n\n'.join(map(self.pgn, parties.get(mois, []))) if suite.endswith('/pgn') else {'games': parties.get(mois, [])}
        contenu = (reponse if isinstance(reponse, str) else json.dumps(reponse or {'code': 0})).encode()
        self.repondre(404 if reponse is None else 200, contenu, content_type='application/json; charset=utf-8', access_control_allow_origin='*', cache_control='public, max-age=5',
                      expires=time.strftime('%a, %d %b %Y %H:%M:%S', time.gmtime(time.time() + 5)), last_modified=time.strftime('%A, %d-%b-%Y %H:%M:%S GMT+0000', time.gmtime()))

    @staticmethod
    def pgn(g):
        fin, (gagnant, score) = time.gmtime(g['end_time']), ('white', '1-0') if g['white']['result'] == 'win' else ('black', '0-1')
        entetes = {'Event': 'Live Chess', 'White': g['white']['username'], 'Black': g['black']['username'], 'Result': score, 'WhiteElo': 800, 'BlackElo': 800, 'TimeControl': g['time_control'],
                   'Termination': g[gagnant]['username'] + ' won by checkmate', 'EndDate': time.strftime('%Y.%m.%d', fin), 'EndTime': time.strftime('%H:%M:%S', fin), 'Link': g['url']}
        return ''.join('[%s "%s"]\n' % x for x in entetes.items()) + '\n' + g['pgn'].split('\n\n')[1] + ' ' + score


def servir(classe):
    serveur = ThreadingHTTPServer(('127.0.0.1', 0), classe)
    serveur.daemon_threads = True
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    return 'http://127.0.0.1:%d' % serveur.server_address[1]


def ouvrir(navigateur, adresse, profil):
    options, *chemins = NAVIGATEURS[navigateur]
    programme = next(filter(None, map(shutil.which, chemins)), None)
    if not programme:
        raise SystemExit('Ce navigateur n’est pas installé : ' + navigateur)
    return subprocess.Popen([programme] + [o.format(profil=profil) for o in options] + [adresse], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def suivre(delai):
    """Affiche le récit de la page. Vrai si tout a marché."""
    juste, fin = True, time.time() + delai
    while True:
        try:
            r = Site.recits.get(timeout=max(1, fin - time.time()))
        except queue.Empty:
            print('ÉCHEC : la page ne dit plus rien.')
            return False
        if 'fin' in r:
            print(r['fin'])
            return juste
        juste = juste and not r.get('echec')
        print('%s %5.1f s  %s%s' % ('ÉCHEC' if r.get('echec') else '   ok', r['secondes'], r['etape'], ' : ' + r['echec'] if r.get('echec') else ''), flush=True)


def main():
    options = argparse.ArgumentParser(description='Essaie le coach dans un vrai navigateur.')
    options.add_argument('navigateur', choices=NAVIGATEURS)
    options.add_argument('--delai', type=int, default=450, help='secondes avant d’abandonner (450 par défaut)')
    options = options.parse_args()
    for numero in range(1, 8):      # une par mois, ou presque, et assez avec les Blancs pour que le coach connaisse l'ouverture
        ChessCom.client.ajouter(numero, int(time.time()) - numero * 40 * JOUR, **PARTICULIERES.get(numero, {}))
    composants, essai = construire.composants(), [('chesscom.py', construire.CHESSCOM, servir(ChessCom)), ('navigateur.js', '}, 25000);', '}, 3000);')]      # l'essai est plus impatient
    nouveautes = [('index.html', '>Mon coach échecs</p>', '>Mon coach échecs, version 2</p>'), ('parties.js', "'Tes parties'", "'Tes parties, version 2'")]
    reponses = [('app.js', 'const r = await api(', 'const r = window.reponses?.shift() ?? await api(')]
    Site.versions = [construire.fabriquer(composants, essai + suite) for suite in ([], nouveautes, reponses)]
    profil = tempfile.mkdtemp()
    programme = ouvrir(options.navigateur, servir(Site) + '/essai.html', profil)
    try:
        juste = suivre(options.delai)
    finally:
        programme.terminate()
        programme.wait()
        shutil.rmtree(profil, ignore_errors=True)
    sys.exit(0 if juste else 1)


if __name__ == '__main__':
    main()
