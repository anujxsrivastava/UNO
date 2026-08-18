# UNO Game Development TODO

## Modes
- [x] Play vs Computer — 1 human, 1–3 bots (works offline)
- [x] Play Online — room codes, host starts, bots can fill spare seats
- [x] Home screen offering both modes
- [x] Removed pass-and-play (one device = one player)

## Fixed
- [x] Service worker served a stale cached page after deploys — shell is now
      network-first and the cache version is bumped when shell files change

## Ideas for later
- [ ] Stackable +2 / +4 as an optional house rule
- [ ] Challenge a Wild +4
- [ ] Sound effects
- [ ] WebSockets instead of polling for online play
- [ ] Move game and room storage to Redis so it survives restarts
- [ ] Rejoin an online game after closing the tab
