"""Le coach dans l'application Android. Java appelle demarrer(), puis affiche la page.

C'est le même serveur que sur un ordinateur, avec le Stockfish fourni dans l'application. Mais sur un téléphone, les autres
applications voient aussi ce port : la page doit donc présenter une clé, tirée au sort à chaque lancement."""
import os
import secrets
import threading

from . import serveur
from .suivi import Coach


def demarrer(donnees, stockfish, signaler):
    """Lance le coach. Rend le port et la clé de la page. signaler(faites, restantes) suit les analyses en cours."""
    os.environ['STOCKFISH'] = stockfish      # jamais dans les réglages : son chemin change à chaque mise à jour
    coach = Coach(donnees)
    coach.signaler = signaler
    serveur.Reponse.coach, serveur.Reponse.cle = coach, secrets.token_urlsafe(32)
    ecoute = serveur.Serveur(('127.0.0.1', 0), serveur.Reponse)
    threading.Thread(target=ecoute.serve_forever, daemon=True).start()
    return ecoute.server_address[1], serveur.Reponse.cle


def arreter():
    """Le bouton « Arrêter » de la notification."""
    serveur.Reponse.coach.arreter()
