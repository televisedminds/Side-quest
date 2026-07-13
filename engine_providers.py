#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VALEV v8.1 — automatic odds sources
===================================
Turns "paste the odds" into "the odds are already there" for as many books
as can actually be reached reliably:

  pinnacle       Pinnacle's public guest API (the one their own site uses,
                 read-only, no account). One request covers EVERY Valorant
                 match: match & map moneylines, map handicaps, total maps,
                 round handicaps, round totals, team round totals. Pinnacle
                 is the sharpest book in the market — if the model beats
                 Pinnacle's price, softer books (GG.BET, Thunderpick,
                 Dexsport…) are almost always beatable on the same side.

  vlr-embedded   vlr.gg match pages embed live pre-match moneylines from
                 sponsor books (Thunderpick, Rainbet, …). We already fetch
                 those pages for box scores, so these odds are free — no
                 extra requests, no Cloudflare fight.

  custom_url     any endpoint you control returning rows in our schema
                 (kept from v8.0 — see engine_odds.fetch_provider).

Why not scrape gg.bet / thunderpick.io / dexsport.io directly? Their sites
sit behind Cloudflare (they answer HTTP 403 "Just a moment…" to scripts) and
their ToS ban scraping. The two sources above give the same signal without
the fragility: Pinnacle prices every market, and Thunderpick's own moneyline
arrives via vlr.gg. Signals also print the MINIMUM odds that make the bet
+EV, so you can take the price at whichever book you personally use.

Every function degrades gracefully and reports its own status — the AUTO tab
shows exactly which sources are alive.
"""

import json
import re
import time
import urllib.parse

PINNACLE_HOST = "https://guest.api.arcadia.pinnacle.com/0.1"
# the public key Pinnacle's own website ships to every visitor
PINNACLE_KEY = "CmX2KcMrXuFmNg6YFbmTxE0y9CIrOi0R"
ESPORTS_SPORT_ID = 12


def _nrm(s):
    return "".join(c for c in (s or "").lower() if c.isalnum())


def american_to_decimal(price):
    try:
        p = float(price)
    except (TypeError, ValueError):
        return None
    if p == 0:
        return None
    return round(p / 100.0 + 1, 3) if p > 0 else round(100.0 / abs(p) + 1, 3)


# ── team-name matching (provider name <-> vlr name) ─────────────────────────
_STOP = ("esports", "esport", "team", "gaming", "club", "gc")

def _tokens(name):
    t = re.sub(r"[^a-z0-9 ]", " ", (name or "").lower()).split()
    return [x for x in t if x not in _STOP] or t

def team_match(a, b):
    """True when a and b plausibly name the same team ('BBL' vs 'BBL Esports',
    '100T' vs '100 Thieves', 'NS RedForce' vs 'Nongshim RedForce')."""
    na, nb = _nrm(a), _nrm(b)
    if not na or not nb:
        return False
    if na == nb or na in nb or nb in na:
        return True
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    hits = sum(1 for x in ta if any(x == y or (len(x) > 3 and (x in y or y in x))
                                    for y in tb))
    return hits >= max(1, min(len(ta), len(tb)))


def match_teams_to_vlr(prov_home, prov_away, vlr_t1, vlr_t2):
    """-> 'straight' | 'flipped' | None : how provider home/away maps onto the
    vlr page order (our sel A/B)."""
    if team_match(prov_home, vlr_t1) and team_match(prov_away, vlr_t2):
        return "straight"
    if team_match(prov_home, vlr_t2) and team_match(prov_away, vlr_t1):
        return "flipped"
    return None


# ── Pinnacle ────────────────────────────────────────────────────────────────
def fetch_pinnacle_board(http_get):
    """Two GETs -> every Valorant matchup with its full market list.
    Returns {"matchups":[{id,home,away,league,start_ms,bo,markets:[...]}],
             "error": str|None}."""
    try:
        mtxt = http_get(PINNACLE_HOST + "/sports/%d/matchups?withSpecials=false"
                        % ESPORTS_SPORT_ID,
                        headers={"X-API-Key": PINNACLE_KEY, "Accept": "application/json"})
        ktxt = http_get(PINNACLE_HOST + "/sports/%d/markets/straight?primaryOnly=false&withSpecials=false"
                        % ESPORTS_SPORT_ID,
                        headers={"X-API-Key": PINNACLE_KEY, "Accept": "application/json"})
        matchups = json.loads(mtxt)
        markets = json.loads(ktxt)
    except Exception as e:
        return {"matchups": [], "error": str(e)}

    by_id = {}
    for m in matchups:
        league = ((m.get("league") or {}).get("name")) or ""
        if "valorant" not in league.lower():
            continue
        parts = m.get("participants") or []
        home = next((p.get("name") for p in parts if p.get("alignment") == "home"), None)
        away = next((p.get("name") for p in parts if p.get("alignment") == "away"), None)
        if not home or not away:
            continue
        start = m.get("startTime")
        if not start:
            per0 = next((p for p in (m.get("periods") or []) if p.get("period") == 0), None)
            start = (per0 or {}).get("cutoffAt")
        start_ms = None
        if start:
            try:
                import calendar
                start_ms = calendar.timegm(time.strptime(start[:19], "%Y-%m-%dT%H:%M:%S")) * 1000
            except Exception:
                start_ms = None
        by_id[m["id"]] = {"id": m["id"], "home": home, "away": away,
                          "league": league, "start_ms": start_ms,
                          "bo": m.get("bestOfX"), "markets": []}
    for k in markets:
        mid = k.get("matchupId")
        if mid in by_id:
            by_id[mid]["markets"].append(k)
    return {"matchups": list(by_id.values()), "error": None}


def pinnacle_rows_for(matchup, orientation):
    """Normalize one Pinnacle matchup's straight markets into our odds rows.
    orientation: 'straight' (home = vlr team A) or 'flipped'."""
    def side_of(designation):
        if designation not in ("home", "away"):
            return None
        if orientation == "straight":
            return "A" if designation == "home" else "B"
        return "B" if designation == "home" else "A"

    rows = []
    for k in matchup.get("markets") or []:
        typ, per = k.get("type"), k.get("period")
        scope = "match" if per == 0 else ("map%d" % per if per in (1, 2, 3, 4, 5) else None)
        if scope is None:
            continue
        prices = k.get("prices") or []
        if typ == "moneyline":
            mkt = "moneyline" if scope == "match" else "map_winner"
            for p in prices:
                sel = side_of(p.get("designation"))
                dec = american_to_decimal(p.get("price"))
                if sel and dec:
                    rows.append({"market": mkt, "scope": scope, "sel": sel,
                                 "sel_name": matchup["home"] if p["designation"] == "home" else matchup["away"],
                                 "line": None, "odds": dec, "book": "pinnacle"})
        elif typ == "spread":
            mkt = "map_handicap" if scope == "match" else "round_handicap"
            for p in prices:
                sel = side_of(p.get("designation"))
                dec = american_to_decimal(p.get("price"))
                pts = p.get("points")
                if sel and dec and pts is not None:
                    rows.append({"market": mkt, "scope": scope, "sel": sel,
                                 "sel_name": matchup["home"] if p["designation"] == "home" else matchup["away"],
                                 "line": float(pts), "odds": dec, "book": "pinnacle"})
        elif typ == "total":
            mkt = "total_maps" if scope == "match" else "round_total"
            for p in prices:
                dec = american_to_decimal(p.get("price"))
                pts = p.get("points")
                if p.get("designation") in ("over", "under") and dec and pts is not None:
                    rows.append({"market": mkt, "scope": scope, "sel": p["designation"],
                                 "sel_name": p["designation"].title(),
                                 "line": float(pts), "odds": dec, "book": "pinnacle"})
        elif typ == "team_total" and scope != "match":
            team_sel = side_of(k.get("side"))
            if not team_sel:
                continue
            for p in prices:
                dec = american_to_decimal(p.get("price"))
                pts = p.get("points")
                if p.get("designation") in ("over", "under") and dec and pts is not None:
                    rows.append({"market": "team_rounds", "scope": scope,
                                 "sel": p["designation"],
                                 "sel_name": "%s rounds %s" % (
                                     matchup["home"] if k.get("side") == "home" else matchup["away"],
                                     p["designation"]),
                                 "team": team_sel,
                                 "line": float(pts), "odds": dec, "book": "pinnacle"})
    return rows


def pinnacle_find(board, vlr_t1, vlr_t2, vlr_ts=None, window_h=16):
    """Find the Pinnacle matchup for a vlr match; returns (matchup, orientation)."""
    best = None
    for mu in board.get("matchups") or []:
        ori = match_teams_to_vlr(mu["home"], mu["away"], vlr_t1, vlr_t2)
        if not ori:
            continue
        if vlr_ts and mu.get("start_ms"):
            if abs(mu["start_ms"] - vlr_ts) > window_h * 3600e3:
                continue
        # prefer the closest start time when several rematches exist
        gap = abs((mu.get("start_ms") or 0) - (vlr_ts or 0))
        if best is None or gap < best[2]:
            best = (mu, ori, gap)
    return (best[0], best[1]) if best else (None, None)


# ── vlr.gg embedded sponsor odds ────────────────────────────────────────────
def parse_embedded_odds(html, team_names):
    """Pre-match moneylines vlr.gg prints on upcoming match pages
    ('TeamA 1.69 vs 2.09 TeamB Pre-match', one block per sponsor book).
    Skips post-match recaps ('returned') and anything flagged live — those are
    not the pre-match line we model against."""
    rows = []
    t1 = team_names[0] if team_names else ""
    t2 = team_names[1] if len(team_names) > 1 else ""
    for m in re.finditer(r'match-bet-item(.*?)</a>', html or "", re.S):
        b = m.group(1)
        book_m = re.search(r'/img/pd/([a-z0-9\-]+)\.', b)
        book = book_m.group(1) if book_m else "book"
        txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b))
        low = txt.lower()
        if "returned" in low or "live" in low:
            continue                      # post-match recap or a live line
        mm = re.search(r"(\d{1,2}\.\d{2})\s+vs\s+(\d{1,2}\.\d{2})", txt)
        if not mm:
            continue
        o1, o2 = float(mm.group(1)), float(mm.group(2))
        if not (1.01 <= o1 <= 60 and 1.01 <= o2 <= 60):
            continue
        # vig sanity: a real 2-way moneyline implies ~102-115%. Reject misreads.
        implied = 1.0 / o1 + 1.0 / o2
        if not (0.98 <= implied <= 1.30):
            continue
        # page order is team1-first; only flip if the text before the first
        # price clearly names team 2 and NOT team 1
        frag = txt[:mm.start()][-40:]
        m1 = bool(t1 and team_match(frag, t1))
        m2 = bool(t2 and team_match(frag, t2))
        first_team = "B" if (m2 and not m1) else "A"
        second_team = "B" if first_team == "A" else "A"
        rows.append({"market": "moneyline", "scope": "match", "sel": first_team,
                     "sel_name": t1 if first_team == "A" else t2,
                     "line": None, "odds": o1, "book": book})
        rows.append({"market": "moneyline", "scope": "match", "sel": second_team,
                     "sel_name": t2 if first_team == "A" else t1,
                     "line": None, "odds": o2, "book": book})
    return rows


# ── OddsPapi aggregator (the auto path for PLAYER PROPS) ─────────────────────
# Free self-serve key at oddspapi.io. One key -> Valorant odds from 350+ books
# (Thunderpick, GG.BET, Pinnacle, …) INCLUDING player kill props. This is how
# you get soft-book prop lines without scraping a Cloudflare-walled site.
ODDSPAPI = "https://api.oddspapi.io/v4"
OP_SPORT_VALORANT = 61
# documented market ids; the rest are discovered and reported for mapping
OP_MARKETS = {"171": ("moneyline", "A"), "172": ("moneyline", "B")}

def fetch_oddspapi(api_key, match, http_get, day_span=2):
    """Find this match on OddsPapi by team names + date, pull its odds, and
    normalize what we can. Returns {rows, matched, seen_markets, error}. Never
    raises. seen_markets lets us map any book's prop market ids precisely once
    you run it live with a real key."""
    if not api_key:
        return {"rows": [], "matched": False, "seen_markets": [], "error": "no OddsPapi key"}
    import time as _t
    t1, t2 = match.get("team1"), match.get("team2")
    ts = match.get("ts") or _t.time() * 1000
    frm = _t.strftime("%Y-%m-%d", _t.gmtime(ts / 1000 - day_span * 86400))
    to = _t.strftime("%Y-%m-%d", _t.gmtime(ts / 1000 + day_span * 86400))
    try:
        fx = json.loads(http_get("%s/fixtures?apiKey=%s&sportId=%d&from=%s&to=%s&hasOdds=true"
                                 % (ODDSPAPI, urllib.parse.quote(api_key), OP_SPORT_VALORANT, frm, to)))
    except Exception as e:
        return {"rows": [], "matched": False, "seen_markets": [], "error": "fixtures: %s" % e}
    fixtures = fx if isinstance(fx, list) else (fx.get("fixtures") or fx.get("data") or [])
    fid, ori = None, "straight"
    for f in fixtures:
        p1, p2 = f.get("participant1Name"), f.get("participant2Name")
        o = match_teams_to_vlr(p1, p2, t1, t2)
        if o:
            fid, ori = f.get("fixtureId") or f.get("id"), o
            break
    if not fid:
        return {"rows": [], "matched": False, "seen_markets": [], "error": "no OddsPapi fixture matched"}
    try:
        od = json.loads(http_get("%s/odds?apiKey=%s&fixtureId=%s"
                                 % (ODDSPAPI, urllib.parse.quote(api_key), urllib.parse.quote(str(fid)))))
    except Exception as e:
        return {"rows": [], "matched": True, "seen_markets": [], "error": "odds: %s" % e}
    rows, seen = _oddspapi_normalize(od, ori)
    return {"rows": rows, "matched": True, "seen_markets": sorted(seen), "error": None}

def _op_price(node):
    """An OddsPapi outcome node may hold {price} or {players:{'0':{price}}}."""
    if not isinstance(node, dict):
        return None
    if node.get("price"):
        try:
            return float(node["price"])
        except (TypeError, ValueError):
            return None
    pl = node.get("players")
    if isinstance(pl, dict):
        for v in pl.values():
            if isinstance(v, dict) and v.get("price"):
                try:
                    return float(v["price"])
                except (TypeError, ValueError):
                    return None
    return None

def _oddspapi_normalize(od, ori):
    """bookmakerOdds -> our rows. Confidently maps the documented match-winner
    market (171/172); best-effort for player props (outcomes carrying a player
    name + a line) and over/under totals. Unknown market ids are collected in
    `seen` so they can be mapped precisely later, never guessed into a bet."""
    rows, seen = [], set()
    books = (od.get("bookmakerOdds") or od.get("bookmakers") or {})
    def side(desig):
        if desig not in ("A", "B"):
            return desig
        if ori == "straight":
            return desig
        return "B" if desig == "A" else "A"
    for book, bd in books.items():
        markets = (bd.get("markets") if isinstance(bd, dict) else {}) or {}
        for mid, m in markets.items():
            seen.add(str(mid))
            outcomes = (m.get("outcomes") if isinstance(m, dict) else {}) or {}
            # documented: 171 = match winner team1/team2
            if str(mid) in OP_MARKETS:
                mkt, _ = OP_MARKETS[str(mid)]
                for oid, node in outcomes.items():
                    price = _op_price(node)
                    if not price:
                        continue
                    sel = "A" if str(oid) in ("171",) else ("B" if str(oid) in ("172",) else None)
                    if sel is None:
                        continue
                    rows.append({"market": "moneyline", "scope": "match", "sel": side(sel),
                                 "sel_name": sel, "line": None, "odds": price, "book": book})
                continue
            # best-effort: player props — an outcome that names a player + line
            for oid, node in outcomes.items():
                if not isinstance(node, dict):
                    continue
                price = _op_price(node)
                if not price:
                    continue
                player = node.get("playerName") or node.get("player") or (m.get("player") if isinstance(m, dict) else None)
                line = node.get("handicap") or node.get("line") or (m.get("handicap") if isinstance(m, dict) else None)
                name = (m.get("name") or "") + " " + (node.get("name") or "")
                low = name.lower()
                if player and line is not None and ("kill" in low or "map" not in low):
                    sidev = "over" if "over" in low or str(oid).lower().endswith("o") else (
                        "under" if "under" in low or str(oid).lower().endswith("u") else None)
                    if sidev:
                        try:
                            rows.append({"market": "player_kills", "scope": "match",
                                         "player": str(player), "sel": sidev,
                                         "sel_name": str(player), "line": float(line),
                                         "odds": price, "book": book})
                        except (TypeError, ValueError):
                            pass
    return rows, seen


# ── generic "paste a URL, I fetch & parse it" ───────────────────────────────
def scan_url(url, http_get, team_names, paste_parser):
    """Fetch a URL server-side and try to read odds from it:
      - JSON in our schema (a list of rows, or {markets:[...]})  -> used directly
      - JSON in OddsPapi's /odds shape                            -> normalized
      - HTML with server-rendered odds text                      -> paste_parser
    Returns {rows, kind, note}. Cloudflare/JS-only pages are reported clearly
    instead of silently returning nothing."""
    try:
        txt = http_get(url)
    except Exception as e:
        msg = str(e)
        if "403" in msg or "503" in msg or "cloudflare" in msg.lower():
            return {"rows": [], "kind": "blocked",
                    "note": "that site blocked the server (Cloudflare / login wall) — no site "
                            "lets a server read its odds page directly. Use the paste box, or an "
                            "OddsPapi key for auto odds (it aggregates that book for you)."}
        return {"rows": [], "kind": "error", "note": "couldn't fetch that URL: %s" % msg}
    head = txt[:2000].lower()
    if "just a moment" in head or "cf-chl" in head or "enable javascript" in head:
        return {"rows": [], "kind": "blocked",
                "note": "that page is behind Cloudflare / needs a login or JavaScript — a "
                        "server can't read it. Use the paste box (copy the page text) instead, "
                        "or use an OddsPapi key for auto odds."}
    stripped = txt.strip()
    if stripped[:1] in ("{", "["):
        try:
            j = json.loads(stripped)
        except Exception:
            j = None
        if j is not None:
            cand = j.get("markets") if isinstance(j, dict) else j
            if isinstance(cand, list) and cand and isinstance(cand[0], dict) and cand[0].get("odds"):
                out = []
                for r in cand:
                    if r.get("odds"):
                        out.append({"market": r.get("market") or "moneyline",
                                    "scope": r.get("scope") or "match", "sel": r.get("sel") or "A",
                                    "sel_name": r.get("sel_name") or "", "player": r.get("player"),
                                    "line": r.get("line"), "odds": float(r["odds"]),
                                    "book": r.get("book") or "url"})
                return {"rows": out, "kind": "json-schema", "note": "read %d odds rows from JSON" % len(out)}
            if isinstance(j, dict) and j.get("bookmakerOdds"):
                rows, seen = _oddspapi_normalize(j, "straight")
                return {"rows": rows, "kind": "json-oddspapi",
                        "note": "read %d rows (OddsPapi shape); market ids: %s" % (len(rows), ",".join(sorted(seen))[:120])}
        return {"rows": [], "kind": "json-unknown",
                "note": "that JSON isn't in a shape I recognize. Point the URL at an OddsPapi "
                        "/odds endpoint, or an endpoint returning [{market,scope,sel,line,odds,book}]."}
    # HTML: strip tags and run the deterministic paste parser
    import re as _re
    text = _re.sub(r"<[^>]+>", " ", txt)
    parsed = paste_parser(text, team_names, book="url")
    n = len(parsed.get("rows") or [])
    return {"rows": parsed.get("rows") or [], "kind": "html",
            "note": ("read %d odds rows from the page text" % n) if n else
                    "no odds found in that page's text — it may load odds via JavaScript; use paste/OddsPapi instead"}


# ── shared: map a human market name + outcome to our schema ─────────────────
_MAP_NUM = re.compile(r"\bmap\s*([1-5])\b", re.I)

def _classify_market_name(market, outcome, team_a_name, team_b_name):
    """Given readable market + outcome names (odds-api.io / PandaScore style),
    return (market, scope, sel, line, player) in OUR schema, or None. Never
    guesses a bet from an unrecognized name — returns None so it's skipped."""
    mk = (market or "").lower()
    oc = (outcome or "").lower()
    mm = _MAP_NUM.search(mk) or _MAP_NUM.search(oc)
    scope = ("map%s" % mm.group(1)) if mm else "match"

    def side_by_team(text):
        if team_match(text, team_a_name):
            return "A"
        if team_match(text, team_b_name):
            return "B"
        return None

    def ou(text):
        if "over" in text or text.strip() in ("o", "más", "+"):
            return "over"
        if "under" in text or text.strip() in ("u", "-"):
            return "under"
        return None

    # player kills (props)
    if "kill" in mk or "kill" in oc:
        # player name usually sits in the market name ("Player Kills - keiko") or a
        # dedicated field the caller passes as team_a placeholder; try the market tail
        player = None
        m2 = re.search(r"[-:]\s*([A-Za-z0-9_.]{2,20})\s*$", market or "")
        if m2:
            player = m2.group(1)
        side = ou(oc) or ou(mk)
        return ("player_kills", scope, side, None, player) if side else None

    # totals (maps or rounds)
    if "total" in mk or "over/under" in mk or "o/u" in mk:
        side = ou(oc) or ou(mk)
        if not side:
            return None
        if "round" in mk:
            return ("round_total", scope if scope != "match" else "map1", side, None, None)
        return ("total_maps", "match", side, None, None)

    # handicap (maps or rounds)
    if "handicap" in mk or "spread" in mk:
        sel = side_by_team(outcome) or side_by_team(market)
        if not sel:
            return None
        return (("round_handicap" if "round" in mk else "map_handicap"),
                (scope if "round" in mk else "match"), sel, None, None)

    # winner / moneyline (match or map)
    if any(w in mk for w in ("winner", "moneyline", "money line", "to win", "1x2", "match result", "head to head", "h2h")) \
            or mk.strip() in ("match", "map", "result"):
        sel = side_by_team(outcome) or side_by_team(market)
        if not sel:
            return None
        return (("map_winner" if scope != "match" else "moneyline"), scope, sel, None, None)
    return None


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _looks_book(k):
    k = (k or "").lower()
    return any(b in k for b in ("pinnacle", "bet365", "thunderpick", "ggbet", "gg.bet",
                                "rivalry", "1xbet", "betway", "unibet", "draftkings", "fanduel",
                                "parimatch", "betano", "stake"))

def _walk_odds_entries(node, book=None, market=None, line=None, _depth=0, _out=None):
    """Flatten a variety of odds-JSON shapes into (bookmaker, market, outcome,
    odds, line) tuples, carrying bookmaker/market/line CONTEXT down the tree so a
    market name on a parent applies to its child outcomes. Handles:
      - flat lists of odds entries
      - bookmaker -> markets[] -> outcomes[]  (sibling market name)
      - {book: {market: {outcome: decimal_odds}}}  (keys as labels/outcomes)"""
    out = [] if _out is None else _out
    if _depth > 8 or node is None:
        return out
    if isinstance(node, list):
        for it in node:
            _walk_odds_entries(it, book, market, line, _depth + 1, out)
        return out
    if not isinstance(node, dict):
        return out
    b = node.get("bookmaker") or node.get("book") or node.get("bookmakerName") or book
    m = node.get("market") or node.get("marketName") or node.get("market_name") or node.get("marketType") or market
    ln = node.get("line", node.get("handicap", node.get("points", node.get("hcp", line))))
    outcome = node.get("outcome") or node.get("name") or node.get("selection") or node.get("label")
    odds = node.get("odds") or node.get("price") or node.get("decimal") or node.get("value") or node.get("odd")
    if _num(odds) and (outcome or m):
        out.append((b, m, outcome, _num(odds), _num(ln)))
    _CTX = ("bookmaker", "book", "bookmakerName", "market", "marketName", "market_name",
            "marketType", "outcome", "name", "selection", "label", "odds", "price",
            "decimal", "value", "odd", "line", "handicap", "points", "hcp")
    for k, v in node.items():
        if k in _CTX:
            continue
        if isinstance(v, (int, float)) and _num(v) is not None and 1.01 <= _num(v) <= 200:
            # {market: {outcomeName: decimalOdds}} — key is the outcome, value the odds
            out.append((b, m, k, _num(v), ln))
        elif isinstance(v, (list, dict)):
            if _looks_book(k):
                _walk_odds_entries(v, k, m, ln, _depth + 1, out)     # k is a bookmaker label
            elif m is None:
                _walk_odds_entries(v, b, k, ln, _depth + 1, out)     # k is a market label
            else:
                _walk_odds_entries(v, b, m, ln, _depth + 1, out)
    return out


def _normalize_named_odds(odds_json, ori, team_a, team_b, default_book):
    """odds-api.io / PandaScore style -> our rows, by human market names. Sides
    are resolved by NAME-matching each outcome to the vlr team names (team_a =
    vlr team A), so no positional orientation flip is needed."""
    rows, seen = [], set()
    for (book, market, outcome, odds, line) in _walk_odds_entries(odds_json):
        if not odds:
            continue
        seen.add((market or "?")[:40])
        cls = _classify_market_name(market, outcome, team_a, team_b)
        if not cls:
            continue
        mkt, scope, sel, _l, player = cls
        row = {"market": mkt, "scope": scope, "sel": sel,
               "sel_name": outcome or "", "line": line, "odds": odds,
               "book": (book or default_book)}
        if player:
            row["player"] = player
        if mkt in ("map_handicap", "round_handicap", "total_maps", "round_total",
                   "player_kills") and line is None:
            continue          # these markets are meaningless without a line
        rows.append(row)
    return rows, sorted(seen)[:25]


# ── odds-api.io (esports; readable market names; free tier) ─────────────────
ODDSAPIIO = "https://api.odds-api.io/v3"

def fetch_odds_api_io(api_key, match, http_get):
    """Find the Valorant event on odds-api.io by team names, pull its odds, and
    normalize by market name. Returns {rows, matched, seen_markets, error}."""
    if not api_key:
        return {"rows": [], "matched": False, "seen_markets": [], "error": "no odds-api.io key"}
    t1, t2 = match.get("team1"), match.get("team2")
    key = urllib.parse.quote(api_key)
    ev_id, ori = None, "straight"
    try:
        q = urllib.parse.quote((t1 or "").split()[0] if t1 else "")
        txt = http_get("%s/events/search?query=%s&apiKey=%s" % (ODDSAPIIO, q, key))
        events = json.loads(txt)
        events = events if isinstance(events, list) else (events.get("events") or events.get("data") or [])
    except Exception as e:
        return {"rows": [], "matched": False, "seen_markets": [], "error": "events: %s" % e}
    for ev in events:
        home = ev.get("home") or ev.get("homeTeam") or ev.get("team1")
        away = ev.get("away") or ev.get("awayTeam") or ev.get("team2")
        o = match_teams_to_vlr(home, away, t1, t2)
        if o:
            ev_id, ori = ev.get("id") or ev.get("eventId"), o
            break
    if not ev_id:
        return {"rows": [], "matched": False, "seen_markets": [], "error": "no odds-api.io event matched"}
    try:
        od = json.loads(http_get("%s/odds?eventId=%s&apiKey=%s" % (ODDSAPIIO, urllib.parse.quote(str(ev_id)), key)))
    except Exception as e:
        return {"rows": [], "matched": True, "seen_markets": [], "error": "odds: %s" % e}
    rows, seen = _normalize_named_odds(od, ori, t1, t2, "odds-api.io")
    return {"rows": rows, "matched": True, "seen_markets": seen, "error": None}


# ── PandaScore (esports; Bearer token; match-level odds) ────────────────────
PANDASCORE = "https://api.pandascore.co"

def fetch_pandascore(api_key, match, http_get):
    """PandaScore Valorant match odds. Bearer token (also accepted as ?token=).
    Match markets (winner) mainly — PandaScore is stats-first, so kill props are
    usually absent; we map what's there and report the rest."""
    if not api_key:
        return {"rows": [], "matched": False, "seen_markets": [], "error": "no PandaScore key"}
    t1, t2 = match.get("team1"), match.get("team2")
    tok = urllib.parse.quote(api_key)
    # find the upcoming/running match by team names
    mid, ori = None, "straight"
    try:
        for status in ("running", "upcoming"):
            txt = http_get("%s/valorant/matches/%s?token=%s&per_page=50" % (PANDASCORE, status, tok))
            arr = json.loads(txt)
            for mm in (arr if isinstance(arr, list) else []):
                opps = [ (o.get("opponent") or {}).get("name") for o in (mm.get("opponents") or []) ]
                if len(opps) >= 2:
                    o = match_teams_to_vlr(opps[0], opps[1], t1, t2)
                    if o:
                        mid, ori = mm.get("id"), o
                        break
            if mid:
                break
    except Exception as e:
        return {"rows": [], "matched": False, "seen_markets": [], "error": "matches: %s" % e}
    if not mid:
        return {"rows": [], "matched": False, "seen_markets": [], "error": "no PandaScore match matched"}
    try:
        od = json.loads(http_get("%s/valorant/matches/%s/odds?token=%s" % (PANDASCORE, urllib.parse.quote(str(mid)), tok)))
    except Exception as e:
        return {"rows": [], "matched": True, "seen_markets": [], "error": "odds: %s" % e}
    rows, seen = _normalize_named_odds(od, ori, t1, t2, "pandascore")
    return {"rows": rows, "matched": True, "seen_markets": seen, "error": None}
