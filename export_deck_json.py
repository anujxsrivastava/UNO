# export_deck_json.py
import json
from game import build_deck

deck = build_deck()

# shuffle hata ke "standard order" chahiye to:
# from game import Color, CardType, Card
# yahan custom ordered list bana sakte ho
# but simple version: jo build_deck se aya, usi ka JSON

deck_json = [card.to_dict() for card in deck]

with open("uno_deck.json", "w", encoding="utf-8") as f:
    json.dump(deck_json, f, indent=2)

print("Saved uno_deck.json with", len(deck_json), "cards")
