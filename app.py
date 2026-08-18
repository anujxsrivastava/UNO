"""Flask backend for the UNO game.

Teen tarah se khel sakte ho:
  bot    - tum vs computer (browser session me game)
  local  - ek hi device par kai insaan, baari baari (pass and play)
  online - alag alag device, room code se jud kar
"""

import os
import uuid

from flask import Flask, jsonify, request, send_from_directory, session
from flask_cors import CORS

from game import Game
from rooms import RoomError, RoomStore

app = Flask(__name__, static_folder="static", static_url_path="")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "uno-dev-secret-change-me")
app.config["JSON_SORT_KEYS"] = False
CORS(app, supports_credentials=True)

# session id -> Game (bot aur local mode ke liye)
GAMES = {}
MAX_GAMES = 400

ROOMS = RoomStore()


# ---------------------------------------------------------------- helpers

def session_id():
    sid = session.get("sid")
    if not sid:
        sid = uuid.uuid4().hex
        session["sid"] = sid
        session.permanent = True
    return sid


def get_game(create=True):
    sid = session_id()
    game = GAMES.get(sid)
    if game is None and create:
        if len(GAMES) >= MAX_GAMES:          # purane games hata do
            for old in list(GAMES)[: MAX_GAMES // 2]:
                GAMES.pop(old, None)
        game = GAMES[sid] = Game(player_count=2, mode="bot")
    return game


def viewer_of(game):
    """Local mode me jiski baari hai wahi apna haath dekhta hai."""
    if game.mode == "local":
        return game.current_player
    return 0


def actor_of(game):
    """Kaun chal chal sakta hai. Bot mode me sirf player 0."""
    if game.mode == "local":
        return game.current_player
    return 0


def state_response(ok=True, message=""):
    game = get_game()
    payload = game.to_dict(viewer=viewer_of(game))
    payload["success"] = ok
    payload["message"] = message
    return jsonify(payload)


def act(method_name, *args, **kwargs):
    """Session game par ek chaal chalao aur nayi state lauta do."""
    game = get_game()
    actor = actor_of(game)
    if game.players[actor].is_ai:
        return state_response(False, "It is the computer's turn.")
    ok, msg = getattr(game, method_name)(actor, *args, **kwargs)
    return state_response(ok, msg)


def roster_from(data):
    """Home screen ke options se players ki list banao."""
    mode = data.get("mode", "bot")
    names = [str(n).strip()[:14] for n in (data.get("names") or [])]

    def clamp(value, low, high, fallback):
        try:
            return max(low, min(high, int(value)))
        except (TypeError, ValueError):
            return fallback

    # purana API: {"player_count": n} = tum + (n-1) bots
    if "player_count" in data and "bots" not in data and mode == "bot":
        total = clamp(data.get("player_count"), 2, Game.MAX_PLAYERS, 2)
        roster = [(names[0] if names and names[0] else "You", False)]
        roster += [(Game.BOT_NAMES[i], True) for i in range(total - 1)]
        return roster, "bot"

    if mode == "local":
        humans = clamp(data.get("humans", 2), 1, Game.MAX_PLAYERS, 2)
        bots = clamp(data.get("bots", 0), 0, Game.MAX_PLAYERS - humans, 0)
        if humans + bots < 2:
            bots = 1
        roster = [(names[i] if i < len(names) and names[i] else "Player %d" % (i + 1), False)
                  for i in range(humans)]
        roster += [(Game.BOT_NAMES[i], True) for i in range(bots)]
        return roster, "local"

    bots = clamp(data.get("bots", 1), 1, Game.MAX_PLAYERS - 1, 1)
    roster = [(names[0] if names and names[0] else "You", False)]
    roster += [(Game.BOT_NAMES[i], True) for i in range(bots)]
    return roster, "bot"


# ---------------------------------------------------------------- static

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


# ------------------------------------------------- single device (bot/local)

@app.route("/state", methods=["GET"])
def get_state():
    return state_response(True, "")


@app.route("/new", methods=["POST"])
def new_game():
    data = request.get_json(silent=True) or {}
    roster, mode = roster_from(data)
    GAMES[session_id()] = Game(roster=roster, mode=mode)
    return state_response(True, "New game started.")


@app.route("/play", methods=["POST"])
def play_card():
    data = request.get_json(silent=True) or {}
    try:
        card_idx = int(data.get("card_index"))
    except (TypeError, ValueError):
        return state_response(False, "No card selected.")
    return act("play_card", card_idx,
               chosen_color=data.get("chosen_color"),
               said_uno=bool(data.get("said_uno")))


@app.route("/draw", methods=["POST"])
def draw_card():
    return act("draw_card")


@app.route("/pass", methods=["POST"])
def pass_turn():
    return act("pass_turn")


@app.route("/uno", methods=["POST"])
def call_uno():
    return act("call_uno")


@app.route("/ai-step", methods=["POST"])
def ai_step():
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
    GAMES[session_id()] = Game(
        roster=[(p.name, p.is_ai) for p in game.players], mode=game.mode)
    return state_response(True, "Game reset.")


# ------------------------------------------------------------------- online

def room_payload(room, token, ok=True, message=""):
    payload = room.state(token)
    payload["success"] = ok
    payload["message"] = message
    payload["token"] = token
    return jsonify(payload)


@app.errorhandler(RoomError)
def room_error(error):
    return jsonify({"success": False, "message": str(error), "phase": "error"}), 200


@app.route("/online/create", methods=["POST"])
def online_create():
    data = request.get_json(silent=True) or {}
    room, token = ROOMS.create(data.get("name"))
    return room_payload(room, token, True, "Room " + room.code + " created.")


@app.route("/online/join", methods=["POST"])
def online_join():
    data = request.get_json(silent=True) or {}
    room, token = ROOMS.join(data.get("code"), data.get("name"))
    return room_payload(room, token, True, "Joined room " + room.code + ".")


@app.route("/online/start", methods=["POST"])
def online_start():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(data.get("code"))
    room.start(data.get("token"), bots=data.get("bots", 0))
    return room_payload(room, data.get("token"), True, "Game started.")


@app.route("/online/state", methods=["GET"])
def online_state():
    room = ROOMS.get(request.args.get("code"))
    return room_payload(room, request.args.get("token"))


@app.route("/online/leave", methods=["POST"])
def online_leave():
    data = request.get_json(silent=True) or {}
    ROOMS.drop(data.get("code"), data.get("token"))
    return jsonify({"success": True, "message": "You left the room.", "phase": "left"})


def online_act(method_name, data, *args, **kwargs):
    room = ROOMS.get(data.get("code"))
    member = room.member(data.get("token"))
    if room.game is None:
        raise RoomError("The game has not started yet.")
    ok, msg = getattr(room.game, method_name)(member.index, *args, **kwargs)
    return room_payload(room, member.token, ok, msg)


@app.route("/online/play", methods=["POST"])
def online_play():
    data = request.get_json(silent=True) or {}
    try:
        card_idx = int(data.get("card_index"))
    except (TypeError, ValueError):
        raise RoomError("No card selected.")
    return online_act("play_card", data, card_idx,
                      chosen_color=data.get("chosen_color"),
                      said_uno=bool(data.get("said_uno")))


@app.route("/online/draw", methods=["POST"])
def online_draw():
    return online_act("draw_card", request.get_json(silent=True) or {})


@app.route("/online/pass", methods=["POST"])
def online_pass():
    return online_act("pass_turn", request.get_json(silent=True) or {})


@app.route("/online/uno", methods=["POST"])
def online_uno():
    return online_act("call_uno", request.get_json(silent=True) or {})


@app.route("/online/ai-step", methods=["POST"])
def online_ai_step():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(data.get("code"))
    member = room.member(data.get("token"))
    if room.game is None:
        raise RoomError("The game has not started yet.")
    ok, msg = room.game.ai_take_turn()
    return room_payload(room, member.token, ok, msg)


@app.route("/online/next-round", methods=["POST"])
def online_next_round():
    data = request.get_json(silent=True) or {}
    room = ROOMS.get(data.get("code"))
    member = room.member(data.get("token"))
    if room.game is None or not room.game.game_over:
        raise RoomError("Finish this round first.")
    if room.game.match_over:
        raise RoomError("Match is over - start a new room.")
    room.game.start_round()
    return room_payload(room, member.token, True, "Next round dealt.")


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"success": False, "message": "Not found"}), 404


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV", "development") != "production"
    # host 0.0.0.0 taaki phone/tablet same wifi se khel sake
    app.run(host="0.0.0.0", port=port, debug=debug, threaded=True)
