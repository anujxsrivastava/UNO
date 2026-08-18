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
- [x] Rosters so humans can sit in any seat (not just seat 0)
- [x] Event stream (play / draw with sequence numbers) for animations

## Modes
- [x] Play vs Computer — 1 human, 1–3 bots
- [x] Pass & Play — 2–4 humans on one device, screen covered between turns
- [x] Play Online — room codes, host starts, bots can fill spare seats
- [x] Home screen offering all three modes

## Backend (Flask)
- [x] Routes: /state, /new, /play, /draw, /pass, /uno, /ai-step, /next-round, /reset
- [x] One game per browser session for single-device modes
- [x] Online rooms with per-player tokens; hands scoped to the token
- [x] Invalid input returns a message instead of a 500

## Frontend
- [x] Players seated left / top / right in clockwise order, you at the bottom
- [x] Cards fly from a seat to the discard pile, and from the deck to a seat
- [x] Card art: gradients, gloss, SVG Skip and Reverse, four-colour wild wheel
- [x] Colour picker for wild cards
- [x] Round and match result screens with scores
- [x] Playable cards highlighted, unplayable ones dimmed
- [x] Responsive from 320px phones to desktop, plus phone landscape

## PWA
- [x] manifest.json with icons and theme colours
- [x] sw.js caching the app shell, never caching game API calls
- [x] App icons (SVG + 192/512 PNG)

## Testing
- [x] Unit tests for deck, matching rules and every card effect
- [x] Roster, viewer-privacy and event-stream tests
- [x] Online room tests: join, host-only start, private hands, full round
- [x] API tests including a full game played over HTTP
- [x] Randomised fuzz run: no lost cards, no stuck games
- [x] Checked in browser at phone, tablet, landscape and desktop widths

## Ideas for later
- [ ] Stackable +2 / +4 as an optional house rule
- [ ] Challenge a Wild +4
- [ ] Sound effects
- [ ] WebSockets instead of polling for online play
- [ ] Move game and room storage to Redis so it survives restarts
- [ ] Rejoin an online game after closing the tab
