"""Tout ce que le coach garde de toi, dans un seul fichier : pour ne rien perdre, ou pour retrouver tes analyses sur un autre appareil.

Relire ce fichier n'efface rien : chaque appareil garde ce que l'autre n'avait pas. Entre deux analyses de la même partie, la plus récente gagne,
et un commentaire écrit à la main survit toujours.
"""
import base64
import binascii
import gzip
import json
import re
import time
import zlib

from . import chesscom
from .entrainement import RYTHME

FORME = 1      # à augmenter si la forme du fichier change : un ancien coach refusera alors les nouveaux fichiers au lieu de mal les lire
CONTENU = {'historique': list, 'parties': dict, 'trouves': list, 'finies': list, 'revisions': dict, 'conseils': dict, 'reglages': dict}
A_LA_MAIN = 'lu', 'dec', 'fen', 'resume', 'lecon'
LIGNE = {'id': str, 'fin': int, 'cadence': str, 'controle': str, 'couleur': str, 'adversaire': str, 'resultat': str, 'elo': int, 'elo_lui': int, 'classee': bool, 'debut': str}


class Illisible(ValueError):
    """Ce fichier ne peut pas être relu. Le message dit pourquoi."""


def ecrire(pseudo, contenu, complet):
    """Le nom du fichier, et son contenu en base64 : du JSON compressé."""
    donnees = json.dumps(dict(contenu, coach=FORME, pseudo=pseudo, complet=complet), ensure_ascii=False, separators=(',', ':')).encode()
    return {'nom': 'Coach échecs, %s, %s.coach' % (pseudo, time.strftime('%Y-%m-%d')), 'contenu': base64.b64encode(gzip.compress(donnees, 6)).decode()}


def lire(texte):
    """Ce que contient ce fichier. Tout est vérifié avant d'écrire quoi que ce soit."""
    try:
        s = json.loads(gzip.decompress(base64.b64decode(texte, validate=True)))
        forme, pseudo = s['coach'], s['pseudo']
    except (binascii.Error, EOFError, KeyError, OSError, TypeError, ValueError, zlib.error):
        raise Illisible('Ce fichier n’est pas une sauvegarde du coach, ou il est abîmé.')
    if type(forme) is int and forme > FORME:
        raise Illisible('Cette sauvegarde vient d’une version plus récente du coach. Recharge la page, puis réessaie.')
    juste = (chesscom.pseudo_valide(pseudo) and isinstance(s.get('complet'), (int, float)) and all(isinstance(s.get(c), forme) for c, forme in CONTENU.items())
             and all(isinstance(h, dict) and all(isinstance(h.get(c), forme) for c, forme in LIGNE.items()) for h in s['historique'])
             and all(re.fullmatch(r'\w+', i) and isinstance(p, dict) and isinstance(p.get('m'), list) and p.get('id') == i for i, p in s['parties'].items())
             and all(isinstance(c, str) for liste in ('trouves', 'finies') for c in s[liste]))
    if not juste:
        raise Illisible('Ce fichier n’est pas une sauvegarde du coach, ou il est abîmé.')
    return s


def historiques(ici, autres):
    """Les parties des deux, reconnues à leur heure de fin. « par » manque dans celles d'un ancien coach."""
    connues = {h['fin'] for h in ici}
    return sorted(ici + [{c: h[c] for c in [*LIGNE, *(['par'] if isinstance(h.get('par'), str) else [])]} for h in autres if h['fin'] not in connues], key=lambda h: h['fin'])


def analyse(ici, autre):
    """La meilleure des deux analyses d'une même partie. « ici » : celle de cet appareil, ou None."""
    if not ici:
        return autre
    gardee, laissee = (autre, ici) if autre.get('regles', 0) > ici.get('regles', 0) else (ici, autre)
    if laissee.get('lu') and not gardee.get('lu'):
        gardee = dict(gardee, **{c: laissee[c] for c in A_LA_MAIN if c in laissee})
    if laissee.get('off') and not gardee.get('off'):      # les précisions données par chess.com valent mieux qu'une estimation
        gardee = dict(gardee, off=True, **{q: dict(gardee[q], prec=laissee[q]['prec'], clas=laissee[q]['clas']) for q in ('moi', 'lui')})
    return gardee


def reunir(ici, autres):
    return ici + [x for x in autres if x not in ici]


def revisions(ici, autres):
    """Pour chaque position, la réponse la plus récente. Pour chaque cadence, la dernière dose."""
    cartes, doses = dict(ici.get('cartes', {})), dict(ici.get('doses', {}))
    for c, carte in autres.get('cartes', {}).items():
        if c not in cartes or _vue(carte) > _vue(cartes[c]):
            cartes[c] = carte
    for c, d in autres.get('doses', {}).items():
        if c not in doses or (d['jour'], len(d['notes'])) > (doses[c]['jour'], len(doses[c]['notes'])):
            doses[c] = d
    return {'cartes': cartes, 'doses': doses}


def _vue(carte):
    """Le jour où tu as vu cette position pour la dernière fois."""
    rang, jour = carte
    return jour - RYTHME[rang]
