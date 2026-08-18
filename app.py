"""Flask backend for the UNO game.

Har browser ka apna game hota hai (cookie me session id). Player 0 hamesha
insaan hai, baaki bots. Frontend /ai-step ko baar baar call karke bots ki
chaal ek-ek karke dikhata hai.
"""

import os
import uuid

from flask import Flask, jsonify, request, send_from_directory, session
from flask_cors import CORS

from game import Game

app = Flask(__name__, static_folder="static", static_url_path="")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "uno-dev-secret-change-me")
app.config["JSON_SORT_KEYS"] = False
CORS(app, supports_credentials=True)

# session id -> Game. Chhote demo ke liye in-memory store kaafi hai.
GAMES = {}
MAX_GAMES = 200

HUMAN = 0


def get_game(create=True):
    sid = session.get("sid")
    if not sid:
        sid = uuid.uuid4().hex
        session["sid"] = sid
        session.permanent = True
    game = GAMES.get(sid)
    if game is None and create:
        if len(GAMES) >= MAX_GAMES:  # purane games hata do
            for old in list(GAMES)[: MAX_GAMES // 2]:
                GAMES.pop(old, None)
        game = GAMES[sid] = Game(player_count=2)
    return game


def state_response(ok=True, message=""):
    game = get_game()
    payload = game.to_dict(viewer=HUMAN)
    payload["success"] = ok
    payload["message"] = message
    return jsonify(payload)


# ---------------------------------------------------------------- static files

@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/manifest.json")
def manifest():
    return send_from_directory("static", "manifest.json")


@app.route("/favicon.ico")
def favicon():
    return send_from_directory("static/icons", "icon.svg", mimetype="image/svg+xml")


@app.route("/sw.js")
def service_worker():
    response = send_from_directory("static", "sw.js")
    response.headers["Cache-Control"] = "no-cache"
    return response


# ---------------------------------------------------------------------- routes

@app.route("/state", methods=["GET"])
def get_state():
    return state_response(True, "")


@app.route("/new", methods=["POST"])
def new_game():
    data = request.get_json(silent=True) or {}
    try:
        count = int(data.get("player_count", 2))
    except (TypeError, ValueError):
        count = 2
    sid = session.get("sid") or uuid.uuid4().hex
    session["sid"] = sid
    session.permanent = True
    GAMES[sid] = Game(player_count=count)
    return state_response(True, "New game started.")


@app.route("/play", methods=["POST"])
def play_card():
    data = request.get_json(silent=True) or {}
    game = get_game()
    try:
        card_idx = int(data.get("card_index"))
    except (TypeError, ValueError):
        return state_response(False, "No card selected.")
    ok, msg = game.play_card(
        HUMAN,
        card_idx,
        chosen_color=data.get("chosen_color"),
        said_uno=bool(data.get("said_uno")),
    )
    return state_response(ok, msg)


@app.route("/draw", methods=["POST"])
def draw_card():
    game = get_game()
    ok, msg = game.draw_card(HUMAN)
    return state_response(ok, msg)


@app.route("/pass", methods=["POST"])
def pass_turn():
    game = get_game()
    ok, msg = game.pass_turn(HUMAN)
    return state_response(ok, msg)


@app.route("/uno", methods=["POST"])
def call_uno():
    game = get_game()
    ok, msg = game.call_uno(HUMAN)
    return state_response(ok, msg)


@app.route("/ai-step", methods=["POST"])
def ai_step():
    """Ek bot ki ek chaal. Frontend tab tak call karta hai jab tak turn wapas na aaye."""
    game = get_game()
    ok, msg = game.ai_take_turn()
    return state_response(ok, msg)


@app.route("/next-round", methods=["POST"])
def next_round():
    game = get_game()
    if not game.game_over:
        return state_response(False, "Finish this round first.")
    if game.match_over:
        return state_response(False, "Match is over - start a new game.")
    game.start_round()
    return state_response(True, "Next round dealt.")


@app.route("/reset", methods=["POST"])
def reset_game():
    game = get_game()
    GAMES[session["sid"]] = Game(player_count=len(game.players))
    return state_response(True, "Game reset.")


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"success": False, "message": "Not found"}), 404


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV", "development") != "production"
    # host 0.0.0.0 taaki phone/tablet same wifi se khel sake
    app.run(host="0.0.0.0", port=port, debug=debug)
