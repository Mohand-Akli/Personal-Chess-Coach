# Personal Chess Coach

This application turns your chess.com games into a personal chess coach that runs on your own computer, phone or tablet. It reads your public games, analyzes them with Stockfish, labels every move the way chess.com does, shows the best move with an arrow, turns your own mistakes into exercises, and tells you what to work on to reach your next rating milestone. It is one single app, the same on Mac, Windows, iPhone, iPad and Android. It installs in seconds, and needs no password and no subscription.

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
<a href="https://mohand-akli.github.io/Personal-Chess-Coach/">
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
- On an Android phone or tablet: a recent version of Chrome

Nothing else to install: Stockfish, the free chess engine, is inside the app.

## Key Features
- **One App for Every Device:** Use the same coach on a computer, an iPhone, an iPad or an Android phone. The same engine does the same work everywhere, so a game gets exactly the same labels on each of them (`web/`).
- **One-Click Installation:** Install the coach from a web page, without a terminal and without a security warning. It then has its own icon and window, opens without a connection and updates itself (`web/`).
- **Adapted to Every Level:** Choose nothing: everything follows your rating, from beginner to master. The computer you train against makes the mistakes of players of that rating, a beginner gets the simplest positions first, a strong player also works on smaller mistakes, and the advice changes with your level (`variante.py`, `entrainement.py`, `conseils.py`).
- **Game Import:** Read every bullet, blitz and rapid game of a player from the public chess.com API. After that, come back to the page when a game ends: it appears by itself, most of the time within seconds (`chesscom.py`, `guet.py`).
- **Game Review:** Give each move one of the 12 chess.com labels, from *Brilliant* to *Blunder*, with an overview like the one chess.com shows after a game, an evaluation graph, an accuracy score and the best move as an arrow (`analyse.py`, `moteur.py`).
- **Labels Close to chess.com:** Get nearly the same number of best, excellent or brilliant moves as on chess.com. Six quick looks at the game vote on the labels, and a deeper search chooses which moves receive them. Compared with chess.com on 260 games, the coach is as close to it as chess.com is to itself when the same game is opened twice (`analyse.py`).
- **Playable Board:** Move the pieces in a reviewed game to see what another move would have given. Play on for both sides: Stockfish labels each move you try and shows the best reply (`variante.py`).
- **Arcade Animations:** Watch each move glide with a trail of light and captures burst. Brilliant moves, excellent moves and checkmates get a bubble, in the spirit of the chess.com style of the same name. Nothing moves if your device asks for less motion (`animation.js`).
- **Brilliant Moves:** Recognize a real sacrifice, even when the piece can only be taken later or the opponent does better to leave it (`analyse.py`).
- **Plain-Language Explanations:** Say why a move is a mistake, what the opponent could answer and which question would have avoided it (`explications.py`).
- **Three Separate Reports:** Follow your rating, win rate, accuracy, clock and serious mistakes in bullet, blitz and rapid, never mixed together (`stats.py`).
- **As Many Games as You Want:** Choose how many games to analyze, from 20 to every game you ever played. The coach says how long it will take, waits when the connection drops, and offers to resume if you close it (`analyses.js`, `suivi.py`).
- **Daily Training:** Solve five positions a day from your own games: your serious mistakes and the checkmates you missed. The ones you fail come back the next day, then less and less often (`entrainement.py`).
- **Mistake Trainer:** Replay all your serious mistakes on the board, sorted by type: play the move you should have found, and try again until you get it (`erreurs.js`).
- **Punish Your Mistakes:** Take your opponent's seat right after your own mistake, and find the move that punishes it. In a review, one button plays the rest of the punishment on the board (`erreurs.js`, `partie.js`).
- **Won Games to Finish:** Go back to a game that slipped away, at the last moment when you were winning, and checkmate a Stockfish that plays like your opponent, at the same rating (`finir.js`, `variante.py`).
- **Rating Milestones:** Aim for the next 100 points in bullet, then blitz, then rapid, and watch a pawn walk toward the milestone. The next goal appears as soon as one is passed, and a passed milestone stays passed (`stats.py`).
- **Automatic Advice:** Read about your own results from the first visit: your form, how you lose, and what stands between you and the next milestone. Once your games are analyzed, add a training plan, the questions that would have avoided most of your mistakes (two in bullet, up to four in rapid) and goals set one step above your own numbers. It all comes from simple rules, without any AI service, and changes with your games (`conseils.py`).
- **Opening Repertoire:** Find the name of the openings you really play, the mistakes you repeat and the lines to learn (`repertoire.py`, `ouvertures.txt`).
- **Opening Practice:** Play your opening against the computer, which answers with the moves your opponents really chose, as often as they did (`ouverture.js`, `repertoire.py`).
- **Backup File:** Save your games, analyses and training in one file, and open it in the coach on another computer or phone. Opening a backup erases nothing: it adds what was missing (`sauvegarde.py`).

![Daily training: a position from one of your own games, where you look for the move you missed](docs/training.png)

![Report for one time control: win rate, accuracy, serious mistakes and rating curve](docs/report.png)

## Project Structure
```text
├── .github/workflows/
│   ├── site.yml           # Tries the web app in real browsers, then publishes it
│   └── tests.yml          # Runs the tests on Linux and Windows
├── .gitignore
├── LICENSE
├── README.md
├── docs/                  # Screenshots
├── src/
│   ├── __init__.py
│   ├── analyse.py         # Labels, accuracy and turning point of a game
│   ├── chesscom.py        # Public chess.com API
│   ├── conseils.py        # Automatic advice
│   ├── demandes.py        # What the page can ask, and the answers
│   ├── echecs.py          # Rules of chess, FEN, SAN and PGN
│   ├── entrainement.py    # Daily training and won games to finish
│   ├── explications.py    # Sentences that explain each move
│   ├── guet.py            # When to ask chess.com for new games
│   ├── moteur.py          # What the coach says to Stockfish
│   ├── ouvertures.py      # Opening book
│   ├── ouvertures.txt     # Opening lines and names
│   ├── page/              # Web page (HTML, CSS, JavaScript)
│   ├── repertoire.py      # The openings you play
│   ├── sauvegarde.py      # Backup file
│   ├── stats.py           # Statistics and milestones
│   ├── suivi.py           # Your games, settings and analysis queue
│   ├── variante.py        # Evaluates the moves you try, and plays against you
│   └── web.py             # Runs the coach inside a web browser
├── tests/                 # Tests, no Internet needed
└── web/                   # Puts the app together: src/, Python and Stockfish in a browser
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

1. In Chrome, open **[mohand-akli.github.io/Personal-Chess-Coach](https://mohand-akli.github.io/Personal-Chess-Coach/)**, or scan the code above.
2. Tap **Installer**, and confirm. There is no file to download.
3. Open **Coach échecs** from your home screen and type your chess.com username.

   <img src="docs/phone.png" alt="The coach on a phone: the list of games and the daily training" width="480">

## Usage

Open the coach and type your chess.com username: it reads all your games. Then click a game to analyze it, which takes about 20 seconds on a recent computer, or, the first time, let the coach analyze your last 20 games in one go.

For a more complete report, open **Mon bilan** and click **Analyser plus de parties**. Choose a number, even 1,000, and leave the computer on with the coach open: count about 6 to 7 hours for 1,000 games. The report grows with each game, and can cover all your analyzed games or only the latest.

The page has five tabs:
- **Mes parties:** your games. Click one to open its review.
- **Mon bilan:** your report for one time control.
- **M’entraîner:** four exercises made from your own games: today's five positions, all your serious mistakes, how to punish them, and the won games to finish.
- **Prochain palier:** your next milestone and how to reach it.
- **Mon ouverture:** the openings you play. Click **Joue ton ouverture** to play them against the computer.

In a review, the board is playable. Drag a piece, or click it and then a square, and keep going for White and for Black. The first evaluation takes a second or two. **Meilleur coup** plays the move Stockfish would choose, the arrow keys go back and forth, and **Revenir à la partie** (or the Esc key) returns to the game. After a mistake, **Montre-moi la suite** plays what it allowed.

You can also list players to ignore, for example a friend you play for fun. Those games stay visible but do not count in your statistics.

After a game, come back to the coach: your new game appears by itself, and Stockfish analyzes it while you look at the page. It stops as soon as you do something else, so it never slows down a game you are playing. The settings let you turn this off. The **Actualiser** button looks for new games at once, and keeps looking until chess.com gives them.

To find everything on another device, click **Sauvegarder** in the settings, send yourself the file, and open it there with **Ouvrir une sauvegarde**.

## Notes
- **New games:** chess.com publishes a finished game within seconds, but then repeats the same answer for 30 minutes to whoever asks again. So the coach asks as rarely as it can, and has two looks at your games per half hour. When both are used, **Actualiser** keeps loading, says that the wait comes from chess.com and at what time your new game will appear. To see it at once, type your opponent's username.
- **Language:** The interface, the advice and the code comments are in French.
- **Privacy:** Your games, settings and analyses stay on your device, in the data of the app. The coach only contacts chess.com, for public games and profile pictures, Google Fonts, for the two fonts of the page, and GitHub Pages, which hosts the app, for its own files and updates.
- **How it runs:** The first launch downloads 8 MB, and the app then opens in a few seconds, even without a connection. A new analysis needs one, because the moves of your games come from chess.com. Use one window at a time: the last one opened takes over. A new version is downloaded in the background, and used the next time you open the app. Clearing the data of the site in your browser also deletes your analyses, unless you kept a backup file.
- **Safari:** It deletes the data of a page that you have not visited for a week. Adding the coach to the Dock, or to the home screen of an iPhone or iPad, avoids this.
- **iPhone and iPad:** Apple does not let a web page install itself, so the page shows the steps for your version of iOS. The installed app has its own data: deleting its icon deletes your analyses. An analysis pauses when you leave the app or when the display turns off. From iOS 18.4, the app keeps the display on until the analysis is done. This version has been tried on simulated iPhones and iPads, not yet on a real one.
- **Estimates:** chess.com does not publish its formulas. The accuracy was tuned on 209 games with official figures, and is about 4 points away from them on average. The labels follow the [rules published by chess.com](https://support.chess.com/en/articles/8572705-how-are-moves-classified-what-is-a-blunder-or-brilliant-etc), with the same engine, Stockfish 19 Lite, and are tuned to match the overview it shows at the end of a game: 421 overviews of 260 games, played around 600 Elo. On these games, the numbers of brilliant, excellent, best and great moves add up to 3 differences per game on average. The result is the same on 83 other games, which were not used for the tuning. They cannot all match: opening the same overview twice on chess.com already changes about 3 labels. Its full review uses a stronger engine and often disagrees with its own overview, so it also disagrees with the coach: about half of the moves get the same label. When a game has already been reviewed on chess.com, the coach shows the official accuracy.
- **Strength of the computer:** When it plays against you, Stockfish picks a less good move from time to time. How often was tuned on 3,600 positions from public games between 200 and 2700 Elo: at each level, it gives away as much per move as the players of that level, within about one point of winning chances.
- **Several devices:** They give the same labels, but each one keeps its own analyses. The backup file carries them from one to the other.
- **Android:** An analysis pauses when you leave the app. The installed app shares its data with Chrome: clearing the data of the site there also deletes your analyses. Versions 1.0 to 1.2, which came as an APK file, are no longer updated.
- **Building the app:** Run `python3 web/construire.py`, then `python3 -m http.server -d web/site` and open `http://localhost:8000`. It downloads [Pyodide](https://pyodide.org), which runs Python in a browser, and [Stockfish.js](https://github.com/nmrugg/stockfish.js), and checks both.
- **Tests:** Run `python3 -m unittest`. To try the app in a real browser, run `python3 web/essayer.py chrome` (or `edge`, `firefox`, `safari`, or `iphone` and `android`, which are Chrome posing as a phone): it goes through the first launch, an analysis whose labels must be the expected ones, each exercise, a start without a connection, an update and a backup.
- **Screenshots:** They show the Opera Game, played by Paul Morphy in 1858, and an imaginary player.
- This project is not affiliated with chess.com or Stockfish.

## License
MIT

The app also contains [Stockfish.js 19.0.2](https://github.com/nmrugg/stockfish.js/tree/v19.0.2), under the GNU GPL v3, as well as [Pyodide](https://github.com/pyodide/pyodide), under the MPL 2.0, and Python. Their licenses are in [web/licences.txt](web/licences.txt).
