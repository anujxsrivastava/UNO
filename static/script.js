/* ============================================================
   UNO frontend - talks to the Flask API and renders the table.
   ============================================================ */

(function () {
    "use strict";

    var API = "";                 // same origin
    var state = null;             // last state from the server
    var busy = false;             // koi request chal rahi hai
    var pendingWildIndex = null;  // wild card jiska colour chunna hai
    var aiTimer = null;
    var prevHandSize = 0;
    var unoArmed = false;         // UNO button daba diya, ab card khelo

    var el = {
        app: document.getElementById("app"),
        boot: document.getElementById("boot"),
        bootText: document.getElementById("boot-text"),
        opponents: document.getElementById("opponents"),
        topCard: document.getElementById("top-card"),
        colorChip: document.getElementById("color-chip"),
        drawPile: document.getElementById("draw-pile"),
        drawCount: document.getElementById("draw-count"),
        hand: document.getElementById("your-hand"),
        handCount: document.getElementById("hand-count"),
        message: document.getElementById("message"),
        turnBanner: document.getElementById("turn-banner"),
        direction: document.getElementById("direction"),
        roundLabel: document.getElementById("round-label"),
        deckLabel: document.getElementById("deck-label"),
        drawBtn: document.getElementById("draw-btn"),
        passBtn: document.getElementById("pass-btn"),
        unoBtn: document.getElementById("uno-btn"),
        newBtn: document.getElementById("new-btn"),
        menuBtn: document.getElementById("menu-btn"),
        colorModal: document.getElementById("color-modal"),
        colorCancel: document.getElementById("color-cancel"),
        resultModal: document.getElementById("result-modal"),
        resultTitle: document.getElementById("result-title"),
        resultText: document.getElementById("result-text"),
        scoreList: document.getElementById("score-list"),
        resultPrimary: document.getElementById("result-primary"),
        resultSecondary: document.getElementById("result-secondary"),
        menuModal: document.getElementById("menu-modal"),
        menuClose: document.getElementById("menu-close")
    };

    /* -------------------------------------------------------- networking */

    function call(path, body) {
        var opts = {
            method: body === undefined ? "GET" : "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" }
        };
        if (body !== undefined) opts.body = JSON.stringify(body || {});
        return fetch(API + path, opts).then(function (res) {
            if (!res.ok) throw new Error("Server error " + res.status);
            return res.json();
        });
    }

    function send(path, body) {
        if (busy) return Promise.resolve();
        busy = true;
        setControlsEnabled(false);
        return call(path, body)
            .then(function (data) {
                apply(data);
            })
            .catch(function (err) {
                showMessage(err.message + " - is the server running?", true);
            })
            .then(function () {
                busy = false;
                render();
            });
    }

    /* -------------------------------------------------------- state apply */

    function apply(data) {
        if (!data) return;
        state = data;
        if (data.message) showMessage(data.message, data.success === false);
        render();
        scheduleAI();
    }

    function scheduleAI() {
        clearTimeout(aiTimer);
        if (!state || state.game_over) return;
        var me = state.players[state.current_player];
        if (!me || !me.is_ai) return;
        aiTimer = setTimeout(function () {
            send("/ai-step", {});
        }, 950);
    }

    /* -------------------------------------------------------- rendering */

    // asli UNO cards par shabd nahi, nishaan hote hain
    var SYMBOL = {
        SKIP: "⊘",            // circle with a slash
        REVERSE: "⇄",         // two arrows
        DRAW_TWO: "+2",
        WILD: "◆",            // diamond, colour wheel ke upar
        WILD_DRAW_FOUR: "+4"
    };

    function glyph(card) {
        return card.type === "NUMBER" ? String(card.value) : SYMBOL[card.type];
    }

    function cardEl(card, opts) {
        opts = opts || {};
        var mark = glyph(card);
        var node = document.createElement("div");
        node.className = "card " + card.color;

        var face = document.createElement("span");
        face.className = "face" + (mark.length > 1 ? " small" : "");
        face.textContent = mark;
        node.appendChild(face);

        ["tl", "br"].forEach(function (pos) {
            var c = document.createElement("span");
            c.className = "corner " + pos;
            c.textContent = mark;
            node.appendChild(c);
        });

        node.setAttribute("aria-label", describe(card));
        if (opts.role) node.setAttribute("role", opts.role);
        return node;
    }

    function describe(card) {
        var colour = card.color === "wild" ? "Wild" : capitalise(card.color);
        if (card.type === "NUMBER") return colour + " " + card.value;
        if (card.type === "WILD") return "Wild";
        if (card.type === "WILD_DRAW_FOUR") return "Wild draw four";
        return colour + " " + card.label;
    }

    function capitalise(word) {
        return word.charAt(0).toUpperCase() + word.slice(1);
    }

    function render() {
        if (!state) return;
        el.boot.hidden = true;
        el.app.hidden = false;

        renderOpponents();
        renderTable();
        renderHand();
        renderControls();
        renderResult();
    }

    function renderOpponents() {
        el.opponents.innerHTML = "";
        state.players.forEach(function (p) {
            if (p.is_you) return;
            var box = document.createElement("div");
            box.className = "opponent" + (p.index === state.current_player && !state.game_over ? " active" : "");

            var name = document.createElement("div");
            name.className = "name";
            name.textContent = p.name;
            box.appendChild(name);

            var fan = document.createElement("div");
            fan.className = "mini-fan";
            var shown = Math.min(p.card_count, 7);
            for (var i = 0; i < shown; i++) {
                var mini = document.createElement("span");
                mini.className = "mini-card";
                fan.appendChild(mini);
            }
            box.appendChild(fan);

            var count = document.createElement("div");
            count.className = "count";
            count.textContent = p.card_count + (p.card_count === 1 ? " card" : " cards");
            box.appendChild(count);

            var score = document.createElement("div");
            score.className = "score";
            score.textContent = p.score + " pts";
            box.appendChild(score);

            if (p.card_count === 1) {
                var flag = document.createElement("span");
                flag.className = "uno-flag";
                flag.textContent = "UNO";
                box.appendChild(flag);
            }
            el.opponents.appendChild(box);
        });
    }

    function renderTable() {
        el.topCard.className = "card";
        el.topCard.innerHTML = "";
        if (state.top_card) {
            var built = cardEl(state.top_card);
            el.topCard.className = built.className;
            el.topCard.innerHTML = built.innerHTML;
            el.topCard.setAttribute("aria-label", "Top card " + describe(state.top_card));
        }

        el.colorChip.className = "color-chip " + state.active_color;
        el.colorChip.setAttribute("aria-label", "Active colour " + state.active_color);

        el.drawCount.textContent = state.draw_pile_count;
        el.deckLabel.textContent = state.draw_pile_count + " left";
        el.roundLabel.textContent = "Round " + state.round;
        el.direction.className = "direction" + (state.direction === -1 ? " ccw" : "");

        var yourTurn = state.current_player === 0 && !state.game_over;
        el.turnBanner.textContent = state.game_over
            ? "Round over"
            : (yourTurn ? "Your turn" : state.players[state.current_player].name + " is playing");
        el.turnBanner.className = "turn-banner" + (yourTurn ? " you" : "");
    }

    function renderHand() {
        var yourTurn = state.current_player === 0 && !state.game_over;
        var playable = state.playable || [];
        var drawn = state.drawn_card_index;

        el.hand.innerHTML = "";
        state.your_hand.forEach(function (card, index) {
            var node = cardEl(card, { role: "listitem" });
            var canPlay = yourTurn && playable.indexOf(index) !== -1 &&
                          (drawn === null || drawn === undefined || drawn === index);

            if (canPlay) {
                node.classList.add("playable");
                node.tabIndex = 0;
                node.addEventListener("click", function () { onCardTap(index, card); });
                node.addEventListener("keydown", function (e) {
                    if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        onCardTap(index, card);
                    }
                });
            } else if (yourTurn) {
                node.classList.add("dim");
            }
            if (index >= prevHandSize) node.classList.add("deal-in");
            el.hand.appendChild(node);
        });

        prevHandSize = state.your_hand.length;
        el.handCount.textContent = state.your_hand.length +
            (state.your_hand.length === 1 ? " card" : " cards");
    }

    function renderControls() {
        var yourTurn = state.current_player === 0 && !state.game_over;
        var mustDecide = state.drawn_card_index !== null && state.drawn_card_index !== undefined;

        el.drawPile.disabled = !yourTurn || mustDecide || busy;
        el.drawBtn.disabled = !yourTurn || mustDecide || busy;
        el.passBtn.hidden = !mustDecide;
        el.passBtn.disabled = !yourTurn || busy;

        var canUno = yourTurn && state.your_hand.length === 2;
        el.unoBtn.disabled = !canUno || busy;
        el.unoBtn.classList.toggle("ready", canUno);
    }

    function setControlsEnabled(on) {
        [el.drawBtn, el.passBtn, el.unoBtn, el.drawPile].forEach(function (b) {
            b.disabled = !on;
        });
    }

    function renderResult() {
        if (!state.game_over) {
            el.resultModal.hidden = true;
            return;
        }
        var winner = state.players[state.winner];
        var iWon = state.winner === 0;

        if (state.match_over) {
            el.resultTitle.textContent = state.match_winner === 0 ? "You win the match!" : "Match over";
            el.resultText.textContent = state.players[state.match_winner].name +
                " reached " + state.target_score + " points.";
            el.resultPrimary.textContent = "Play again";
        } else {
            el.resultTitle.textContent = iWon ? "You won the round!" : "Round over";
            el.resultText.textContent = winner.name + " emptied their hand. First to " +
                state.target_score + " points wins the match.";
            el.resultPrimary.textContent = "Next round";
        }

        el.scoreList.innerHTML = "";
        state.players.slice().sort(function (a, b) { return b.score - a.score; })
            .forEach(function (p) {
                var li = document.createElement("li");
                if (p.index === state.winner) li.className = "win";
                var name = document.createElement("span");
                name.textContent = p.name;
                var score = document.createElement("span");
                score.textContent = p.score + " pts";
                li.appendChild(name);
                li.appendChild(score);
                el.scoreList.appendChild(li);
            });

        el.resultModal.hidden = false;
    }

    function showMessage(text, isWarning) {
        el.message.textContent = text;
        el.message.className = "message" + (isWarning ? " warn" : "");
    }

    /* -------------------------------------------------------- actions */

    function onCardTap(index, card) {
        if (busy) return;
        if (card.color === "wild") {
            pendingWildIndex = index;
            el.colorModal.hidden = false;
            return;
        }
        playCard(index, null);
    }

    function playCard(index, colour) {
        // ek card bacha to UNO apne aap bol do agar button daba rakha hai
        var saidUno = state.your_hand.length === 2 ? unoArmed : false;
        unoArmed = false;
        prevHandSize = state.your_hand.length - 1;
        send("/play", { card_index: index, chosen_color: colour, said_uno: saidUno });
    }

    el.drawBtn.addEventListener("click", function () { send("/draw", {}); });
    el.drawPile.addEventListener("click", function () {
        if (!el.drawPile.disabled) send("/draw", {});
    });
    el.passBtn.addEventListener("click", function () { send("/pass", {}); });

    el.unoBtn.addEventListener("click", function () {
        unoArmed = true;
        el.unoBtn.classList.remove("ready");
        showMessage("UNO armed - now play your card.", false);
    });

    el.newBtn.addEventListener("click", function () { el.menuModal.hidden = false; });
    el.menuBtn.addEventListener("click", function () { el.menuModal.hidden = false; });
    el.menuClose.addEventListener("click", function () { el.menuModal.hidden = true; });

    Array.prototype.forEach.call(document.querySelectorAll(".count-pick"), function (btn) {
        btn.addEventListener("click", function () {
            el.menuModal.hidden = true;
            el.resultModal.hidden = true;
            prevHandSize = 0;
            send("/new", { player_count: parseInt(btn.dataset.count, 10) });
        });
    });

    Array.prototype.forEach.call(document.querySelectorAll(".color-pick"), function (btn) {
        btn.addEventListener("click", function () {
            el.colorModal.hidden = true;
            if (pendingWildIndex === null) return;
            var idx = pendingWildIndex;
            pendingWildIndex = null;
            playCard(idx, btn.dataset.color);
        });
    });

    el.colorCancel.addEventListener("click", function () {
        pendingWildIndex = null;
        el.colorModal.hidden = true;
    });

    el.resultPrimary.addEventListener("click", function () {
        el.resultModal.hidden = true;
        prevHandSize = 0;
        send(state.match_over ? "/reset" : "/next-round", {});
    });

    el.resultSecondary.addEventListener("click", function () {
        el.resultModal.hidden = true;
        el.menuModal.hidden = false;
    });

    // Esc closes any open modal
    document.addEventListener("keydown", function (e) {
        if (e.key !== "Escape") return;
        if (!el.colorModal.hidden) { pendingWildIndex = null; el.colorModal.hidden = true; }
        if (!el.menuModal.hidden) el.menuModal.hidden = true;
    });

    // double-tap zoom band karo taaki cards tap karna smooth rahe
    document.addEventListener("dblclick", function (e) { e.preventDefault(); }, { passive: false });

    /* -------------------------------------------------------- boot */

    function boot() {
        call("/state")
            .then(function (data) {
                prevHandSize = 0;
                apply(data);
            })
            .catch(function (err) {
                el.bootText.textContent = "Could not reach the server (" + err.message +
                    "). Start it with: python app.py";
            });
    }

    if ("serviceWorker" in navigator) {
        window.addEventListener("load", function () {
            navigator.serviceWorker.register("/sw.js").catch(function () { /* offline optional */ });
        });
    }

    boot();
})();
