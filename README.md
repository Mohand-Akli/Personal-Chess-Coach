# Personal Chess Coach

This Python application turns your chess.com games into a personal chess coach that runs on your own computer, or on your Android phone. It reads your public games, analyzes them with Stockfish, labels every move the way chess.com does, shows the best move with an arrow, and tells you what to work on to reach your next rating milestone. It needs no password, no subscription and no extra Python package.

<br>

<a href="https://www.linkedin.com/in/mohand-akli-zidani" target="_blank">
<img src="https://img.shields.io/badge/LinkedIn-0077B5?&style=for-the-badge&logo=linkedin&logoColor=white" alt="linkedin" style="margin-bottom: 5px;" />
</a>

<br>

![Review of a game, with a label on every move and an arrow for the best move](docs/game-review.png)

## Table of Contents
- [Prerequisites](#prerequisites)
- [Key Features](#key-features)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Usage](#usage)
- [Notes](#notes)
- [License](#license)

## Prerequisites
- A chess.com username with public bullet, blitz or rapid games

On a phone, Android 8 or newer with a 64-bit processor. Nothing else to install: Stockfish is inside the app.

On a computer:
- Python 3.9 or newer
- [Stockfish](https://stockfishchess.org/download/), the free chess engine (see [Installation](#installation))
- A recent web browser

## Key Features
- **Game Import:** Read every bullet, blitz and rapid game of a player from the public chess.com API. After that, come back to the page when a game ends: it appears by itself, most of the time within seconds (`chesscom.py`, `guet.py`).
- **Game Review:** Evaluate each position with Stockfish and give each move one of the 11 chess.com labels, from *Brilliant* to *Blunder*, with an evaluation graph, an accuracy score and the best move as an arrow (`analyse.py`, `moteur.py`).
- **Plain-Language Explanations:** Say why a move is a mistake, what the opponent could answer and which question would have avoided it (`explications.py`).
- **Three Separate Reports:** Follow your rating, win rate, accuracy, clock and serious mistakes in bullet, blitz and rapid, never mixed together (`stats.py`).
- **Mistake Trainer:** Replay your own serious mistakes, sorted by type, and look for the best move before you see it (`stats.py`).
- **Rating Milestones:** Aim for the next 100 points in bullet, then blitz, then rapid. The next goal appears as soon as a milestone is passed, and a passed milestone stays passed (`stats.py`).
- **Automatic Advice:** Get a training plan, four questions to ask before each move and measurable goals, computed from your own numbers with simple rules, without any AI service (`conseils.py`).
- **Opening Repertoire:** Find the name of the openings you really play, the mistakes you repeat and the lines to learn (`repertoire.py`, `ouvertures.txt`).

- **Android App:** Get the same coach on a phone, with Stockfish included. Analyses go on when the screen is off (`android/`, `telephone.py`).

![Report for one time control: win rate, accuracy, serious mistakes and rating curve](docs/report.png)

## Project Structure
```text
├── .github/workflows/
│   ├── android.yml        # Builds the Android app
│   └── tests.yml          # Runs the tests on Linux, macOS and Windows
├── .gitignore
├── LICENSE
├── README.md
├── android/               # Android app: runs src/ and Stockfish on a phone
├── coach.py               # Start here
├── docs/                  # Screenshots
├── src/
│   ├── __init__.py
│   ├── analyse.py         # Labels, accuracy and turning point of a game
│   ├── chesscom.py        # Public chess.com API
│   ├── conseils.py        # Automatic advice
│   ├── echecs.py          # Rules of chess, FEN, SAN and PGN
│   ├── explications.py    # Sentences that explain each move
│   ├── guet.py            # When to ask chess.com for new games
│   ├── moteur.py          # Finds Stockfish and talks to it
│   ├── ouvertures.py      # Opening book
│   ├── ouvertures.txt     # Opening lines and names
│   ├── page/              # Web page (HTML, CSS, JavaScript)
│   ├── repertoire.py      # The openings you play
│   ├── serveur.py         # Local web server
│   ├── stats.py           # Statistics and milestones
│   ├── suivi.py           # Your games, settings and analysis queue
│   └── telephone.py       # Starts the coach inside the Android app
└── tests/                 # Tests, no Internet needed
```

## Installation

### On an Android phone

1. On your phone, download [coach-echecs.apk](https://github.com/Mohand-Akli/Personal-Chess-Coach/releases/latest/download/coach-echecs.apk), or scan this code:

   <img src="docs/qr.png" alt="QR code of the download link" width="180">

2. Open the file. The first time, Android asks you to allow your browser to install apps.
3. Tap **Install**, open **Coach échecs** and type your chess.com username.

   <img src="docs/phone.png" alt="The coach on a phone: the list of games and the review of a game" width="480">

### On a computer

1. Clone this repository:
   ```bash
   git clone https://github.com/Mohand-Akli/Personal-Chess-Coach.git
   cd Personal-Chess-Coach
   ```
2. Install Stockfish:
   - macOS, with [Homebrew](https://brew.sh):
     ```bash
     brew install stockfish
     ```
   - Ubuntu or Debian:
     ```bash
     sudo apt install stockfish
     ```
   - Windows: download the ZIP file from [stockfishchess.org](https://stockfishchess.org/download/), unzip it, and move the unzipped folder into a new folder named `moteur` inside this project.

There is no Python package to install.

## Usage

On a phone, open the app: there is nothing to start. On a computer, start the coach:

```bash
python3 coach.py
```

On Windows, use `python coach.py`.

Your browser opens `http://localhost:8765`. Type your chess.com username, and the coach reads all your games. Then click a game to analyze it, which takes about 20 seconds on a recent computer, or, the first time, let the coach analyze your last 20 games in one go. Keep the terminal window open while you use the coach.

- `--port`: Use another port than 8765.
- `--sans-ouvrir`: Do not open the browser.

The page has five tabs:
- **Mes parties:** your games. Click one to open its review.
- **Mon bilan:** your report for one time control.
- **Mes erreurs:** your serious mistakes, to replay.
- **Prochain palier:** your next milestone and how to reach it.
- **Mon ouverture:** the openings you play.

You can also list players to ignore, for example a friend you play for fun. Those games stay visible but do not count in your statistics.

To run the tests:

```bash
python3 -m unittest
```

## Notes
- **Python from python.org on macOS:** If the coach cannot find the certificates needed to reach chess.com, open the Python folder in Applications and run `Install Certificates.command`.
- **New games:** chess.com publishes a finished game within seconds, but then repeats the same answer for 30 minutes to whoever asks again. So the coach asks as rarely as it can, and has two looks at your games per half hour. When both are used, it tells you at what time your new game will appear. To see it at once, type your opponent's username.
- **Language:** The interface, the advice and the code comments are in French.
- **Privacy:** Your games, settings and analyses stay on your computer, in the `donnees` folder, or inside the app on your phone. The coach only contacts chess.com, for public games and profile pictures, and Google Fonts, for the two fonts of the page. The page cannot be reached from another device.
- **Estimates:** chess.com does not publish its accuracy formula. The one used here was tuned on 209 games with official figures, and is about 4 points away from them on average. The labels follow the [rules published by chess.com](https://support.chess.com/en/articles/8572705-how-are-moves-classified-what-is-a-blunder-or-brilliant-etc), but some moves may get a different one. When a game has already been reviewed on chess.com, the coach shows the official accuracy. These settings are made for Stockfish 19: the evaluations of Stockfish 17, the version inside the Android app, are first converted to the same scale.
- **Phone and computer:** They do not share their analyses. The app contains Stockfish 17.1, as published by its authors. Uninstalling the app deletes its analyses. This Stockfish needs 4 KB memory pages, the default on current phones: it does not start on a phone switched to 16 KB pages in the developer options.
- **Building the Android app:** Open the `android` folder in Android Studio, or run `sh gradlew assembleDebug` inside it (`gradlew.bat assembleDebug` on Windows). It needs a JDK 17 or newer, the Android SDK and Python 3.14. Stockfish is downloaded and checked during the build.
- **Another copy of Stockfish:** Set the `STOCKFISH` environment variable to the path of the program you want to use.
- **Your own advice:** A `conseils.json` file in `donnees/joueurs/<username>/` replaces the automatic texts. It looks like `{"disc": {"blitz": {...}}, "ouv": {...}}`: each time control uses the format returned by `src/conseils.py`, and the openings use the one returned by `src/repertoire.py`.
- **Screenshots:** They show the Opera Game, played by Paul Morphy in 1858, and an imaginary player.
- This project is not affiliated with chess.com or Stockfish.

## License
MIT

The Android app also contains [Stockfish 17.1](https://github.com/official-stockfish/Stockfish/tree/sf_17.1), under the GNU GPL v3, as well as Python and Chaquopy. Their licenses are in [android/licences.txt](android/licences.txt).
