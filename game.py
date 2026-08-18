"""UNO game engine.

Pure-Python rules engine: deck building, dealing, turn order, card effects,
UNO calls, scoring and a simple computer opponent. No Flask imports here so
the engine stays testable on its own.
"""

from enum import Enum, auto
import random


class Color(Enum):
    RED = "red"
    YELLOW = "yellow"
    GREEN = "green"
    BLUE = "blue"
    WILD = "wild"  # wild cards ke liye


class CardType(Enum):
    NUMBER = auto()
    SKIP = auto()
    REVERSE = auto()
    DRAW_TWO = auto()
    WILD = auto()
    WILD_DRAW_FOUR = auto()


PLAY_COLORS = [Color.RED, Color.YELLOW, Color.GREEN, Color.BLUE]

# points ke liye (round jeetne wale ko baaki sabke haath ki value milti hai)
ACTION_POINTS = 20
WILD_POINTS = 50


class Card:
    def __init__(self, color, card_type, value=None):
        self.color = color          # Color enum
        self.card_type = card_type  # CardType enum
        self.value = value          # 0-9 for NUMBER cards, baaki None

    @property
    def is_wild(self):
        return self.card_type in (CardType.WILD, CardType.WILD_DRAW_FOUR)

    @property
    def points(self):
        if self.card_type == CardType.NUMBER:
            return self.value or 0
        if self.is_wild:
            return WILD_POINTS
        return ACTION_POINTS

    @property
    def label(self):
        if self.card_type == CardType.NUMBER:
            return str(self.value)
        return {
            CardType.SKIP: "Skip",
            CardType.REVERSE: "Reverse",
            CardType.DRAW_TWO: "+2",
            CardType.WILD: "Wild",
            CardType.WILD_DRAW_FOUR: "+4",
        }[self.card_type]

    def matches(self, active_color, top_card):
        """Kya ye card current discard pile ke upar khela ja sakta hai?"""
        if self.is_wild:
            return True
        if self.color == active_color:
            return True
        if top_card is None:
            return True
        if self.card_type == CardType.NUMBER:
            return (top_card.card_type == CardType.NUMBER
                    and top_card.value == self.value)
        return top_card.card_type == self.card_type

    def to_dict(self):
        return {
            "color": self.color.value,     # "red"
            "type": self.card_type.name,   # "NUMBER", "SKIP" etc
            "value": self.value,           # 0-9 or None
            "label": self.label,
        }

    @classmethod
    def from_dict(cls, data):
        color = Color(data["color"])
        card_type = CardType[data["type"]]
        return cls(color, card_type, data.get("value"))

    def __repr__(self):
        if self.card_type == CardType.NUMBER:
            return f"{self.color.value} {self.value}"
        return f"{self.color.value} {self.card_type.name}"


def build_deck():
    """Standard 108 card UNO deck, shuffled."""
    deck = []

    for color in PLAY_COLORS:
        # ek 0 card
        deck.append(Card(color, CardType.NUMBER, 0))

        # 1-9 ke do-do card
        for n in range(1, 10):
            deck.append(Card(color, CardType.NUMBER, n))
            deck.append(Card(color, CardType.NUMBER, n))

        # 2 SKIP, 2 REVERSE, 2 DRAW_TWO
        for _ in range(2):
            deck.append(Card(color, CardType.SKIP))
            deck.append(Card(color, CardType.REVERSE))
            deck.append(Card(color, CardType.DRAW_TWO))

    # 4 WILD, 4 WILD_DRAW_FOUR
    for _ in range(4):
        deck.append(Card(Color.WILD, CardType.WILD))
        deck.append(Card(Color.WILD, CardType.WILD_DRAW_FOUR))

    random.shuffle(deck)
    return deck


class Player:
    def __init__(self, name, is_ai=False):
        self.name = name
        self.is_ai = is_ai
        self.hand = []
        self.score = 0
        self.said_uno = False


class Game:
    """Ek poora UNO game: 2-4 players, player 0 hamesha insaan hai."""

    HAND_SIZE = 7
    MAX_PLAYERS = 4
    DEFAULT_NAMES = ["You", "Bot Ava", "Bot Neo", "Bot Rex"]
    BOT_NAMES = ["Bot Ava", "Bot Neo", "Bot Rex"]

    def __init__(self, player_count=2, roster=None, target_score=500, mode="bot"):
        """roster = [(name, is_ai), ...]. Bina roster ke: player 0 insaan, baaki bot."""
        if roster is None:
            player_count = max(2, min(self.MAX_PLAYERS, int(player_count)))
            roster = [(self.DEFAULT_NAMES[i], i > 0) for i in range(player_count)]
        roster = list(roster)[: self.MAX_PLAYERS]
        if len(roster) < 2:
            raise ValueError("A game needs at least 2 players.")

        self.mode = mode                # "bot" | "local" | "online"
        self.target_score = target_score
        self.players = [Player(name, is_ai) for name, is_ai in roster]
        self.events = []                # animation ke liye - kaunsa card kahan gaya
        self.event_seq = 0
        self.round_number = 0
        self.match_over = False
        self.match_winner = None
        self.log = []
        self.start_round()

    # ------------------------------------------------------------------ setup

    def start_round(self):
        self.round_number += 1
        self.draw_pile = build_deck()
        self.discard_pile = []
        self.direction = 1
        self.current_player = 0
        self.game_over = False
        self.winner = None
        self.drawn_card_index = None        # abhi jo card uthaya, wahi khel sakte ho
        self.log = []
        self.events = []                    # nayi round, purani animations bhool jao

        for player in self.players:
            player.hand = []
            player.said_uno = False

        for _ in range(self.HAND_SIZE):
            for player in self.players:
                player.hand.append(self._draw_from_pile())

        # pehla card palto - Wild Draw Four ko wapas deck me daal do
        first = self._draw_from_pile()
        while first.card_type == CardType.WILD_DRAW_FOUR:
            self.draw_pile.insert(random.randrange(len(self.draw_pile) + 1), first)
            first = self._draw_from_pile()

        self.discard_pile.append(first)
        self.active_color = random.choice(PLAY_COLORS) if first.is_wild else first.color

        self._note("Round " + str(self.round_number) + " started.")
        self._apply_start_card(first)

    def _apply_start_card(self, card):
        """Pehle card ka effect (asli UNO rules)."""
        if card.card_type == CardType.SKIP:
            self._note("Starting card is a Skip - you lose the turn.")
            self._advance(1)
        elif card.card_type == CardType.REVERSE:
            self.direction *= -1
            self._note("Starting card is a Reverse - play order flipped.")
            if len(self.players) > 2:
                self.current_player = len(self.players) - 1
        elif card.card_type == CardType.DRAW_TWO:
            self._note("Starting card is a +2 - you draw 2.")
            self._give_cards(0, 2)
            self._advance(1)
        elif card.card_type == CardType.WILD:
            self._note("Starting Wild - colour set to " + self.active_color.value + ".")

    # ------------------------------------------------------------- pile helpers

    def _draw_from_pile(self):
        if not self.draw_pile:
            self._reshuffle()
        if not self.draw_pile:
            return None
        return self.draw_pile.pop()

    def _reshuffle(self):
        """Discard pile (top card chhod ke) wapas draw pile me."""
        if len(self.discard_pile) <= 1:
            return
        top = self.discard_pile.pop()
        recycled = self.discard_pile
        self.discard_pile = [top]
        for card in recycled:
            if card.is_wild:
                card.color = Color.WILD  # chosen colour bhool jao
        random.shuffle(recycled)
        self.draw_pile = recycled
        self._note("Draw pile empty - discard pile reshuffled.")

    def _give_cards(self, player_idx, count):
        drawn = []
        for _ in range(count):
            card = self._draw_from_pile()
            if card is None:
                break
            self.players[player_idx].hand.append(card)
            drawn.append(card)
        if drawn:
            self.players[player_idx].said_uno = False
            self._event("draw", player=player_idx, count=len(drawn))
        return drawn

    def _note(self, message):
        self.log.append(message)
        self.log = self.log[-40:]

    def _event(self, kind, **fields):
        """Frontend isse card ki udaan (animation) banata hai."""
        self.event_seq += 1
        fields["seq"] = self.event_seq
        fields["kind"] = kind
        self.events.append(fields)
        self.events = self.events[-12:]

    def _say(self, player, bot_form, you_form):
        """Log line with the right verb: 'Bot Ava draws 2' vs 'You draw 2'."""
        message = player.name + " " + (bot_form if player.is_ai else you_form)
        self._note(message)
        return message

    # ------------------------------------------------------------- turn helpers

    @property
    def top_card(self):
        return self.discard_pile[-1] if self.discard_pile else None

    def _next_index(self, steps=1):
        return (self.current_player + self.direction * steps) % len(self.players)

    def _advance(self, steps=1):
        self.current_player = self._next_index(steps)
        self.drawn_card_index = None

    def playable_indexes(self, player_idx):
        top = self.top_card
        return [i for i, c in enumerate(self.players[player_idx].hand)
                if c.matches(self.active_color, top)]

    # ------------------------------------------------------------------ actions

    def play_card(self, player_idx, card_idx, chosen_color=None, said_uno=False):
        if self.game_over:
            return False, "Round is already over - start a new round."
        if player_idx != self.current_player:
            return False, "It is not your turn."

        player = self.players[player_idx]
        if not isinstance(card_idx, int) or not (0 <= card_idx < len(player.hand)):
            return False, "That card is not in your hand."
        if self.drawn_card_index is not None and card_idx != self.drawn_card_index:
            return False, "You drew a card - play that one or pass."

        card = player.hand[card_idx]
        if not card.matches(self.active_color, self.top_card):
            return False, "You cannot play " + card.label + " on " + self.active_color.value + "."

        new_color = None
        if card.is_wild:
            if chosen_color is None:
                return False, "Pick a colour for your wild card."
            try:
                new_color = Color(str(chosen_color).lower())
            except ValueError:
                return False, "That colour does not exist."
            if new_color == Color.WILD:
                return False, "Pick red, yellow, green or blue."

        player.hand.pop(card_idx)
        self.discard_pile.append(card)
        self.drawn_card_index = None

        if card.is_wild:
            card.color = new_color
            self.active_color = new_color
        else:
            self.active_color = card.color

        message = player.name + " played " + card.label
        if card.is_wild:
            message += " and chose " + new_color.value
        self._note(message + ".")
        self._event("play", player=player_idx, card=card.to_dict())

        # UNO call - ek card bacha aur bola nahi to 2 card penalty
        if len(player.hand) == 1:
            if said_uno:
                player.said_uno = True
                self._say(player, "shouts UNO!", "shout UNO!")
            else:
                self._give_cards(player_idx, 2)
                self._say(player, "forgot to say UNO - draws 2 cards.",
                          "forgot to say UNO - draw 2 cards.")
        else:
            player.said_uno = False

        if not player.hand:
            self._finish_round(player_idx)
            return True, ("You win the round!" if not player.is_ai
                          else player.name + " wins the round!")

        self._apply_effect(card)
        return True, message

    def _apply_effect(self, card):
        two_player = len(self.players) == 2
        target = self._next_index(1)
        victim = self.players[target]

        if card.card_type == CardType.SKIP:
            self._say(victim, "is skipped.", "are skipped.")
            self._advance(2)
        elif card.card_type == CardType.REVERSE:
            if two_player:
                self._note("Reverse acts as a Skip with two players.")
                self._advance(2)
            else:
                self.direction *= -1
                self._note("Play order reversed.")
                self._advance(1)
        elif card.card_type == CardType.DRAW_TWO:
            self._give_cards(target, 2)
            self._say(victim, "draws 2 and is skipped.", "draw 2 and are skipped.")
            self._advance(2)
        elif card.card_type == CardType.WILD_DRAW_FOUR:
            self._give_cards(target, 4)
            self._say(victim, "draws 4 and is skipped.", "draw 4 and are skipped.")
            self._advance(2)
        else:
            self._advance(1)

    def draw_card(self, player_idx):
        """Ek card uthao. Agar khelne layak hai to turn abhi khatam nahi hota."""
        if self.game_over:
            return False, "Round is already over - start a new round."
        if player_idx != self.current_player:
            return False, "It is not your turn."
        if self.drawn_card_index is not None:
            return False, "You already drew - play that card or pass."

        drawn = self._give_cards(player_idx, 1)
        if not drawn:
            return False, "No cards left to draw."

        card = drawn[0]
        player = self.players[player_idx]
        self._note(player.name + " drew a card.")

        if card.matches(self.active_color, self.top_card):
            self.drawn_card_index = len(player.hand) - 1
            return True, "You drew " + card.label + " - play it or pass."

        self._advance(1)
        return True, "You drew a card that cannot be played - turn passed."

    def pass_turn(self, player_idx):
        if self.game_over:
            return False, "Round is already over."
        if player_idx != self.current_player:
            return False, "It is not your turn."
        if self.drawn_card_index is None:
            return False, "You must draw a card before passing."
        self._note(self.players[player_idx].name + " passed.")
        self._advance(1)
        return True, "Turn passed."

    def call_uno(self, player_idx):
        player = self.players[player_idx]
        if len(player.hand) != 1:
            return False, "You can only call UNO with one card left."
        player.said_uno = True
        self._note(player.name + " shouts UNO!")
        return True, "UNO!"

    # ----------------------------------------------------------------- computer

    def ai_take_turn(self):
        """Current AI player ki ek chaal. Frontend isko step-by-step chalata hai."""
        if self.game_over:
            return False, "Round is over."
        idx = self.current_player
        player = self.players[idx]
        if not player.is_ai:
            return False, "It is your turn."

        options = self.playable_indexes(idx)
        if not options:
            drawn = self._give_cards(idx, 1)
            if not drawn:
                self._advance(1)
                return True, player.name + " could not draw."
            self._note(player.name + " drew a card.")
            if drawn[0].matches(self.active_color, self.top_card):
                return self._ai_play(idx, len(player.hand) - 1)
            self._advance(1)
            return True, player.name + " passed."

        return self._ai_play(idx, self._ai_choose(idx, options))

    def _ai_choose(self, idx, options):
        """Aggressive card pehle jab agla player UNO ke kareeb ho."""
        hand = self.players[idx].hand
        pressure = len(self.players[self._next_index(1)].hand) <= 2

        def rank(i):
            card = hand[i]
            if card.card_type == CardType.WILD_DRAW_FOUR:
                return 0 if pressure else 5
            if card.card_type == CardType.DRAW_TWO:
                return 1 if pressure else 3
            if card.card_type in (CardType.SKIP, CardType.REVERSE):
                return 2 if pressure else 3
            if card.card_type == CardType.WILD:
                return 6
            return 4  # number cards - inhe pehle nikaalo

        return sorted(options, key=lambda i: (rank(i), -hand[i].points))[0]

    def _ai_play(self, idx, card_idx):
        chosen = None
        if self.players[idx].hand[card_idx].is_wild:
            chosen = self._ai_pick_color(idx).value
        return self.play_card(idx, card_idx, chosen_color=chosen, said_uno=True)

    def _ai_pick_color(self, idx):
        counts = {c: 0 for c in PLAY_COLORS}
        for card in self.players[idx].hand:
            if card.color in counts:
                counts[card.color] += 1
        best = max(counts.values())
        if best == 0:
            return random.choice(PLAY_COLORS)
        return random.choice([c for c, n in counts.items() if n == best])

    # ------------------------------------------------------------------ scoring

    def _finish_round(self, winner_idx):
        self.game_over = True
        self.winner = winner_idx
        self.drawn_card_index = None
        points = sum(card.points
                     for i, p in enumerate(self.players) if i != winner_idx
                     for card in p.hand)
        winner = self.players[winner_idx]
        winner.score += points
        self._say(winner,
                  "wins the round and scores " + str(points) + " points.",
                  "win the round and score " + str(points) + " points.")
        if winner.score >= self.target_score:
            self.match_over = True
            self.match_winner = winner_idx
            self._say(winner, "wins the match!", "win the match!")

    # -------------------------------------------------------------- serialising

    def to_dict(self, viewer=0):
        """viewer = jiski aankhon se dekh rahe hain (uska hi haath dikhta hai)."""
        viewer = max(0, min(len(self.players) - 1, int(viewer)))
        top = self.top_card
        return {
            "mode": self.mode,
            "viewer": viewer,
            "events": list(self.events),
            "round": self.round_number,
            "top_card": top.to_dict() if top else None,
            "active_color": self.active_color.value,
            "your_hand": [c.to_dict() for c in self.players[viewer].hand],
            "playable": self.playable_indexes(viewer) if self.current_player == viewer else [],
            "drawn_card_index": self.drawn_card_index,
            "current_player": self.current_player,
            "direction": self.direction,
            "game_over": self.game_over,
            "winner": self.winner,
            "match_over": self.match_over,
            "match_winner": self.match_winner,
            "target_score": self.target_score,
            "draw_pile_count": len(self.draw_pile),
            "discard_count": len(self.discard_pile),
            "players": [
                {
                    "index": i,
                    "name": p.name,
                    "is_ai": p.is_ai,
                    "is_you": i == viewer,
                    "card_count": len(p.hand),
                    "score": p.score,
                    "said_uno": p.said_uno,
                }
                for i, p in enumerate(self.players)
            ],
            "log": self.log[-12:],
        }
