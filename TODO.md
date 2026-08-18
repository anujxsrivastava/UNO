# UNO Game Development TODO

## Core Game Logic
- [x] Card, Color, CardType and build_deck (108 card deck)
- [x] Game class: dealing, turn order, direction, active colour
- [x] Card effects: Skip, Reverse, +2, Wild, Wild +4
- [x] Reverse behaves as Skip in a 2 player game
- [x] First-card rules (Wild +4 goes back in the deck, Skip/Reverse/+2 apply)
- [x] Draw-then-play rule with an explicit pass
- [x] UNO call with a 2 card penalty when forgotten
- [x] Reshuffle the discard pile when the draw pile runs out
- [x] Round scoring and a 500 point match
- [x] Computer opponent that saves action cards for the right moment

## Backend (Flask)
- [x] Routes: /state, /new, /play, /draw, /pass, /uno, /ai-step, /next-round, /reset
- [x] One game per browser session instead of a single shared global game
- [x] Invalid input returns a message instead of a 500

## Frontend
- [x] static/index.html — table, opponents, piles, hand, controls
- [x] static/styles.css — CSS-drawn cards, responsive down to 320px
- [x] static/script.js — rendering, API calls, bot turn stepping
- [x] Colour picker for wild cards
- [x] Round and match result screens with scores
- [x] Playable cards highlighted, unplayable ones dimmed

## PWA
- [x] manifest.json with icons and theme colours
- [x] sw.js caching the app shell, never caching game API calls
- [x] App icons (SVG + 192/512 PNG)

## Testing
- [x] Unit tests for deck, matching rules and every card effect
- [x] API tests including a full game played over HTTP
- [x] Randomised fuzz run: no lost cards, no stuck games
- [x] Checked in browser at phone, tablet and desktop widths

## Ideas for later
- [ ] Stackable +2 / +4 as an optional house rule
- [ ] Challenge a Wild +4
- [ ] Sound effects and card-flight animations
- [ ] Online multiplayer with WebSockets
- [ ] Move game storage to Redis so it survives restarts
