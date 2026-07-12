#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VALEV v8 — odds hub
===================
One normalized odds schema for every input path:

  paste (Select All -> Copy on the book's match page)   -> parse_match_odds_text
  provider APIs (your key, fetched on a schedule)        -> fetch_provider
  the OCR screenshot path stays in server.py (player props)

Normalized row:
  {"market": moneyline|map_winner|map_handicap|total_maps|correct_score|
             round_total|round_handicap|team_rounds|pistol|overtime,
   "scope":  match|map1|map2|map3|map4|map5,
   "sel":    A|B|over|under|yes|no|"2-0"...,      (A/B = page order of the match)
   "sel_name": the raw selection text,
   "line":   float or None,
   "odds":   decimal odds,
   "book":   source label}

Deterministic text parsing — every row echoes back to the UI so you verify
before betting. Nothing here guesses: unrecognized lines are simply skipped
and counted.
"""

import json
import os
import re
import threading
import time
import urllib.request
import urllib.parse

_STORE_LOCK = threading.Lock()


def _nrm(s):
    return "".join(c for c in (s or "").lower() if c.isalnum())


# ── odds / number classification ────────────────────────────────────────────
_ODDS_RE = re.compile(r"^(\d{1,2})[.,](\d{1,3})$")
_AMER_RE = re.compile(r"^[+-]\d{3,4}$")
_LINE_RE = re.compile(r"^([+-]?\d{1,2})[.,]5$")
_SCORE_RE = re.compile(r"^([0-3])\s*[-:]\s*([0-3])$")


def _to_odds(tok):
    m = _ODDS_RE.match(tok)
    if m:
        v = float(tok.replace(",", "."))
        return v if 1.01 <= v <= 60 else None
    if _AMER_RE.match(tok):
        n = float(tok)
        return (n / 100 + 1) if n > 0 else (100 / abs(n) + 1)
    return None


def _to_line(tok):
    m = _LINE_RE.match(tok)
    if not m:
        return None
    try:
        return float(tok.replace(",", "."))
    except ValueError:
        return None


# ── market / scope headers ──────────────────────────────────────────────────
_SCOPE_PATS = [
    ("map1", re.compile(r"\bmap\s*1\b|\b1st\s+map\b|\bfirst\s+map\b", re.I)),
    ("map2", re.compile(r"\bmap\s*2\b|\b2nd\s+map\b|\bsecond\s+map\b", re.I)),
    ("map3", re.compile(r"\bmap\s*3\b|\b3rd\s+map\b|\bthird\s+map\b", re.I)),
    ("map4", re.compile(r"\bmap\s*4\b|\b4th\s+map\b", re.I)),
    ("map5", re.compile(r"\bmap\s*5\b|\b5th\s+map\b", re.I)),
]
# order matters: most specific first. (pat, market, forced_scope_kind)
_MKT_PATS = [
    (re.compile(r"correct\s+(map\s+)?score|match\s+score|exact\s+score", re.I), "correct_score", "match"),
    (re.compile(r"total\s+maps|maps?\s+total|over/under\s+maps", re.I), "total_maps", "match"),
    (re.compile(r"maps?\s+handicap|handicap\s*\(?maps|series\s+handicap", re.I), "map_handicap", "match"),
    (re.compile(r"total\s+rounds|rounds?\s+total|round\s+over/under", re.I), "round_total", None),
    (re.compile(r"rounds?\s+handicap|handicap\s*\(?rounds", re.I), "round_handicap", None),
    (re.compile(r"team\s+total\s+rounds|team\s+rounds", re.I), "team_rounds", None),
    (re.compile(r"pistol|1st\s+round\s+winner|first\s+round\s+winner|round\s+1\s+winner", re.I), "pistol", None),
    (re.compile(r"overtime|\bOT\b\s*(yes|no|\?)", re.I), "overtime", None),
    (re.compile(r"(match|map|series)?\s*winner|moneyline|money\s+line|to\s+win\s+(the\s+)?(match|map|series)|1x2|\bwin\b\s*$", re.I), "moneyline", None),
    (re.compile(r"handicap", re.I), "map_handicap", None),  # bare "Handicap": scope decides maps vs rounds
]
# lines that mean "this is a PLAYER PROPS section" — the match parser goes quiet
_PLAYER_PAT = re.compile(r"kills|deaths|assists|headshots|player\s+props|first\s+blood", re.I)
_NOISE_WORDS = {"cash", "out", "bet", "slip", "boost", "boosted", "sgp", "same",
                "game", "parlay", "live", "suspended", "esports", "valorant",
                "more", "markets", "market", "all", "odds", "vs"}


def parse_match_odds_text(text, team_names, book="paste"):
    """Deterministic state machine over the pasted page text.
    team_names = [nameA, nameB] in the match's page order."""
    tA = _nrm(team_names[0]) if team_names and len(team_names) > 0 else ""
    tB = _nrm(team_names[1]) if team_names and len(team_names) > 1 else ""

    rows, skipped = [], 0
    market, scope = None, "match"
    player_mode = False
    pend = None          # {"sel","sel_name","line"} waiting for odds

    def team_of(word):
        w = _nrm(word)
        if not w or len(w) < 2:
            return None
        if tA and (w in tA or tA in w):
            return "A"
        if tB and (w in tB or tB in w):
            return "B"
        return None

    def flush():
        nonlocal pend
        pend = None

    def emit(sel, sel_name, line, odds):
        nonlocal pend
        mkt = market
        sc = scope
        if mkt == "moneyline" and sc.startswith("map"):
            mkt = "map_winner"
        if mkt == "map_handicap" and sc.startswith("map"):
            mkt = "round_handicap"       # "Map 2 — Handicap" is a rounds line
        if mkt == "map_handicap" and line is not None and abs(line) >= 3:
            mkt = "round_handicap"       # ±3.5 or bigger can't be a maps line
        if mkt is None:
            # a bare "TeamName 1.87" pair before any header is a match winner quote
            mkt = "map_winner" if sc.startswith("map") else "moneyline"
        if mkt in ("moneyline", "map_winner", "pistol") and sel in ("over", "under"):
            return  # over/under with no totals header — refuse to guess
        if mkt in ("total_maps", "round_total", "team_rounds") and sel in ("A", "B") and line is None:
            return
        rows.append({"market": mkt, "scope": sc, "sel": sel, "sel_name": sel_name,
                     "line": line, "odds": odds, "book": book})
        pend = None

    for raw_line in (text or "").splitlines():
        ln = raw_line.strip()
        if not ln:
            continue
        low = " " + ln.lower() + " "

        if _PLAYER_PAT.search(ln):
            player_mode = True
            market = None
            flush()
            continue

        new_market = None
        for pat, mkt, forced in _MKT_PATS:
            if pat.search(ln):
                new_market = (mkt, forced)
                break
        new_scope = None
        for sc, pat in _SCOPE_PATS:
            if pat.search(ln):
                new_scope = sc
                break
        if new_market:
            market = new_market[0]
            if new_market[1] == "match":
                scope = "match"
            elif new_scope:
                scope = new_scope
            player_mode = False
            flush()
        elif new_scope:
            scope = new_scope
            flush()
        if player_mode:
            continue

        # token walk: selections then numbers
        toks = ln.replace("(", " ").replace(")", " ").split()
        i = 0
        while i < len(toks):
            tok = toks[i].strip(",;·|")
            if not tok:
                i += 1
                continue
            sm = _SCORE_RE.match(tok) or (
                _SCORE_RE.match(tok + toks[i + 1]) if i + 1 < len(toks) and toks[i + 1] in (":", "-") else None)
            if market == "correct_score" and sm:
                pend = {"sel": "%s-%s" % (sm.group(1), sm.group(2)),
                        "sel_name": tok, "line": None}
                i += 1
                continue
            lw = tok.lower().strip(":")
            if lw in ("over", "o", "más", "mas"):
                pend = {"sel": "over", "sel_name": "Over", "line": None}
                i += 1
                continue
            if lw in ("under", "u", "menos"):
                pend = {"sel": "under", "sel_name": "Under", "line": None}
                i += 1
                continue
            if lw in ("yes", "no") and market == "overtime":
                pend = {"sel": lw, "sel_name": tok, "line": None}
                i += 1
                continue
            # multi-word team names: try 1-3 token windows. Windows may not
            # contain number-like tokens — otherwise "NRG 1.93" would swallow
            # the odds into the name fragment.
            matched_team = None
            for span in (3, 2, 1):
                if i + span <= len(toks):
                    window = [w.strip(",;·|") for w in toks[i:i + span]]
                    if any(_to_odds(w) is not None or _to_line(w) is not None for w in window):
                        continue
                    frag = " ".join(window)
                    side = team_of(frag)
                    if side:
                        matched_team = (side, frag, span)
                        break
            if matched_team:
                pend = {"sel": matched_team[0], "sel_name": matched_team[1], "line": None}
                i += matched_team[2]
                continue
            line_v = _to_line(tok)
            odds_v = _to_odds(tok)
            if pend is not None and line_v is not None and pend["line"] is None and (
                    tok.startswith(("+", "-")) or market in
                    ("total_maps", "round_total", "team_rounds", "map_handicap", "round_handicap")):
                pend["line"] = line_v
                i += 1
                continue
            if pend is not None and odds_v is not None:
                emit(pend["sel"], pend["sel_name"], pend["line"], odds_v)
                i += 1
                continue
            if odds_v is None and line_v is None and lw not in _NOISE_WORDS and len(lw) > 1:
                skipped += 1
            i += 1

    # sanity: drop handicap rows with no line, totals with no line
    clean = []
    for r in rows:
        if r["market"] in ("map_handicap", "round_handicap", "total_maps",
                           "round_total", "team_rounds") and r["line"] is None:
            continue
        clean.append(r)
    return {"rows": clean, "skipped_tokens": skipped,
            "vig": vig_report(clean)}


def vig_report(rows):
    """Pair 2-way markets and report overround; a pair implying <100% is a
    misread (flag it, exactly like the player-prop path does)."""
    pairs = {}
    for r in rows:
        if r["market"] == "correct_score":
            key = (r["market"], r["scope"], None)
        else:
            key = (r["market"], r["scope"], r["line"] if r["sel"] in ("over", "under") else
                   (abs(r["line"]) if r["line"] is not None else None))
        pairs.setdefault(key, []).append(r)
    out = []
    for key, rs in pairs.items():
        if len(rs) < 2:
            continue
        imp = sum(1.0 / r["odds"] for r in rs if r["odds"])
        out.append({"market": key[0], "scope": key[1], "line": key[2],
                    "n": len(rs), "sum_implied": round(imp, 4),
                    "flag": "misread?" if imp < 0.98 else ("high vig" if imp > 1.12 else "ok")})
    return out


def devig_two_way(odds_a, odds_b):
    if not odds_a or not odds_b:
        return None
    ia, ib = 1.0 / odds_a, 1.0 / odds_b
    return ia / (ia + ib)


def temper_toward_market(p_model, p_sharp, market_trust=0.5):
    """Regress the model's probability toward the sharp book's no-vig fair
    probability. Beating a sharp book by a lot is almost always model error, so
    we only keep a fraction (1 - market_trust) of the disagreement.

    market_trust = 0   -> trust the model fully (ignore the market)
    market_trust = 0.5 -> split the difference (default; the market is real info)
    market_trust = 1   -> never disagree with the sharp book (no bets vs it)

    On the logit scale so it behaves near 0 and 1. Returns p_model unchanged
    when there's no sharp price to anchor to."""
    if p_sharp is None:
        return p_model
    mt = min(1.0, max(0.0, market_trust))
    if mt <= 0:
        return p_model
    lm, ls = _logit(p_model), _logit(p_sharp)
    return _sigmoid(lm + mt * (ls - lm))


def _logit(p):
    import math
    p = min(1 - 1e-6, max(1e-6, p))
    return math.log(p / (1 - p))


def _sigmoid(x):
    import math
    return 1.0 / (1.0 + math.exp(-x))


# sharpness order: de-vig the SAME book's two sides, and when several books
# price a market, trust the sharpest one's fair. NEVER pair side A from one book
# with side B from another — different vig/timing fakes an arbitrage that de-vigs
# to nonsense (the 2.16-with-4.75 bug).
_BOOK_SHARPNESS = {"pinnacle": 3, "custom": 2, "provider": 2}
def _book_rank(book):
    return _BOOK_SHARPNESS.get((book or "").lower(), 1)

def fair_prob_map(rows):
    """{(market,scope,sel,line[,team]): fair_prob} — each market de-vigged from a
    SINGLE book's own two opposite sides, preferring the sharpest book available.

    Side-specific opposite pairing:
      moneyline / map_winner : (A, None) <-> (B, None)
      total_maps / round_total: (over, L) <-> (under, L)
      team_rounds            : (over, L, team) <-> (under, L, team)
      map/round handicap     : (A, L) <-> (B, -L)   (opposite bet is the mirror line)
    """
    # per-book best odds, side-preserving
    by_book = {}
    for r in rows:
        b = r.get("book") or "book"
        by_book.setdefault(b, {})
        k = (r.get("market"), r.get("scope") or "match", r.get("sel"), r.get("line"), r.get("team"))
        cur = by_book[b].get(k)
        if r.get("odds") and (cur is None or r["odds"] > cur):
            by_book[b][k] = r["odds"]

    fair, fair_rank = {}, {}
    def consider(out_key, pa, book):
        if pa is None:
            return
        rk = _book_rank(book)
        if out_key not in fair_rank or rk > fair_rank[out_key]:
            fair[out_key] = pa
            fair_rank[out_key] = rk

    for book, best in by_book.items():
        for (mkt, scope, sel, line, team) in list(best.keys()):
            if mkt in ("moneyline", "map_winner") and sel == "A":
                pa = devig_two_way(best.get((mkt, scope, "A", None, None)),
                                   best.get((mkt, scope, "B", None, None)))
                consider((mkt, scope, "A", None), pa, book)
                consider((mkt, scope, "B", None), None if pa is None else 1 - pa, book)
            elif mkt in ("total_maps", "round_total") and sel == "over":
                pa = devig_two_way(best.get((mkt, scope, "over", line, None)),
                                   best.get((mkt, scope, "under", line, None)))
                consider((mkt, scope, "over", line), pa, book)
                consider((mkt, scope, "under", line), None if pa is None else 1 - pa, book)
            elif mkt == "team_rounds" and sel == "over":
                pa = devig_two_way(best.get((mkt, scope, "over", line, team)),
                                   best.get((mkt, scope, "under", line, team)))
                consider((mkt, scope, "over", line, team), pa, book)
                consider((mkt, scope, "under", line, team), None if pa is None else 1 - pa, book)
            elif mkt in ("map_handicap", "round_handicap") and sel == "A" and line is not None:
                pa = devig_two_way(best.get((mkt, scope, "A", line, None)),
                                   best.get((mkt, scope, "B", -line, None)))
                consider((mkt, scope, "A", line), pa, book)
                consider((mkt, scope, "B", -line), None if pa is None else 1 - pa, book)
    return fair


def fair_lookup(fair, row):
    """Fetch the de-vigged fair prob for one odds row from fair_prob_map output,
    with the correct signed line and (for team totals) team key."""
    mkt, scope, sel, line = row.get("market"), row.get("scope") or "match", row.get("sel"), row.get("line")
    if mkt == "team_rounds":
        return fair.get((mkt, scope, sel, line, row.get("team")))
    return fair.get((mkt, scope, sel, line))


# ── file-backed odds store ──────────────────────────────────────────────────
class OddsStore(object):
    def __init__(self, path):
        self.path = path

    def _read(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _write(self, doc):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        os.replace(tmp, self.path)

    def get(self, match_id):
        with _STORE_LOCK:
            return self._read().get(str(match_id)) or {"rows": [], "updated": None, "sources": []}

    def put(self, match_id, rows, source):
        """Replace this SOURCE's rows for the match, keep other sources' rows.
        Rows are tagged with `_src=source` so a source that emits rows under many
        book names (e.g. 'vlr-embed' -> thunderpick, rainbet) is still cleanly
        replaced each refresh instead of piling up duplicates."""
        with _STORE_LOCK:
            doc = self._read()
            cur = doc.get(str(match_id)) or {"rows": [], "sources": []}
            kept = [r for r in cur.get("rows", []) if r.get("_src") != source]
            fresh = []
            for r in rows:
                r = dict(r)
                r["_src"] = source
                r["_at"] = int(time.time() * 1000)
                fresh.append(r)
            merged = kept + fresh
            srcs = sorted(set([r.get("_src") for r in merged if r.get("_src")]))
            books = sorted(set([r.get("book") for r in merged if r.get("book")]))
            doc[str(match_id)] = {"rows": merged, "updated": int(time.time() * 1000),
                                  "sources": srcs, "books": books}
            # keep the store small: drop matches older than 14 days
            cutoff = time.time() * 1000 - 14 * 86400e3
            doc = {k: v for k, v in doc.items()
                   if (v.get("updated") or 0) >= cutoff}
            self._write(doc)
            return doc[str(match_id)]

    def all_ids(self):
        with _STORE_LOCK:
            return list(self._read().keys())


# ── provider adapters (all optional; your keys, your accounts) ──────────────
def fetch_provider(cfg, match, http_get):
    """cfg = settings['providers']; match = {'id','team1','team2','ts'}.
    Tries the configured providers in order and returns normalized rows.

    custom_url: any endpoint YOU control that returns either
        [ {market, scope, sel, line, odds, book}, ... ]      (our schema), or
        {"markets": [ ...same... ]}
      Placeholders {team1} {team2} {id} {date} are substituted. This is the
      universal adapter: point it at your own scraper/aggregator subscription
      output and the whole app becomes hands-free."""
    rows, errors = [], []
    prov = cfg or {}
    if prov.get("custom_url"):
        try:
            url = (prov["custom_url"]
                   .replace("{team1}", urllib.parse.quote(match.get("team1") or ""))
                   .replace("{team2}", urllib.parse.quote(match.get("team2") or ""))
                   .replace("{id}", str(match.get("id") or ""))
                   .replace("{date}", time.strftime("%Y-%m-%d",
                            time.gmtime((match.get("ts") or time.time() * 1000) / 1000))))
            txt = http_get(url)
            j = json.loads(txt)
            cand = j.get("markets") if isinstance(j, dict) else j
            for r in cand or []:
                if not isinstance(r, dict) or not r.get("odds"):
                    continue
                rows.append({"market": r.get("market") or "moneyline",
                             "scope": r.get("scope") or "match",
                             "sel": r.get("sel") or "A",
                             "sel_name": r.get("sel_name") or r.get("sel") or "",
                             "line": r.get("line"),
                             "odds": float(r["odds"]),
                             "book": r.get("book") or "custom"})
        except Exception as e:
            errors.append("custom_url: %s" % e)
    return {"rows": rows, "errors": errors}


# ── EV join: model board x stored odds ──────────────────────────────────────
def market_model_p(model, row):
    """Model probability for one odds row, from price_match() output.
    Returns (p, conf, note) or None when the model can't price that market."""
    if not model:
        return None
    series = model.get("series") or {}
    per_map = model.get("per_map") or {}
    maps_order = model.get("maps_order") or []
    bo = model.get("best_of") or 3

    def map_for_scope(scope):
        if scope == "match":
            return None
        try:
            idx = int(scope[3:]) - 1
        except Exception:
            return None
        return maps_order[idx] if idx < len(maps_order) else None

    def conf_for(scope):
        if scope == "match":
            return model.get("conf")
        m = map_for_scope(scope)
        return per_map.get(m, {}).get("conf") if m else None

    mkt, sc, sel, line = row.get("market"), row.get("scope") or "match", row.get("sel"), row.get("line")
    locked = bool(model.get("locked_maps"))
    slot_maps = model.get("slot_maps") or []
    note = None
    if sc != "match":
        def map_p(pm):
            """Probability of this market on ONE specific map's pmfs, or None."""
            if mkt in ("moneyline", "map_winner"):
                return pm["p_win"] if sel == "A" else (1 - pm["p_win"]) if sel == "B" else None
            if mkt == "round_total" and line is not None:
                po = float(pm["round_totals"].get(str(line), _pmf_over_str(pm["rounds_pmf"], line)))
                return po if sel == "over" else (1 - po) if sel == "under" else None
            if mkt == "round_handicap" and line is not None:
                # A@-l and B@+l are exact complements (no x.5 push)
                if sel == "A":
                    return _pmf_over_str(pm["margin_pmf"], -line)
                if sel == "B":
                    return 1.0 - _pmf_over_str(pm["margin_pmf"], line)
                return None
            if mkt == "team_rounds" and line is not None:
                team = row.get("team")
                if team not in ("A", "B"):
                    return None
                key = "team_rounds" if team == "A" else "team_rounds_b"
                po = pm.get(key, {}).get(str(line))
                if po is None:
                    po = _pmf_over_str(pm["a_rounds_pmf" if team == "A" else "b_rounds_pmf"], line)
                po = float(po)
                return po if sel == "over" else (1 - po) if sel == "under" else None
            if mkt == "pistol":
                return pm["p_pistol"] if sel == "A" else (1 - pm["p_pistol"]) if sel == "B" else None
            if mkt == "overtime":
                return pm["p_ot"] if sel == "yes" else (1 - pm["p_ot"]) if sel == "no" else None
            return None

        idx = None
        try:
            idx = int(sc[3:]) - 1
        except Exception:
            idx = None
        # POST-veto (locked) or a certain slot: exact single-map price.
        # PRE-veto: the book's "Map N" is whatever lands in slot N, so we mix
        # each candidate map's price by its probability of taking that slot —
        # apples to apples with the book, no fake edge from guessing one map.
        dist = slot_maps[idx] if (idx is not None and idx < len(slot_maps)) else None
        if dist and (len(dist) > 1 or not locked):
            num, den, contributed = 0.0, 0.0, []
            for mp, w in dist.items():
                pm = per_map.get(mp)
                if not pm:
                    continue
                pv = map_p(pm)
                if pv is None:
                    return None
                num += w * pv
                den += w
                contributed.append(mp)
            if den <= 0:
                return None
            p = num / den
            if not locked:
                top = max(dist, key=dist.get)
                note = "map %s = veto-weighted (%.0f%% %s)" % (sc[3:], dist[top] * 100, top)
        else:
            m = map_for_scope(sc)
            if not m or m not in per_map:
                return None
            p = map_p(per_map[m])
            if p is None:
                return None
        return (p, conf_for(sc), note)

    if mkt == "moneyline":
        p = series.get("p_match") if sel == "A" else (1 - series.get("p_match", 0.5)) if sel == "B" else None
    elif mkt == "total_maps" and line is not None:
        pmf = {int(k): v for k, v in (series.get("maps_pmf") or {}).items()}
        po = sum(v for k, v in pmf.items() if k > line)
        p = po if sel == "over" else (1 - po) if sel == "under" else None
    elif mkt == "map_handicap" and line is not None:
        key = "%s:%+g" % (sel, line)
        p = (series.get("handicap") or {}).get(key)
    elif mkt == "correct_score" and sel:
        cs = series.get("cs") or {}
        p = cs.get(sel)
        if p is None and "-" in str(sel):
            a, b = str(sel).split("-")
            p = cs.get("%s-%s" % (b, a))  # they may quote it loser-first
            if p is not None:
                note = "score read as %s-%s (B first)" % (b, a)
    else:
        return None
    return None if p is None else (p, model.get("conf"), note)


def _pmf_over_str(pmf, line):
    return sum(v for k, v in (pmf or {}).items() if float(k) > line)
