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


class RosterAndEventTests(unittest.TestCase):
    def test_roster_seats_humans_anywhere(self):
        g = Game(roster=[("Anuj", False), ("Priya", False), ("Bot Ava", True)], mode="online")
        self.assertEqual([p.is_ai for p in g.players], [False, False, True])
        self.assertEqual(g.mode, "online")

    def test_roster_needs_two_players(self):
        with self.assertRaises(ValueError):
            Game(roster=[("Solo", False)])

    def test_roster_is_capped_at_four(self):
        g = Game(roster=[("a", False)] * 6)
        self.assertEqual(len(g.players), 4)

    def test_viewer_sees_only_their_own_hand(self):
        g = Game(roster=[("A", False), ("B", False)], mode="online")
        a = g.to_dict(viewer=0)["your_hand"]
        b = g.to_dict(viewer=1)["your_hand"]
        self.assertNotEqual(a, b)
        self.assertEqual(g.to_dict(viewer=1)["viewer"], 1)

    def test_events_describe_play_and_draw(self):
        g = Game(player_count=2)
        g.players[0].hand = [Card(Color.RED, CardType.NUMBER, 3),
                             Card(Color.BLUE, CardType.NUMBER, 8)]
        g.discard_pile = [Card(Color.RED, CardType.NUMBER, 5)]
        g.active_color = Color.RED
        g.current_player = 0
        g.events = []
        g.play_card(0, 0, said_uno=True)
        kinds = [e["kind"] for e in g.events]
        self.assertIn("play", kinds)
        played = [e for e in g.events if e["kind"] == "play"][0]
        self.assertEqual(played["player"], 0)
        self.assertEqual(played["card"]["type"], "NUMBER")
        self.assertTrue(all("seq" in e for e in g.events))

    def test_event_seq_always_increases(self):
        """Har snapshot me seq badhta hai, aur sabse bada seq kabhi ghatta nahi."""
        g = Game(player_count=3)
        highest = 0
        for _ in range(12):
            if g.game_over:
                break
            if g.players[g.current_player].is_ai:
                g.ai_take_turn()
            else:
                g.draw_card(0)
            seqs = [e["seq"] for e in g.events]
            self.assertEqual(seqs, sorted(seqs), "events out of order in one snapshot")
            self.assertEqual(len(seqs), len(set(seqs)), "duplicate seq numbers")
            if seqs:
                self.assertGreaterEqual(max(seqs), highest)
                highest = max(seqs)

    def test_events_are_capped(self):
        g = Game(player_count=2)
        for _ in range(60):
            g._event("draw", player=0, count=1)
        self.assertLessEqual(len(g.events), 12)


class ModeApiTests(unittest.TestCase):
    def setUp(self):
        app_module.app.config["TESTING"] = True
        self.client = app_module.app.test_client()

    def test_only_seat_zero_is_human(self):
        """Ek device par sirf ek insaan - baaki sab bot."""
        data = self.client.post("/new", json={"mode": "bot", "bots": 3}).get_json()
        self.assertEqual([p["is_ai"] for p in data["players"]], [False, True, True, True])
        self.assertEqual(data["viewer"], 0)

    def test_local_mode_request_still_gives_a_bot_game(self):
        """Purana 'local' payload aaye to bhi ek hi insaan hoga."""
        data = self.client.post("/new", json={
            "mode": "local", "humans": 4, "names": ["Anuj", "Priya"]}).get_json()
        self.assertEqual(data["mode"], "bot")
        self.assertEqual(sum(0 if p["is_ai"] else 1 for p in data["players"]), 1)

    def test_bot_mode_picks_bot_count(self):
        data = self.client.post("/new", json={"mode": "bot", "bots": 3, "names": ["Anuj"]}).get_json()
        self.assertEqual(len(data["players"]), 4)
        self.assertEqual(data["players"][0]["name"], "Anuj")
        self.assertEqual([p["is_ai"] for p in data["players"]], [False, True, True, True])

    def test_always_at_least_two_players(self):
        for payload in ({"bots": 0}, {"bots": -5}, {"player_count": 1}, {}):
            data = self.client.post("/new", json=payload).get_json()
            self.assertGreaterEqual(len(data["players"]), 2, payload)


class OnlineRoomTests(unittest.TestCase):
    def setUp(self):
        app_module.app.config["TESTING"] = True
        self.host = app_module.app.test_client()
        self.guest = app_module.app.test_client()

    def open_room(self, guest_name="Priya"):
        a = self.host.post("/online/create", json={"name": "Anuj"}).get_json()
        b = self.guest.post("/online/join",
                            json={"code": a["code"], "name": guest_name}).get_json()
        return a, b

    def test_create_and_join(self):
        a, b = self.open_room()
        self.assertEqual(len(a["code"]), 4)
        self.assertEqual([m["name"] for m in b["members"]], ["Anuj", "Priya"])
        self.assertTrue(a["is_host"])
        self.assertFalse(b["is_host"])

    def test_unknown_code_is_reported(self):
        r = self.guest.post("/online/join", json={"code": "ZZZZ", "name": "X"}).get_json()
        self.assertFalse(r["success"])
        self.assertIn("No room", r["message"])

    def test_only_host_starts(self):
        a, b = self.open_room()
        bad = self.guest.post("/online/start",
                              json={"code": a["code"], "token": b["token"]}).get_json()
        self.assertFalse(bad["success"])
        good = self.host.post("/online/start",
                              json={"code": a["code"], "token": a["token"]}).get_json()
        self.assertTrue(good["success"])
        self.assertEqual(good["phase"], "playing")

    def test_hands_stay_private(self):
        a, b = self.open_room()
        self.host.post("/online/start", json={"code": a["code"], "token": a["token"]})
        sa = self.host.get("/online/state?code=%s&token=%s" % (a["code"], a["token"])).get_json()
        sb = self.guest.get("/online/state?code=%s&token=%s" % (a["code"], b["token"])).get_json()
        self.assertEqual(sa["viewer"], 0)
        self.assertEqual(sb["viewer"], 1)
        self.assertNotEqual(sa["your_hand"], sb["your_hand"])

    def test_cannot_play_out_of_turn_online(self):
        a, b = self.open_room()
        self.host.post("/online/start", json={"code": a["code"], "token": a["token"]})
        state = self.host.get("/online/state?code=%s&token=%s" % (a["code"], a["token"])).get_json()
        waiting = b if state["current_player"] == 0 else a
        r = self.guest.post("/online/play", json={
            "code": a["code"], "token": waiting["token"], "card_index": 0}).get_json()
        self.assertFalse(r["success"])

    def test_bad_token_rejected(self):
        a, _ = self.open_room()
        r = self.guest.get("/online/state?code=%s&token=nope" % a["code"]).get_json()
        self.assertFalse(r["success"])

    def test_room_fills_up(self):
        a, _ = self.open_room()
        for name in ("C", "D"):
            app_module.app.test_client().post("/online/join",
                                              json={"code": a["code"], "name": name})
        extra = app_module.app.test_client().post(
            "/online/join", json={"code": a["code"], "name": "E"}).get_json()
        self.assertFalse(extra["success"])
        self.assertIn("full", extra["message"])

    def test_host_can_add_bots(self):
        a = self.host.post("/online/create", json={"name": "Anuj"}).get_json()
        solo = self.host.post("/online/start",
                              json={"code": a["code"], "token": a["token"]}).get_json()
        self.assertFalse(solo["success"], "one human alone cannot start")
        started = self.host.post("/online/start", json={
            "code": a["code"], "token": a["token"], "bots": 2}).get_json()
        self.assertTrue(started["success"])
        self.assertEqual([p["is_ai"] for p in started["players"]], [False, True, True])

    def test_full_online_round_plays_out(self):
        a, b = self.open_room()
        self.host.post("/online/start", json={"code": a["code"], "token": a["token"]})
        seats = {0: (self.host, a["token"]), 1: (self.guest, b["token"])}
        state = self.host.get("/online/state?code=%s&token=%s" % (a["code"], a["token"])).get_json()
        for _ in range(3000):
            if state["game_over"]:
                break
            client, token = seats[state["current_player"]]
            body = {"code": a["code"], "token": token}
            me = client.get("/online/state?code=%s&token=%s" % (a["code"], token)).get_json()
            if me["drawn_card_index"] is not None:
                client.post("/online/pass", json=body)
            elif me["playable"]:
                idx = me["playable"][0]
                card = me["your_hand"][idx]
                body.update({"card_index": idx, "said_uno": True,
                             "chosen_color": "red" if card["color"] == "wild" else None})
                client.post("/online/play", json=body)
            else:
                client.post("/online/draw", json=body)
            state = self.host.get("/online/state?code=%s&token=%s"
                                  % (a["code"], a["token"])).get_json()
        self.assertTrue(state["game_over"])
        self.assertIsNotNone(state["winner"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
