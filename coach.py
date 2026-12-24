#!/usr/bin/env python3
"""Lance ton coach d'échecs et l'ouvre dans ton navigateur : python3 coach.py"""
import sys

if sys.version_info < (3, 9):
    sys.exit('Il faut Python 3.9 ou plus récent. Tu as Python %d.%d.' % sys.version_info[:2])
sys.dont_write_bytecode = True

from src.serveur import main

if __name__ == '__main__':
    main()
