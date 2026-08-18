/* ============================================================
   UNO frontend
     - home screen with three modes (bot / pass and play / online)
     - players seated around the table on four sides
     - cards fly between seats and the piles
   ============================================================ */

(function () {
    "use strict";

    var S = {
        mode: null,            // "bot" | "local" | "online"
        state: null,           // latest state from the server
        busy: false,
        pendingWild: null,     // wild card index waiting for a colour
        unoArmed: false,
        lastSeq: 0,            // last animated event
        prevHand: 0,
        revealedFor: null,     // pass-and-play: whose hand is on screen
        online: { code: null, token: null, isHost: false },
        timer: null,
        poller: null
    };

    var $ = function (id) { return document.getElementById(id); };
    var el = {};
    ["home", "lobby", "app", "boot", "boot-text", "top-card", "color-chip", "draw-pile",
     "draw-count", "your-hand", "hand-count", "hand-title", "message", "turn-banner",
     "direction", "round-label", "deck-label", "draw-btn", "pass-btn", "uno-btn",
     "new-btn", "menu-btn", "home-btn", "color-modal", "color-cancel", "result-modal",
     "result-title", "result-text", "score-list", "result-primary", "result-secondary",
     "menu-modal", "menu-close", "menu-new", "menu-home", "home-message", "handoff",
     "handoff-name", "handoff-reveal", "lobby-code", "lobby-members", "lobby-host-tools",
     "lobby-wait", "start-online", "leave-room", "local-names", "bot-name", "online-name",
     "room-code", "create-room", "join-room", "start-bot", "start-local"
    ].forEach(function (id) { el[id] = $(id); });

    /* ----------------------------------------------------------- networking */

    function call(path, body) {
        var opts = {
            method: body === undefined ? "GET" : "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" }
        };
        if (body !== undefined) opts.body = JSON.stringify(body || {});
        return fetch(path, opts).then(function (res) {
            if (!res.ok) throw new Error("Server error " + res.status);
            return res.json();
        });
    }

    /** Game action - path differs between single-device and online play. */
    function send(action, body) {
        if (S.busy) return Promise.resolve();
        S.busy = true;
        var payload = body || {};
        var path = action;
        if (S.mode === "online") {
            path = "/online" + action;
            payload.code = S.online.code;
            payload.token = S.online.token;
        }
        return call(path, payload)
            .then(apply)
            .catch(function (err) { showMessage(err.message, true); })
            .then(function () { S.busy = false; render(); });
    }

    /* ------------------------------------------------------------- screens */

    function show(name) {
        el.boot.hidden = true;
        el.home.hidden = name !== "home";
        el.lobby.hidden = name !== "lobby";
        el.app.hidden = name !== "game";
        if (name !== "game") { clearTimeout(S.timer); }
        if (name !== "lobby" && name !== "game") stopPolling();
    }

    function goHome() {
        clearTimeout(S.timer);
        stopPolling();
        S.mode = null;
        S.state = null;
        S.lastSeq = 0;
        S.revealedFor = null;
        show("home");
        closeSetups();
    }

    function closeSetups() {
        ["setup-bot", "setup-local", "setup-online"].forEach(function (id) {
            $(id).hidden = true;
        });
        document.querySelectorAll(".mode-card").forEach(function (c) {
            c.classList.remove("active");
        });
        el["home-message"].textContent = "";
    }

    /* --------------------------------------------------------- state apply */

    function apply(data) {
        if (!data) return;

        if (data.success === false && data.phase === "error") {
            showHomeMessage(data.message);
            showMessage(data.message, true);
            return;
        }
        if (data.phase === "lobby") {
            S.online.isHost = !!data.is_host;
            renderLobby(data);
            show("lobby");
            return;
        }
        if (data.phase === "left") { goHome(); return; }

        var first = S.state === null;
        S.state = data;
        if (data.message) showMessage(data.message, data.success === false);
        if (first || el.app.hidden) show("game");

        // pass and play: naya khiladi aaya to pehle parda dikhao
        if (S.mode === "local" && !data.game_over) {
            var seat = data.current_player;
            if (!data.players[seat].is_ai && S.revealedFor !== seat) {
                showHandoff(data.players[seat].name);
            }
        }

        animateEvents(data.events || []);
        render();
        scheduleBot();
    }

    function scheduleBot() {
        clearTimeout(S.timer);
        var s = S.state;
        if (!s || s.game_over) return;
        if (!s.players[s.current_player].is_ai) return;
        if (S.mode === "online" && !S.online.isHost) return;   // host bots ko chalata hai
        S.timer = setTimeout(function () { send("/ai-step", {}); }, 950);
    }

    function startPolling() {
        stopPolling();
        S.poller = setInterval(function () {
            if (S.busy) return;
            call("/online/state?code=" + encodeURIComponent(S.online.code) +
                 "&token=" + encodeURIComponent(S.online.token))
                .then(apply)
                .catch(function () { /* agli baar phir koshish */ });
        }, 1300);
    }

    function stopPolling() {
        if (S.poller) { clearInterval(S.poller); S.poller = null; }
    }

    /* ------------------------------------------------------- card building */

    function svgIcon(kind) {
        var ns = "http://www.w3.org/2000/svg";
        var svg = document.createElementNS(ns, "svg");
        svg.setAttribute("viewBox", "0 0 32 32");
        if (kind === "SKIP") {
            var c = document.createElementNS(ns, "circle");
            c.setAttribute("cx", "16"); c.setAttribute("cy", "16"); c.setAttribute("r", "11");
            var bar = document.createElementNS(ns, "line");
            bar.setAttribute("x1", "8"); bar.setAttribute("y1", "24");
            bar.setAttribute("x2", "24"); bar.setAttribute("y2", "8");
            svg.appendChild(c); svg.appendChild(bar);
        } else {                                   // REVERSE - do teer
            var up = document.createElementNS(ns, "path");
            up.setAttribute("d", "M11 26 L11 10 M6 15 L11 9 L16 15");
            var down = document.createElementNS(ns, "path");
            down.setAttribute("d", "M21 6 L21 22 M16 17 L21 23 L26 17");
            svg.appendChild(up); svg.appendChild(down);
        }
        return svg;
    }

    function markFor(card, forCorner) {
        // wild ke corner par chhota chaar-rangi bindu
        if (card.type === "WILD") {
            if (forCorner) {
                var pip = document.createElement("span");
                pip.className = "pip";
                return pip;
            }
            return null;
        }
        if (card.type === "SKIP" || card.type === "REVERSE") return svgIcon(card.type);
        var text = card.type === "NUMBER" ? String(card.value)
                 : (card.type === "DRAW_TWO" ? "+2" : "+4");
        return document.createTextNode(text);
    }

    function cardEl(card, opts) {
        opts = opts || {};
        var node = document.createElement("div");
        node.className = "card " + card.color;

        if (card.color === "wild") {
            var wheel = document.createElement("span");
            wheel.className = "wheel";
            ["q1", "q2", "q3", "q4"].forEach(function (q) {
                var s = document.createElement("span");
                s.className = q;
                wheel.appendChild(s);
            });
            node.appendChild(wheel);
        }

        var face = document.createElement("span");
        face.className = "face";
        var mark = markFor(card, false);
        if (mark) {
            face.appendChild(mark);
            if (card.type === "DRAW_TWO" || card.type === "WILD_DRAW_FOUR") {
                face.classList.add("small");
            }
        }
        node.appendChild(face);

        ["tl", "br"].forEach(function (pos) {
            var c = document.createElement("span");
            c.className = "corner " + pos;
            var m = markFor(card, true);
            if (m) c.appendChild(m);
            node.appendChild(c);
        });

        node.setAttribute("aria-label", describe(card));
        if (opts.role) node.setAttribute("role", opts.role);
        return node;
    }

    function backEl() {
        var node = document.createElement("div");
        node.className = "card card-back";
        var oval = document.createElement("span");
        oval.className = "back-oval";
        var t = document.createElement("span");
        t.className = "back-text";
        t.textContent = "UNO";
        oval.appendChild(t);
        node.appendChild(oval);
        return node;
    }

    function describe(card) {
        var colour = card.color === "wild" ? "Wild" : capitalise(card.color);
        if (card.type === "NUMBER") return colour + " " + card.value;
        if (card.type === "WILD") return "Wild";
        if (card.type === "WILD_DRAW_FOUR") return "Wild draw four";
        return colour + " " + card.label;
    }

    function capitalise(w) { return w.charAt(0).toUpperCase() + w.slice(1); }

    /* ------------------------------------------------------------ seating */

    // ghadi ki seedh me: neeche -> baayen -> upar -> daayen
    var SEATS = {
        2: [null, "top"],
        3: [null, "left", "right"],
        4: [null, "left", "top", "right"]
    };

    function seatOf(playerIndex) {
        var s = S.state;
        var n = s.players.length;
        var rel = (playerIndex - s.viewer + n) % n;
        return (SEATS[n] || SEATS[4])[rel] || null;
    }

    function seatNode(playerIndex) {
        var seat = seatOf(playerIndex);
        return seat ? document.querySelector('.seat[data-seat="' + seat + '"]') : el["your-hand"];
    }

    function renderSeats() {
        var s = S.state;
        ["top", "left", "right"].forEach(function (name) {
            document.querySelector('.seat[data-seat="' + name + '"]').innerHTML = "";
        });

        s.players.forEach(function (p) {
            var seat = seatOf(p.index);
            if (!seat) return;                       // ye tum ho, neeche haath me
            var host = document.querySelector('.seat[data-seat="' + seat + '"]');

            var tag = document.createElement("div");
            tag.className = "player-tag" + (p.index === s.current_player && !s.game_over ? " active" : "");

            var name = document.createElement("div");
            name.className = "name";
            name.textContent = p.name;

            var fan = document.createElement("div");
            fan.className = "fan " + (seat === "top" ? "fan-h" : "fan-v");
            var shown = Math.min(p.card_count, 6);
            for (var i = 0; i < shown; i++) {
                var m = document.createElement("span");
                m.className = "mini";
                fan.appendChild(m);
            }

            var meta = document.createElement("div");
            meta.className = "meta";
            var cards = document.createElement("span");
            cards.className = "meta-cards";
            cards.textContent = p.card_count + (p.card_count === 1 ? " card" : " cards");
            var pts = document.createElement("span");
            pts.className = "meta-pts";
            pts.textContent = " · " + p.score + " pts";
            meta.appendChild(cards);
            meta.appendChild(pts);

            if (seat === "top") { tag.appendChild(name); tag.appendChild(fan); tag.appendChild(meta); }
            else { tag.appendChild(fan); tag.appendChild(name); tag.appendChild(meta); }

            if (p.card_count === 1) {
                var flag = document.createElement("span");
                flag.className = "uno-flag";
                flag.textContent = "UNO";
                tag.appendChild(flag);
            }
            host.appendChild(tag);
        });
    }

    /* ---------------------------------------------------------- animations */

    function flyCard(fromEl, toEl, card, faceDown, delay) {
        if (!fromEl || !toEl) return;
        var from = fromEl.getBoundingClientRect();
        var to = toEl.getBoundingClientRect();
        if (!from.width || !to.width) return;

        var flyer = faceDown ? backEl() : cardEl(card);
        flyer.classList.add("flyer");
        flyer.style.left = (from.left + from.width / 2) + "px";
        flyer.style.top = (from.top + from.height / 2) + "px";
        flyer.style.transform = "translate(-50%, -50%) scale(0.82) rotate(-8deg)";
        flyer.style.opacity = "0.2";
        document.body.appendChild(flyer);

        setTimeout(function () {
            flyer.style.opacity = "1";
            flyer.style.left = (to.left + to.width / 2) + "px";
            flyer.style.top = (to.top + to.height / 2) + "px";
            flyer.style.transform = "translate(-50%, -50%) scale(1) rotate(3deg)";
        }, 20 + (delay || 0));

        setTimeout(function () {
            flyer.remove();
            if (!faceDown) {
                var pile = document.querySelector(".discard-pile");
                pile.classList.add("landing");
                setTimeout(function () { pile.classList.remove("landing"); }, 240);
            }
        }, 500 + (delay || 0));
    }

    function animateEvents(events) {
        var fresh = events.filter(function (e) { return e.seq > S.lastSeq; });
        if (!fresh.length) { if (events.length) S.lastSeq = events[events.length - 1].seq; return; }
        S.lastSeq = fresh[fresh.length - 1].seq;

        // pehli render par purane events ke liye animation mat chalao
        if (!S.animReady) { S.animReady = true; return; }

        var delay = 0;
        fresh.forEach(function (e) {
            if (e.kind === "play") {
                flyCard(seatNode(e.player), $("top-card"), e.card, false, delay);
                delay += 120;
            } else if (e.kind === "draw") {
                var n = Math.min(e.count || 1, 4);
                for (var i = 0; i < n; i++) {
                    flyCard($("draw-pile"), seatNode(e.player), null, true, delay);
                    delay += 110;
                }
            }
        });
    }

    /* ----------------------------------------------------------- rendering */

    function render() {
        var s = S.state;
        if (!s) return;
        renderSeats();
        renderTable();
        renderHand();
        renderControls();
        renderResult();
    }

    function renderTable() {
        var s = S.state;
        el["top-card"].className = "card";
        el["top-card"].innerHTML = "";
        if (s.top_card) {
            var built = cardEl(s.top_card);
            el["top-card"].className = built.className;
            el["top-card"].innerHTML = built.innerHTML;
            el["top-card"].setAttribute("aria-label", "Top card " + describe(s.top_card));
        }

        el["color-chip"].className = "color-chip " + s.active_color;
        el["draw-count"].textContent = s.draw_pile_count;
        el["deck-label"].textContent = s.draw_pile_count + " left";
        el["round-label"].textContent = "Round " + s.round;
        el["direction"].className = "direction" + (s.direction === -1 ? " ccw" : "");

        var mine = s.current_player === s.viewer && !s.game_over;
        el["turn-banner"].textContent = s.game_over ? "Round over"
            : (mine ? "Your turn" : s.players[s.current_player].name + "'s turn");
        el["turn-banner"].className = "turn-banner" + (mine ? " you" : "");
    }

    function renderHand() {
        var s = S.state;
        var mine = s.current_player === s.viewer && !s.game_over;
        var playable = s.playable || [];
        var drawn = s.drawn_card_index;
        var hidden = S.mode === "local" && S.revealedFor !== s.viewer && !s.game_over;

        el["your-hand"].innerHTML = "";
        el["your-hand"].className = "hand" + (hidden ? " hidden-hand" : "");

        s.your_hand.forEach(function (card, index) {
            var node = cardEl(card, { role: "listitem" });
            var canPlay = mine && !hidden && playable.indexOf(index) !== -1 &&
                          (drawn === null || drawn === undefined || drawn === index);
            if (canPlay) {
                node.classList.add("playable");
                node.tabIndex = 0;
                node.addEventListener("click", function () { onCardTap(index, card); });
                node.addEventListener("keydown", function (e) {
                    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onCardTap(index, card); }
                });
            } else if (mine) {
                node.classList.add("dim");
            }
            if (index >= S.prevHand) node.classList.add("deal-in");
            el["your-hand"].appendChild(node);
        });

        S.prevHand = s.your_hand.length;
        el["hand-count"].textContent = s.your_hand.length + (s.your_hand.length === 1 ? " card" : " cards");
        el["hand-title"].textContent = (S.mode === "local" || S.mode === "online")
            ? s.players[s.viewer].name + "'s hand" : "Your hand";
    }

    function renderControls() {
        var s = S.state;
        var mine = s.current_player === s.viewer && !s.game_over;
        var hidden = S.mode === "local" && S.revealedFor !== s.viewer;
        var mustDecide = s.drawn_card_index !== null && s.drawn_card_index !== undefined;
        var live = mine && !hidden && !S.busy;

        el["draw-pile"].disabled = !live || mustDecide;
        el["draw-btn"].disabled = !live || mustDecide;
        el["pass-btn"].hidden = !mustDecide;
        el["pass-btn"].disabled = !live;

        var canUno = live && s.your_hand.length === 2;
        el["uno-btn"].disabled = !canUno;
        el["uno-btn"].classList.toggle("ready", canUno);
    }

    function renderResult() {
        var s = S.state;
        if (!s.game_over) { el["result-modal"].hidden = true; return; }

        var winner = s.players[s.winner];
        var iWon = s.winner === s.viewer;

        if (s.match_over) {
            el["result-title"].textContent = s.match_winner === s.viewer ? "You win the match!" : "Match over";
            el["result-text"].textContent = s.players[s.match_winner].name +
                " reached " + s.target_score + " points.";
            el["result-primary"].textContent = "Play again";
        } else {
            el["result-title"].textContent = iWon ? "You won the round!" : winner.name + " won the round";
            el["result-text"].textContent = "First to " + s.target_score + " points wins the match.";
            el["result-primary"].textContent = "Next round";
        }

        el["score-list"].innerHTML = "";
        s.players.slice().sort(function (a, b) { return b.score - a.score; }).forEach(function (p) {
            var li = document.createElement("li");
            if (p.index === s.winner) li.className = "win";
            var n = document.createElement("span");
            n.textContent = p.name + (p.index === s.viewer ? " (you)" : "");
            var sc = document.createElement("span");
            sc.textContent = p.score + " pts";
            li.appendChild(n); li.appendChild(sc);
            el["score-list"].appendChild(li);
        });
        el["result-modal"].hidden = false;
    }

    function showMessage(text, warn) {
        el.message.textContent = text || "";
        el.message.className = "message" + (warn ? " warn" : "");
    }

    function showHomeMessage(text) { el["home-message"].textContent = text || ""; }

    /* ------------------------------------------------------ pass and play */

    function showHandoff(name) {
        el["handoff-name"].textContent = name;
        el.handoff.hidden = false;
    }

    el["handoff-reveal"].addEventListener("click", function () {
        el.handoff.hidden = true;
        S.revealedFor = S.state ? S.state.current_player : null;
        S.prevHand = 0;
        render();
    });

    /* -------------------------------------------------------------- lobby */

    function renderLobby(data) {
        el["lobby-code"].textContent = data.code;
        el["lobby-members"].innerHTML = "";
        data.members.forEach(function (m) {
            var li = document.createElement("li");
            var n = document.createElement("span");
            n.textContent = m.name + (m.index === data.you.index ? " (you)" : "");
            var t = document.createElement("span");
            t.className = "tag";
            t.textContent = m.is_host ? "host" : "";
            li.appendChild(n); li.appendChild(t);
            el["lobby-members"].appendChild(li);
        });
        for (var i = 0; i < data.free_seats; i++) {
            var li2 = document.createElement("li");
            li2.className = "empty";
            li2.textContent = "waiting for a player…";
            el["lobby-members"].appendChild(li2);
        }
        el["lobby-host-tools"].hidden = !data.is_host;
        el["lobby-wait"].hidden = data.is_host;
        el["start-online"].disabled = !data.can_start && pickValue("lobby-bots") === 0;
    }

    /* ------------------------------------------------------------ actions */

    function onCardTap(index, card) {
        if (S.busy) return;
        if (card.color === "wild") {
            S.pendingWild = index;
            el["color-modal"].hidden = false;
            return;
        }
        playCard(index, null);
    }

    function playCard(index, colour) {
        var said = S.state.your_hand.length === 2 ? S.unoArmed : false;
        S.unoArmed = false;
        S.prevHand = S.state.your_hand.length - 1;
        if (S.mode === "local") S.revealedFor = null;   // chaal ke baad parda wapas
        send("/play", { card_index: index, chosen_color: colour, said_uno: said });
    }

    function pickValue(rowId) { return parseInt($(rowId).dataset.value, 10) || 0; }

    function wirePickRow(rowId, onChange) {
        var row = $(rowId);
        row.querySelectorAll(".pick").forEach(function (b) {
            if (b.dataset.value === row.dataset.value) b.classList.add("on");
            b.addEventListener("click", function () {
                row.dataset.value = b.dataset.value;
                row.querySelectorAll(".pick").forEach(function (x) { x.classList.remove("on"); });
                b.classList.add("on");
                if (onChange) onChange(parseInt(b.dataset.value, 10));
            });
        });
    }

    function localNameInputs() {
        var n = pickValue("local-humans");
        var existing = {};
        el["local-names"].querySelectorAll("input").forEach(function (i, idx) { existing[idx] = i.value; });
        el["local-names"].innerHTML = "";
        for (var i = 0; i < n; i++) {
            var input = document.createElement("input");
            input.type = "text";
            input.maxLength = 14;
            input.placeholder = "Player " + (i + 1);
            input.value = existing[i] || "";
            input.autocomplete = "off";
            el["local-names"].appendChild(input);
        }
    }

    function namesFrom(container) {
        var out = [];
        container.querySelectorAll("input").forEach(function (i) { out.push(i.value.trim()); });
        return out;
    }

    function beginGame(mode, body) {
        S.mode = mode;
        S.state = null;
        S.lastSeq = 0;
        S.animReady = false;
        S.prevHand = 0;
        S.revealedFor = mode === "local" ? null : 0;
        body.mode = mode;
        call("/new", body).then(function (data) {
            if (mode === "local") S.revealedFor = null;
            apply(data);
        }).catch(function (e) { showHomeMessage(e.message); });
    }

    /* ---------------------------------------------------------- home wiring */

    document.querySelectorAll(".mode-card").forEach(function (card) {
        card.addEventListener("click", function () {
            closeSetups();
            card.classList.add("active");
            $("setup-" + card.dataset.mode).hidden = false;
            $("setup-" + card.dataset.mode).scrollIntoView({ behavior: "smooth", block: "nearest" });
        });
    });

    document.querySelectorAll(".back-home").forEach(function (b) {
        b.addEventListener("click", closeSetups);
    });

    wirePickRow("bot-count");
    wirePickRow("local-humans", localNameInputs);
    wirePickRow("local-bots");
    wirePickRow("lobby-bots", function () {
        el["start-online"].disabled = false;
    });
    localNameInputs();

    el["start-bot"].addEventListener("click", function () {
        beginGame("bot", { bots: pickValue("bot-count"), names: [el["bot-name"].value.trim()] });
    });

    el["start-local"].addEventListener("click", function () {
        beginGame("local", {
            humans: pickValue("local-humans"),
            bots: pickValue("local-bots"),
            names: namesFrom(el["local-names"])
        });
    });

    el["create-room"].addEventListener("click", function () {
        S.mode = "online";
        call("/online/create", { name: el["online-name"].value.trim() }).then(function (d) {
            if (d.success === false) { showHomeMessage(d.message); return; }
            S.online.code = d.code; S.online.token = d.token; S.online.isHost = true;
            S.animReady = false; S.lastSeq = 0; S.prevHand = 0; S.revealedFor = 0;
            apply(d);
            startPolling();
        }).catch(function (e) { showHomeMessage(e.message); });
    });

    el["join-room"].addEventListener("click", function () {
        var code = el["room-code"].value.trim().toUpperCase();
        if (code.length < 4) { showHomeMessage("Enter the 4 character room code."); return; }
        S.mode = "online";
        call("/online/join", { code: code, name: el["online-name"].value.trim() }).then(function (d) {
            if (d.success === false) { showHomeMessage(d.message); return; }
            S.online.code = d.code; S.online.token = d.token; S.online.isHost = !!d.is_host;
            S.animReady = false; S.lastSeq = 0; S.prevHand = 0; S.revealedFor = 0;
            apply(d);
            startPolling();
        }).catch(function (e) { showHomeMessage(e.message); });
    });

    el["start-online"].addEventListener("click", function () {
        call("/online/start", {
            code: S.online.code, token: S.online.token, bots: pickValue("lobby-bots")
        }).then(apply).catch(function (e) { showHomeMessage(e.message); });
    });

    el["leave-room"].addEventListener("click", function () {
        call("/online/leave", { code: S.online.code, token: S.online.token })
            .then(goHome).catch(goHome);
    });

    /* --------------------------------------------------------- game wiring */

    el["draw-btn"].addEventListener("click", function () { send("/draw", {}); });
    el["draw-pile"].addEventListener("click", function () {
        if (!el["draw-pile"].disabled) send("/draw", {});
    });
    el["pass-btn"].addEventListener("click", function () {
        if (S.mode === "local") S.revealedFor = null;
        send("/pass", {});
    });

    el["uno-btn"].addEventListener("click", function () {
        S.unoArmed = true;
        el["uno-btn"].classList.remove("ready");
        showMessage("UNO armed - now play your card.");
    });

    el["home-btn"].addEventListener("click", goHome);
    el["menu-btn"].addEventListener("click", function () { el["menu-modal"].hidden = false; });
    el["menu-close"].addEventListener("click", function () { el["menu-modal"].hidden = true; });
    el["menu-home"].addEventListener("click", function () { el["menu-modal"].hidden = true; goHome(); });
    el["new-btn"].addEventListener("click", function () { el["menu-modal"].hidden = false; });

    el["menu-new"].addEventListener("click", function () {
        el["menu-modal"].hidden = true;
        S.prevHand = 0;
        S.revealedFor = S.mode === "local" ? null : 0;
        send("/reset", {});
    });

    document.querySelectorAll(".color-pick").forEach(function (b) {
        b.addEventListener("click", function () {
            el["color-modal"].hidden = true;
            if (S.pendingWild === null) return;
            var idx = S.pendingWild;
            S.pendingWild = null;
            playCard(idx, b.dataset.color);
        });
    });

    el["color-cancel"].addEventListener("click", function () {
        S.pendingWild = null;
        el["color-modal"].hidden = true;
    });

    el["result-primary"].addEventListener("click", function () {
        el["result-modal"].hidden = true;
        S.prevHand = 0;
        S.revealedFor = S.mode === "local" ? null : 0;
        send(S.state.match_over ? "/reset" : "/next-round", {});
    });

    el["result-secondary"].addEventListener("click", function () {
        el["result-modal"].hidden = true;
        goHome();
    });

    document.addEventListener("keydown", function (e) {
        if (e.key !== "Escape") return;
        if (!el["color-modal"].hidden) { S.pendingWild = null; el["color-modal"].hidden = true; }
        if (!el["menu-modal"].hidden) el["menu-modal"].hidden = true;
    });

    document.addEventListener("dblclick", function (e) { e.preventDefault(); }, { passive: false });

    /* ---------------------------------------------------------------- boot */

    if ("serviceWorker" in navigator) {
        window.addEventListener("load", function () {
            navigator.serviceWorker.register("/sw.js").catch(function () {});
        });
    }

    // server tak pahunch hai? phir home dikhao
    call("/state").then(function () { show("home"); })
        .catch(function (err) {
            el["boot-text"].textContent = "Could not reach the server (" + err.message +
                "). Start it with: python app.py";
        });
})();
