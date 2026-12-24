"""Fabrique la version pour navigateur : un dossier de fichiers à publier tels quels, sans serveur.

    python3 web/construire.py            le résultat est dans web/site

GitHub le fait à chaque changement, puis publie le résultat (.github/workflows/site.yml)."""
import argparse
import base64
import hashlib
import io
import json
import os
import re
import shutil
import tarfile
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
CHESSCOM = 'https://api.chess.com'
STOCKFISH = 'https://github.com/nmrugg/stockfish.js/releases/download/v19.0.2/'
PYODIDE = 'https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz'
# Ce qui ne vient pas du projet : où le mettre, où le prendre, et l'empreinte SHA-256 attendue.
COMPOSANTS = {
    'pyodide/pyodide.mjs': (PYODIDE, '1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70'),
    'pyodide/pyodide.asm.mjs': (PYODIDE, '22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972'),
    'pyodide/pyodide.asm.wasm': (PYODIDE, 'e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329'),
    'pyodide/pyodide-lock.json': (PYODIDE, '5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010'),
    'pyodide/python_stdlib.zip': (PYODIDE, '2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28'),
    'stockfish/stockfish-19-lite-single.js': (STOCKFISH + 'stockfish-19-lite-single.js', '2ecba87750dc4dbd47085c1975610980f0cedba87ebab2e47a91f43ba5c3404c'),
    'stockfish/stockfish-19-lite-single.wasm': (STOCKFISH + 'stockfish-19-lite-single.wasm', 'ee4f115bdb2d32cadf96cada104a05b5ec257d7ad6f57582190b49bc71f096de'),
}
# La page n'a le droit de charger que ses propres fichiers, les parties et les photos de profil de chess.com, et les deux polices de Google.
POLITIQUE = ("default-src 'none'; script-src 'self'; worker-src 'self'; manifest-src 'self'; connect-src 'self'; img-src 'self' data: https://images.chesscomfiles.com; "
             "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; base-uri 'none'; form-action 'none'")
TETE = '''<meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="%s">
  <meta name="description" content="Ton coach d’échecs personnel : il lit tes parties chess.com, Stockfish cherche tes erreurs, et tout reste sur ton appareil.">
  <meta name="theme-color" content="#0c192b">
  <link rel="manifest" href="manifest.webmanifest">
  <link rel="apple-touch-icon" href="icones/pleine-512.png">''' % POLITIQUE


def lire(*noms):
    with open(os.path.join(RACINE, *noms), encoding='utf-8') as f:
        return f.read()


def remplacer(texte, avant, apres):
    if texte.count(avant) != 1:
        raise SystemExit('Introuvable, ou présent plusieurs fois : ' + avant)
    return texte.replace(avant, apres)


def composants():
    """Le contenu de chaque composant : déjà téléchargé dans web/composants, ou pris sur Internet. Son empreinte est vérifiée à chaque fois."""
    contenus, paquets = {}, {}
    for nom, (adresse, empreinte) in COMPOSANTS.items():
        garde = os.path.join(ICI, 'composants', *nom.split('/'))
        if os.path.exists(garde):
            with open(garde, 'rb') as f:
                contenu = f.read()
        else:
            if adresse not in paquets:
                print('Je télécharge', adresse)
                with urllib.request.urlopen(adresse, timeout=60) as f:
                    paquets[adresse] = f.read()
            contenu = paquets[adresse]
            if adresse.endswith('.tgz'):
                with tarfile.open(fileobj=io.BytesIO(contenu)) as paquet:
                    contenu = paquet.extractfile('package/' + nom.split('/')[-1]).read()
        if hashlib.sha256(contenu).hexdigest() != empreinte:
            raise SystemExit('Ce n’est pas le fichier attendu : ' + (garde if os.path.exists(garde) else adresse))
        if not os.path.exists(garde):
            os.makedirs(os.path.dirname(garde), exist_ok=True)
            with open(garde, 'wb') as f:
                f.write(contenu)
        contenus[nom] = contenu
    return contenus


def licences():
    """La liste des logiciels fournis, puis les textes communs avec l'application Android."""
    _, gpl, python, _ = re.split(r'(?m)^(?==+ TEXTE \d)', lire('android', 'licences.txt'))
    return lire('web', 'licences.txt') + '\n\n' + gpl + python


def fabriquer(contenus, retouches=()):
    """Tous les fichiers du site : {nom: contenu}. retouches : pour les essais, des (nom, avant, après) à changer dans les fichiers du projet."""
    page, sources = os.path.join(RACINE, 'src', 'page'), os.path.join(RACINE, 'src')
    textes = {nom: lire('src', 'page', nom) for nom in os.listdir(page)}
    textes.update({nom: lire('web', nom) for nom in ('navigateur.js', 'travail.js', 'manifest.webmanifest')})
    python = {nom: lire('src', nom) for nom in sorted(os.listdir(sources)) if nom.endswith(('.py', '.txt')) and nom not in ('serveur.py', 'telephone.py')}
    for nom, avant, apres in retouches:
        ensemble = python if nom in python else textes
        ensemble[nom] = remplacer(ensemble[nom], avant, apres)
    accueil = remplacer(textes['index.html'], '<meta charset="utf-8">', TETE)
    textes['index.html'] = remplacer(accueil, '<script type="module" src="app.js">', '<script type="module" src="navigateur.js">')
    textes['coach.json'] = json.dumps(python, ensure_ascii=False)
    fichiers = {nom: texte.encode() for nom, texte in dater(textes).items()}
    fichiers['licences.txt'] = licences().encode()
    for nom in os.listdir(os.path.join(ICI, 'icones')):
        if nom.endswith('.png'):
            with open(os.path.join(ICI, 'icones', nom), 'rb') as f:
                fichiers['icones/' + nom] = f.read()
    return lister(dict(contenus, **fichiers))


def dater(textes):
    """Ajoute une version à l'adresse des fichiers de la page, partout où elle les demande. Sans cela, Safari mélange parfois ceux de deux versions."""
    version = hashlib.sha256(''.join(textes[nom] for nom in sorted(textes)).encode()).hexdigest()[:8]
    noms = '|'.join(re.escape(nom) for nom in textes if nom.endswith(('.js', '.css', '.json')))
    return {nom: texte if nom == 'coach.json' else re.sub(r"""(["'])((?:\./)?(?:%s))\1""" % noms, r'\1\2?%s\1' % version, texte) for nom, texte in textes.items()}


def lister(fichiers):
    """Ajoute sw.js, qui garde le site sur l'appareil : il connaît l'empreinte de chaque fichier."""
    empreintes = {nom: base64.b64encode(hashlib.sha256(contenu).digest()).decode() for nom, contenu in sorted(fichiers.items()) if nom != 'sw.js'}
    return dict(fichiers, **{'sw.js': remplacer(lire('web', 'sw.js'), 'const FICHIERS = {};', 'const FICHIERS = %s;' % json.dumps(empreintes, indent=2)).encode()})


def main():
    options = argparse.ArgumentParser(description='Fabrique la version pour navigateur.')
    options.add_argument('--sortie', default=os.path.join(ICI, 'site'), help='le dossier à remplir (web/site par défaut) ; ce qu’il contient est effacé')
    sortie = options.parse_args().sortie
    fichiers = fabriquer(composants())
    shutil.rmtree(sortie, ignore_errors=True)
    for nom, contenu in fichiers.items():
        chemin = os.path.join(sortie, *nom.split('/'))
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, 'wb') as f:
            f.write(contenu)
    print('%d fichiers, %.1f Mo, dans %s' % (len(fichiers), sum(map(len, fichiers.values())) / 1e6, sortie))


if __name__ == '__main__':
    main()
