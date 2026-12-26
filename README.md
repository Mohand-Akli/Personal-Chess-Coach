# Personal Chess Coach

This application turns your chess.com games into a personal chess coach that runs on your own computer or phone. It reads your public games, analyzes them with Stockfish, labels every move the way chess.com does, shows the best move with an arrow, and tells you what to work on to reach your next rating milestone. It installs in seconds, and needs no password and no subscription.

<br>

<a href="https://www.linkedin.com/in/mohand-akli-zidani" target="_blank">
<img src="https://img.shields.io/badge/LinkedIn-0077B5?&style=for-the-badge&logo=linkedin&logoColor=white" alt="linkedin" style="margin-bottom: 5px;" />
</a>

<a href="https://mohand-akli.github.io/Personal-Chess-Coach/">
<img src="https://img.shields.io/badge/Install_on_Mac_or_Windows-81B64C?style=for-the-badge" alt="Install on Mac or Windows" height="42" />
</a>
<a href="https://mohand-akli.github.io/Personal-Chess-Coach/">
<img src="https://img.shields.io/badge/Install_on_iPhone_or_iPad-234669?style=for-the-badge&logo=apple&logoColor=white" alt="Install on iPhone or iPad" height="42" />
</a>
<a href="https://github.com/Mohand-Akli/Personal-Chess-Coach/releases/latest/download/coach-echecs.apk">
<img src="https://img.shields.io/badge/Install_on_Android-4B7399?style=for-the-badge&logo=android&logoColor=white" alt="Install on Android" height="42" />
</a>

<br>



<br>

![Review of a game, with a label on every move and an arrow for the best move](docs/game-review.png)

<p align="center">
<img src="docs/opera-game.png" alt="The end of the Opera Game, animated: a brilliant queen sacrifice, then checkmate" width="400" />
</p>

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
- On a computer: Mac, Windows or Linux, with a recent version of Chrome, Edge or Safari
- On an iPhone or iPad: iOS 16.4 or newer
- On an Android phone: Android 8 or newer, with a 64-bit processor

Nothing else to install: Stockfish, the free chess engine, is inside the app.

## Key Features
- **One-Click Installation:** Install the coach from a web page, without a terminal and without a security warning. It then has its own icon and window, opens without a connection and updates itself (`web/`).
- **iPhone and iPad App:** Add the same coach to the home screen, without the App Store and without an account. It opens full screen, even without a connection (`web/`).
- **Android App:** Get the same coach on an Android phone. Analyses go on when the screen is off (`android/`, `telephone.py`).
- **Game Import:** Read every bullet, blitz and rapid game of a player from the public chess.com API. After that, come back to the page when a game ends: it appears by itself, most of the time within seconds (`chesscom.py`, `guet.py`).
- **Game Review:** Evaluate each position with Stockfish and give each move one of the 12 chess.com labels, from *Brilliant* to *Blunder*, with an evaluation graph, an accuracy score and the best move as an arrow (`analyse.py`, `moteur.py`).
- **Playable Board:** Move the pieces in a reviewed game to see what another move would have given. Play on for both sides: Stockfish labels each move you try and shows the best reply (`variante.py`).
- **Arcade Animations:** Watch each move glide with a trail of light and captures burst. Brilliant moves, excellent moves and checkmates get a bubble, in the spirit of the chess.com style of the same name. Nothing moves if your device asks for less motion (`animation.js`).
- **Brilliant Moves:** Recognize a real sacrifice, even when the piece can only be taken later or the opponent does better to leave it (`analyse.py`).
- **Plain-Language Explanations:** Say why a move is a mistake, what the opponent could answer and which question would have avoided it (`explications.py`).
- **Three Separate Reports:** Follow your rating, win rate, accuracy, clock and serious mistakes in bullet, blitz and rapid, never mixed together (`stats.py`).
- **Mistake Trainer:** Replay your own serious mistakes, sorted by type, and look for the best move before you see it (`stats.py`).
- **Rating Milestones:** Aim for the next 100 points in bullet, then blitz, then rapid. The next goal appears as soon as a milestone is passed, and a passed milestone stays passed (`stats.py`).
- **Automatic Advice:** Get a training plan, four questions to ask before each move and measurable goals, computed from your own numbers with simple rules, without any AI service (`conseils.py`).
- **Opening Repertoire:** Find the name of the openings you really play, the mistakes you repeat and the lines to learn (`repertoire.py`, `ouvertures.txt`).

![Report for one time control: win rate, accuracy, serious mistakes and rating curve](docs/report.png)

## Project Structure
```text
├── .github/workflows/
│   ├── android.yml        # Builds the Android app
│   ├── site.yml           # Tries the web app in real browsers, then publishes it
│   └── tests.yml          # Runs the tests on Linux, macOS and Windows
├── .gitignore
├── LICENSE
├── README.md
├── android/               # Android app: runs src/ and Stockfish on a phone
├── coach.py               # Starts the coach from the source code
├── docs/                  # Screenshots
├── src/
│   ├── __init__.py
│   ├── analyse.py         # Labels, accuracy and turning point of a game
│   ├── chesscom.py        # Public chess.com API
│   ├── conseils.py        # Automatic advice
│   ├── demandes.py        # What the page can ask, and the answers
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
│   ├── telephone.py       # Starts the coach inside the Android app
│   ├── variante.py        # Evaluates the moves you try on the board
│   └── web.py             # Runs the coach inside a web browser
├── tests/                 # Tests, no Internet needed
└── web/                   # Web app: runs src/ and Stockfish in a browser
```

## Installation

### On a Mac or a PC

1. In Chrome or Edge, open **[mohand-akli.github.io/Personal-Chess-Coach](https://mohand-akli.github.io/Personal-Chess-Coach/)**.
2. Click **Installer** at the top of the page, and confirm.
3. Type your chess.com username.

That is all. The coach now has its own icon and window, and opens like any other app: from the Start menu on Windows, from Spotlight or the Dock on a Mac.

![First page of the coach, with the button that installs it](docs/install.png)

You can also use the page without installing anything. In other browsers:
- **Safari on a Mac:** in the **File** menu, choose **Add to Dock** (macOS Sonoma or newer).
- **Firefox:** the page works, but Chrome or Edge is needed to install it as an app.

### On an iPhone or an iPad

1. In Safari, open **[mohand-akli.github.io/Personal-Chess-Coach](https://mohand-akli.github.io/Personal-Chess-Coach/)**, or scan this code with the Camera app:

   <img src="docs/qr-web.png" alt="QR code of the web app" width="180">

2. Follow the three steps on the page: tap **Share**, then **Add to Home Screen**, then **Add**.
3. Open **Coach échecs** from your home screen and type your chess.com username.

### On an Android phone

1. On your phone, download [coach-echecs.apk](https://github.com/Mohand-Akli/Personal-Chess-Coach/releases/latest/download/coach-echecs.apk), or scan this code:

   <img src="docs/qr.png" alt="QR code of the download link" width="180">

2. Open the file. The first time, Android asks you to allow your browser to install apps.
3. Tap **Install**, open **Coach échecs** and type your chess.com username.

   <img src="docs/phone.png" alt="The coach on a phone: the list of games and the review of a game" width="480">

### From the source code

This is for developers, or if you want the coach to use the full version of Stockfish. You need Python 3.9 or newer, and no extra Python package.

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
3. Start the coach (on Windows, use `python coach.py`):
   ```bash
   python3 coach.py
   ```

Your browser opens `http://localhost:8765`. Keep the terminal window open while you use the coach. Two options: `--port` uses another port than 8765, and `--sans-ouvrir` does not open the browser.

## Usage

Open the coach and type your chess.com username: it reads all your games. Then click a game to analyze it, which takes about 20 seconds on a recent computer, or, the first time, let the coach analyze your last 20 games in one go.

The page has five tabs:
- **Mes parties:** your games. Click one to open its review.
- **Mon bilan:** your report for one time control.
- **Mes erreurs:** your serious mistakes, to replay.
- **Prochain palier:** your next milestone and how to reach it.
- **Mon ouverture:** the openings you play.

In a review, the board is playable. Drag a piece, or click it and then a square, and keep going for White and for Black. The first evaluation takes a second or two. **Meilleur coup** plays the move Stockfish would choose, the arrow keys go back and forth, and **Revenir à la partie** (or the Esc key) returns to the game.

You can also list players to ignore, for example a friend you play for fun. Those games stay visible but do not count in your statistics.

After a game, come back to the coach: your new game appears by itself. The **Actualiser** button looks for it at once.

## Notes
- **New games:** chess.com publishes a finished game within seconds, but then repeats the same answer for 30 minutes to whoever asks again. So the coach asks as rarely as it can, and has two looks at your games per half hour. When both are used, it tells you at what time your new game will appear. To see it at once, type your opponent's username.
- **Language:** The interface, the advice and the code comments are in French.
- **Privacy:** Your games, settings and analyses stay on your device: in your browser for the web app, inside the app on a phone, and in the `donnees` folder when you run the source code. The coach only contacts chess.com, for public games and profile pictures, and Google Fonts, for the two fonts of the page. The web app also gets its own files and updates from GitHub Pages, the site that hosts it.
- **Web app:** The first launch downloads 8 MB, and the app then opens in a few seconds, even without a connection. A new analysis needs one, because the moves of your games come from chess.com. Use one window at a time: the last one opened takes over. A new version is downloaded in the background, and used the next time you open the app. Clearing the data of the site in your browser also deletes your analyses.
- **Safari:** It deletes the data of a page that you have not visited for a week. Adding the coach to the Dock, or to the home screen of an iPhone or iPad, avoids this.
- **iPhone and iPad:** Apple does not let a web page install itself, so the page shows the steps for your version of iOS. The installed app has its own data: deleting its icon deletes your analyses. An analysis pauses when you leave the app or when the display turns off. From iOS 18.4, the app keeps the display on until the analysis is done. This version has been tried on simulated iPhones and iPads, not yet on a real one.
- **Estimates:** chess.com does not publish its accuracy formula. The one used here was tuned on 209 games with official figures, and is about 4 points away from them on average. The labels follow the [rules published by chess.com](https://support.chess.com/en/articles/8572705-how-are-moves-classified-what-is-a-blunder-or-brilliant-etc) and were tuned on 453 moves it had labelled itself: about two moves in three get exactly the same label, and most of the others are one step away. The summary that chess.com shows at the end of a game and its full review do not always agree with each other either. When a game has already been reviewed on chess.com, the coach shows the official accuracy. These settings are made for Stockfish 19: the evaluations of Stockfish 17, the version inside the Android app, are first converted to the same scale. The web app uses the light version of Stockfish 19 made for browsers. On 14 test games, it found 126 of the 139 serious mistakes seen by the full version, which itself finds 130 of them when it analyzes the same games again.
- **Phone and computer:** They do not share their analyses. The Android app contains Stockfish 17.1, as published by its authors. Uninstalling the app deletes its analyses. This Stockfish needs 4 KB memory pages, the default on current phones: it does not start on a phone switched to 16 KB pages in the developer options.
- **Building the Android app:** Open the `android` folder in Android Studio, or run `sh gradlew assembleDebug` inside it (`gradlew.bat assembleDebug` on Windows). It needs a JDK 17 or newer, the Android SDK and Python 3.14. Stockfish is downloaded and checked during the build.
- **Building the web app:** Run `python3 web/construire.py`: the result is in `web/site`. It downloads [Pyodide](https://pyodide.org), which runs Python in a browser, and [Stockfish.js](https://github.com/nmrugg/stockfish.js), and checks both.
- **Tests:** Run `python3 -m unittest`. To try the web app in a real browser, run `python3 web/essayer.py chrome` (or `edge`, `firefox`, `safari`, or `iphone`, which is Chrome posing as an iPhone): it goes through the first launch, an analysis, a start without a connection and an update.
- **Python from python.org on macOS:** If the source version cannot find the certificates needed to reach chess.com, open the Python folder in Applications and run `Install Certificates.command`.
- **Another copy of Stockfish:** In the source version, set the `STOCKFISH` environment variable to the path of the program you want to use.
- **Your own advice:** In the source version, a `conseils.json` file in `donnees/joueurs/<username>/` replaces the automatic texts. It looks like `{"disc": {"blitz": {...}}, "ouv": {...}}`: each time control uses the format returned by `src/conseils.py`, and the openings use the one returned by `src/repertoire.py`.
- **Screenshots:** They show the Opera Game, played by Paul Morphy in 1858, and an imaginary player.
- This project is not affiliated with chess.com or Stockfish.

## License
MIT

The web app also contains [Stockfish.js 19.0.2](https://github.com/nmrugg/stockfish.js/tree/v19.0.2), under the GNU GPL v3, as well as [Pyodide](https://github.com/pyodide/pyodide), under the MPL 2.0, and Python. Their licenses are in [web/licences.txt](web/licences.txt).

The Android app also contains [Stockfish 17.1](https://github.com/official-stockfish/Stockfish/tree/sf_17.1), under the GNU GPL v3, as well as Python and Chaquopy. Their licenses are in [android/licences.txt](android/licences.txt).
