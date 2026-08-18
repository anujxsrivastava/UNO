"""Tests for the UNO engine and the Flask API.

Run with:  python test_game.py
"""

import random
import unittest

from game import Card, CardType, Color, Game, build_deck
import app as app_module


class DeckTests(unittest.TestCase):
    def test_deck_size_and_composition(self):
        deck = build_deck()
        self.assertEqual(len(deck), 108)
        self.assertEqual(sum(1 for c in deck if c.card_type == CardType.NUMBER), 76)
        self.assertEqual(sum(1 for c in deck if c.card_type == CardType.WILD), 4)
        self.assertEqual(sum(1 for c in deck if c.card_type == CardType.WILD_DRAW_FOUR), 4)
        self.assertEqual(sum(1 for c in deck if c.card_type == CardType.SKIP), 8)

    def test_round_trip_serialisation(self):
        card = Card(Color.GREEN, CardType.DRAW_TWO)
        clone = Card.from_dict(card.to_dict())
        self.assertEqual(clone.color, card.color)
        self.assertEqual(clone.card_type, card.card_type)


class MatchingTests(unittest.TestCase):
    def test_colour_number_and_symbol_matches(self):
        top = Card(Color.RED, CardType.NUMBER, 5)
        self.assertTrue(Card(Color.RED, CardType.NUMBER, 9).matches(Color.RED, top))
        self.assertTrue(Card(Color.BLUE, CardType.NUMBER, 5).matches(Color.RED, top))
        self.assertFalse(Card(Color.BLUE, CardType.NUMBER, 9).matches(Color.RED, top))
        self.assertTrue(Card(Color.WILD, CardType.WILD).matches(Color.RED, top))

    def test_symbol_matches_across_colours(self):
        top = Card(Color.RED, CardType.SKIP)
        self.assertTrue(Card(Color.BLUE, CardType.SKIP).matches(Color.RED, top))
        self.assertFalse(Card(Color.BLUE, CardType.REVERSE).matches(Color.RED, top))


class GameRuleTests(unittest.TestCase):
    def setUp(self):
        random.seed(3)
        self.game = Game(player_count=2)
        self.game.current_player = 0
        self.game.game_over = False

    def stack(self, hand, top, colour=None):
        """Hand aur discard pile ko fix karke ek deterministic situation banao."""
        g = self.game
        g.players[0].hand = list(hand)
        g.discard_pile = [top]
        g.active_color = colour or top.color
        g.current_player = 0
        g.drawn_card_index = None
        return g

    def test_deal_gives_seven_cards_each(self):
        for player in Game(4).players:
            self.assertEqual(len(player.hand), 7)

    def test_cannot_play_out_of_turn(self):
        ok, msg = self.game.play_card(1, 0)
        self.assertFalse(ok)
        self.assertIn("turn", msg)

    def test_rejects_bad_index(self):
        self.assertFalse(self.game.play_card(0, 999)[0])
        self.assertFalse(self.game.play_card(0, -1)[0])
        self.assertFalse(self.game.play_card(0, "x")[0])

    def test_rejects_illegal_card(self):
        g = self.stack([Card(Color.BLUE, CardType.NUMBER, 9)],
                       Card(Color.RED, CardType.NUMBER, 5))
        ok, msg = g.play_card(0, 0)
        self.assertFalse(ok)
        self.assertIn("cannot play", msg)

    def test_wild_requires_colour(self):
        g = self.stack([Card(Color.WILD, CardType.WILD)],
                       Card(Color.RED, CardType.NUMBER, 5))
        self.assertFalse(g.play_card(0, 0)[0])
        self.assertFalse(g.play_card(0, 0, chosen_color="purple")[0])
        self.assertFalse(g.play_card(0, 0, chosen_color="wild")[0])

    def test_wild_sets_active_colour(self):
        g = self.stack([Card(Color.WILD, CardType.WILD), Card(Color.RED, CardType.NUMBER, 1)],
                       Card(Color.RED, CardType.NUMBER, 5))
        ok, _ = g.play_card(0, 0, chosen_color="green")
        self.assertTrue(ok)
        self.assertEqual(g.active_color, Color.GREEN)

    def test_draw_two_hits_next_player(self):
        g = self.stack([Card(Color.RED, CardType.DRAW_TWO), Card(Color.RED, CardType.NUMBER, 1)],
                       Card(Color.RED, CardType.NUMBER, 5))
        before = len(g.players[1].hand)
        g.play_card(0, 0)
        self.assertEqual(len(g.players[1].hand), before + 2)
        self.assertEqual(g.current_player, 0, "victim is skipped in a 2 player game")

    def test_wild_draw_four_gives_four(self):
        g = self.stack([Card(Color.WILD, CardType.WILD_DRAW_FOUR), Card(Color.RED, CardType.NUMBER, 1)],
                       Card(Color.RED, CardType.NUMBER, 5))
        before = len(g.players[1].hand)
        g.play_card(0, 0, chosen_color="blue")
        self.assertEqual(len(g.players[1].hand), before + 4)
        self.assertEqual(g.active_color, Color.BLUE)

    def test_reverse_acts_as_skip_with_two_players(self):
        g = self.stack([Card(Color.RED, CardType.REVERSE), Card(Color.RED, CardType.NUMBER, 1)],
                       Card(Color.RED, CardType.NUMBER, 5))
        g.play_card(0, 0)
        self.assertEqual(g.current_player, 0)

    def test_reverse_flips_direction_with_three_players(self):
        random.seed(11)
        g = Game(3)
        g.players[0].hand = [Card(Color.RED, CardType.REVERSE), Card(Color.RED, CardType.NUMBER, 2)]
        g.discard_pile = [Card(Color.RED, CardType.NUMBER, 5)]
        g.active_color = Color.RED
        g.current_player = 0
        g.direction = 1
        g.play_card(0, 0)
        self.assertEqual(g.direction, -1)
        self.assertEqual(g.current_player, 2)

    def test_uno_penalty_when_not_called(self):
        g = self.stack([Card(Color.RED, CardType.NUMBER, 1), Card(Color.BLUE, CardType.NUMBER, 8)],
                       Card(Color.RED, CardType.NUMBER, 5))
        g.play_card(0, 0, said_uno=False)
        self.assertEqual(len(g.players[0].hand), 3, "1 left + 2 penalty cards")

    def test_no_penalty_when_uno_called(self):
        g = self.stack([Card(Color.RED, CardType.NUMBER, 1), Card(Color.BLUE, CardType.NUMBER, 8)],
                       Card(Color.RED, CardType.NUMBER, 5))
        g.play_card(0, 0, said_uno=True)
        self.assertEqual(len(g.players[0].hand), 1)
        self.assertTrue(g.players[0].said_uno)

    def test_winning_scores_opponent_hand(self):
        g = self.stack([Card(Color.RED, CardType.NUMBER, 1)],
                       Card(Color.RED, CardType.NUMBER, 5))
        g.players[1].hand = [Card(Color.BLUE, CardType.NUMBER, 9),
                             Card(Color.WILD, CardType.WILD),
                             Card(Color.GREEN, CardType.SKIP)]
        ok, _ = g.play_card(0, 0, said_uno=True)
        self.assertTrue(ok)
        self.assertTrue(g.game_over)
        self.assertEqual(g.winner, 0)
        self.assertEqual(g.players[0].score, 9 + 50 + 20)

    def test_draw_then_pass_flow(self):
        g = self.stack([Card(Color.BLUE, CardType.NUMBER, 9)],
                       Card(Color.RED, CardType.NUMBER, 5))
        self.assertFalse(g.pass_turn(0)[0], "cannot pass before drawing")
        ok, _ = g.draw_card(0)
        self.assertTrue(ok)
        if g.drawn_card_index is not None:      # drawn card was playable
            self.assertTrue(g.pass_turn(0)[0])
        self.assertEqual(g.current_player, 1)

    def test_cannot_play_other_card_after_drawing(self):
        g = self.stack([Card(Color.RED, CardType.NUMBER, 3)],
                       Card(Color.RED, CardType.NUMBER, 5))
        g.draw_pile.append(Card(Color.RED, CardType.NUMBER, 7))
        g.draw_card(0)
        self.assertEqual(g.drawn_card_index, 1)
        self.assertFalse(g.play_card(0, 0)[0], "must play the drawn card or pass")
        self.assertTrue(g.play_card(0, 1, said_uno=True)[0])

    def test_reshuffle_when_draw_pile_empty(self):
        g = self.game
        g.discard_pile = [Card(Color.RED, CardType.NUMBER, i % 10) for i in range(20)]
        g.draw_pile = []
        card = g._draw_from_pile()
        self.assertIsNotNone(card)
        self.assertEqual(len(g.discard_pile), 1)

    def test_no_cards_are_lost_over_a_full_round(self):
        random.seed(5)
        g = Game(4)
        for _ in range(2000):
            if g.game_over:
                break
            if g.players[g.current_player].is_ai:
                g.ai_take_turn()
            else:
                opts = g.playable_indexes(0)
                if g.drawn_card_index is not None:
                    g.pass_turn(0)
                elif opts:
                    c = g.players[0].hand[opts[0]]
                    g.play_card(0, opts[0],
                                chosen_color="red" if c.is_wild else None, said_uno=True)
                else:
                    g.draw_card(0)
        self.assertTrue(g.game_over)
        total = sum(len(p.hand) for p in g.players) + len(g.draw_pile) + len(g.discard_pile)
        self.assertEqual(total, 108)


class ApiTests(unittest.TestCase):
    def setUp(self):
        app_module.app.config["TESTING"] = True
        self.client = app_module.app.test_client()

    def test_index_serves_html(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"UNO", res.data)

    def test_static_assets_exist(self):
        for path in ("/styles.css", "/script.js", "/manifest.json", "/sw.js", "/icons/icon.svg"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_state_shape(self):
        data = self.client.get("/state").get_json()
        for key in ("top_card", "your_hand", "players", "active_color", "playable"):
            self.assertIn(key, data)
        # normally 7, but a starting +2 makes you draw 2 before your first turn
        expected = 9 if data["top_card"]["type"] == "DRAW_TWO" else 7
        self.assertEqual(len(data["your_hand"]), expected)
        self.assertNotEqual(data["active_color"], "wild")

    def test_new_game_with_four_players(self):
        data = self.client.post("/new", json={"player_count": 4}).get_json()
        self.assertEqual(len(data["players"]), 4)

    def test_player_count_is_clamped(self):
        data = self.client.post("/new", json={"player_count": 99}).get_json()
        self.assertEqual(len(data["players"]), 4)
        data = self.client.post("/new", json={"player_count": "abc"}).get_json()
        self.assertEqual(len(data["players"]), 2)

    def test_bad_play_returns_state_not_500(self):
        self.client.post("/new", json={"player_count": 2})
        res = self.client.post("/play", json={})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.get_json()["success"])

        res = self.client.post("/play", json={"card_index": 500})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.get_json()["success"])

    def test_full_game_over_http(self):
        """Client se poora game khelo jab tak round khatam na ho."""
        self.client.post("/new", json={"player_count": 3})
        state = self.client.get("/state").get_json()
        for _ in range(3000):
            if state["game_over"]:
                break
            if state["current_player"] != 0:
                state = self.client.post("/ai-step", json={}).get_json()
                continue
            if state["drawn_card_index"] is not None:
                state = self.client.post("/pass", json={}).get_json()
            elif state["playable"]:
                idx = state["playable"][0]
                card = state["your_hand"][idx]
                state = self.client.post("/play", json={
                    "card_index": idx,
                    "chosen_color": "red" if card["color"] == "wild" else None,
                    "said_uno": True,
                }).get_json()
            else:
                state = self.client.post("/draw", json={}).get_json()
        self.assertTrue(state["game_over"])
        self.assertIsNotNone(state["winner"])

        nxt = self.client.post("/next-round", json={}).get_json()
        self.assertTrue(nxt["success"] or nxt["match_over"])

    def test_sessions_are_isolated(self):
        other = app_module.app.test_client()
        self.client.post("/new", json={"player_count": 2})
        other.post("/new", json={"player_count": 4})
        self.assertEqual(len(self.client.get("/state").get_json()["players"]), 2)
        self.assertEqual(len(other.get("/state").get_json()["players"]), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
