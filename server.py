#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VALEV v8 — local data engine
============================
Runs a small web server on your machine that fetches REAL pages from vlr.gg
(server-side, so no browser CORS limits), parses them, caches them on disk,
and serves a clean JSON API + the VALEV frontend at http://localhost:8017

No AI anywhere in the data path. No dependencies — Python 3.8+ standard library only.

    python server.py          (or double-click start-windows.bat)

Endpoints (all JSON):
  /api/health                      engine + network status
  /api/schedule?pages=2            upcoming + live matches (vlr.gg /matches)
  /api/results?pages=1             recent results
  /api/match?id=553123             one match: teams, UTC time, event, rosters, per-map stats
                                   + per-round detail + veto, when vlr has them
  /api/team?id=2593                team roster
  /api/team/rounds?id=2593         team round-level profile (attack/defense/pistol/OT/veto)
  /api/player/search?q=aspas       find a player -> id
  /api/player/log?id=29873&n=24    REAL per-map log: date/event/opp/map/agent/K/D/FK/ADR/rounds/win
  /api/match/model?id=553123       priced match markets: winner / maps / handicaps / totals / rounds
  /api/odds?match=...              stored odds for a match (paste/provider fed)
  /api/odds/paste  (POST)          parse a pasted odds page into the store
  /api/autopilot                   background scanner state; POST .../config .../scan
  /api/cache/clear                 wipe disk cache
  /api/debug/fetch?url=...         raw fetch diagnostics (vlr.gg URLs only)

v8 parses BOTH vlr layouts: the 2026 div grid (ovw-table / data-col) and the
legacy <table mod-overview> markup, so old cached pages keep working.
"""

import base64
import concurrent.futures as cf
import hmac
import gzip
import hashlib
import io
import json
import os
import re
import secrets
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zlib
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import engine_markets as MK
import engine_odds as OD
import engine_notify as NT
import engine_providers as PV
import engine_autopilot as AP

socket.setdefaulttimeout(20)  # belt-and-braces: no socket op may hang forever

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
PORT          = int(os.environ.get("VALEV_PORT", "8017"))
BASE          = "https://www.vlr.gg"
FALLBACK_API  = "https://vlrggapi.vercel.app"   # community JSON mirror of vlr.gg (schedule fallback only)
ROOT          = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR     = os.path.join(ROOT, "cache")
PUBLIC_DIR    = os.path.join(ROOT, "public")
THROTTLE_S    = float(os.environ.get("VALEV_THROTTLE", "0.30"))  # min seconds between hits to vlr.gg
MAX_WORKERS   = 4
PASSWORD = os.environ.get("VALEV_PASS", "")
SESSION_DAYS = 30
_SESS_FILE = os.path.join(CACHE_DIR, "sessions.json")

def _sess_load():
    try:
        with open(_SESS_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        now = time.time()
        return {k: v for k, v in d.items() if isinstance(v, (int, float)) and v > now}
    except Exception:
        return {}

def _sess_save():
    try:
        os.makedirs(os.path.dirname(_SESS_FILE) or ".", exist_ok=True)
        with open(_SESS_FILE, "w", encoding="utf-8") as f:
            json.dump(SESSIONS, f)
    except Exception:
        pass

SESSIONS = _sess_load()   # token -> expiry unix ts; file-backed so service
                          # restarts / droplet reboots don't log every phone out
COOKIE_NAME = "valev_session"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

# cache TTLs (seconds)
TTL = {
    "schedule": 120,          # /matches pages
    "results": 300,
    "match_done": 30 * 86400, # finished match pages never change
    "match_open": 60,         # live/upcoming match pages
    "team": 6 * 3600,
    "history": 15 * 60,       # player match-history list (so new games show up)
    "search": 24 * 3600,
    "fallback": 120,
    "pinnacle": 90,           # odds move; keep the board fresh but don't hammer
}

MAP_NAMES = ["Ascent", "Haven", "Split", "Breeze", "Corrode", "Summit", "Lotus", "Pearl",
             "Abyss", "Sunset", "Bind", "Icebox", "Fracture", "District", "Kasbah",
             "Drift", "Glitch", "Piazza"]

os.makedirs(CACHE_DIR, exist_ok=True)

# shared odds store — both the autopilot and the interactive match view read/write it
ODDS_STORE = OD.OddsStore(os.path.join(CACHE_DIR, "odds_store.json"))
_PIN_BOARD = {"at": 0, "data": None}
_PIN_LOCK = threading.Lock()

def pinnacle_board_cached():
    """Pinnacle's public Valorant board, refreshed at most every TTL['pinnacle']
    seconds. One board covers every live match, so this is cheap and shared."""
    with _PIN_LOCK:
        if _PIN_BOARD["data"] is not None and time.time() - _PIN_BOARD["at"] < TTL["pinnacle"]:
            return _PIN_BOARD["data"]
        board = PV.fetch_pinnacle_board(http_get)
        _PIN_BOARD["data"] = board
        _PIN_BOARD["at"] = time.time()
        return board

def ingest_auto_odds(match_id, md, use_pinnacle=True, use_vlr=True):
    """Pull auto odds (Pinnacle board + vlr embedded moneylines) into the shared
    store for one match. Returns a short status dict for the UI."""
    teams = md.get("teams") or []
    status = {"pinnacle": None, "vlr_embed": None}
    if len(teams) < 2:
        return status
    if use_pinnacle:
        try:
            board = pinnacle_board_cached()
            if board.get("error"):
                status["pinnacle"] = "error: " + board["error"]
            else:
                mu, ori = PV.pinnacle_find(board, teams[0]["name"], teams[1]["name"], md.get("ts"))
                if mu:
                    rows = PV.pinnacle_rows_for(mu, ori)
                    if rows:
                        ODDS_STORE.put(match_id, rows, "pinnacle")
                        status["pinnacle"] = "%d markets" % len(rows)
                    else:
                        status["pinnacle"] = "matched, no priced markets yet"
                else:
                    status["pinnacle"] = "no Pinnacle line for this match"
        except Exception as e:
            status["pinnacle"] = "error: %s" % e
    if use_vlr and md.get("book_odds"):
        try:
            ODDS_STORE.put(match_id, md["book_odds"], "vlr-embed")
            status["vlr_embed"] = "%d moneyline(s)" % len(md["book_odds"])
        except Exception as e:
            status["vlr_embed"] = "error: %s" % e
    return status

# Optional OCR (screenshot odds reading). Degrades gracefully if not installed.
# Works with EITHER the pytesseract package OR just the tesseract binary on PATH
# (the VPS path: `apt install tesseract-ocr python3-pil`, no pip needed).
import shutil as _shutil
import subprocess as _subprocess
try:
    from PIL import Image
    _PIL_OK = True
except Exception:
    _PIL_OK = False
_PYTESS_OK, _OCR_VER, _OCR_MODE = False, None, None
try:
    import pytesseract
    _OCR_VER = str(pytesseract.get_tesseract_version())
    _PYTESS_OK, _OCR_MODE = True, "pytesseract"
except Exception:
    pass
if _PIL_OK and not _PYTESS_OK and _shutil.which("tesseract"):
    try:
        _v = _subprocess.run(["tesseract", "--version"], capture_output=True,
                             text=True, timeout=10).stdout.splitlines()[0]
        _OCR_VER = _v.split()[-1] if _v.split() else "found"
        _OCR_MODE = "binary"
    except Exception:
        pass
_OCR_OK = bool(_PIL_OK and _OCR_MODE)


STATE = {
    "started": time.time(),
    "requests_made": 0,
    "bytes_fetched": 0,
    "last_vlr_status": None,
    "last_vlr_error": None,
    "cloudflare_blocked": False,
    "ssl_insecure_fallback": False,
}

# ----------------------------------------------------------------------------
# Polite HTTP layer: UA + gzip + global throttle + retries + SSL fallback
# ----------------------------------------------------------------------------
_throttle_lock = threading.Lock()
_last_hit = [0.0]

def _throttled_wait():
    with _throttle_lock:
        now = time.time()
        wait = THROTTLE_S - (now - _last_hit[0])
        if wait > 0:
            time.sleep(wait)
        _last_hit[0] = time.time()

_ssl_ctx = ssl.create_default_context()

def http_get(url, timeout=15, retries=2, headers=None):
    """GET url, return decoded text. Raises RuntimeError with a human message.
    `headers` merge over the defaults (odds providers need API-key headers)."""
    global _ssl_ctx
    last_err = None
    for attempt in range(retries + 1):
        _throttled_wait()
        hdrs = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
            "Referer": BASE + "/",
        }
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = gzip.decompress(raw)
                elif enc == "deflate":
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                STATE["requests_made"] += 1
                STATE["bytes_fetched"] += len(raw)
                STATE["last_vlr_status"] = resp.status
                text = raw.decode("utf-8", "replace")
                if "vlr.gg" in url and ("Just a moment" in text[:3000] or "cf-chl" in text[:3000]):
                    STATE["cloudflare_blocked"] = True
                    raise RuntimeError("vlr.gg served a Cloudflare challenge to this IP — "
                                       "wait a minute, or change network/VPN, then retry.")
                STATE["cloudflare_blocked"] = False
                return text
        except ssl.SSLCertVerificationError as e:
            # common on fresh Windows Pythons with no cert store — degrade once, loudly
            if not STATE["ssl_insecure_fallback"]:
                STATE["ssl_insecure_fallback"] = True
                _ssl_ctx = ssl._create_unverified_context()
                last_err = e
                continue
            last_err = e
        except urllib.error.HTTPError as e:
            STATE["last_vlr_status"] = e.code
            if e.code in (403, 503) and "vlr.gg" in url:
                STATE["cloudflare_blocked"] = True
                last_err = RuntimeError("vlr.gg answered HTTP %d (likely Cloudflare rate-block). "
                                        "Wait ~60s or change network, then retry." % e.code)
            else:
                last_err = RuntimeError("HTTP %d from %s" % (e.code, url))
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as e:
            last_err = RuntimeError("network error reaching %s: %s" %
                                    (urllib.parse.urlparse(url).netloc, getattr(e, "reason", e)))
        if attempt < retries:
            time.sleep(0.8 * (attempt + 1))
    STATE["last_vlr_error"] = str(last_err)
    raise last_err if isinstance(last_err, Exception) else RuntimeError(str(last_err))

# ----------------------------------------------------------------------------
# Disk cache (JSON envelopes)
# ----------------------------------------------------------------------------
def _ckey(key):
    return os.path.join(CACHE_DIR, hashlib.sha1(key.encode()).hexdigest() + ".json")

def cache_get(key, ttl):
    p = _ckey(key)
    try:
        with open(p, "r", encoding="utf-8") as f:
            env = json.load(f)
        if time.time() - env["at"] <= ttl:
            return env["data"]
    except Exception:
        pass
    return None

def cache_put(key, data):
    try:
        with open(_ckey(key), "w", encoding="utf-8") as f:
            json.dump({"at": time.time(), "data": data}, f)
    except Exception:
        pass

def cache_clear():
    n = 0
    for fn in os.listdir(CACHE_DIR):
        try:
            os.remove(os.path.join(CACHE_DIR, fn))
            n += 1
        except Exception:
            pass
    return n

def cached_fetch(url, kind):
    hit = cache_get(url, TTL[kind])
    if hit is not None:
        return hit, True
    text = http_get(url)
    cache_put(url, text)
    return text, False

# ----------------------------------------------------------------------------
# Small HTML helpers (regex on vlr.gg's stable class names)
# ----------------------------------------------------------------------------
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")

def strip_tags(s):
    return WS_RE.sub(" ", TAG_RE.sub(" ", s or "")).strip()

def first_int(s):
    m = re.search(r"-?\d+", s or "")
    return int(m.group(0)) if m else None

def blocks_with_class(html, tag, klass):
    """Yield (open_tag, inner) for every <tag ...class contains klass...>...</tag>.
    Assumes these particular elements don't nest (true for vlr's a/tr items)."""
    pat = re.compile(r"<%s\b[^>]*>" % tag)
    close = "</%s>" % tag
    for m in pat.finditer(html):
        if klass not in m.group(0):
            continue
        end = html.find(close, m.end())
        if end == -1:
            continue
        yield m.group(0), html[m.end():end]

def rel_to_ts(s, now=None):
    """'1d 2h' / '2h 30m' / '45m' / '1w 2d'  ->  unix ms in the future. None if unparsable."""
    if not s:
        return None
    if "ago" in s.lower():
        return None            # finished matches say "3h 12m ago" — that's the past
    now = now or time.time()
    w = re.search(r"(\d+)\s*w", s); d = re.search(r"(\d+)\s*d", s)
    h = re.search(r"(\d+)\s*h", s); m = re.search(r"(\d+)\s*m", s)
    if not (w or d or h or m):
        return None
    sec = 0
    if w: sec += int(w.group(1)) * 604800
    if d: sec += int(d.group(1)) * 86400
    if h: sec += int(h.group(1)) * 3600
    if m: sec += int(m.group(1)) * 60
    return int((now + sec) * 1000)

def _us_eastern_utc_offset(dt):
    """Hours behind UTC for US Eastern at naive local dt (manual DST rule:
    2nd Sunday of March 02:00 -> 1st Sunday of November 02:00). No tzdata needed."""
    import datetime as _dt
    y = dt.year
    mar = _dt.datetime(y, 3, 1)
    dst_start = mar + _dt.timedelta(days=((6 - mar.weekday()) % 7) + 7, hours=2)
    nov = _dt.datetime(y, 11, 1)
    dst_end = nov + _dt.timedelta(days=(6 - nov.weekday()) % 7, hours=2)
    return -4 if dst_start <= dt < dst_end else -5

def utc_str_to_ms(s):
    """vlr's data-utc-ts ('2026-07-09 04:00:00') is, despite the name, in US
    EASTERN time (the site renders for its default timezone). Verified against
    live matches: a 15:00 Bangkok start carries 04:00 in the attribute
    (= 04:00 EDT = 08:00 UTC). Convert Eastern -> unix ms."""
    try:
        import datetime as _dt
        import calendar as _cal
        dt = _dt.datetime.strptime(s.strip(), "%Y-%m-%d %H:%M:%S")
        off = _us_eastern_utc_offset(dt)
        return int((_cal.timegm(dt.timetuple()) - off * 3600) * 1000)
    except Exception:
        return None

def _nrm(s):
    """lowercase, alphanumeric only — forgiving team/map name comparisons."""
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())

def parse_veto_note(note, team_names):
    """'NRG ban Split; BBL pick Haven; ...; Lotus remains' -> structured steps.
    team_index resolves against the match's two team names (either direction
    substring match, so 'BBL' == 'BBL Esports')."""
    steps = []
    for part in re.split(r"[;\n]", note or ""):
        part = part.strip().rstrip(".")
        if not part:
            continue
        m = re.match(r"(.*?)\s+(ban|pick)s?\s+([A-Za-z ]+)$", part, re.I)
        if m:
            who = m.group(1).strip()
            idx = None
            for i, tn in enumerate(team_names or []):
                a, b = _nrm(who), _nrm(tn)
                if a and b and (a in b or b in a):
                    idx = i
                    break
            steps.append({"team": who, "team_index": idx,
                          "action": m.group(2).lower(), "map": m.group(3).strip().title()})
            continue
        m2 = re.match(r"([A-Za-z ]+?)\s+remains?$", part, re.I)
        if m2:
            steps.append({"team": None, "team_index": None, "action": "remains",
                          "map": m2.group(1).strip().title()})
    return steps or None

def agent_from_cell(cell_html):
    m = re.search(r"agents/([a-z0-9\-]+)\.(?:png|webp|jpg)", cell_html or "", re.I)
    name = None
    if m:
        name = m.group(1)
    else:
        m2 = re.search(r'(?:title|alt)="([^"]+)"', cell_html or "")
        if m2:
            name = m2.group(1)
    if not name:
        return None
    name = name.strip().lower()
    special = {"kayo": "KAY/O", "kay/o": "KAY/O"}
    return special.get(name, name.capitalize())

# ----------------------------------------------------------------------------
# Parsers
# ----------------------------------------------------------------------------
def parse_matches_list(html, page_kind="upcoming"):
    """Parse /matches or /matches/results into rows. ts comes from the ETA
    (relative to now), which is timezone-cookie-proof."""
    out = []
    # walk date headers + match items in document order
    events = []
    for m in re.finditer(r'<div class="wf-label mod-large">(.*?)</div>', html, re.S):
        events.append(("date", m.start(), strip_tags(re.sub(r"<span.*?</span>", "", m.group(1), flags=re.S))))
    for open_tag, inner in _match_items(html):
        idm = re.search(r'href="/(\d+)/([^"]*)"', open_tag)
        if not idm:
            continue
        events.append(("match", html.find(open_tag), (idm.group(1), idm.group(2), inner)))
    events.sort(key=lambda t: t[1])

    cur_date = None
    now = time.time()
    for kind, _pos, payload in events:
        if kind == "date":
            cur_date = payload
            continue
        mid, slug, inner = payload
        names = [strip_tags(x) for x in
                 re.findall(r'match-item-vs-team-name[^>]*>(.*?)</div>', inner, re.S)]
        scores = [strip_tags(x) for x in
                  re.findall(r'match-item-vs-team-score[^>]*>(.*?)</div>', inner, re.S)]
        status_m = re.search(r'ml-status[^>]*>\s*([^<]*)<', inner)
        eta_m = re.search(r'ml-eta[^>]*>\s*([^<]*)<', inner)
        time_m = re.search(r'match-item-time[^>]*>\s*([^<]*)<', inner)
        series_m = re.search(r'<div[^>]*match-item-event-series[^>]*>(.*?)</div>', inner, re.S)
        ev_block = re.search(r'match-item-event(?!-)[^>]*>(.*)$', inner, re.S)
        event_name = ""
        if ev_block:
            eb = ev_block.group(1)
            if series_m:
                eb = eb.replace(series_m.group(0), " ")
            event_name = strip_tags(eb)
        status_raw = (status_m.group(1).strip() if status_m else "").lower()
        eta = eta_m.group(1).strip() if eta_m else ""
        has_scores = (len(scores) >= 2 and first_int(scores[0]) is not None
                      and first_int(scores[1]) is not None)
        if status_raw == "live":
            status, ts = "live", int(now * 1000)
        elif (status_raw.startswith("complete") or status_raw in ("final", "finished", "ended")
              or page_kind == "results" or "ago" in eta.lower() or has_scores):
            # markup-drift-proof: a row with two real scores that isn't LIVE is over.
            status, ts = "completed", None
        else:
            status, ts = "upcoming", rel_to_ts(eta, now)
            if ts:
                ts = int(round(ts / 300000.0)) * 300000   # matches start on :00/:05 — "3h 18m" truncates seconds
        out.append({
            "id": mid,
            "url": BASE + "/" + mid + "/" + slug,
            "team1": names[0] if len(names) > 0 else "TBD",
            "team2": names[1] if len(names) > 1 else "TBD",
            "score1": first_int(scores[0]) if len(scores) > 0 else None,
            "score2": first_int(scores[1]) if len(scores) > 1 else None,
            "event": event_name or "Valorant",
            "round": strip_tags(series_m.group(1)) if series_m else "",
            "status": status,
            "eta": eta,
            "time_text": (time_m.group(1).strip() if time_m else ""),
            "date_label": cur_date,
            "ts": ts,
        })
    return out

def _match_items(html):
    """Anchor blocks whose opening tag contains match-item (list pages)."""
    for m in re.finditer(r"<a\b[^>]*>", html):
        tag = m.group(0)
        if 'class="' in tag and "match-item" in tag:
            end = html.find("</a>", m.end())
            if end != -1:
                yield tag, html[m.end():end]

def parse_match_page(html, match_id):
    """Full parse of one /<id>/<slug> page."""
    d = {"id": str(match_id), "url": BASE + "/" + str(match_id)}
    ts_m = re.search(r'data-utc-ts="([\d\-: ]+)"', html)
    d["ts"] = utc_str_to_ms(ts_m.group(1)) if ts_m else None

    ev = re.search(r'class="match-header-event"[^>]*>(.*?)</a>', html, re.S)
    series = ""
    event_name = ""
    if ev:
        inner = ev.group(1)
        sm = re.search(r'<div[^>]*match-header-event-series[^>]*>(.*?)</div>', inner, re.S)
        if sm:
            series = strip_tags(sm.group(1))
            inner = inner.replace(sm.group(0), " ")
        event_name = strip_tags(inner)
    d["event"], d["round"] = event_name, series

    evlink = re.search(r'class="match-header-event"[^>]*href="(/event/\d+/[^"]*)"', html)
    d["event_url"] = (BASE + evlink.group(1)) if evlink else None

    teams = []
    for tm in re.finditer(
            r'match-header-link[^"]*"\s+href="/team/(\d+)/([^"]*)"(.*?)</a>', html, re.S):
        name_m = re.search(r'wf-title-med[^>]*>(.*?)</div>', tm.group(3), re.S)
        teams.append({"id": tm.group(1), "slug": tm.group(2),
                      "name": strip_tags(name_m.group(1)) if name_m else tm.group(2)})
    d["teams"] = teams[:2]

    notes = [strip_tags(x) for x in re.findall(r'match-header-vs-note[^>]*>(.*?)</div>', html, re.S)]
    d["bo"] = next((n for n in notes if re.search(r"bo\s*\d", n, re.I)), None)
    d["state_note"] = next((n for n in notes if not re.search(r"bo\s*\d", n, re.I)), None)

    sc = re.search(r'match-header-vs-score(.*?)</div>\s*</div>', html, re.S)
    if sc:
        nums = re.findall(r">\s*(\d+)\s*<", sc.group(1))
        if len(nums) >= 2:
            d["score"] = [int(nums[0]), int(nums[1])]

    vm = re.search(r'match-header-note[^>]*>(.*?)</div>', html, re.S)
    if vm:
        note = strip_tags(vm.group(1))
        if note:
            d["veto_note"] = note
            d["veto"] = parse_veto_note(note, [t["name"] for t in d.get("teams") or []])

    # live sponsor moneylines vlr prints on upcoming pages (Thunderpick, …)
    d["book_odds"] = PV.parse_embedded_odds(html, [t["name"] for t in d.get("teams") or []])

    d["maps"] = _parse_games(html, d.get("teams") or [])
    d["completed"] = bool(d.get("score")) and any(g["players"] for g in d["maps"])
    return d

def _players_from_tables(chunk):
    """LEGACY layout: two <table mod-overview> per game (pre-2026 vlr, cached pages)."""
    players = []
    tpos = [m.start() for m in re.finditer(r"<table[^>]*mod-overview", chunk)]
    tpos.append(len(chunk))
    for ti in range(len(tpos) - 1):
        tchunk = chunk[tpos[ti]:tpos[ti + 1]]
        for _tr_open, row in blocks_with_class(tchunk, "tr", ""):
            if "mod-player" not in row:
                continue
            pm = re.search(r'href="/player/(\d+)/([^"]*)"(.*?)</a>', row, re.S)
            if not pm:
                continue
            pname_m = re.search(r'class="text-of"[^>]*>(.*?)</div>', pm.group(3), re.S)
            ptag_m = re.search(r'ge-text-light[^>]*>(.*?)</div>', pm.group(3), re.S)
            agent_cell = re.search(r'mod-agents(.*?)</td>', row, re.S)
            def stat(cls):
                c = re.search(r'mod-vlr-%s(.*?)</td>' % cls, row, re.S)
                if not c:
                    return None
                both = re.search(r'mod-both[^>]*>(.*?)</span>', c.group(1), re.S)
                return first_int(strip_tags(both.group(1)) if both else strip_tags(c.group(1)))
            players.append({
                "player_id": pm.group(1),
                "name": strip_tags(pname_m.group(1)) if pname_m else pm.group(2),
                "team_tag": strip_tags(ptag_m.group(1)) if ptag_m else "",
                "team_index": min(ti, 1),
                "agent": agent_from_cell(agent_cell.group(1) if agent_cell else ""),
                "kills": stat("kills"),
                "deaths": stat("deaths"),
                "assists": stat("assists"),
            })
    return players


def _num(s):
    """'88%' -> 88, '+10' -> 10, '223' -> 223, '1.74' -> 1.74, '' -> None."""
    s = strip_tags(s or "").replace("%", "").replace("&nbsp;", " ").strip()
    if not s or s in ("-", "–", "/"):
        return None
    try:
        v = float(s)
        return int(v) if v == int(v) and "." not in s else v
    except ValueError:
        m = re.search(r"-?\d+(?:\.\d+)?", s)
        return None if not m else (float(m.group(0)) if "." in m.group(0) else int(m.group(0)))


def _players_from_ovw(chunk):
    """2026 layout: two div grids per game (`ovw-table`), one per team. Cells are
    `data-col` divs/spans holding <span class="side mod-both">v</span> (+ mod-t /
    mod-ct side splits). Gives K/D/A plus rating, ACS, KAST, ADR, HS%, FK, FD."""
    players = []
    tpos = [m.start() for m in re.finditer(r'class="ovw-table"', chunk)]
    if not tpos:
        return []
    tpos.append(len(chunk))
    for ti in range(len(tpos) - 1):
        tchunk = chunk[tpos[ti]:tpos[ti + 1]]
        rpos = [m.start() for m in re.finditer(r'<div class="ovw-row">', tchunk)]
        rpos.append(len(tchunk))
        for ri in range(len(rpos) - 1):
            row = tchunk[rpos[ri]:rpos[ri + 1]]
            pm = re.search(r'href="/player/(\d+)/([^"]*)"(.*?)</a>', row, re.S)
            if not pm:
                continue
            name_m = re.search(r'ovw-player-name[^>]*>(.*?)</div>', pm.group(3), re.S)
            tag_m = re.search(r'ovw-player-tag[^>]*>(.*?)</div>', pm.group(3), re.S)
            agent_cell = re.search(r'ovw-agents(.*?)(?=<div class="ovw-cell|\Z)', row, re.S)

            def cell(col):
                m = re.search(r'data-col="%s"[^>]*>(.*?)(?=data-col=|\Z)' % col, row, re.S)
                return m.group(1) if m else ""

            def val(col, side="mod-both"):
                m = re.search(r'class="side %s[^"]*"[^>]*>\s*([^<]*)<' % side, cell(col))
                return _num(m.group(1)) if m else None

            def ival(col, side="mod-both"):
                v = val(col, side)
                return int(v) if isinstance(v, (int, float)) else None

            p = {
                "player_id": pm.group(1),
                "name": strip_tags(name_m.group(1)) if name_m else pm.group(2),
                "team_tag": strip_tags(tag_m.group(1)) if tag_m else "",
                "team_index": min(ti, 1),
                "agent": agent_from_cell(agent_cell.group(1) if agent_cell else ""),
                "kills": ival("kills"),
                "deaths": ival("deaths"),
                "assists": ival("assists"),
                # v8 extras (None-safe everywhere downstream)
                "rating": val("rating2"),
                "acs": ival("acs"),
                "kast": ival("kast"),
                "adr": ival("adr"),
                "hsp": ival("hsp"),
                "fk": ival("fb"),      # vlr calls first kills "fb" (first blood)
                "fd": ival("fd"),
                "kills_atk": ival("kills", "mod-t"),
                "kills_def": ival("kills", "mod-ct"),
            }
            players.append(p)
    return players


def _parse_rounds(chunk):
    """Round-by-round strip (`vlr-rounds`): for every played round — round number,
    which team won (0/1 in page order), the WINNER's side (atk/def) and the win
    method (elim / defuse / boom = spike detonation / time). Upcoming or hidden
    maps have no strip -> None."""
    i = chunk.find('class="vlr-rounds"')
    if i == -1:
        return None
    block = chunk[i:]
    for stopper in ('ovw-filter', 'wf-filter-inset', 'mod-overview'):
        s = block.find(stopper)
        if s > -1:
            block = block[:s]
    cols = [m.start() for m in re.finditer(r'<div class="vlr-rounds-row-col"', block)]
    cols.append(len(block))
    rounds = []
    for ci in range(len(cols) - 1):
        col = block[cols[ci]:cols[ci + 1]]
        tm = re.search(r'title="([^"]*)"', col[:80])
        if not tm or not tm.group(1).strip():
            continue                      # spacer / unplayed filler squares
        nm = re.search(r'rnd-num">\s*(\d+)', col)
        if not nm:
            continue
        n = int(nm.group(1))
        winner, side = None, None
        for idx, cls in enumerate(re.findall(r'<div class="rnd-sq([^"]*)">', col)[:2]):
            if "mod-win" in cls:
                winner = idx
                side = "def" if "mod-ct" in cls else ("atk" if "mod-t" in cls else None)
        if winner is None:
            continue
        meth = re.search(r'/round/([a-z]+)\.(?:webp|png|svg)', col)
        rounds.append([n, winner, side, meth.group(1) if meth else None])
    if not rounds:
        return None
    rounds.sort(key=lambda r: r[0])
    # both teams' sides are fixed within a half; any winner square reveals them
    s0 = None
    for n, w, sd, _m in rounds:
        if n <= 12 and sd:
            s0 = sd if w == 0 else ("atk" if sd == "def" else "def")
            break
    pistols = [None, None]
    for n, w, _sd, _m in rounds:
        if n == 1:
            pistols[0] = w
        elif n == 13:
            pistols[1] = w
    return {"rounds": rounds,
            "sides_first_half": [s0, ("atk" if s0 == "def" else "def") if s0 else None],
            "pistols": pistols,
            "ot_rounds": len([r for r in rounds if r[0] > 24])}


def _parse_games(html, teams):
    """Split page into vm-stats-game slices, parse each. Tries the 2026 div-grid
    layout first, then the legacy table layout — cached pages keep parsing."""
    games = []
    spans = [m.start() for m in re.finditer(r'<div class="vm-stats-game[ "]', html)]
    spans.append(len(html))
    for i in range(len(spans) - 1):
        chunk = html[spans[i]:spans[i + 1]]
        gid = re.search(r'data-game-id="(\w+)"', chunk[:200])
        if not gid or gid.group(1) == "all":
            continue
        head = chunk[:4000]
        map_name = None
        mm = re.search(r'class="map"[^>]*>.*?<span[^>]*>\s*([A-Za-z ]+?)\s*<', head, re.S)
        if mm:
            map_name = mm.group(1).strip()
        if not map_name or map_name.lower() == "map":
            for cand in MAP_NAMES:
                if re.search(r">\s*%s\s*<" % cand, head):
                    map_name = cand
                    break
        scores = [int(x) for x in re.findall(r'class="score[^"]*"[^>]*>\s*(\d+)\s*<', head)[:2]]
        pick_m = re.search(r'picked\s+mod-(\d)', head)
        picked = (int(pick_m.group(1)) - 1) if pick_m else None
        dur_m = re.search(r'map-duration[^>]*>\s*([\d:]+)', head)
        players = _players_from_ovw(chunk) or _players_from_tables(chunk)
        g = {
            "game_id": gid.group(1),
            "map": map_name,
            "picked": picked,
            "score": scores if len(scores) == 2 else None,
            "rounds": sum(scores) if len(scores) == 2 else None,
            "duration": dur_m.group(1) if dur_m else None,
            "players": [p for p in players if p["kills"] is not None],
        }
        rd = _parse_rounds(chunk)
        if rd:
            g["rounds_detail"] = rd["rounds"]
            g["sides_first_half"] = rd["sides_first_half"]
            g["pistols"] = rd["pistols"]
            g["ot_rounds"] = rd["ot_rounds"]
        games.append(g)
    return games

def team_kills_of(game, idx):
    """Total kills by one side on one map (for kill-share)."""
    t = sum(p["kills"] for p in game["players"]
            if p["team_index"] == idx and p["kills"] is not None)
    return t or None

def parse_player_history(html):
    """/player/matches/<id>/<slug>/?page=N -> [{match_id, date}] newest first."""
    out = []
    for open_tag, inner in blocks_with_class(html, "a", "m-item"):
        if "m-item-games" in open_tag:
            continue
        idm = re.search(r'href="/(\d+)/', open_tag)
        if not idm:
            continue
        dm = re.search(r'm-item-date[^>]*>\s*<div>\s*([\d/]+)\s*</div>', inner)
        out.append({"match_id": idm.group(1),
                    "date": (dm.group(1).replace("/", "-") if dm else None)})
    return out

def parse_team_page(html, team_id):
    roster = []
    for m in re.finditer(r'team-roster-item(?!-)(.*?)(?=team-roster-item(?!-)|team-summary|$)',
                         html, re.S):
        chunk = m.group(1)
        pm = re.search(r'href="/player/(\d+)/([^"]*)"', chunk)
        if not pm:
            continue
        alias = re.search(r'team-roster-item-name-alias[^>]*>(.*?)</div>', chunk, re.S)
        role = re.search(r'team-roster-item-name-role[^>]*>(.*?)</div>', chunk, re.S)
        roster.append({
            "player_id": pm.group(1),
            "slug": pm.group(2),
            "name": strip_tags(alias.group(1)) if alias else pm.group(2),
            "role": strip_tags(role.group(1)) if role else "",
        })
    name_m = re.search(r'team-header-name.*?<h1[^>]*>(.*?)</h1>', html, re.S)
    # players first, then subs, then staff
    def rank(r):
        rl = (r["role"] or "").lower()
        if not rl: return 0
        if "sub" in rl: return 1
        if "inactive" in rl: return 2
        return 3
    roster.sort(key=rank)
    return {"id": str(team_id),
            "name": strip_tags(name_m.group(1)) if name_m else None,
            "roster": roster}

def parse_player_search(html):
    out = []
    for open_tag, inner in blocks_with_class(html, "a", "search-item"):
        pm = re.search(r'href="/player/(\d+)/([^"]*)"', open_tag)
        if not pm:
            continue
        title = re.search(r'search-item-title[^>]*>(.*?)</div>', inner, re.S)
        desc = re.search(r'search-item-desc[^>]*>(.*?)</div>', inner, re.S)
        out.append({"player_id": pm.group(1), "slug": pm.group(2),
                    "name": strip_tags(title.group(1)) if title else pm.group(2),
                    "real_name": strip_tags(desc.group(1)) if desc else ""})
    return out

# ----------------------------------------------------------------------------
# Fallback schedule (community JSON API) — only used if vlr.gg HTML fails
# ----------------------------------------------------------------------------
def fallback_schedule():
    rows = []
    for q, status in (("live_score", "live"), ("upcoming", "upcoming")):
        try:
            txt, _ = cached_fetch(FALLBACK_API + "/match?q=" + q, "fallback")
            j = json.loads(txt)
            segs = (j.get("data") or {}).get("segments") or []
            for i, m in enumerate(segs):
                rows.append({
                    "id": re.sub(r"\D", "", str(m.get("match_page") or "")) or ("fb%d" % i),
                    "url": (BASE + m["match_page"]) if m.get("match_page") else None,
                    "team1": m.get("team1") or "TBD", "team2": m.get("team2") or "TBD",
                    "score1": first_int(str(m.get("score1") or "")),
                    "score2": first_int(str(m.get("score2") or "")),
                    "event": m.get("match_event") or m.get("tournament_name") or "Valorant",
                    "round": m.get("match_series") or m.get("round_info") or "",
                    "status": status, "eta": m.get("time_until_match") or "",
                    "time_text": "", "date_label": None,
                    "ts": (int(time.time() * 1000) if status == "live"
                           else rel_to_ts(m.get("time_until_match"))),
                })
        except Exception:
            continue
    return rows

# ----------------------------------------------------------------------------
# Aggregators
# ----------------------------------------------------------------------------
def get_schedule(pages=2):
    rows, src, errs = [], "vlr.gg", []
    for p in range(1, max(1, min(pages, 4)) + 1):
        url = BASE + "/matches" + ("" if p == 1 else "/?page=%d" % p)
        try:
            html, _ = cached_fetch(url, "schedule")
            rows += parse_matches_list(html, "upcoming")
        except Exception as e:
            errs.append(str(e))
            break
    if not rows:
        fb = fallback_schedule()
        if fb:
            return {"src": "vlrggapi (fallback — vlr.gg unreachable)", "matches": fb,
                    "warnings": errs, "fetched_at": int(time.time() * 1000)}
    seen, dedup = set(), []
    for r in rows:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        dedup.append(r)
    return {"src": src, "matches": dedup, "warnings": errs,
            "fetched_at": int(time.time() * 1000)}

def get_results(pages=1):
    rows, errs = [], []
    for p in range(1, max(1, min(pages, 3)) + 1):
        url = BASE + "/matches/results" + ("" if p == 1 else "/?page=%d" % p)
        try:
            html, _ = cached_fetch(url, "results")
            rows += parse_matches_list(html, "results")
        except Exception as e:
            errs.append(str(e))
            break
    return {"src": "vlr.gg", "matches": rows, "warnings": errs,
            "fetched_at": int(time.time() * 1000)}

def get_match(match_id, with_rosters=True):
    url = BASE + "/" + str(match_id)
    d = None
    old = cache_get(url, TTL["match_done"])
    if old is not None:
        d0 = parse_match_page(old, match_id)
        if d0["completed"]:
            d = d0  # finished matches never change — serve from the long cache
    if d is None:
        html, _ = cached_fetch(url, "match_open")
        d = parse_match_page(html, match_id)
        if d["completed"]:
            cache_put(url, html)  # refresh stamp; long TTL applies on read above
    if with_rosters:
        for t in d.get("teams", []):
            try:
                t["roster"] = get_team(t["id"])["roster"]
            except Exception as e:
                t["roster"] = []
                t["roster_error"] = str(e)
    return d

def get_match_cached_long(match_id):
    """Match pages for finished games are immutable — read with the long TTL."""
    url = BASE + "/" + str(match_id)
    hit = cache_get(url, TTL["match_done"])
    if hit is not None:
        return parse_match_page(hit, match_id), True
    html = http_get(url)
    cache_put(url, html)
    return parse_match_page(html, match_id), False

def get_team(team_id):
    url = BASE + "/team/" + str(team_id)
    html, _ = cached_fetch(url, "team")
    return parse_team_page(html, team_id)

def search_players(q):
    url = BASE + "/search/?" + urllib.parse.urlencode({"q": q, "type": "players"})
    html, _ = cached_fetch(url, "search")
    return parse_player_search(html)

def extract_live_state(md):
    """From a live match page: which maps are already decided (and who won), and
    the in-progress map's round score + current side. Returns (decided, current)
    or (None, None) when nothing is live/decided yet. Team index 0 = team A."""
    maps = md.get("maps") or []
    decided, current = [], None
    for g in maps:
        sc = g.get("score")
        nm = g.get("map")
        if not sc or None in sc or not nm:
            continue
        if sc[0] >= 13 or sc[1] >= 13:
            decided.append({"map": nm, "winner": 0 if sc[0] > sc[1] else 1})
        elif (sc[0] + sc[1]) > 0:
            # in-progress: infer whose turn it is to attack from the last round's side
            a_att = True
            det = g.get("rounds_detail") or []
            if det:
                n, w, side, _m = det[-1]
                # side is the WINNER's side on that round; next round keeps halves
                nxt_rnd = (sc[0] + sc[1]) + 1
                first_half = nxt_rnd <= 12
                sf = g.get("sides_first_half") or [None, None]
                if sf[0] in ("atk", "def"):
                    a_att = (sf[0] == "atk") if first_half else (sf[0] == "def")
            current = {"map": nm, "a_rounds": sc[0], "b_rounds": sc[1], "a_on_attack": a_att}
    return (decided or None), current

def get_match_model(match_id, locked_maps=None, want_matches=12, live=False):
    """Fetch both teams' round-level data and price every match/map market."""
    md = get_match(match_id, with_rosters=False)
    teams = md.get("teams") or []
    if len(teams) < 2:
        raise RuntimeError("match %s has no two teams yet (TBD?)" % match_id)
    bo = 3
    if md.get("bo"):
        b = "".join(c for c in md["bo"] if c.isdigit())
        bo = int(b) if b in ("1", "3", "5") else 3
    trA = get_team_rounds(teams[0]["id"], teams[0].get("slug") or "x", want_matches)
    trB = get_team_rounds(teams[1]["id"], teams[1].get("slug") or "x", want_matches)
    profA, profB = MK.build_profile(trA), MK.build_profile(trB)
    model = MK.price_match(profA, profB, best_of=bo, locked_maps=locked_maps,
                           veto_steps=md.get("veto"),
                           seed=int(match_id) if str(match_id).isdigit() else 1)
    model["match_id"] = str(match_id)
    model["match"] = {"team1": teams[0]["name"], "team2": teams[1]["name"],
                      "event": md.get("event"), "ts": md.get("ts"), "bo": md.get("bo"),
                      "veto_note": md.get("veto_note")}
    model["team_rounds_meta"] = [
        {"matches_scanned": trA.get("matches_scanned"), "maps": len(trA.get("maps") or []),
         "misses": len(trA.get("misses") or [])},
        {"matches_scanned": trB.get("matches_scanned"), "maps": len(trB.get("maps") or []),
         "misses": len(trB.get("misses") or [])}]
    # live: re-price from the current score (softer live odds, real remaining picture)
    if live:
        decided, current = extract_live_state(md)
        if decided or current:
            model = MK.apply_live_state(model, decided or [], current)
            model["match"] = model.get("match") or {}
            model["match_id"] = str(match_id)
    # auto-pull odds so the board shows EV immediately, no paste required
    apcfg = AUTOPILOT.cfg if "AUTOPILOT" in globals() else {}
    model["odds_status"] = ingest_auto_odds(
        str(match_id), md,
        use_pinnacle=apcfg.get("use_pinnacle", True),
        use_vlr=apcfg.get("use_vlr_odds", True))
    return model

def get_player_log(player_id, slug="x", want_maps=24, max_matches=16, progress=None):
    """The core: real per-map rows for one player, newest first."""
    hist, pages = [], 0
    while len(hist) < max_matches and pages < 6:
        pages += 1
        url = "%s/player/matches/%s/%s/?page=%d" % (BASE, player_id, slug or "x", pages)
        html, _ = cached_fetch(url, "history")
        page_rows = parse_player_history(html)
        if not page_rows:
            break
        hist += page_rows
    hist = hist[:max_matches]

    rows, misses, teams_seen, name_seen = [], [], {}, None
    lock = threading.Lock()

    def work(h):
        nonlocal name_seen
        try:
            md, _cached = get_match_cached_long(h["match_id"])
        except Exception as e:
            with lock:
                misses.append({"match_id": h["match_id"], "err": str(e)})
            return
        tnames = [t["name"] for t in md.get("teams", [])] + ["", ""]
        for g in md.get("maps", []):
            me = next((p for p in g["players"] if p["player_id"] == str(player_id)), None)
            if not me:
                continue
            my_i = me["team_index"]
            opp = tnames[1 - my_i] if my_i in (0, 1) else ""
            sc = g.get("score") or [None, None]
            won = (sc[my_i] > sc[1 - my_i]) if (None not in sc and my_i in (0, 1)) else None
            with lock:
                name_seen = name_seen or me["name"]
                teams_seen[tnames[my_i] or me["team_tag"]] = \
                    teams_seen.get(tnames[my_i] or me["team_tag"], 0) + 1
                rows.append({
                    "ts": md.get("ts"),
                    "date": (h.get("date") or
                             (datetime.fromtimestamp((md.get("ts") or 0) / 1000, timezone.utc)
                              .strftime("%Y-%m-%d") if md.get("ts") else "")),
                    "event": md.get("event") or "",
                    "round": md.get("round") or "",
                    "opponent": opp,
                    "map": g.get("map") or "",
                    "agent": me.get("agent") or "",
                    "kills": me["kills"],
                    "deaths": me.get("deaths"),
                    "assists": me.get("assists"),
                    "fk": me.get("fk"),
                    "fd": me.get("fd"),
                    "adr": me.get("adr"),
                    "rating": me.get("rating"),
                    "kills_atk": me.get("kills_atk"),
                    "kills_def": me.get("kills_def"),
                    "rounds": g.get("rounds"),
                    "won": won,
                    "team_kills": team_kills_of(g, my_i) if my_i in (0, 1) else None,
                    "picked_by_me": (g.get("picked") == my_i) if g.get("picked") is not None else None,
                    "match_id": md["id"],
                    "match_url": md["url"],
                })
        if not any(p["player_id"] == str(player_id)
                   for g in md.get("maps", []) for p in g["players"]):
            with lock:
                misses.append({"match_id": h["match_id"],
                               "err": "player not in this match's stat tables (sub/upcoming?)"})

    with cf.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        list(ex.map(work, hist))

    rows.sort(key=lambda r: (r["ts"] or 0), reverse=True)
    rows = rows[:want_maps]
    team = max(teams_seen, key=teams_seen.get) if teams_seen else ""
    return {"player_id": str(player_id), "player": name_seen or slug, "team": team,
            "rows": rows, "matches_scanned": len(hist), "misses": misses,
            "src": "vlr.gg match pages (real box scores)",
            "fetched_at": int(time.time() * 1000)}

# ----------------------------------------------------------------------------
# Team round-level data (v8) — the input for match/map market models
# ----------------------------------------------------------------------------
def get_team_history(team_id, slug="x", max_matches=16):
    """Recent matches for a team (same m-item markup as player history)."""
    url = "%s/team/matches/%s/%s/" % (BASE, team_id, slug or "x")
    html, _ = cached_fetch(url, "history")
    return parse_player_history(html)[:max_matches]

def get_team_rounds(team_id, slug="x", want_matches=12):
    """Round-level profile: for each recent finished map — attack/defense round
    counts, pistols, OT, opponent, veto steps. Every number traces to a vlr.gg
    box score. This is the data the map/match models run on."""
    hist = get_team_history(team_id, slug, max_matches=want_matches + 4)
    maps_out, veto_rows, misses = [], [], []
    name_seen = None
    lock = threading.Lock()

    def work(h):
        nonlocal name_seen
        try:
            md, _cached = get_match_cached_long(h["match_id"])
        except Exception as e:
            with lock:
                misses.append({"match_id": h["match_id"], "err": str(e)})
            return
        tms = md.get("teams") or []
        my_i = next((i for i, t in enumerate(tms) if str(t.get("id")) == str(team_id)), None)
        if my_i is None:
            return                      # e.g. upcoming match in the list
        with lock:
            if name_seen is None and my_i < len(tms):
                name_seen = tms[my_i].get("name")
            if md.get("veto"):
                for st in md["veto"]:
                    veto_rows.append({"match_id": md["id"], "ts": md.get("ts"),
                                      "mine": st.get("team_index") == my_i,
                                      "action": st["action"], "map": st["map"]})
        for g in md.get("maps") or []:
            sc = g.get("score") or [None, None]
            if None in sc:
                continue
            entry = {
                "match_id": md["id"], "ts": md.get("ts"),
                "event": md.get("event") or "", "map": g.get("map") or "",
                "opponent": (tms[1 - my_i].get("name") if len(tms) > 1 else ""),
                "won": sc[my_i] > sc[1 - my_i],
                "score_for": sc[my_i], "score_against": sc[1 - my_i],
                "picked_by_me": (g.get("picked") == my_i) if g.get("picked") is not None else None,
                "ot_rounds": g.get("ot_rounds") or 0,
            }
            det = g.get("rounds_detail")
            if det:
                aw = an = dw = dn = 0
                for n, w, sd, _meth in det:
                    if n > 24:
                        continue        # OT rounds excluded from side rates
                    if sd is None:
                        continue
                    # winner w sat on side sd; the loser sat on the other side
                    my_side = sd if w == my_i else ("atk" if sd == "def" else "def")
                    if my_side == "atk":
                        an += 1
                        aw += 1 if w == my_i else 0
                    else:
                        dn += 1
                        dw += 1 if w == my_i else 0
                entry.update({"atk_w": aw, "atk_n": an, "def_w": dw, "def_n": dn})
                pis = g.get("pistols") or [None, None]
                entry["pistols_won"] = sum(1 for p in pis if p == my_i)
                entry["pistols_n"] = sum(1 for p in pis if p is not None)
            with lock:
                maps_out.append(entry)

    with cf.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        list(ex.map(work, hist))

    maps_out.sort(key=lambda r: (r["ts"] or 0), reverse=True)
    # veto tendencies: how often this team picks / bans each map (their own steps)
    picks, bans = {}, {}
    for v in veto_rows:
        if not v["mine"]:
            continue
        d = picks if v["action"] == "pick" else (bans if v["action"] == "ban" else None)
        if d is not None:
            d[v["map"]] = d.get(v["map"], 0) + 1
    return {"team_id": str(team_id), "name": name_seen or slug,
            "maps": maps_out, "veto": {"picks": picks, "bans": bans,
                                       "steps_seen": len(veto_rows)},
            "matches_scanned": len(hist), "misses": misses,
            "src": "vlr.gg match pages (round strips)",
            "fetched_at": int(time.time() * 1000)}

# ----------------------------------------------------------------------------
# HTTP server
# ----------------------------------------------------------------------------
# ── OCR helpers ─────────────────────────────────────────────────────────────
# Kill-prop boards are dark-mode grids; Tesseract is trained on dark-on-light
# print. Preprocessing (invert dark themes, upscale, contrast) is where most
# "16.5 read as 10.8" errors die. The token->board logic is a pure function so
# it can be unit-tested without Tesseract installed.

_MKT_PATS = [
    (12,  re.compile(r"maps?\s*1\s*[-+&e]\s*2|first\s+two\s+maps", re.I)),
    (1,   re.compile(r"\bmap\s*1\b|\b1st\s+map\b|\bfirst\s+map\b", re.I)),
    (2,   re.compile(r"\bmap\s*2\b|\b2nd\s+map\b|\bsecond\s+map\b", re.I)),
    (3,   re.compile(r"\bmap\s*3\b|\b3rd\s+map\b|\bthird\s+map\b", re.I)),
    ("M", re.compile(r"\bmatch\s+(total|kills)\b|\ball\s+maps\b|\bfull\s+match\b", re.I)),
]
_SKIP_WORDS = {"over", "under", "player", "players", "props", "prop", "total", "totals",
               "kills", "kill", "map", "maps", "incl", "overtime", "match", "the", "and",
               "bet", "slip", "esports", "valorant", "cash", "out", "odds", "all",
               "markets", "market", "live", "more", "less", "line", "lines", "boost",
               "boosted", "sgp", "same", "game", "parlay", "suspended", "starting",
               "soon", "today", "tomorrow", "vs", "handicap", "winner", "moneyline"}
_NUM_RE = re.compile(r"^\d{1,2}(?:[.,]\d{1,2})?$")


def _tess_data(image, cfg):
    """image_to_data via pytesseract when installed, else the tesseract binary
    (TSV mode). Returns the same dict-of-lists shape either way."""
    if _PYTESS_OK:
        return pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT,
                                         config=cfg)
    import tempfile
    keys = ("text", "conf", "left", "top", "width", "height")
    d = {k: [] for k in keys}
    fd, tmp = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    try:
        image.save(tmp, "PNG")
        args = ["tesseract", tmp, "stdout"] + [a for a in cfg.split() if a] + ["tsv"]
        out = _subprocess.run(args, capture_output=True, text=True, timeout=60).stdout
    finally:
        try: os.unlink(tmp)
        except OSError: pass
    lines = out.splitlines()
    if not lines:
        return d
    hdr = lines[0].split("\t")
    idx = {k: hdr.index(k) for k in keys if k in hdr}
    if len(idx) < len(keys):
        return d
    for ln in lines[1:]:
        c = ln.split("\t")
        if len(c) != len(hdr):
            continue
        d["text"].append(c[idx["text"]])
        try: d["conf"].append(float(c[idx["conf"]]))
        except ValueError: d["conf"].append(-1.0)
        for k in ("left", "top", "width", "height"):
            try: d[k].append(int(c[idx[k]]))
            except ValueError: d[k].append(0)
    return d


def _ocr_preprocess(img):
    """Grayscale, invert dark themes, autocontrast, LANCZOS upscale."""
    from PIL import ImageOps
    g = img.convert("L")
    hist = g.histogram()
    total = sum(hist) or 1
    mean = sum(i * c for i, c in enumerate(hist)) / total
    if mean < 128:                       # dark sportsbook theme -> invert
        g = ImageOps.invert(g)
    g = ImageOps.autocontrast(g, cutoff=1)
    if g.width < 1600:
        s = 1600.0 / g.width
        g = g.resize((int(g.width * s), int(g.height * s)), Image.LANCZOS)
    return g


def _explode_token(raw, x, y, conf):
    """Split glued OCR tokens like '(1.84/1.81)' or 'O1.84' into number
    subtokens. Keeps left->right order via a tiny x offset; remembers a forced
    Over/Under side when the book prints o/u prefixes."""
    out = []
    parts = re.split(r"[/|]", raw)
    for i, part in enumerate(parts):
        t = part.strip().strip("()[]{}<>:;,")
        if not t:
            continue
        side = None
        m = re.match(r"^[oO](\d.*)$", t)
        if m and _NUM_RE.match(m.group(1).replace(",", ".")):
            side, t = "O", m.group(1)
        else:
            m = re.match(r"^[uU](\d.*)$", t)
            if m and _NUM_RE.match(m.group(1).replace(",", ".")):
                side, t = "U", m.group(1)
        t = t.replace(",", ".")
        out.append({"t": t, "x": x + i * 1e-3, "y": y, "conf": conf, "side": side})
    return out


def _classify_num(t):
    """-> ('line', v) | ('badline', v) | ('odds', v) | (None, None)"""
    if not _NUM_RE.match(t):
        return (None, None)
    try:
        v = float(t)
    except Exception:
        return (None, None)
    if 5 <= v <= 60:
        f = v - int(v)
        if f < 1e-6 or abs(f - 0.5) < 1e-6:
            return ("line", round(v * 2) / 2.0)
        if "." in t and len(t.split(".")[1]) == 2 and 1.01 <= v <= 20:
            return ("odds", v)          # e.g. 7.25 can only be a price
        return ("badline", v)
    if 1.01 <= v <= 20 and "." in t:
        return ("odds", v)
    return (None, None)


def _split_columns(row):
    """Split one y-row into logical rows at big x gaps when both halves carry
    their own kill line — fixes two-column boards mixing players."""
    row = sorted(row, key=lambda k: k["x"])
    lines_x = [t["x"] for t in row if _classify_num(t["t"])[0] == "line"]
    if len(lines_x) < 2:
        return [row]
    segs, cur = [], [row[0]]
    for tk in row[1:]:
        if tk["x"] - cur[-1]["x"] > 0.16:
            segs.append(cur)
            cur = [tk]
        else:
            cur.append(tk)
    segs.append(cur)
    if len(segs) < 2:
        return [row]
    with_line = [s for s in segs if any(_classify_num(t["t"])[0] == "line" for t in s)]
    return segs if len(with_line) >= 2 else [row]


def ocr_tokens_to_board(toks):
    """Pure function: OCR word tokens -> structured board. toks are dicts of
    {t, x (0..1), y (px), conf}. Returns the /api/ocr payload."""
    warns = []
    sub = []
    for tk in toks:
        sub.extend(_explode_token(tk["t"], tk["x"], tk["y"], tk.get("conf", -1)))
    sub.sort(key=lambda k: k["y"])
    rows, cur, row_y0 = [], [], None
    for tk in sub:
        if row_y0 is None or (abs(tk["y"] - cur[-1]["y"]) <= 20 and tk["y"] - row_y0 <= 34):
            cur.append(tk)
            if row_y0 is None:
                row_y0 = tk["y"]
        else:
            rows.append(cur)
            cur, row_y0 = [tk], tk["y"]
    if cur:
        rows.append(cur)

    parsed, name_marks, mkt_marks, bad_vals = [], [], [], []
    for yrow in rows:
        for r in _split_columns(yrow):
            r.sort(key=lambda k: k["x"])
            y = sum(t["y"] for t in r) / len(r)
            cx = sum(t["x"] for t in r) / len(r)
            lines, odds, bads = [], [], []
            for t in r:
                kind, v = _classify_num(t["t"])
                if kind == "line":
                    lines.append((v, t))
                elif kind == "odds":
                    odds.append((v, t))
                elif kind == "badline":
                    bads.append(t["t"])
            joined = " ".join(t["t"] for t in r)
            inline_mkt = None
            for tag, pat in _MKT_PATS:
                if pat.search(joined):
                    inline_mkt = tag
                    break
            if lines and odds:
                over = under = None
                forced_o = [o for o in odds if o[1]["side"] == "O"]
                forced_u = [o for o in odds if o[1]["side"] == "U"]
                if forced_o:
                    over = forced_o[0][0]
                if forced_u:
                    under = forced_u[0][0]
                free = [o for o in odds if o[1]["side"] is None]
                if over is None and under is None:
                    if len(free) >= 2:
                        over, under = free[0][0], free[1][0]   # leftmost = Over
                    elif len(free) == 1:
                        if free[0][1]["x"] < 0.5:
                            over = free[0][0]
                        else:
                            under = free[0][0]
                elif over is None and free:
                    over = free[0][0]
                elif under is None and free:
                    under = free[-1][0]
                low = min((o[1]["conf"] for o in odds if o[1]["conf"] >= 0), default=99)
                parsed.append({"y": y, "cx": cx, "line": lines[0][0], "over": over,
                               "under": under, "min_conf": round(low, 1),
                               "mkt": inline_mkt})
                if len(odds) > 2 + len(forced_o) + len(forced_u):
                    warns.append("A row near a %.1f line had %d prices — took the "
                                 "first two; verify that row." % (lines[0][0], len(odds)))
            elif bads and odds:
                bad_vals.extend(bads)
            elif inline_mkt is not None and not lines:
                mkt_marks.append({"y": y, "mkt": inline_mkt})
            else:
                words = [t["t"] for t in r]
                jl = joined.lower()
                nm = None
                # which stat is this market header quoting? kills unless it says otherwise
                stat = "kills"
                if "death" in jl:
                    stat = "deaths"
                elif "assist" in jl:
                    stat = "assists"
                elif "headshot" in jl or " hs " in jl:
                    stat = "hs"
                if any(w in jl for w in ("total kills", "total deaths", "total assists",
                                         "player", "o/u", "over/under")):
                    for i, w in enumerate(words):
                        if w.lower().strip(":") == "player" and i + 1 < len(words):
                            cand = words[i + 1].strip(":,-")
                            if cand.lower() not in _SKIP_WORDS and len(cand) >= 2:
                                nm = cand
                                break
                    if not nm:
                        for w in words:
                            cw = re.sub(r"[^A-Za-z0-9_\-\.]", "", w)
                            if cw and cw.lower() not in _SKIP_WORDS and \
                               re.search(r"[A-Za-z]", cw) and len(cw) >= 2:
                                nm = cw
                                break
                elif not lines and not odds and not bads and \
                        not any(p.search(joined) for _, p in _MKT_PATS):
                    # loose fallback: bare name header row(s). Side-by-side card
                    # headers ("bipo        mada") cluster by x-gap so EACH
                    # column gets its own name mark.
                    clusters, ccur = [], [r[0]]
                    for t in r[1:]:
                        if t["x"] - ccur[-1]["x"] > 0.22:
                            clusters.append(ccur)
                            ccur = [t]
                        else:
                            ccur.append(t)
                    clusters.append(ccur)
                    for cl in clusters:
                        if not (1 <= len(cl) <= 3):
                            continue
                        clean = [re.sub(r"[^A-Za-z0-9_\-\.]", "", t["t"]) for t in cl]
                        clean = [cw for cw in clean if cw]
                        if clean and all(2 <= len(cw) <= 16 and re.search(r"[A-Za-z]", cw)
                                         and cw.lower() not in _SKIP_WORDS for cw in clean):
                            name_marks.append({"stat": "kills", "y": y,
                                               "cx": sum(t["x"] for t in cl) / len(cl),
                                               "name": clean[0]})
                if nm:
                    name_marks.append({"y": y, "cx": cx, "name": nm, "stat": stat})

    name_marks.sort(key=lambda m: m["y"])
    mkt_marks.sort(key=lambda m: m["y"])

    def name_for(y, cx):
        above = [m for m in name_marks if m["y"] <= y + 5]
        if not above:
            return {"name": "?", "stat": "kills"}
        last_y = above[-1]["y"]
        near = [m for m in above if last_y - m["y"] <= 12]   # side-by-side names
        near.sort(key=lambda m: abs(m["cx"] - cx))
        return {"name": near[0]["name"], "stat": near[0].get("stat", "kills")}

    def mkt_for(y):
        best = None
        for m in mkt_marks:
            if m["y"] <= y + 5:
                best = m["mkt"]
            else:
                break
        return best

    players, order = {}, []
    for p in parsed:
        mark = name_for(p["y"], p["cx"])
        nm = mark["name"]
        if nm not in players:
            players[nm] = []
            order.append(nm)
        entry = {"line": p["line"], "over": p["over"], "under": p["under"],
                 "min_conf": p["min_conf"],
                 "mkt": p["mkt"] if p["mkt"] is not None else mkt_for(p["y"])}
        if mark.get("stat") and mark["stat"] != "kills":
            entry["stat"] = mark["stat"]
        players[nm].append(entry)

    if not parsed:
        warns.append("No odds rows detected. Make sure the Over/Under numbers are "
                     "clearly visible, or try a full-page capture.")
    lowc = [p for p in parsed if 0 <= p["min_conf"] < 60]
    if lowc:
        warns.append("%d row(s) had low OCR confidence — double-check those." % len(lowc))
    if bad_vals:
        uniq = sorted(set(bad_vals))
        warns.append("Ignored %d misread line value(s): %s — kill lines end in .5, "
                     "so these are OCR errors; re-crop those rows if you need them."
                     % (len(bad_vals), ", ".join(uniq)))
    for nm in order:
        if len(players[nm]) > 6:
            warns.append("\u201c%s\u201d collected %d lines — if that looks like two "
                         "players merged, a name row was missed; re-crop." % (nm, len(players[nm])))
    mkts = sorted({str(l["mkt"]) for n in order for l in players[n] if l["mkt"] is not None})
    return {"players": [{"name": n, "lines": players[n]} for n in order],
            "raw_rows": len(parsed), "warnings": warns,
            "bad_line_values": sorted(set(bad_vals)), "markets_seen": mkts}


def ocr_parse_board(image_bytes):
    """Read a sportsbook odds screenshot into structured rows. OCR fills the
    odds ONLY; the UI shows everything read so the user verifies before betting."""
    import io as _io
    img = Image.open(_io.BytesIO(image_bytes))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    try:
        proc = _ocr_preprocess(img)
    except Exception:
        proc = img if img.mode == "RGB" else img.convert("RGB")

    def run(image, cfg):
        data = _tess_data(image, cfg)
        W = image.width
        toks = []
        for i in range(len(data["text"])):
            t = (data["text"][i] or "").strip()
            if not t:
                continue
            try:
                conf = float(data.get("conf", ["-1"])[i])
            except Exception:
                conf = -1
            toks.append({"t": t,
                         "x": (data["left"][i] + data["width"][i] / 2.0) / W,
                         "y": data["top"][i] + data["height"][i] / 2.0,
                         "conf": conf})
        return ocr_tokens_to_board(toks)

    board = run(proc, "--psm 6")            # uniform-block mode suits odds grids
    if not board["players"]:
        board = run(proc, "")               # default segmentation
    if not board["players"] and proc is not img:
        board = run(img.convert("RGB"), "")  # last resort: raw image
    return board


class Handler(BaseHTTPRequestHandler):
    server_version = "VALEV/8.3"

    def log_message(self, fmt, *args):
        sys.stdout.write("  [%s] %s\n" % (time.strftime("%H:%M:%S"), fmt % args))

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def _err(self, msg, code=502):
        self._send(code, {"error": str(msg)})

    def _cookie(self, name):
        raw = self.headers.get("Cookie", "")
        for part in raw.split(";"):
            part = part.strip()
            if part.startswith(name + "="):
                return part[len(name) + 1:]
        return None

    def _authorized(self):
        if not PASSWORD:
            return True
        tok = self._cookie(COOKIE_NAME)
        exp = SESSIONS.get(tok) if tok else None
        return bool(exp and exp > time.time())

    def _set_session_cookie(self, token, max_age):
        secure = " Secure;" if self.headers.get("X-Forwarded-Proto", "").lower() == "https" else ""
        self.send_header("Set-Cookie", "%s=%s; HttpOnly; SameSite=Lax;%s Path=/; Max-Age=%d"
                          % (COOKIE_NAME, token, secure, max_age))

    def _login_page(self):
        html = """<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>VALEV login</title><style>
:root{color-scheme:dark}body{background:#0a0d15;color:#c7d0e5;font:15px -apple-system,system-ui,sans-serif;
display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:20px;
padding-top:max(20px,env(safe-area-inset-top))}
.card{max-width:340px;width:100%}
.logo{font-size:22px;font-weight:900;letter-spacing:2px;color:#eef2fb;margin-bottom:22px;text-align:center}
.logo i{color:#ff3355;font-style:normal}
input{width:100%;box-sizing:border-box;background:#121927;border:1px solid #212a40;border-radius:10px;
color:#eef2fb;padding:13px 14px;font-size:16px;outline:none;margin-bottom:12px}
input:focus{border-color:#2d3854}
button{width:100%;padding:13px;border-radius:10px;border:none;background:#ff3355;color:#fff;
font-weight:800;font-size:14px}
.err{color:#ff8899;font-size:12.5px;margin:-4px 0 12px;min-height:1em}
</style></head><body><div class="card">
<div class="logo"><i>&#9679;</i> VALEV</div>
<form id="f"><input type="password" id="p" placeholder="Dashboard password" autofocus autocomplete="current-password">
<div class="err" id="e"></div><button type="submit">Sign in</button></form></div>
<script>
document.getElementById("f").onsubmit=function(ev){
  ev.preventDefault();
  fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({password:document.getElementById("p").value})})
  .then(function(r){return r.json().then(function(j){return{ok:r.ok,j:j};});})
  .then(function(res){if(res.ok)location.reload();
    else document.getElementById("e").textContent=res.j.error||"wrong password";});};
</script></body></html>"""
        return html.encode("utf-8")

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                payload = json.loads(raw.decode("utf-8", "replace")) if raw else {}
            except Exception:
                payload = {}
            path = self.path.rstrip("/")
            # everything except login itself requires a session (this also
            # closes a hole where POST routes like /api/ocr were unauthenticated)
            if path != "/api/login" and not self._authorized():
                return self._err("login required", 401)
            if path == "/api/state":
                if len(raw or b"") > 2_000_000:
                    return self._err("state too large", 413)
                doc = payload if isinstance(payload, dict) and payload else None
                if doc is None:
                    return self._err("bad state json", 400)
                try:
                    os.makedirs(CACHE_DIR, exist_ok=True)
                    with open(os.path.join(CACHE_DIR, "ui_state.json"), "w", encoding="utf-8") as f:
                        json.dump(doc, f)
                    return self._send(200, {"ok": True})
                except Exception as e:
                    return self._err("couldn't save state: %s" % e)

            if path == "/api/login":
                pw = str(payload.get("password", ""))
                if PASSWORD and hmac.compare_digest(pw, PASSWORD):
                    token = secrets.token_urlsafe(24)
                    SESSIONS[token] = time.time() + SESSION_DAYS * 86400
                    _sess_save()
                    body = json.dumps({"ok": True}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self._set_session_cookie(token, SESSION_DAYS * 86400)
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    body = json.dumps({"error": "wrong password"}).encode()
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                return
            if path == "/api/odds/paste":
                mid = str(payload.get("match_id") or "").strip()
                text = payload.get("text") or ""
                if not mid or not text.strip():
                    return self._err("need match_id and text", 400)
                try:
                    md = get_match(mid, with_rosters=False)
                    tnames = [t["name"] for t in (md.get("teams") or [])]
                except Exception:
                    tnames = payload.get("teams") or []
                parsed = OD.parse_match_odds_text(text, tnames,
                                                  book=str(payload.get("book") or "paste"))
                stored = AUTOPILOT.store.put(mid, parsed["rows"], str(payload.get("book") or "paste"))
                return self._send(200, {"parsed": parsed, "stored": stored,
                                        "teams": tnames})
            if path == "/api/odds/test-provider":
                prov = str(payload.get("provider") or "").strip()
                key = str(payload.get("key") or "").strip()
                mid = str(payload.get("match_id") or "").strip()
                if not prov or not key:
                    return self._err("need provider and key", 400)
                if mid:
                    try:
                        md = get_match(mid, with_rosters=False)
                        tms = md.get("teams") or []
                        m = {"id": mid, "team1": tms[0]["name"] if tms else "",
                             "team2": tms[1]["name"] if len(tms) > 1 else "", "ts": md.get("ts")}
                    except Exception:
                        m = {"id": mid, "team1": payload.get("team1") or "",
                             "team2": payload.get("team2") or "", "ts": None}
                else:
                    m = {"id": "", "team1": payload.get("team1") or "",
                         "team2": payload.get("team2") or "", "ts": None}
                fn = {"oddspapi": PV.fetch_oddspapi, "oddsapiio": PV.fetch_odds_api_io,
                      "pandascore": PV.fetch_pandascore}.get(prov)
                if not fn:
                    return self._err("unknown provider (oddspapi/oddsapiio/pandascore)", 400)
                try:
                    res = fn(key, m, http_get)
                except Exception as e:
                    return self._err("%s: %s" % (type(e).__name__, e), 502)
                sample = (res.get("rows") or [])[:12]
                return self._send(200, {"provider": prov, "matched": res.get("matched"),
                                        "rows": len(res.get("rows") or []),
                                        "seen_markets": res.get("seen_markets"),
                                        "error": res.get("error"), "sample": sample})
            if path == "/api/odds/scan-url":
                mid = str(payload.get("match_id") or "").strip()
                url = (payload.get("url") or "").strip()
                if not mid or not url.lower().startswith(("http://", "https://")):
                    return self._err("need match_id and a full http(s) URL", 400)
                try:
                    md = get_match(mid, with_rosters=False)
                    tnames = [t["name"] for t in (md.get("teams") or [])]
                except Exception:
                    tnames = payload.get("teams") or []
                res = PV.scan_url(url, http_get, tnames, OD.parse_match_odds_text)
                stored = None
                if res.get("rows"):
                    stored = ODDS_STORE.put(mid, res["rows"], "url-scan")
                return self._send(200, {"scan": res, "stored": stored, "teams": tnames})
            if path == "/api/odds/manual":
                mid = str(payload.get("match_id") or "").strip()
                rows = payload.get("rows") or []
                if not mid or not isinstance(rows, list):
                    return self._err("need match_id and rows[]", 400)
                clean = []
                for r in rows:
                    try:
                        clean.append({"market": str(r.get("market") or "moneyline"),
                                      "scope": str(r.get("scope") or "match"),
                                      "sel": str(r.get("sel") or "A"),
                                      "sel_name": str(r.get("sel_name") or ""),
                                      "line": (float(r["line"]) if r.get("line") is not None else None),
                                      "odds": float(r["odds"]),
                                      "book": str(r.get("book") or "manual")})
                    except Exception:
                        continue
                stored = AUTOPILOT.store.put(mid, clean, str(payload.get("book") or "manual"))
                return self._send(200, {"stored": stored})
            if path == "/api/autopilot/config":
                cfg = AUTOPILOT.save_cfg(payload if isinstance(payload, dict) else {})
                return self._send(200, {"cfg": AUTOPILOT.public_cfg()})
            if path == "/api/autopilot/scan":
                ids = payload.get("match_ids") if isinstance(payload, dict) else None
                def run():
                    AUTOPILOT.scan(ids)
                threading.Thread(target=run, daemon=True).start()
                return self._send(200, {"started": True})
            if path == "/api/notify/test":
                res = NT.send_all((AUTOPILOT.cfg or {}).get("notify"),
                                  "VALEV test — alerts are wired up.")
                return self._send(200, {"result": res or {"none": "no channel configured"}})
            if path == "/api/ocr":
                if not _OCR_OK:
                    if sys.platform.startswith("linux"):
                        fix = ("On the server console run: apt install -y tesseract-ocr "
                               "python3-pil   then: systemctl restart valev")
                    elif sys.platform == "darwin":
                        fix = "Run: brew install tesseract && pip3 install pillow, then relaunch."
                    else:
                        fix = ("Install Tesseract from github.com/UB-Mannheim/tesseract "
                               "(one-time), then restart start-windows.bat.")
                    return self._err("OCR isn't set up on the machine running the engine yet. "
                                     + fix, 501)
                try:
                    return self._send(200, ocr_parse_board(raw))
                except Exception as e:
                    return self._err("Couldn't read that image: %s" % e, 400)
            if path == "/api/logout":
                tok = self._cookie(COOKIE_NAME)
                if tok:
                    SESSIONS.pop(tok, None)
                    _sess_save()
                body = json.dumps({"ok": True}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self._set_session_cookie("", 0)
                self.end_headers()
                self.wfile.write(body)
                return
            body = json.dumps({"error": "unknown route"}).encode()
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except BrokenPipeError:
            pass
        except Exception as e:
            try:
                self._err("%s: %s" % (type(e).__name__, e), 500)
            except Exception:
                pass

    def do_GET(self):
        try:
            if not self._authorized():
                if self.path.startswith("/api/"):
                    return self._err("login required", 401)
                body = self._login_page()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            u = urllib.parse.urlparse(self.path)
            q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            route = u.path.rstrip("/") or "/"

            if route == "/" or route == "/index.html":
                return self._static("index.html")
            if not route.startswith("/api/"):
                return self._static(route.lstrip("/"))

            if route == "/api/state":
                try:
                    with open(os.path.join(CACHE_DIR, "ui_state.json"), "r", encoding="utf-8") as f:
                        return self._send(200, json.load(f))
                except Exception:
                    return self._send(200, {})

            if route == "/api/health":
                net = {"ok": False, "detail": ""}
                try:
                    t0 = time.time()
                    http_get(BASE + "/matches", timeout=8, retries=0)
                    net = {"ok": True, "detail": "vlr.gg reachable in %dms"
                                                 % int((time.time() - t0) * 1000)}
                except Exception as e:
                    net = {"ok": False, "detail": str(e)}
                return self._send(200, {
                    "engine": "VALEV v8.3 local", "python": sys.version.split()[0],
                    "autopilot": {"enabled": bool(AUTOPILOT.cfg.get("enabled")),
                                  "busy": AUTOPILOT.busy,
                                  "scanned_at": AUTOPILOT.state.get("scanned_at"),
                                  "queue": len(AUTOPILOT.state.get("queue") or [])},
                    "auth_enabled": bool(PASSWORD),
                    "ocr_available": _OCR_OK,
                    "ocr_version": _OCR_VER,
                    "ocr_mode": _OCR_MODE,
                    "platform": sys.platform,
                    "uptime_s": int(time.time() - STATE["started"]),
                    "requests_made": STATE["requests_made"],
                    "mb_fetched": round(STATE["bytes_fetched"] / 1e6, 2),
                    "cache_files": len(os.listdir(CACHE_DIR)),
                    "throttle_s": THROTTLE_S,
                    "ssl_insecure_fallback": STATE["ssl_insecure_fallback"],
                    "cloudflare_blocked": STATE["cloudflare_blocked"],
                    "network": net,
                })
            if route == "/api/schedule":
                return self._send(200, get_schedule(int(q.get("pages", 2))))
            if route == "/api/results":
                return self._send(200, get_results(int(q.get("pages", 1))))
            if route == "/api/match":
                if not q.get("id"):
                    return self._err("missing ?id=", 400)
                return self._send(200, get_match(q["id"]))
            if route == "/api/team":
                if not q.get("id"):
                    return self._err("missing ?id=", 400)
                return self._send(200, get_team(q["id"]))
            if route == "/api/team/rounds":
                if not q.get("id"):
                    return self._err("missing ?id=", 400)
                n = max(6, min(int(q.get("n", 12)), 25))
                return self._send(200, get_team_rounds(q["id"], q.get("slug", "x"), n))
            if route == "/api/match/model":
                if not q.get("id"):
                    return self._err("missing ?id=", 400)
                locked = [m.strip().title() for m in (q.get("maps") or "").split(",") if m.strip()]
                return self._send(200, get_match_model(
                    q["id"], locked_maps=locked or None,
                    want_matches=max(6, min(int(q.get("n", 12)), 25)),
                    live=(q.get("live") in ("1", "true", "yes"))))
            if route == "/api/odds":
                if not q.get("match"):
                    return self._err("missing ?match=", 400)
                return self._send(200, AUTOPILOT.store.get(q["match"]))
            if route == "/api/autopilot":
                return self._send(200, {
                    "cfg": AUTOPILOT.public_cfg(),
                    "state": AUTOPILOT.state,
                    "busy": AUTOPILOT.busy,
                    "last_error": AUTOPILOT.last_error,
                })
            if route == "/api/player/search":
                if not q.get("q"):
                    return self._err("missing ?q=", 400)
                return self._send(200, {"results": search_players(q["q"])})
            if route == "/api/player/log":
                if not q.get("id"):
                    return self._err("missing ?id=", 400)
                n = max(6, min(int(q.get("n", 40)), 80))
                return self._send(200, get_player_log(
                    q["id"], q.get("slug", "x"), want_maps=n,
                    max_matches=max(8, min(int(q.get("m", n // 2 + 8)), 40))))
            if route == "/api/cache/clear":
                return self._send(200, {"cleared": cache_clear()})
            if route == "/api/debug/fetch":
                url = q.get("url", "")
                host = urllib.parse.urlparse(url).netloc
                if host not in ("www.vlr.gg", "vlr.gg", "vlrggapi.vercel.app"):
                    return self._err("debug fetch allowed for vlr.gg / vlrggapi only", 400)
                try:
                    t0 = time.time()
                    text = http_get(url)
                    return self._send(200, {"ok": True, "ms": int((time.time() - t0) * 1000),
                                            "bytes": len(text), "head": text[:1500]})
                except Exception as e:
                    return self._send(200, {"ok": False, "error": str(e)})
            return self._err("unknown route " + route, 404)
        except BrokenPipeError:
            pass
        except Exception as e:
            try:
                self._err("%s: %s" % (type(e).__name__, e), 500)
            except Exception:
                pass

    def _static(self, rel):
        rel = rel.replace("..", "").lstrip("/") or "index.html"
        p = os.path.join(PUBLIC_DIR, rel)
        if not os.path.isfile(p):
            return self._err("not found: " + rel, 404)
        ctypes = {".html": "text/html; charset=utf-8", ".js": "text/javascript",
                  ".css": "text/css", ".png": "image/png", ".svg": "image/svg+xml",
                  ".ico": "image/x-icon"}
        ext = os.path.splitext(p)[1].lower()
        with open(p, "rb") as f:
            self._send(200, f.read(), ctypes.get(ext, "application/octet-stream"))

# the background scanner: schedule -> prefetch -> models -> odds join -> alerts
AUTOPILOT = AP.Autopilot({
    "get_schedule": get_schedule,
    "get_match": get_match,
    "get_team_rounds": get_team_rounds,
    "get_player_log": lambda pid, slug, n, m: get_player_log(pid, slug, want_maps=n, max_matches=m),
    "http_get": http_get,
    "cache_dir": CACHE_DIR,
    "odds_store": ODDS_STORE,
    "pinnacle_board": pinnacle_board_cached,
})

def _lan_ip():
    try:
        sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sk.connect(("8.8.8.8", 80))
        ip = sk.getsockname()[0]
        sk.close()
        return ip
    except Exception:
        return None

def main():
    addr = (os.environ.get("VALEV_HOST", "0.0.0.0"), PORT)
    httpd = ThreadingHTTPServer(addr, Handler)
    url = "http://localhost:%d" % PORT
    print("")
    print("  ██╗   ██╗ █████╗ ██╗     ███████╗██╗   ██╗   v8")
    print("  ██║   ██║██╔══██╗██║     ██╔════╝██║   ██║")
    print("  ╚██╗ ██╔╝███████║██║     █████╗  ╚██╗ ██╔╝   local data + market engine")
    print("   ╚████╔╝ ██╔══██║██║     ██╔══╝   ╚████╔╝    real vlr.gg data · rounds · match markets")
    print("    ╚═══╝  ╚═╝  ╚═╝╚══════╝╚══════╝   ╚═══╝    autopilot scanner · no AI in the data path")
    print("")
    print("  Running:  %s" % url)
    lan = _lan_ip()
    if lan:
        print("  Phone:    http://%s:%d   (same Wi-Fi · click Allow if Windows Firewall asks)" % (lan, PORT))
    print("  Cache:    %s" % CACHE_DIR)
    print("  Stop:     Ctrl+C (or close this window)")
    print("")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  bye.")

if __name__ == "__main__":
    main()
