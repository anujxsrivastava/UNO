"""Online multiplayer rooms.

Har room ka ek chhota code hota hai. Log code daal ke judte hain, host game
shuru karta hai. Client polling karke state leta hai - turn based game ke liye
ye kaafi hai, WebSocket ki zaroorat nahi.
"""

import random
import string
import threading
import time
import uuid

from game import Game

# I, O, 0, 1 hata diye - log inhe galat padhte hain
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 4

ROOM_IDLE_SECONDS = 3 * 60 * 60      # 3 ghante baad room saaf
LOBBY_MAX = Game.MAX_PLAYERS


class RoomError(Exception):
    """Aisi galti jo user ko dikhani hai."""


class Member:
    def __init__(self, token, name, index):
        self.token = token
        self.name = name
        self.index = index
        self.seen = time.time()


class Room:
    def __init__(self, code, host_name):
        self.code = code
        self.members = []
        self.game = None
        self.created = time.time()
        self.touched = time.time()
        self.host_token = self.add_member(host_name).token

    # ------------------------------------------------------------- membership

    def add_member(self, name):
        if self.game is not None:
            raise RoomError("That game has already started.")
        if len(self.members) >= LOBBY_MAX:
            raise RoomError("That room is full (%d players max)." % LOBBY_MAX)
        name = (name or "").strip()[:14] or "Player %d" % (len(self.members) + 1)
        if any(m.name.lower() == name.lower() for m in self.members):
            name = name + " " + str(len(self.members) + 1)
        member = Member(uuid.uuid4().hex, name, len(self.members))
        self.members.append(member)
        self.touched = time.time()
        return member

    def member(self, token):
        for m in self.members:
            if m.token == token:
                m.seen = time.time()
                self.touched = time.time()
                return m
        raise RoomError("You are not in this room any more.")

    def remove(self, token):
        if self.game is not None:
            return                       # game ke beech me seat nahi hatate
        self.members = [m for m in self.members if m.token != token]
        for i, m in enumerate(self.members):
            m.index = i
        if self.members and self.host_token not in [m.token for m in self.members]:
            self.host_token = self.members[0].token
        self.touched = time.time()

    # ------------------------------------------------------------------- game

    def start(self, token, bots=0):
        if self.game is not None:
            raise RoomError("The game has already started.")
        if token != self.host_token:
            raise RoomError("Only the host can start the game.")
        bots = max(0, min(int(bots or 0), LOBBY_MAX - len(self.members)))
        if len(self.members) + bots < 2:
            raise RoomError("Wait for another player, or add a bot.")

        roster = [(m.name, False) for m in self.members]
        roster += [(Game.BOT_NAMES[i], True) for i in range(bots)]
        self.game = Game(roster=roster, mode="online")
        self.touched = time.time()
        return self.game

    def state(self, token):
        member = self.member(token)
        if self.game is None:
            return {
                "phase": "lobby",
                "code": self.code,
                "you": {"name": member.name, "index": member.index},
                "is_host": token == self.host_token,
                "members": [{"name": m.name, "index": m.index,
                             "is_host": m.token == self.host_token}
                            for m in self.members],
                "can_start": token == self.host_token and len(self.members) >= 2,
                "free_seats": LOBBY_MAX - len(self.members),
            }
        payload = self.game.to_dict(viewer=member.index)
        payload["phase"] = "playing"
        payload["code"] = self.code
        payload["is_host"] = token == self.host_token
        return payload


class RoomStore:
    """Saare rooms, thread-safe (gunicorn threads ke liye)."""

    def __init__(self):
        self._rooms = {}
        self._lock = threading.Lock()

    def _new_code(self):
        for _ in range(200):
            code = "".join(random.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
            if code not in self._rooms:
                return code
        raise RoomError("Could not create a room, please try again.")

    def _sweep(self):
        cutoff = time.time() - ROOM_IDLE_SECONDS
        for code in [c for c, r in self._rooms.items() if r.touched < cutoff]:
            self._rooms.pop(code, None)

    def create(self, host_name):
        with self._lock:
            self._sweep()
            code = self._new_code()
            room = Room(code, host_name)
            self._rooms[code] = room
            return room, room.host_token

    def join(self, code, name):
        with self._lock:
            room = self._get(code)
            member = room.add_member(name)
            return room, member.token

    def _get(self, code):
        code = (code or "").strip().upper()
        room = self._rooms.get(code)
        if room is None:
            raise RoomError("No room with code " + (code or "?") + ".")
        return room

    def get(self, code):
        with self._lock:
            return self._get(code)

    def drop(self, code, token):
        with self._lock:
            try:
                self._get(code).remove(token)
            except RoomError:
                return
            room = self._rooms.get((code or "").strip().upper())
            if room is not None and not room.members:
                self._rooms.pop(room.code, None)

    @property
    def count(self):
        return len(self._rooms)
