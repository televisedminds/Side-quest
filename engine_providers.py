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
