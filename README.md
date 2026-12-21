# UNO Game

[![CI](https://github.com/anujxsrivastava/UNO/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/anujxsrivastava/UNO/actions/workflows/tests.yml)

[![Python Version](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![Flask Version](https://img.shields.io/badge/flask-3.0+-green.svg)](https://flask.palletsprojects.com/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A playable web version of UNO built with Flask and vanilla JavaScript. Play
against the computer on your own device, or online with friends using a room
code — on a phone, tablet or laptop.

## Try a round

[Open the hosted game](https://uno-game-k213.onrender.com/) or follow the [local setup](#quick-start). Choose **Play vs Computer** for one player. For online play, create a room on one device and join from another using the four-character code. Check that each player sees their own hand and that turns stay in sync.

## Two ways to play

The home screen offers both; pick one and it sets itself up.

| Mode | Who plays | How it works |
|------|-----------|--------------|
| **Play vs Computer** | You + 1–3 bots | Works offline once installed. Bots hold back action cards until you are close to winning |
| **Play Online** | 2–4 people, one device each | Host creates a room and shares a 4-character code. Bots can fill spare seats |

One device means one human player. Several people on the same screen is not a
thing here — everyone plays from their own phone via a room code.

## Features

- **Full UNO rules** — Skip, Reverse, +2, Wild, Wild +4, the draw-then-play rule,
  the UNO call with a 2-card penalty, deck reshuffling and round scoring.
- **Players seated around the table** — you at the bottom, everyone else placed
  left, top and right in clockwise turn order, each with their own fanned hand.
- **Cards that move** — every play flies from the player's seat to the discard
  pile, and every draw flies from the deck to the player who took it.
- **Match play** — every round scores the cards left in the losing hands; first
  player to 500 points wins the match.
- **Responsive** — one layout for phone portrait, phone landscape, tablet and
  desktop. All card art is CSS and inline SVG, so nothing depends on images.
- **Touch friendly** — 48px minimum tap targets, no hover-only interactions,
  swipeable hand, safe-area padding for notched phones.
- **Installable PWA** — manifest, icons and a service worker that caches the app
  shell while always fetching game state live.
- **Tested** — 49 unit and API tests plus a randomised full-game fuzz check.

### Hand privacy

Nobody can read a hand that is not theirs. The server only ever sends the hand of
the player doing the looking — online, that is the seat tied to your token.
Everyone else is described only by how many cards they hold.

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
| `/new` | POST | Start a new game vs bots | `{"bots": 1-3, "names": ["your name"]}`. `{"player_count": 2-4}` also works and means you plus bots |
| `/play` | POST | Play a card from your hand | `{"card_index": int, "chosen_color": "red\|yellow\|green\|blue", "said_uno": bool}` |
| `/draw` | POST | Draw one card | `{}` |
| `/pass` | POST | Pass after drawing | `{}` |
| `/uno` | POST | Call UNO | `{}` |
| `/ai-step` | POST | Advance the current bot by one move | `{}` |
| `/next-round` | POST | Deal the next round after a win | `{}` |
| `/reset` | POST | Reset scores and start over | `{}` |

### Online endpoints

Online play is not cookie-scoped — each player gets a `token` on create/join and
sends it with every action, which is what decides whose hand they can see.

| Endpoint | Method | Description | Request body |
|----------|--------|-------------|--------------|
| `/online/create` | POST | Open a room, become host | `{"name": str}` → `{"code", "token"}` |
| `/online/join` | POST | Join by code | `{"code": str, "name": str}` → `{"code", "token"}` |
| `/online/start` | POST | Host deals the first round | `{"code", "token", "bots": 0-2}` |
| `/online/state` | GET | Lobby or game state for you | query `?code=&token=` |
| `/online/play` `/draw` `/pass` `/uno` | POST | Same as above, plus `code` and `token` | |
| `/online/ai-step` | POST | Advance a bot in the room | `{"code", "token"}` |
| `/online/next-round` | POST | Deal the next round | `{"code", "token"}` |
| `/online/leave` | POST | Leave the lobby | `{"code", "token"}` |

Clients poll `/online/state` about once a second — a turn-based card game does not
need WebSockets. Rooms are dropped after 3 hours idle.

### Example

```bash
curl -c jar -b jar http://localhost:5000/state
```

```bash
curl -c jar -b jar -X POST http://localhost:5000/play -H "Content-Type: application/json" -d "{\"card_index\": 0, \"said_uno\": false}"
```

Key state fields: `top_card`, `active_color`, `your_hand` (only ever your own),
`viewer` (which seat that hand belongs to), `playable` (indexes you may legally
play), `drawn_card_index`, `current_player`, `direction`, `players`, `game_over`,
`winner`, `match_over`, `log`, and `events` — the play/draw stream the frontend
uses to animate cards moving between seats.

## Project structure

```
UNO/
│── app.py              # Flask routes for all three modes
│── game.py             # Rules engine: deck, turns, effects, scoring, bot
│── rooms.py            # Online rooms: codes, membership, per-player tokens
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

Game state lives in memory — the `GAMES` dict in `app.py` and the room store in
`rooms.py` — which decides where this can be hosted:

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
with its own `GAMES` dict and its own room store, so a player's requests would land
on a worker that has never seen their game — an online room created on one worker
would be "not found" on another. Threads share memory, so scale with `--threads`,
not `--workers`.

Two other things to expect:

- `SECRET_KEY` signs the session cookie that ties a browser to its game. If it
  changes, everyone gets a fresh game. Set it once and leave it.
- On Render's free tier the service sleeps after inactivity, which clears games in
  progress and makes the next request slow while it wakes.

To run several workers or survive restarts, move `GAMES` and the room store to Redis.

### Running locally

`gunicorn` is Linux/macOS only, so on Windows keep using `python app.py` for local
development (the requirement is marked so pip skips it on Windows).

## License

MIT — see [LICENSE](LICENSE).

## Acknowledgments

Inspired by the classic UNO card game by Mattel. Built with Flask and vanilla
JavaScript.
