"""Le petit serveur local : il donne la page au navigateur et transmet ses demandes au coach. Il n'est visible que depuis cet appareil."""
import http.client
import json
import os
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import demandes
from .suivi import Coach

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'page')
GENRES = {'.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.txt': 'text/plain'}
PORT = 8765
# La page n'a le droit de charger que ses propres fichiers, les deux polices de Google et les photos de profil de chess.com.
POLITIQUE = ("default-src 'none'; script-src 'self'; connect-src 'self'; img-src data: https://images.chesscomfiles.com; "
             "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
             "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def edition():
    """Change quand un fichier de la page change : la page ouverte se recharge alors toute seule."""
    return int(max(os.path.getmtime(os.path.join(PAGE, f)) for f in os.listdir(PAGE)))


class Reponse(BaseHTTPRequestHandler):
    """Répond à une seule demande par connexion (c'est le réglage de base de Python) : un site ne peut donc pas en glisser une
    deuxième, valable celle-là, dans le contenu d'une demande refusée."""
    coach = None
    cle = None      # sur un téléphone, la page doit la présenter (voir telephone.py)

    def log_message(self, *details):
        pass

    def envoyer(self, corps, genre='application/json', code=200):
        if not isinstance(corps, bytes):
            corps = json.dumps(corps, ensure_ascii=False, separators=(',', ':')).encode()
        self.send_response(code)
        self.send_header('Content-Type', genre + '; charset=utf-8')
        self.send_header('Content-Length', str(len(corps)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', POLITIQUE)
        try:
            self.end_headers()
            self.wfile.write(corps)
        except ConnectionError:      # la page s'est fermée entre-temps
            pass

    def local(self):
        """N'accepte que la page du coach : ni un site qui viserait ce port, ni une autre application du téléphone."""
        port = self.server.server_address[1]
        hotes, origine = ('localhost:%d' % port, '127.0.0.1:%d' % port), self.headers.get('Origin')
        connue = self.cle is None or 'cle=' + self.cle in (self.headers.get('Cookie') or '').split('; ')
        if connue and self.headers.get('Host') in hotes and (origine is None or origine in ['http://' + h for h in hotes]):
            return True
        self.envoyer({'erreur': 'Accès refusé.'}, code=403)
        return False

    def do_GET(self):
        chemin = self.path.split('?')[0]
        fichier = 'index.html' if chemin == '/' else chemin[1:]
        if not self.local():
            return
        if fichier not in os.listdir(PAGE):
            return self.repondre(chemin)
        with open(os.path.join(PAGE, fichier), 'rb') as f:
            self.envoyer(f.read(), GENRES[os.path.splitext(fichier)[1]])

    def do_POST(self):
        longueur = self.headers.get('Content-Length', '0')
        if not re.fullmatch(r'\d{1,5}', longueur):
            return self.envoyer({'erreur': 'Demande illisible.'}, code=400)
        contenu = self.rfile.read(int(longueur))      # avant tout refus : raccrocher sans l'avoir lu couperait la réponse
        if self.local():
            self.repondre(self.path, contenu)

    def repondre(self, chemin, contenu=None):
        code, reponse = demandes.repondre(self.coach, chemin, contenu, '' if sys.platform == 'android' else ' Le détail est dans la fenêtre où il tourne.')
        if chemin == '/api/etat' and code == 200:
            reponse['page'] = edition()
        self.envoyer(reponse, code=code)


# ---------------------------------------------------------------- lancement sur un ordinateur
# Les modules qui ne servent qu'ici sont importés sur place : un téléphone démarre plus vite sans eux.
class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != 'win32'      # sous Windows, cette option laisserait deux programmes prendre le même port

    def handle_error(self, demande, adresse):
        if not isinstance(sys.exc_info()[1], ConnectionError):      # une page qui se ferme n'est pas une erreur
            super().handle_error(demande, adresse)


def deja_lance(port):
    import urllib.request
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/ping' % port, timeout=1) as f:
            return json.load(f) == {'coach': True}
    except (OSError, ValueError, http.client.HTTPException):
        return False


def ouvrir(adresse, navigateur=None):
    """Ouvre la page dans le navigateur choisi (réglage « navigateur », sur Mac), ou dans celui par défaut."""
    if navigateur and sys.platform == 'darwin':
        import subprocess
        if subprocess.run(['/usr/bin/open', '-a', navigateur, adresse], stderr=subprocess.DEVNULL).returncode == 0:
            return
    import webbrowser
    webbrowser.open(adresse)


def main():
    import argparse
    options = argparse.ArgumentParser(description='Ton coach d’échecs personnel, sur ton ordinateur.')
    options.add_argument('--port', type=int, help='port du serveur (%d par défaut)' % PORT)
    options.add_argument('--sans-ouvrir', action='store_true', help='ne pas ouvrir le navigateur')
    choix = options.parse_args()
    if choix.port is not None and not 1024 <= choix.port <= 65525:
        options.error('le port doit être entre 1024 et 65525')
    try:
        coach = Coach()
    except OSError as e:
        sys.exit('Le coach ne peut pas lire ses données : %s' % e)
    port, navigateur = choix.port or coach.reglages.get('port', PORT), coach.reglages.get('navigateur')

    def rejoindre(p):
        print('Le coach tourne déjà : http://localhost:%d' % p)
        if not choix.sans_ouvrir:
            ouvrir('http://localhost:%d' % p, navigateur)

    if deja_lance(port):
        return rejoindre(port)
    Reponse.coach, serveur = coach, None
    for p in range(port, port + 10):
        try:
            serveur = Serveur(('127.0.0.1', p), Reponse)
            break
        except OSError:      # port pris : par un autre programme, ou par le coach déjà lancé
            if deja_lance(p):
                return rejoindre(p)
    if not serveur:
        sys.exit('Aucun port libre entre %d et %d.' % (port, port + 9))
    adresse = 'http://localhost:%d' % serveur.server_address[1]
    print('Mon coach échecs est ouvert : %s\nLaisse cette fenêtre ouverte. Ferme-la pour arrêter.' % adresse, flush=True)
    if not choix.sans_ouvrir:
        threading.Timer(.4, ouvrir, (adresse, navigateur)).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
