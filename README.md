# UNO Game

[![Python Version](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![Flask Version](https://img.shields.io/badge/flask-3.0+-green.svg)](https://flask.palletsprojects.com/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A playable web version of UNO built with Flask and vanilla JavaScript. You play
against 1–3 computer opponents in the browser — phone, tablet or laptop.

## Features

- **Full UNO rules** — Skip, Reverse, +2, Wild, Wild +4, the draw-then-play rule,
  the UNO call with a 2-card penalty, deck reshuffling and round scoring.
- **Computer opponents** — 2 to 4 players; bots save their action cards for when
  you are close to winning and pick the colour they hold most of.
- **Match play** — every round scores the cards left in the losing hands; first
  player to 500 points wins the match.
- **Responsive** — one layout that adapts to phone portrait, phone landscape,
  tablet and desktop. Cards are drawn in pure CSS, so nothing depends on images.
- **Touch friendly** — 48px minimum tap targets, no hover-only interactions,
  swipeable hand, safe-area padding for notched phones.
- **Installable PWA** — manifest, icons and a service worker that caches the app
  shell while always fetching game state live.
- **Tested** — 29 unit and API tests plus a randomised full-game fuzz check.

## Quick start

```bash
pip install -r requirements.txt
```

```bash
python app.py
```

Then open <http://localhost:5000>.

The server binds to `0.0.0.0`, so you can also open
`http://<your-computer-ip>:5000` on a phone or tablet on the same Wi-Fi.

### Run the tests

```bash
python test_game.py
```

## How to play

1. Match the top card by **colour**, **number** or **symbol**. Playable cards are
   outlined in yellow; the rest are dimmed.
2. No playable card? Tap the draw pile. If the card you drew fits you may play it,
   otherwise tap **Pass**.
3. Wild cards open a colour picker.
4. When you are about to be left with one card, press **UNO!** *before* playing it.
   Forget and you draw 2 as a penalty.
5. Empty your hand to win the round and score every card left in the other hands
   (numbers = face value, action cards = 20, wilds = 50). First to 500 wins.

## API

All endpoints are JSON and scoped to your browser session (cookie based), so
several people can play at once on the same server. Every response returns the
full game state plus `success` and `message`.

| Endpoint | Method | Description | Request body |
|----------|--------|-------------|--------------|
| `/state` | GET | Current game state | – |
| `/new` | POST | Start a new game | `{"player_count": 2-4}` |
| `/play` | POST | Play a card from your hand | `{"card_index": int, "chosen_color": "red\|yellow\|green\|blue", "said_uno": bool}` |
| `/draw` | POST | Draw one card | `{}` |
| `/pass` | POST | Pass after drawing | `{}` |
| `/uno` | POST | Call UNO | `{}` |
| `/ai-step` | POST | Advance the current bot by one move | `{}` |
| `/next-round` | POST | Deal the next round after a win | `{}` |
| `/reset` | POST | Reset scores and start over | `{}` |

### Example

```bash
curl -c jar -b jar http://localhost:5000/state
```

```bash
curl -c jar -b jar -X POST http://localhost:5000/play -H "Content-Type: application/json" -d "{\"card_index\": 0, \"said_uno\": false}"
```

Key state fields: `top_card`, `active_color`, `your_hand`, `playable` (indexes you
may legally play), `drawn_card_index`, `current_player`, `direction`, `players`,
`game_over`, `winner`, `match_over`, `log`.

## Project structure

```
UNO/
│── app.py              # Flask routes, one game per browser session
│── game.py             # Rules engine: deck, turns, effects, scoring, bot
│── test_game.py        # Unit + API tests
│── export_deck_json.py # Dumps a shuffled deck to uno_deck.json
│── requirements.txt
│── static/
│     ├── index.html    # Game UI
│     ├── styles.css    # Responsive styling, CSS-drawn cards
│     ├── script.js     # Game loop, rendering, API calls
│     ├── manifest.json # PWA manifest
│     ├── sw.js         # Service worker
│     └── icons/        # App icons
```

## Deployment

Game state lives in the in-memory `GAMES` dict in `app.py`, which decides where
this can be hosted:

| Platform | Works | Why |
|----------|-------|-----|
| **Render** | yes | Long-running process, so in-memory state survives between requests |
| **Railway / Fly.io** | yes | Same model |
| **Vercel** | not as-is | Python runs serverless; a request can hit a fresh instance where `GAMES` is empty, so games appear to reset |
| **Netlify** | no | Static hosting plus JavaScript functions only — no Python backend |

### Render (recommended)

`render.yaml` is included, so: **New +** → **Blueprint** → pick this repo → deploy.
It sets the build and start commands, generates a `SECRET_KEY` and pins Python.

To set it up by hand instead, create a **Web Service** with:

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app --workers 1 --threads 8 --bind 0.0.0.0:$PORT`
- Environment: `SECRET_KEY` (any long random string) and `FLASK_ENV=production`

`Procfile` carries the same start command for Railway and other Heroku-style hosts.

**Use exactly one worker.** Each additional gunicorn worker is a separate process
with its own `GAMES` dict, so a player's requests would land on a worker that has
never seen their game and it would look like the game reset. Threads share memory,
so scale with `--threads`, not `--workers`.

Two other things to expect:

- `SECRET_KEY` signs the session cookie that ties a browser to its game. If it
  changes, everyone gets a fresh game. Set it once and leave it.
- On Render's free tier the service sleeps after inactivity, which clears games in
  progress and makes the next request slow while it wakes.

To run several workers or survive restarts, move `GAMES` to Redis.

### Running locally

`gunicorn` is Linux/macOS only, so on Windows keep using `python app.py` for local
development (the requirement is marked so pip skips it on Windows).

## License

MIT — see [LICENSE](LICENSE).

## Acknowledgments

Inspired by the classic UNO card game by Mattel. Built with Flask and vanilla
JavaScript.
