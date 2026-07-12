#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline tests: feed realistic vlr.gg-shaped HTML into the parsers."""
import server as S

FIX_MATCHES = """
<div class="wf-label mod-large"> Mon, July 6, 2026 <span class="wf-tag">Today</span></div>
<div class="wf-card">
<a href="/553101/nrg-vs-karmine-corp-esports-world-cup-2026-gsb" class="wf-module-item match-item mod-color mod-bg-after-striped_purple">
  <div class="match-item-time"> 8:05 PM </div>
  <div class="match-item-vs">
    <div class="match-item-vs-team mod-first">
      <div class="match-item-vs-team-name"><span class="flag mod-us"></span> NRG </div>
      <div class="match-item-vs-team-score js-spoiler"> 1 </div>
    </div>
    <div class="match-item-vs-team">
      <div class="match-item-vs-team-name"><span class="flag mod-eu"></span> Karmine Corp </div>
      <div class="match-item-vs-team-score js-spoiler"> 0 </div>
    </div>
  </div>
  <div class="match-item-eta"><div class="ml mod-live"><div class="ml-status">LIVE</div></div></div>
  <div class="match-item-event text-of">
    <div class="match-item-event-series text-of"> Group Stage&ndash;Decider (B) </div>
    Esports World Cup 2026
  </div>
</a>
</div>
<div class="wf-label mod-large"> Tue, July 7, 2026 </div>
<div class="wf-card">
<a href="/553220/555-vs-yi-jing-challengers-2026-pacific" class="wf-module-item match-item">
  <div class="match-item-time"> 3:00 PM </div>
  <div class="match-item-vs">
    <div class="match-item-vs-team mod-first">
      <div class="match-item-vs-team-name"><span class="flag mod-th"></span> 555 </div>
      <div class="match-item-vs-team-score js-spoiler"> &ndash; </div>
    </div>
    <div class="match-item-vs-team">
      <div class="match-item-vs-team-name"><span class="flag mod-my"></span> Yi-Jing </div>
      <div class="match-item-vs-team-score js-spoiler"> &ndash; </div>
    </div>
  </div>
  <div class="match-item-eta"><div class="ml"><div class="ml-status">Upcoming</div><div class="ml-eta">18h 16m</div></div></div>
  <div class="match-item-event text-of">
    <div class="match-item-event-series text-of"> Main Event&ndash;Upper Semifinals </div>
    Challengers 2026: Pacific Last Chance
  </div>
</a>
</div>
"""

FIX_MATCH_PAGE = """
<a href="/event/2500/esports-world-cup-2026" class="match-header-event">
  <img src="x"><div><div style="font-weight: 700;"> Esports World Cup 2026 </div>
  <div class="match-header-event-series"> Group Stage&ndash;Decider (B) </div></div></a>
<div class="match-header-date">
  <div class="moment-tz-convert" data-moment-format="dddd, MMMM Do" data-utc-ts="2026-07-06 13:05:00"></div>
</div>
<a class="match-header-link wf-link-hover mod-1" href="/team/1034/nrg">
  <div class="match-header-link-name mod-1"><div class="wf-title-med"> NRG </div></div></a>
<div class="match-header-vs-score"><div class="js-spoiler"><span class="match-header-vs-score-winner">2</span><span>:</span><span class="match-header-vs-score-loser">1</span></div></div>
<a class="match-header-link wf-link-hover mod-2" href="/team/8877/karmine-corp">
  <div class="match-header-link-name mod-2"><div class="wf-title-med"> Karmine Corp </div></div></a>
<div class="match-header-vs-note">Final</div>
<div class="match-header-vs-note">Bo3</div>

<div class="vm-stats-game mod-active" data-game-id="all">(combined)</div>

<div class="vm-stats-game " data-game-id="90001">
 <div class="vm-stats-game-header">
  <div class="team"><div class="score mod-win">13</div><div class="team-name">NRG</div></div>
  <div class="map"><div style="x"><span style="position: relative;"> Corrode <span class="picked mod-1"></span></span></div><div class="map-duration">41:22</div></div>
  <div class="team mod-right"><div class="score">9</div></div>
 </div>
 <table class="wf-table-inset mod-overview"><tbody>
  <tr>
   <td class="mod-player"><div><a href="/player/30011/brawk"><div class="text-of">brawk</div><div class="ge-text-light">NRG</div></a></div></td>
   <td class="mod-agents"><div><span class="stats-sq mod-agent small"><img src="/img/vlr/game/agents/neon.png" alt="neon" title="neon"></span></div></td>
   <td class="mod-stat">1.24</td><td class="mod-stat">265</td>
   <td class="mod-stat mod-vlr-kills"><span class="stats-sq"><span class="side mod-side mod-both">22</span><span class="side mod-side mod-t">12</span><span class="side mod-ct">10</span></span></td>
   <td class="mod-stat mod-vlr-deaths"><span class="stats-sq"><span class="side mod-both">/ 14 /</span><span class="side mod-t">/ 8 /</span><span class="side mod-ct">/ 6 /</span></span></td>
   <td class="mod-stat mod-vlr-assists"><span class="stats-sq"><span class="side mod-both">4</span></span></td>
  </tr>
 </tbody></table>
 <table class="wf-table-inset mod-overview"><tbody>
  <tr>
   <td class="mod-player"><div><a href="/player/4004/suygetsu"><div class="text-of">SUYGETSU</div><div class="ge-text-light">KC</div></a></div></td>
   <td class="mod-agents"><div><span class="stats-sq mod-agent small"><img src="/img/vlr/game/agents/cypher.png" alt="cypher"></span></div></td>
   <td class="mod-stat">1.02</td><td class="mod-stat">201</td>
   <td class="mod-stat mod-vlr-kills"><span class="stats-sq"><span class="side mod-side mod-both">16</span></span></td>
   <td class="mod-stat mod-vlr-deaths"><span class="stats-sq"><span class="side mod-both">/ 15 /</span></span></td>
   <td class="mod-stat mod-vlr-assists"><span class="stats-sq"><span class="side mod-both">7</span></span></td>
  </tr>
 </tbody></table>
</div>

<div class="vm-stats-game" data-game-id="90002">
 <div class="vm-stats-game-header">
  <div class="team"><div class="score">7</div></div>
  <div class="map"><div><span style="position: relative;"> Ascent <span class="picked mod-2"></span></span></div></div>
  <div class="team mod-right"><div class="score mod-win">13</div></div>
 </div>
 <table class="wf-table-inset mod-overview"><tbody>
  <tr>
   <td class="mod-player"><div><a href="/player/30011/brawk"><div class="text-of">brawk</div><div class="ge-text-light">NRG</div></a></div></td>
   <td class="mod-agents"><div><span class="stats-sq mod-agent small"><img src="/img/vlr/game/agents/kayo.png" alt="kayo"></span></div></td>
   <td class="mod-stat">0.88</td><td class="mod-stat">180</td>
   <td class="mod-stat mod-vlr-kills"><span class="stats-sq"><span class="side mod-side mod-both">11</span></span></td>
   <td class="mod-stat mod-vlr-deaths"><span class="stats-sq"><span class="side mod-both">/ 16 /</span></span></td>
   <td class="mod-stat mod-vlr-assists"><span class="stats-sq"><span class="side mod-both">9</span></span></td>
  </tr>
 </tbody></table>
</div>
"""

FIX_HISTORY = """
<a href="/553101/nrg-vs-karmine-corp" class="wf-card fc-flex m-item">
 <div class="m-item-event text-of"><div class="text-of" style="font-weight:700">Esports World Cup 2026</div> Group B</div>
 <div class="m-item-team text-of"><span class="m-item-team-name">NRG</span></div>
 <div class="m-item-result mod-win fc-flex"><span>2</span>:<span>1</span></div>
 <div class="m-item-team text-of mod-right"><span class="m-item-team-name">Karmine Corp</span></div>
 <div class="m-item-date"><div>2026/07/06</div> 8:05 PM </div>
</a>
<a href="/552800/nrg-vs-fnatic" class="wf-card fc-flex m-item">
 <div class="m-item-date"><div>2026/07/03</div> 11:00 PM </div>
</a>
"""

FIX_TEAM = """
<div class="team-header-name"><h1 class="wf-title"> NRG </h1></div>
<div class="team-roster-item">
 <a href="/player/30011/brawk"><div class="team-roster-item-name">
  <div class="team-roster-item-name-alias"><i class="flag mod-us"></i> brawk </div>
  <div class="team-roster-item-name-real">Brock Somerhalder</div></div></a></div>
<div class="team-roster-item">
 <a href="/player/30012/mada"><div class="team-roster-item-name">
  <div class="team-roster-item-name-alias"> mada </div></div></a></div>
<div class="team-roster-item">
 <a href="/player/999/coachguy"><div class="team-roster-item-name">
  <div class="team-roster-item-name-alias"> coachguy </div>
  <div class="wf-tag mod-light team-roster-item-name-role"> Head Coach </div></div></a></div>
"""

FIX_SEARCH = """
<a href="/player/29873/aspas" class="search-item wf-module-item">
 <div class="search-item-thumb"><img src="x"></div>
 <div class="search-item-title"> aspas </div>
 <div class="search-item-desc"><span>Erick Santos</span></div>
</a>
"""

def check(name, cond, detail=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else "  -> " + str(detail)))
    return cond

ok = True
rows = S.parse_matches_list(FIX_MATCHES)
ok &= check("matches: count", len(rows) == 2, rows)
ok &= check("matches: live row", rows[0]["status"] == "live" and rows[0]["team1"] == "NRG"
            and rows[0]["team2"] == "Karmine Corp" and rows[0]["id"] == "553101", rows[0])
ok &= check("matches: event text", "Esports World Cup 2026" in rows[0]["event"], rows[0]["event"])
ok &= check("matches: series text", "Decider" in rows[0]["round"], rows[0]["round"])
ok &= check("matches: upcoming eta->ts", rows[1]["status"] == "upcoming"
            and rows[1]["ts"] is not None and rows[1]["eta"] == "18h 16m", rows[1])
ok &= check("matches: date label carried", rows[1]["date_label"] == "Tue, July 7, 2026",
            rows[1]["date_label"])

md = S.parse_match_page(FIX_MATCH_PAGE, "553101")
ok &= check("match: utc ts", md["ts"] == S.utc_str_to_ms("2026-07-06 13:05:00"), md["ts"])
ok &= check("match: teams", [t["name"] for t in md["teams"]] == ["NRG", "Karmine Corp"], md["teams"])
ok &= check("match: team ids", [t["id"] for t in md["teams"]] == ["1034", "8877"], md["teams"])
ok &= check("match: event+series", md["event"] == "Esports World Cup 2026"
            and "Decider" in md["round"], (md["event"], md["round"]))
ok &= check("match: bo", md["bo"] == "Bo3", md["bo"])
ok &= check("match: score", md.get("score") == [2, 1], md.get("score"))
ok &= check("match: two maps (all skipped)", len(md["maps"]) == 2,
            [g["map"] for g in md["maps"]])
g1 = md["maps"][0]
ok &= check("map1: name/rounds", g1["map"] == "Corrode" and g1["rounds"] == 22, g1)
b = next(p for p in g1["players"] if p["name"] == "brawk")
ok &= check("map1: brawk stats", b["kills"] == 22 and b["deaths"] == 14 and b["assists"] == 4
            and b["agent"] == "Neon" and b["team_index"] == 0, b)
s2 = next(p for p in g1["players"] if p["player_id"] == "4004")
ok &= check("map1: opponent side", s2["team_index"] == 1 and s2["kills"] == 16
            and s2["agent"] == "Cypher", s2)
g2 = md["maps"][1]
b2 = next(p for p in g2["players"] if p["player_id"] == "30011")
ok &= check("map2: KAY/O + loss score", b2["agent"] == "KAY/O" and g2["score"] == [7, 13], (b2, g2["score"]))

ok &= check("map picked sides", md["maps"][0].get("picked") == 0 and md["maps"][1].get("picked") == 1,
            [g.get("picked") for g in md["maps"]])
ok &= check("team kills helper", S.team_kills_of(md["maps"][0], 0) == 22 and S.team_kills_of(md["maps"][0], 1) == 16,
            [S.team_kills_of(md["maps"][0], i) for i in (0, 1)])

h = S.parse_player_history(FIX_HISTORY)
ok &= check("history: ids+dates", [x["match_id"] for x in h] == ["553101", "552800"]
            and h[0]["date"] == "2026-07-06", h)

t = S.parse_team_page(FIX_TEAM, "1034")
ok &= check("team: name", t["name"] == "NRG", t["name"])
ok &= check("team: players before staff", [r["name"] for r in t["roster"]][:2] == ["brawk", "mada"]
            and t["roster"][-1]["role"] == "Head Coach", t["roster"])

sr = S.parse_player_search(FIX_SEARCH)
ok &= check("search: aspas", sr and sr[0]["player_id"] == "29873"
            and sr[0]["name"] == "aspas", sr)

ok &= check("eta parse", S.rel_to_ts("1d 2h") is not None and S.rel_to_ts("junk") is None)
ok &= check("agent kayo mapping", S.agent_from_cell('<img src="/agents/kayo.png">') == "KAY/O")

# ── v7.15 OCR token -> board (pure function, no Tesseract needed) ──────────
def tk(t, x, y, conf=90):
    return {"t": t, "x": x, "y": y, "conf": conf}

b = S.ocr_tokens_to_board([
    tk("Player:", 0.05, 10), tk("keiko", 0.12, 10), tk("Total", 0.20, 10), tk("Kills", 0.26, 10),
    tk("Map", 0.05, 40), tk("1", 0.09, 40),
    tk("17.5", 0.10, 70), tk("(1.84/1.81)", 0.40, 70, 83),
])
ok &= check("ocr: glued (1.84/1.81) splits into over/under",
            b["players"] and b["players"][0]["name"] == "keiko"
            and b["players"][0]["lines"][0]["over"] == 1.84
            and b["players"][0]["lines"][0]["under"] == 1.81, b)
ok &= check("ocr: Map 1 header tags the line", b["players"][0]["lines"][0]["mkt"] == 1, b)

b = S.ocr_tokens_to_board([
    tk("Proxh", 0.10, 10),                       # bare-name header (loose rule)
    tk("12,5", 0.10, 40), tk("1,72", 0.40, 40), tk("1,94", 0.60, 40),
])
ok &= check("ocr: comma decimals + loose name row",
            b["players"] and b["players"][0]["name"] == "Proxh"
            and b["players"][0]["lines"][0]["line"] == 12.5
            and b["players"][0]["lines"][0]["over"] == 1.72
            and b["players"][0]["lines"][0]["under"] == 1.94, b)

b = S.ocr_tokens_to_board([
    tk("Maps", 0.05, 10), tk("1-2", 0.11, 10),
    tk("Minny", 0.10, 40),
    tk("29.5", 0.10, 70), tk("O1.90", 0.35, 70), tk("U1.86", 0.55, 70),
])
ok &= check("ocr: Maps 1-2 header + o/u prefixes force sides",
            b["players"][0]["lines"][0]["mkt"] == 12
            and b["players"][0]["lines"][0]["over"] == 1.90
            and b["players"][0]["lines"][0]["under"] == 1.86, b)

# two-column board: left card (bipo 13.5) and right card (mada 16.5) share y
b = S.ocr_tokens_to_board([
    tk("bipo", 0.08, 10), tk("mada", 0.62, 10),
    tk("13.5", 0.06, 40), tk("1.63", 0.16, 40), tk("2.05", 0.28, 40),
    tk("16.5", 0.60, 40), tk("2.07", 0.72, 40), tk("1.62", 0.84, 40),
])
names = {p["name"]: p["lines"][0] for p in b["players"]}
ok &= check("ocr: two-column row splits into two players",
            len(b["players"]) == 2 and "bipo" in names and "mada" in names, b)
ok &= check("ocr: columns keep their own lines and odds",
            names.get("bipo", {}).get("line") == 13.5 and names.get("bipo", {}).get("over") == 1.63
            and names.get("mada", {}).get("line") == 16.5 and names.get("mada", {}).get("under") == 1.62, b)

# both odds on the right half of a wide capture: leftmost price is still Over
b = S.ocr_tokens_to_board([
    tk("skuba", 0.10, 10),
    tk("14.5", 0.55, 40), tk("2.08", 0.70, 40), tk("1.61", 0.85, 40),
])
ok &= check("ocr: over/under by order, not the 0.5 midline",
            b["players"][0]["lines"][0]["over"] == 2.08
            and b["players"][0]["lines"][0]["under"] == 1.61, b)

# misread kill line (10.8) is dropped + reported compactly
b = S.ocr_tokens_to_board([
    tk("keiko", 0.10, 10),
    tk("10.8", 0.10, 40, 40), tk("1.70", 0.40, 40), tk("1.95", 0.60, 40),
])
ok &= check("ocr: illegal .8 line dropped and reported",
            not b["players"] and b["bad_line_values"] == ["10.8"]
            and any("misread" in w for w in b["warnings"]), b)

# book chrome words never become player names
b = S.ocr_tokens_to_board([
    tk("Cash", 0.08, 10), tk("Out", 0.14, 10),
    tk("Minny", 0.10, 40),
    tk("14.5", 0.10, 70), tk("1.84", 0.40, 70), tk("1.81", 0.60, 70),
])
ok &= check("ocr: chrome words skipped, real name wins",
            b["players"] and b["players"][0]["name"] == "Minny", b)


# ── v7.16: schedule/results separation is markup-drift-proof ─────────────────
ok &= check("rel_to_ts: 'ago' is the past, not a countdown",
            S.rel_to_ts("6h 21m ago") is None and S.rel_to_ts("2h 30m") is not None)

FIX_DRIFT = """
<div class="wf-label mod-large"> Thu, July 9, 2026 <span class="wf-tag">Today</span></div>
<div class="wf-card">
<a href="/553400/aaa-vs-bbb-esports-world-cup-2026" class="wf-module-item match-item">
  <div class="match-item-time"> 1:00 PM </div>
  <div class="match-item-vs">
    <div class="match-item-vs-team mod-first">
      <div class="match-item-vs-team-name"> AAA </div>
      <div class="match-item-vs-team-score js-spoiler"> 2 </div></div>
    <div class="match-item-vs-team">
      <div class="match-item-vs-team-name"> BBB </div>
      <div class="match-item-vs-team-score js-spoiler"> 1 </div></div>
  </div>
  <div class="match-item-eta"><div class="ml"><div class="ml-status">Final</div></div></div>
  <div class="match-item-event text-of"><div class="match-item-event-series text-of"> QF </div> Esports World Cup 2026 </div>
</a>
<a href="/553401/ccc-vs-ddd-esports-world-cup-2026" class="wf-module-item match-item">
  <div class="match-item-time"> 2:00 PM </div>
  <div class="match-item-vs">
    <div class="match-item-vs-team mod-first">
      <div class="match-item-vs-team-name"> CCC </div>
      <div class="match-item-vs-team-score js-spoiler"> 2 </div></div>
    <div class="match-item-vs-team">
      <div class="match-item-vs-team-name"> DDD </div>
      <div class="match-item-vs-team-score js-spoiler"> 0 </div></div>
  </div>
  <div class="match-item-eta"><div class="ml"><div class="ml-eta">6h 21m ago</div></div></div>
  <div class="match-item-event text-of"><div class="match-item-event-series text-of"> QF </div> Esports World Cup 2026 </div>
</a>
<a href="/553402/eee-vs-fff-esports-world-cup-2026" class="wf-module-item match-item">
  <div class="match-item-time"> 9:00 PM </div>
  <div class="match-item-vs">
    <div class="match-item-vs-team mod-first">
      <div class="match-item-vs-team-name"> EEE </div>
      <div class="match-item-vs-team-score js-spoiler"> &ndash; </div></div>
    <div class="match-item-vs-team">
      <div class="match-item-vs-team-name"> FFF </div>
      <div class="match-item-vs-team-score js-spoiler"> &ndash; </div></div>
  </div>
  <div class="match-item-eta"><div class="ml"><div class="ml-status">Upcoming</div><div class="ml-eta">7h 2m</div></div></div>
  <div class="match-item-event text-of"><div class="match-item-event-series text-of"> SF </div> Esports World Cup 2026 </div>
</a>
</div>
"""
rows = S.parse_matches_list(FIX_DRIFT, "upcoming")
bym = {r["team1"]: r for r in rows}
ok &= check("drift: 'Final' status -> completed", bym["AAA"]["status"] == "completed", bym.get("AAA"))
ok &= check("drift: 'ago' eta -> completed, no fake countdown",
            bym["CCC"]["status"] == "completed" and bym["CCC"]["ts"] is None, bym.get("CCC"))
ok &= check("drift: scored non-live row never 'upcoming'",
            all(r["status"] != "upcoming" for r in rows if r["score1"] is not None and r["score2"] is not None))
ok &= check("drift: true upcoming untouched",
            bym["EEE"]["status"] == "upcoming" and bym["EEE"]["ts"] is not None, bym.get("EEE"))

# ── v7.16: OCR works with just the tesseract binary (no pytesseract) ─────────
import shutil as _sh
if S._PIL_OK and _sh.which("tesseract"):
    from PIL import Image as _Im, ImageDraw as _Dr, ImageFont as _Ft
    try: _f=_Ft.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",26)
    except Exception: _f=_Ft.load_default()
    _img=_Im.new("RGB",(700,150),(16,18,28)); _d=_Dr.Draw(_img)
    _d.text((30,20),"Minny  Total Kills",font=_f,fill=(230,235,245))
    _d.text((60,70),"14.5",font=_f,fill=(160,168,188))
    _d.text((300,70),"1.84",font=_f,fill=(230,235,245)); _d.text((520,70),"1.81",font=_f,fill=(230,235,245))
    import io as _io
    _buf=_io.BytesIO(); _img.save(_buf,"PNG")
    _was=S._PYTESS_OK
    S._PYTESS_OK=False
    try:
        _b=S.ocr_parse_board(_buf.getvalue())
    finally:
        S._PYTESS_OK=_was
    ok &= check("binary-only OCR path parses a board",
                _b["players"] and _b["players"][0]["name"]=="Minny"
                and _b["players"][0]["lines"][0]["line"]==14.5
                and _b["players"][0]["lines"][0]["over"]==1.84, _b)
else:
    print("SKIP binary-only OCR test (PIL or tesseract binary missing here)")


# ── v7.17: times — vlr data-utc-ts is US Eastern; ETA times snap to 5-min grid ─
import calendar as _c, datetime as _d
_jul = S.utc_str_to_ms("2026-07-09 04:00:00")
ok &= check("time: July attr is EDT (15:00 BKK)",
            _jul == (_c.timegm(_d.datetime(2026,7,9,4,0).timetuple()) + 4*3600) * 1000, _jul)
_jan = S.utc_str_to_ms("2026-01-09 04:00:00")
ok &= check("time: January attr is EST",
            _jan == (_c.timegm(_d.datetime(2026,1,9,4,0).timetuple()) + 5*3600) * 1000, _jan)
_rows = S.parse_matches_list(FIX_DRIFT, "upcoming")
_up = [r for r in _rows if r["status"] == "upcoming"][0]
ok &= check("time: ETA start snapped to 5-min grid (no more 14:59)",
            _up["ts"] is not None and _up["ts"] % 300000 == 0, _up["ts"])

# ── v7.24: deaths/assists markets are tagged, never priced as kills ──────────
b = S.ocr_tokens_to_board([
    tk("Player", 0.05, 20), tk("Ethan", 0.14, 20), tk("Total", 0.24, 20), tk("Deaths", 0.32, 20),
    tk("15.5", 0.10, 60), tk("1.93", 0.40, 60), tk("1.74", 0.60, 60),
    tk("Player", 0.05, 120), tk("keiko", 0.14, 120), tk("Total", 0.24, 120), tk("Kills", 0.32, 120),
    tk("16.5", 0.10, 160), tk("1.60", 0.40, 160), tk("2.12", 0.60, 160),
])
_eth = [p for p in b["players"] if p["name"] == "Ethan"]
_kei = [p for p in b["players"] if p["name"] == "keiko"]
ok &= check("ocr: deaths market tagged", _eth and _eth[0]["lines"][0].get("stat") == "deaths", b)
ok &= check("ocr: kills market has no stat tag", _kei and "stat" not in _kei[0]["lines"][0], b)
print("\n" + ("ALL PARSER TESTS PASSED" if ok else "SOME TESTS FAILED"))
import sys as _s
_s.exit(0 if ok else 1)
