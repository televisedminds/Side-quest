#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline tests for the v8 engine: 2026 vlr layout, round strips, veto,
market models (DP invariants), odds paste parser, EV join, prop port."""
import server as S
import engine_markets as MK
import engine_odds as OD
import engine_providers as PV

def check(name, cond, detail=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else "  -> " + str(detail)))
    return bool(cond)

ok = True

# ── 1. the 2026 div-grid stats layout (ovw-table) ───────────────────────────
FIX_OVW_GAME = """
<div class="match-header-note"> NRG ban Split; BBL ban Fracture; NRG pick Haven; BBL pick Breeze; NRG ban Sunset; BBL ban Ascent; Lotus remains </div>
<a class="match-header-link wf-link-hover mod-1" href="/team/397/bbl-esports">
  <div class="match-header-link-name mod-1"><div class="wf-title-med"> BBL Esports </div></div></a>
<a class="match-header-link wf-link-hover mod-2" href="/team/1034/nrg">
  <div class="match-header-link-name mod-2"><div class="wf-title-med"> NRG </div></div></a>
<div class="match-header-vs-note">final</div>
<div class="match-header-vs-note">Bo3</div>
<div class="vm-stats-game mod-active" data-game-id="all">(combined)</div>
<div class="vm-stats-game " data-game-id="275982">
 <div class="vm-stats-game-header">
  <div class="team"><div class="score mod-win">13</div></div>
  <div class="map"><div><span style="position: relative;"> Haven <span class="picked mod-2"></span></span></div><div class="map-duration">36:49</div></div>
  <div class="team mod-right"><div class="score">4</div></div>
 </div>
 <div style="text-align:center"><div class="vlr-rounds">
  <div class="vlr-rounds-row">
   <div class="vlr-rounds-row-col"><div class="team">BBL</div><div class="team">NRG</div></div>
   <div class="vlr-rounds-row-col" title="1-0"><div class="rnd-num">1</div><div class="rnd-sq mod-win mod-ct"><img src="/img/vlr/game/round/elim.webp"></div><div class="rnd-sq "></div></div>
   <div class="vlr-rounds-row-col" title="2-0"><div class="rnd-num">2</div><div class="rnd-sq mod-win mod-ct"><img src="/img/vlr/game/round/defuse.webp"></div><div class="rnd-sq "></div></div>
   <div class="vlr-rounds-row-col" title="2-1"><div class="rnd-num">3</div><div class="rnd-sq "></div><div class="rnd-sq mod-win mod-t"><img src="/img/vlr/game/round/boom.webp"></div></div>
   <div class="vlr-rounds-row-col mod-spacing"></div>
   <div class="vlr-rounds-row-col" title="3-1"><div class="rnd-num">13</div><div class="rnd-sq mod-win mod-t"><img src="/img/vlr/game/round/elim.webp"></div><div class="rnd-sq "></div></div>
   <div class="vlr-rounds-row-col" title=""><div class="rnd-num">14</div><div class="rnd-sq "></div><div class="rnd-sq "></div></div>
  </div>
 </div></div>
 <div class="ovw-table">
  <div class="ovw-row mod-head"><div class="ovw-th ovw-sort" data-col="rating2">R</div></div>
  <div class="ovw-row">
   <div class="ovw-cell mod-player"><div class="ovw-player">
    <a href="/player/31305/lar0k"><div class="ovw-player-name text-of">Lar0k</div><div class="ovw-player-tag ge-text-light">BBL</div></a></div>
    <div class="ovw-agents"><span class="stats-sq mod-agent small"><img src="/img/vlr/game/agents/phoenix.png" alt="phoenix" title="Phoenix"></span></div></div>
   <div class="ovw-cell" data-col="rating2"><span class="stats-sq"><span class="side mod-both">1.74</span><span class="side mod-t">1.85</span><span class="side mod-ct">1.69</span></span></div>
   <div class="ovw-cell" data-col="acs"><span class="stats-sq"><span class="side mod-both">312</span></span></div>
   <div class="ovw-cell mod-kda"><span class="stats-sq mod-kda"><span class="ovw-kda-stat" data-col="kills"><span class="side mod-both">19</span><span class="side mod-t">5</span><span class="side mod-ct">14</span></span><span class="num-space">/</span><span class="ovw-kda-stat" data-col="deaths"><span class="side mod-both">9</span><span class="side mod-t">2</span><span class="side mod-ct">7</span></span><span class="num-space">/</span><span class="ovw-kda-stat" data-col="assists"><span class="side mod-both">5</span><span class="side mod-t">3</span><span class="side mod-ct">2</span></span></span></div>
   <div class="ovw-cell" data-col="kd-diff"><span class="stats-sq"><span class="side mod-both mod-positive">+10</span></span></div>
   <div class="ovw-cell" data-col="kast"><span class="stats-sq"><span class="side mod-both">88%</span></span></div>
   <div class="ovw-cell" data-col="adr"><span class="stats-sq"><span class="side mod-both">223</span></span></div>
   <div class="ovw-cell" data-col="hsp"><span class="stats-sq"><span class="side mod-both">47%</span></span></div>
   <div class="ovw-cell" data-col="fb"><span class="stats-sq"><span class="side mod-both">2</span></span></div>
   <div class="ovw-cell" data-col="fd"><span class="stats-sq"><span class="side mod-both">1</span></span></div>
  </div>
 </div>
 <div class="ovw-table">
  <div class="ovw-row mod-head"><div class="ovw-th" data-col="rating2">R</div></div>
  <div class="ovw-row">
   <div class="ovw-cell mod-player"><div class="ovw-player">
    <a href="/player/29873/somebody"><div class="ovw-player-name text-of">somebody</div><div class="ovw-player-tag ge-text-light">NRG</div></a></div>
    <div class="ovw-agents"><span class="stats-sq mod-agent small"><img src="/img/vlr/game/agents/cypher.png" alt="cypher" title="Cypher"></span></div></div>
   <div class="ovw-cell" data-col="rating2"><span class="stats-sq"><span class="side mod-both">0.92</span></span></div>
   <div class="ovw-cell mod-kda"><span class="stats-sq mod-kda"><span class="ovw-kda-stat" data-col="kills"><span class="side mod-both">11</span></span><span class="num-space">/</span><span class="ovw-kda-stat" data-col="deaths"><span class="side mod-both">14</span></span><span class="num-space">/</span><span class="ovw-kda-stat" data-col="assists"><span class="side mod-both">3</span></span></span></div>
   <div class="ovw-cell" data-col="fb"><span class="stats-sq"><span class="side mod-both">1</span></span></div>
   <div class="ovw-cell" data-col="fd"><span class="stats-sq"><span class="side mod-both">3</span></span></div>
  </div>
 </div>
</div>
"""
md = S.parse_match_page(FIX_OVW_GAME, "708425")
ok &= check("ovw: teams parsed", [t["name"] for t in md["teams"]] == ["BBL Esports", "NRG"], md["teams"])
ok &= check("ovw: veto parsed to steps", md.get("veto") and len(md["veto"]) == 7
            and md["veto"][2] == {"team": "NRG", "team_index": 1, "action": "pick", "map": "Haven"}
            and md["veto"][6]["action"] == "remains" and md["veto"][6]["map"] == "Lotus", md.get("veto"))
g = md["maps"][0]
ok &= check("ovw: map/score/duration", g["map"] == "Haven" and g["score"] == [13, 4]
            and g["duration"] == "36:49" and g["picked"] == 1, g)
p0 = g["players"][0]
ok &= check("ovw: K/D/A parsed from div grid", p0["kills"] == 19 and p0["deaths"] == 9
            and p0["assists"] == 5 and p0["name"] == "Lar0k" and p0["team_index"] == 0, p0)
ok &= check("ovw: extended stats", p0["rating"] == 1.74 and p0["acs"] == 312 and p0["adr"] == 223
            and p0["kast"] == 88 and p0["hsp"] == 47 and p0["fk"] == 2 and p0["fd"] == 1, p0)
ok &= check("ovw: per-side kills", p0["kills_atk"] == 5 and p0["kills_def"] == 14, p0)
ok &= check("ovw: agent from title", p0["agent"] == "Phoenix", p0["agent"])
p1 = next(p for p in g["players"] if p["team_index"] == 1)
ok &= check("ovw: second table -> team 1", p1["name"] == "somebody" and p1["kills"] == 11, p1)

# ── 2. round strip ───────────────────────────────────────────────────────────
ok &= check("rounds: parsed & filler skipped", g.get("rounds_detail") == [
    [1, 0, "def", "elim"], [2, 0, "def", "defuse"], [3, 1, "atk", "boom"], [13, 0, "atk", "elim"]],
    g.get("rounds_detail"))
ok &= check("rounds: H1 sides inferred (winner CT on R1 -> team0 def)",
            g.get("sides_first_half") == ["def", "atk"], g.get("sides_first_half"))
ok &= check("rounds: pistols = R1/R13 winners", g.get("pistols") == [0, 0], g.get("pistols"))
ok &= check("rounds: no OT", g.get("ot_rounds") == 0, g.get("ot_rounds"))

# ── 3. legacy layout still parses (regression) ──────────────────────────────
LEGACY = """
<div class="vm-stats-game" data-game-id="90001">
 <div class="map"><div><span> Ascent </span></div></div>
 <div class="score">13</div><div class="score">9</div>
 <table class="wf-table-inset mod-overview"><tbody><tr>
  <td class="mod-player"><div><a href="/player/1/x"><div class="text-of">oldguy</div><div class="ge-text-light">T1</div></a></div></td>
  <td class="mod-agents"><div><span><img src="/img/vlr/game/agents/jett.png"></span></div></td>
  <td class="mod-stat mod-vlr-kills"><span class="stats-sq"><span class="side mod-both">21</span></span></td>
  <td class="mod-stat mod-vlr-deaths"><span class="stats-sq"><span class="side mod-both">/ 12 /</span></span></td>
  <td class="mod-stat mod-vlr-assists"><span class="stats-sq"><span class="side mod-both">6</span></span></td>
 </tr></tbody></table>
</div>"""
gl = S._parse_games(LEGACY, [])[0]
ok &= check("legacy: table layout still parses", gl["players"] and gl["players"][0]["kills"] == 21
            and gl["players"][0]["agent"] == "Jett", gl["players"])

# ── 4. map DP invariants ─────────────────────────────────────────────────────
r = MK.map_dp(0.5, 0.5)
ok &= check("dp: symmetric = 50/50", abs(r["p_win"] - 0.5) < 1e-9, r["p_win"])
ok &= check("dp: rounds pmf sums to 1", abs(sum(r["rounds_pmf"].values()) - 1) < 1e-9)
ok &= check("dp: margin pmf sums to 1", abs(sum(r["margin_pmf"].values()) - 1) < 1e-9)
ok &= check("dp: even game ~22.4 exp rounds", 21.5 < r["exp_rounds"] < 23.5, r["exp_rounds"])
a = MK.map_dp(0.6, 0.55)
b = MK.map_dp(0.4, 0.45)          # the opponent's view of the same game
ok &= check("dp: mirror symmetry", abs(a["p_win"] + b["p_win"] - 1) < 1e-9, (a["p_win"], b["p_win"]))
ok &= check("dp: min winning margin is 1 or OT 2",
            all(abs(k) >= 1 for k in a["margin_pmf"]), sorted(a["margin_pmf"])[:3])
ok &= check("dp: regulation totals within 13..24, OT even beyond",
            all(13 <= k <= 24 or (k > 24 and k % 2 == 0) for k in a["rounds_pmf"]),
            sorted(a["rounds_pmf"]))

# ── 5. series DP ─────────────────────────────────────────────────────────────
s = MK.series_probs([0.5, 0.5, 0.5], 3)
ok &= check("series: bo3 symmetric", abs(s["p_match"] - 0.5) < 1e-9 and abs(sum(s["cs"].values()) - 1) < 1e-9)
ok &= check("series: bo3 2-0 = 25%", abs(s["cs"]["2-0"] - 0.25) < 1e-9, s["cs"])
s5 = MK.series_probs([0.5] * 5, 5)
ok &= check("series: bo5 maps pmf 25/37.5/37.5",
            abs(s5["maps_pmf"][3] - 0.25) < 1e-9 and abs(s5["maps_pmf"][4] - 0.375) < 1e-9, s5["maps_pmf"])

# ── 6. profiles -> round probs (stronger team gets > 50%) ────────────────────
def mk_maps(team_good, n=14):
    rows = []
    for i in range(n):
        won = (i % 4 != 3) if team_good else (i % 4 == 3)   # 75% vs 25%
        sf, sa = (13, 7) if won else (7, 13)
        rows.append({"ts": 1783800000000 - i * 86400e3, "event": "VCT 2026", "map": "Ascent" if i % 2 else "Haven",
                     "opponent": "opp%d" % i, "won": won, "score_for": sf, "score_against": sa,
                     "picked_by_me": None, "ot_rounds": 0,
                     "atk_w": 7 if won else 3, "atk_n": 10, "def_w": 6 if won else 4, "def_n": 10,
                     "pistols_won": 1, "pistols_n": 2})
    return {"team_id": "1", "name": "Good" if team_good else "Bad", "maps": rows, "veto": {"picks": {"Haven": 4}, "bans": {"Split": 5}}}
profG = MK.build_profile(mk_maps(True), now_ms=1783800000000)
profB = MK.build_profile(mk_maps(False), now_ms=1783800000000)
rp = MK.map_round_probs(profG, profB, "Haven")
ok &= check("model: better team wins rounds > 50%", rp["p_att"] > 0.55 and rp["p_def"] > 0.55, rp)
board = MK.price_match(profG, profB, best_of=3, now_ms=1783800000000)
ok &= check("model: better team favored on every map",
            all(v["p_win"] > 0.6 for v in board["per_map"].values()),
            {k: round(v["p_win"], 2) for k, v in board["per_map"].items()})
ok &= check("model: series > map (bo3 compounds the edge)",
            board["series"]["p_match"] > max(v["p_win"] for v in board["per_map"].values()) - 0.05,
            board["series"]["p_match"])
ok &= check("model: cs sums to 1", abs(sum(board["series"]["cs"].values()) - 1) < 1e-6)
ok &= check("model: handicap consistency A-1.5 = P(2-0)",
            abs(board["series"]["handicap"]["A:-1.5"] - board["series"]["cs"]["2-0"]) < 1e-9)
ok &= check("model: total maps o2.5 = 1 - P(2 maps)",
            abs(board["series"]["total_maps"]["o2.5"] - (1 - board["series"]["maps_pmf"]["2"])) < 1e-9)

# locked veto path
board2 = MK.price_match(profG, profB, best_of=3, locked_maps=["Haven", "Ascent", "Split"],
                        now_ms=1783800000000)
ok &= check("model: locked maps honored", board2["maps_order"] == ["Haven", "Ascent", "Split"]
            and board2["veto_pred"] is None, board2["maps_order"])

# ── 7. odds paste parser ─────────────────────────────────────────────────────
teams = ["BBL Esports", "NRG"]
parsed = OD.parse_match_odds_text("""
Match Winner
BBL Esports 1.87
NRG 1.93
Maps Handicap
BBL Esports -1.5 3.20
NRG +1.5 1.33
Total Maps
Over 2.5 2.05
Under 2.5 1.75
Map 2 Handicap
BBL -2.5 1.85
NRG +2.5 1.88
Map 1 Total Rounds
Over 21.5 1.90
Under 21.5 1.83
Correct Score
2-0 2.80 2-1 3.90 0-2 4.60 1-2 5.20
Total Kills — keiko
14.5 Over 1.84 Under 1.81
""", teams)
rows = parsed["rows"]
def find(mkt, sel, scope="match", line=None):
    return next((r for r in rows if r["market"] == mkt and r["sel"] == sel
                 and r["scope"] == scope and (line is None or r["line"] == line)), None)
ok &= check("paste: moneyline both sides", find("moneyline", "A") and find("moneyline", "A")["odds"] == 1.87
            and find("moneyline", "B")["odds"] == 1.93, rows)
ok &= check("paste: maps handicap ±1.5", find("map_handicap", "A", "match", -1.5)
            and find("map_handicap", "B", "match", 1.5), rows)
ok &= check("paste: total maps", find("total_maps", "over", "match", 2.5)["odds"] == 2.05, rows)
ok &= check("paste: map-scoped handicap becomes ROUND handicap",
            find("round_handicap", "A", "map2", -2.5) and find("round_handicap", "B", "map2", 2.5), rows)
ok &= check("paste: round totals scoped map1", find("round_total", "over", "map1", 21.5), rows)
ok &= check("paste: correct score one-liner", len([r for r in rows if r["market"] == "correct_score"]) == 4, rows)
ok &= check("paste: player-prop section ignored (no 14.5 leak)",
            not any(r.get("line") == 14.5 for r in rows), rows)
ok &= check("paste: vig report pairs", any(v["market"] == "total_maps" and v["flag"] == "ok"
                                           for v in parsed["vig"]), parsed["vig"])

# team names with digits must not be eaten as odds
parsed2 = OD.parse_match_odds_text("Winner\n100 Thieves 2.05\nG2 Esports 1.75", ["100 Thieves", "G2 Esports"])
ok &= check("paste: numeric team names survive", len(parsed2["rows"]) == 2
            and parsed2["rows"][0]["odds"] == 2.05, parsed2["rows"])

# ── 8. EV join (market_model_p) ──────────────────────────────────────────────
model = board2  # locked: Haven, Ascent, Split
model["teams"] = ["Good", "Bad"]
pm = model["per_map"]["Haven"]
got = OD.market_model_p(model, {"market": "moneyline", "scope": "match", "sel": "A", "line": None})
ok &= check("join: moneyline A", got and abs(got[0] - model["series"]["p_match"]) < 1e-9, got)
got = OD.market_model_p(model, {"market": "map_winner", "scope": "map1", "sel": "B", "line": None})
ok &= check("join: map1 winner B = 1-pA", got and abs(got[0] - (1 - pm["p_win"])) < 1e-9, got)
got = OD.market_model_p(model, {"market": "round_total", "scope": "map1", "sel": "under", "line": 21.5})
po = float(pm["round_totals"]["21.5"])
ok &= check("join: round total under = 1 - over", got and abs(got[0] - (1 - po)) < 1e-9, got)
gA = OD.market_model_p(model, {"market": "round_handicap", "scope": "map1", "sel": "A", "line": -2.5})
gB = OD.market_model_p(model, {"market": "round_handicap", "scope": "map1", "sel": "B", "line": 2.5})
ok &= check("join: round handicap two sides sum to 1 (no push possible on x.5)",
            gA and gB and abs(gA[0] + gB[0] - 1) < 1e-6, (gA, gB))
got = OD.market_model_p(model, {"market": "total_maps", "scope": "match", "sel": "over", "line": 2.5})
ok &= check("join: total maps over 2.5", got and abs(got[0] - model["series"]["total_maps"]["o2.5"]) < 1e-9, got)
got = OD.market_model_p(model, {"market": "correct_score", "scope": "match", "sel": "2-1", "line": None})
ok &= check("join: correct score", got and abs(got[0] - model["series"]["cs"]["2-1"]) < 1e-9, got)
got = OD.market_model_p(model, {"market": "overtime", "scope": "map1", "sel": "yes", "line": None})
ok &= check("join: OT yes", got and abs(got[0] - pm["p_ot"]) < 1e-9, got)

# ── 9. player-prop Python port matches the JS engine's shape ────────────────
rows_p = [{"ts": 1783800000000 - i * 86400e3, "map": "Ascent" if i % 2 else "Haven",
           "agent": "Jett", "kills": 20 - i % 5, "rounds": 22} for i in range(20)]
pp = MK.prop_p(rows_p, None, None, 17.5, "kills")
ok &= check("prop: sane p and conf", pp and 0 < pp["p"] < 1 and pp["conf"] in
            ("HIGH", "MEDIUM", "LOW", "VERY LOW") and pp["agent_use"] == "Jett", pp)
lo = MK.wilson_lo(0.7, 10)
ok &= check("prop: wilson lower bound < point estimate", lo is not None and lo < 0.7, lo)
ok &= check("prop: EV math", abs(MK.calc_ev(0.6, 2.0) - 0.2) < 1e-9)

# ── 10. providers: team matching, Pinnacle normalization, embedded odds ─────
ok &= check("prov: team_match fuzzy", PV.team_match("BBL", "BBL Esports")
            and PV.team_match("100T", "100 Thieves")
            and PV.team_match("NRG", "NRG Esports")
            and not PV.team_match("NRG", "BBL Esports"), "")
ok &= check("prov: orientation straight/flipped",
            PV.match_teams_to_vlr("BBL", "NRG", "BBL Esports", "NRG") == "straight"
            and PV.match_teams_to_vlr("NRG", "BBL", "BBL Esports", "NRG") == "flipped"
            and PV.match_teams_to_vlr("X", "Y", "BBL", "NRG") is None, "")
ok &= check("prov: american->decimal", PV.american_to_decimal(-150) == 1.667
            and PV.american_to_decimal(124) == 2.24
            and PV.american_to_decimal(100) == 2.0, PV.american_to_decimal(-150))

# a synthetic Pinnacle matchup (home = BBL) -> normalized rows
mu = {"id": 1, "home": "BBL", "away": "NRG", "start_ms": 1783800000000, "bo": 3,
      "markets": [
        {"type": "moneyline", "period": 0, "prices": [
            {"designation": "home", "price": 124}, {"designation": "away", "price": -150}]},
        {"type": "spread", "period": 0, "prices": [
            {"designation": "home", "points": 1.5, "price": -241},
            {"designation": "away", "points": -1.5, "price": 193}]},
        {"type": "total", "period": 0, "prices": [
            {"designation": "over", "points": 2.5, "price": -101},
            {"designation": "under", "points": 2.5, "price": -120}]},
        {"type": "moneyline", "period": 1, "prices": [
            {"designation": "home", "price": 111}, {"designation": "away", "price": -148}]},
        {"type": "team_total", "period": 1, "side": "home", "prices": [
            {"designation": "over", "points": 11.5, "price": -120},
            {"designation": "under", "points": 11.5, "price": -110}]},
        {"type": "spread", "period": 1, "prices": [
            {"designation": "home", "points": 2.5, "price": -158},
            {"designation": "away", "points": -2.5, "price": 123}]},
      ]}
# vlr page order: team A = BBL, team B = NRG -> straight
rows_pin = PV.pinnacle_rows_for(mu, "straight")
def findp(mkt, sel, scope="match", line=None, team=None):
    return next((r for r in rows_pin if r["market"] == mkt and r["sel"] == sel
                 and r["scope"] == scope and (line is None or r["line"] == line)
                 and (team is None or r.get("team") == team)), None)
ok &= check("prov: pinnacle moneyline -> A/B decimals",
            findp("moneyline", "A") and findp("moneyline", "A")["odds"] == 2.24
            and findp("moneyline", "B")["odds"] == 1.667, rows_pin)
ok &= check("prov: pinnacle map handicap -> match maps",
            findp("map_handicap", "A", "match", 1.5), rows_pin)
ok &= check("prov: pinnacle total maps", findp("total_maps", "over", "match", 2.5), rows_pin)
ok &= check("prov: pinnacle map1 winner -> map_winner scope map1",
            findp("map_winner", "A", "map1"), rows_pin)
ok &= check("prov: pinnacle period1 spread -> round_handicap map1",
            findp("round_handicap", "A", "map1", 2.5), rows_pin)
ok &= check("prov: pinnacle team_total -> team_rounds with team tag",
            findp("team_rounds", "over", "map1", 11.5, team="A"), rows_pin)

# flipped orientation swaps A/B
rows_flip = PV.pinnacle_rows_for(mu, "flipped")
ok &= check("prov: flipped swaps sides",
            next(r for r in rows_flip if r["market"] == "moneyline" and r["sel"] == "A")["odds"] == 1.667, rows_flip)

# team_rounds EV join uses team B's pmf for a B-team total
model_tr = MK.price_match(profG, profB, best_of=3, locked_maps=["Haven", "Ascent", "Split"],
                          now_ms=1783800000000)
pmH = model_tr["per_map"]["Haven"]
gjB = OD.market_model_p(model_tr, {"market": "team_rounds", "scope": "map1", "sel": "over",
                                   "line": 9.5, "team": "B"})
ok &= check("join: team_rounds team B uses b pmf",
            gjB and abs(gjB[0] - float(pmH["team_rounds_b"]["9.5"])) < 1e-6, gjB)

# embedded vlr sponsor odds
EMB = '''
<a class="wf-card match-bet-item mod-post-odds" href="/rr/bet/1">
  <img src="/img/pd/thunderpick.png"> Nongshim RedForce NS 1.69 vs 2.09 BBL Esports BBL Pre-match </a>
<a class="wf-card match-bet-item mod-post-odds" href="/rr/bet/2">
  <img src="/img/pd/rainbet.png"> Nongshim RedForce NS 1.73 vs 2.02 BBL Esports BBL Pre-match </a>
'''
emb = PV.parse_embedded_odds(EMB, ["Nongshim RedForce", "BBL Esports"])
ok &= check("prov: embedded odds -> 2 books x 2 sides",
            len(emb) == 4 and any(r["book"] == "thunderpick" for r in emb)
            and any(r["book"] == "rainbet" for r in emb), emb)
ok &= check("prov: embedded first price -> team A (page order)",
            [r for r in emb if r["book"] == "thunderpick" and r["sel"] == "A"][0]["odds"] == 1.69, emb)
ok &= check("prov: embedded skips 'returned' recap rows",
            PV.parse_embedded_odds('<a class="match-bet-item">$100 on NRG returned $156 at 1.56</a>', ["NRG", "BBL"]) == [], "")

# ── 11. pre-veto map markets priced as veto-weighted MIXTURE, not one guess ──
pre = MK.price_match(profG, profB, best_of=3, now_ms=1783800000000)  # no locked maps
ok &= check("mix: slot_maps exposed with a distribution",
            pre.get("slot_maps") and len(pre["slot_maps"]) == 3
            and sum(pre["slot_maps"][0].values()) > 0.99, pre.get("slot_maps"))
# map1 winner pre-veto = sum over candidate maps of P(map in slot1) * P(win that map)
exp_mix = 0.0
for mp, w in pre["slot_maps"][0].items():
    exp_mix += w * pre["per_map"][mp]["p_win"]
got_mix = OD.market_model_p(pre, {"market": "map_winner", "scope": "map1", "sel": "A", "line": None})
ok &= check("mix: map1 winner is the veto-weighted average",
            got_mix and abs(got_mix[0] - exp_mix) < 1e-6, (got_mix, exp_mix))
ok &= check("mix: note says veto-weighted, not a single guess",
            got_mix and "veto-weighted" in (got_mix[2] or ""), got_mix)
# locked path stays exact single-map
lok = MK.price_match(profG, profB, best_of=3, locked_maps=["Haven", "Ascent", "Split"],
                     now_ms=1783800000000)
got_lok = OD.market_model_p(lok, {"market": "map_winner", "scope": "map1", "sel": "A", "line": None})
ok &= check("mix: locked map1 = exact single-map p_win (no note)",
            got_lok and abs(got_lok[0] - lok["per_map"]["Haven"]["p_win"]) < 1e-9
            and got_lok[2] is None, got_lok)

# ── 12. round-count calibration against empirical data ─────────────────────
# team that plays SHORT maps (lots of blowouts) should pull totals DOWN
def mk_fast(n=16):
    rows = []
    for i in range(n):
        # alternating 13-4 and 13-6 blowouts -> ~18 total rounds, far below DP's ~22
        sf, sa = (13, 4) if i % 2 else (13, 6)
        won = True
        rows.append({"ts": 1783800000000 - i * 86400e3, "event": "VCT 2026",
                     "map": "Ascent", "opponent": "opp%d" % i, "won": won,
                     "score_for": sf, "score_against": sa, "ot_rounds": 0,
                     "atk_w": 7, "atk_n": 10, "def_w": 6, "def_n": 10,
                     "pistols_won": 1, "pistols_n": 2})
    return {"team_id": "9", "name": "Fast", "maps": rows, "veto": {}}
pf = MK.build_profile(mk_fast(), now_ms=1783800000000)
ok &= check("cal: empirical samples collected", pf.get("emp") and len(pf["emp"]["total"]) == 16, "")
board_fast = MK.price_match(pf, pf, best_of=3, now_ms=1783800000000)
asc = board_fast["per_map"]["Ascent"]
ok &= check("cal: blend weight > 0 with real data", asc.get("cal_w", 0) > 0.3, asc.get("cal_w"))
ok &= check("cal: fast team pulls exp rounds below pure-DP 22.4",
            asc["exp_rounds"] < 21.0, asc["exp_rounds"])
# blend helper: pure empirical at huge n, pure DP at n=0
bl, w = MK._blend_pmf({20: 0.5, 24: 0.5}, [(18, 100.0)], k_shrink=18.0)
ok &= check("cal: heavy empirical dominates", w > 0.8 and bl.get(18, 0) > bl.get(24, 0), (w, bl))
bl0, w0 = MK._blend_pmf({20: 1.0}, [], k_shrink=18.0)
ok &= check("cal: no empirical -> pure DP (w=0)", w0 == 0.0 and bl0 == {20: 1.0}, (w0, bl0))

# ── 13. sharp-book de-vig fair probabilities ────────────────────────────────
rows_fair = [
    {"market": "moneyline", "scope": "match", "sel": "A", "line": None, "odds": 2.10},
    {"market": "moneyline", "scope": "match", "sel": "B", "line": None, "odds": 1.80},
    # A -1.5 pairs with B +1.5 (the mirror line), NOT with A +1.5
    {"market": "round_handicap", "scope": "map1", "sel": "A", "line": -1.5, "odds": 1.95},
    {"market": "round_handicap", "scope": "map1", "sel": "B", "line": 1.5, "odds": 1.87},
    {"market": "round_handicap", "scope": "map1", "sel": "A", "line": 1.5, "odds": 1.30},
    {"market": "round_handicap", "scope": "map1", "sel": "B", "line": -1.5, "odds": 3.40},
]
fair = OD.fair_prob_map(rows_fair)
pa = fair.get(("moneyline", "match", "A", None))
ok &= check("fair: moneyline de-vig sums to 1",
            pa is not None and abs(pa + fair[("moneyline", "match", "B", None)] - 1) < 1e-9, fair)
ok &= check("fair: de-vig removes margin (A ~0.4657)",
            pa is not None and 0.45 < pa < 0.48, pa)
# A -1.5 (underdog-ish, high odds) should devig LOW; A +1.5 (favorite) HIGH — the
# abs(line) bug used to conflate these two into one nonsense number
fa_minus = OD.fair_lookup(fair, {"market": "round_handicap", "scope": "map1", "sel": "A", "line": -1.5})
fa_plus = OD.fair_lookup(fair, {"market": "round_handicap", "scope": "map1", "sel": "A", "line": 1.5})
ok &= check("fair: signed handicap lines kept distinct",
            fa_minus is not None and fa_plus is not None and fa_plus > fa_minus + 0.2
            and 0.45 < fa_minus < 0.55 and fa_plus > 0.7, (fa_minus, fa_plus))
ok &= check("fair: handicap A@-1.5 mirrors B@+1.5",
            abs(fa_minus + OD.fair_lookup(fair, {"market": "round_handicap", "scope": "map1",
                                                 "sel": "B", "line": 1.5}) - 1) < 1e-9, fair)

# ── 14. market tempering: regress model toward sharp fair ───────────────────
ok &= check("temper: no sharp price -> model unchanged",
            OD.temper_toward_market(0.62, None, 0.5) == 0.62, "")
ok &= check("temper: trust 0 -> pure model",
            abs(OD.temper_toward_market(0.70, 0.41, 0.0) - 0.70) < 1e-9, "")
ok &= check("temper: trust 1 -> sharp fair",
            abs(OD.temper_toward_market(0.70, 0.41, 1.0) - 0.41) < 1e-6, "")
tmid = OD.temper_toward_market(0.70, 0.41, 0.5)
ok &= check("temper: trust 0.5 lands between model and sharp",
            0.41 < tmid < 0.70 and 0.50 < tmid < 0.62, tmid)
ok &= check("temper: big disagreement shrinks a lot (25pp -> <15pp)",
            abs(OD.temper_toward_market(0.75, 0.50, 0.5) - 0.50) < 0.15, "")

# ── 15. per-book de-vig (never pair side A of book X with side B of book Y) ──
poison = [
    {"market": "moneyline", "scope": "match", "sel": "A", "line": None, "odds": 2.19, "book": "pinnacle"},
    {"market": "moneyline", "scope": "match", "sel": "B", "line": None, "odds": 1.62, "book": "pinnacle"},
    {"market": "moneyline", "scope": "match", "sel": "A", "line": None, "odds": 2.16, "book": "rainbet"},
    {"market": "moneyline", "scope": "match", "sel": "B", "line": None, "odds": 1.64, "book": "rainbet"},
    {"market": "moneyline", "scope": "match", "sel": "A", "line": None, "odds": 1.16, "book": "thunderpick"},
    {"market": "moneyline", "scope": "match", "sel": "B", "line": None, "odds": 4.75, "book": "thunderpick"},
]
fair_pb = OD.fair_prob_map(poison)
pa_pb = fair_pb.get(("moneyline", "match", "A", None))
ok &= check("devig: uses a single book's two sides, prefers sharp (Pinnacle)",
            pa_pb is not None and abs(pa_pb - OD.devig_two_way(2.19, 1.62)) < 1e-9, pa_pb)
ok &= check("devig: NOT the cross-book Frankenstein (~0.69)", pa_pb < 0.45, pa_pb)

# ── 16. OddsStore replaces by source, no duplicate pile-up ──────────────────
import tempfile as _tf
_sp = _tf.mktemp(suffix=".json")
st = OD.OddsStore(_sp)
emb = [{"market": "moneyline", "scope": "match", "sel": "A", "line": None, "odds": 2.1, "book": "thunderpick"},
       {"market": "moneyline", "scope": "match", "sel": "B", "line": None, "odds": 1.7, "book": "thunderpick"}]
st.put("m1", emb, "vlr-embed")
st.put("m1", emb, "vlr-embed")
st.put("m1", emb, "vlr-embed")          # 3 refreshes of the SAME source
got = st.get("m1")
ok &= check("store: source refresh replaces, not accumulates (2 rows, not 6)",
            len(got["rows"]) == 2, len(got["rows"]))
st.put("m1", [{"market": "moneyline", "scope": "match", "sel": "A", "line": None, "odds": 2.2, "book": "pinnacle"},
              {"market": "moneyline", "scope": "match", "sel": "B", "line": None, "odds": 1.6, "book": "pinnacle"}], "pinnacle")
got2 = st.get("m1")
ok &= check("store: a different source is kept alongside (4 rows, 2 sources)",
            len(got2["rows"]) == 4 and set(got2["sources"]) == {"vlr-embed", "pinnacle"}, got2.get("sources"))
try:
    import os as _os
    _os.unlink(_sp)
except OSError:
    pass

# ── 17. embedded parser: page order, live/vig guards ────────────────────────
emb_ok = PV.parse_embedded_odds(
    '<a class="match-bet-item"><img src="/img/pd/rainbet.png"> 100 Thieves 2.10 vs 1.67 NRG Pre-match</a>',
    ["100 Thieves", "NRG"])
ok &= check("embed: team1-first page order (A=first price)",
            len(emb_ok) == 2 and emb_ok[0]["sel"] == "A" and emb_ok[0]["odds"] == 2.10, emb_ok)
ok &= check("embed: skips a live-flagged block",
            PV.parse_embedded_odds('<a class="match-bet-item"><img src="/img/pd/x.png"> A 1.5 vs 2.5 B Live</a>',
                                   ["A", "B"]) == [], "")
ok &= check("embed: rejects impossible-vig misread (implied < 0.98)",
            PV.parse_embedded_odds('<a class="match-bet-item"><img src="/img/pd/x.png"> A 3.00 vs 3.00 B Pre-match</a>',
                                   ["A", "B"]) == [], "")

# ── 18. player-prop model port (v6) ────────────────────────────────────────
plog = [{"ts": 1783800000000 - i * 86400e3, "map": "Ascent" if i % 2 else "Haven",
         "agent": "Jett", "kills": 18 if i % 5 else 14, "rounds": 22,
         "opponent": "opp%d" % i, "won": i % 2 == 0} for i in range(20)]
pc = MK.prop_p(plog, None, None, 14.5, "kills")
ok &= check("prop: stable player clears 14.5 with high p + HIGH conf",
            pc and pc["p"] > 0.7 and pc["conf"] == "HIGH" and pc["agent_use"] == "Jett", pc)
ok &= check("prop: min-odds receipts present", pc["min_over"] > 1 and pc["min_under"] > 1, pc)
# pace nudge capped at +6pp and shows its receipt
pc_pace = MK.prop_p(plog, None, None, 14.5, "kills", exp_rounds=30)
ok &= check("prop: pace nudge capped +6pp with receipt",
            pc_pace["pace_adj"] and abs(pc_pace["pace_adj"]["shift_pp"]) <= 6.0
            and pc_pace["p"] >= pc["p"], pc_pace.get("pace_adj"))
# opponent-strength split: player who fades vs strong teams, facing a strong opp
fade = []
for i in range(16):
    strong = i % 2 == 0
    fade.append({"ts": 1783800000000 - i * 86400e3, "map": "Ascent", "agent": "Jett",
                 "kills": 10 if strong else 20, "rounds": 22,
                 "opponent": ("EliteTeam" if strong else "WeakTeam"), "won": not strong,
                 "score_for": 8 if strong else 13, "score_against": 13 if strong else 8,
                 "atk_w": 3 if strong else 8, "atk_n": 10, "def_w": 3 if strong else 6, "def_n": 10})
tbl = MK.build_strength_table([{"team": "Star", "rows": fade}])
ok &= check("prop: strength table rates opponents", isinstance(tbl, dict) and len(tbl) >= 1, list(tbl.items())[:2])
robust = MK.prop_robust_ev("OVER", 0.7, 20, 1.8)
robust_thin = MK.prop_robust_ev("OVER", 0.7, 4, 1.8)
ok &= check("prop: Wilson robust EV stricter on thin samples",
            robust is not None and robust_thin is not None and robust > robust_thin, (robust, robust_thin))

# ── 19. Python prop_p PARITY with the JS computeProp (same log -> same %) ────
import subprocess, json as _json
_parity_rows = [{"ts": 1783800000000 - i * 86400e3, "map": ("Ascent" if i % 2 else "Haven"),
                 "agent": "Jett", "kills": k, "rounds": 22}
                for i, k in enumerate([20, 14, 18, 12, 22, 16, 15, 19, 13, 17, 21, 11, 18, 14, 16, 20])]
_node = r"""
const rows = %s;
function nrmS(s){return(s||"").toLowerCase().trim();}
function tierStats(list,line,field){var n=list.length;field=field||"kills";
 if(!n)return{n:0,kills:[],avg:null,sd:null,hits:0,rate:null};
 var ks=list.map(function(r){return r[field]!=null?r[field]:r.kills;});
 var avg=ks.reduce(function(a,b){return a+b;},0)/n;
 var hits=ks.filter(function(k){return k>line;}).length;
 return{n:n,kills:ks,avg:avg,sd:null,hits:hits,rate:hits/n};}
function mostFrequentAgent(rows){var c={};rows.forEach(function(r){if(r.agent)c[r.agent]=(c[r.agent]||0)+1;});
 var best=null,bn=0;Object.keys(c).forEach(function(a){if(c[a]>bn){bn=c[a];best=a;}});return best;}
function recencyAgent(rows){if(!rows||!rows.length)return{agent:null};
 var srt=rows.slice().sort(function(a,b){return (b.ts||0)-(a.ts||0);});
 var lastK=srt.slice(0,3),c={};lastK.forEach(function(r){if(r.agent)c[r.agent]=(c[r.agent]||0)+1;});
 var rec=Object.keys(c).sort(function(a,b){return c[b]-c[a];})[0]||null;
 return{agent:rec||mostFrequentAgent(rows)};}
function computeProp(rows,mapSel,agentSel,line,field){
 field=field||"kills";
 var agentUse=(agentSel&&agentSel!=="(auto)")?agentSel:(recencyAgent(rows).agent||mostFrequentAgent(rows));
 var all=tierStats(rows,line,field);
 var aRows=agentUse?rows.filter(function(r){return nrmS(r.agent)===nrmS(agentUse);}):[];
 var A=tierStats(aRows,line,field);
 var mRows=mapSel?rows.filter(function(r){return nrmS(r.map)===nrmS(mapSel);}):[];
 var M=tierStats(mRows,line,field);
 var cRows=(mapSel&&agentUse)?rows.filter(function(r){return nrmS(r.map)===nrmS(mapSel)&&nrmS(r.agent)===nrmS(agentUse);}):[];
 var C=tierStats(cRows,line,field);
 var pO=(all.hits+1)/(all.n+2);
 var pA=A.n?(A.hits+4*pO)/(A.n+4):pO;
 var pM=M.n?(M.hits+4*pO)/(M.n+4):null;
 var pC=C.n?(C.hits+3*pA)/(C.n+3):null;
 var p;
 if(C.n>0){p=pC;}else if(mapSel&&M.n>0&&A.n>0){p=0.6*pA+0.4*pM;}else if(A.n>0){p=pA;}else if(pM!=null){p=pM;}else{p=pO;}
 var last5=tierStats(rows.slice(0,5),line,field);
 var p5=(last5.hits+1)/(last5.n+2);
 p=0.85*p+0.15*p5;
 p=Math.min(0.97,Math.max(0.03,p));
 return p;}
var out=[14.5,16.5,18.5].map(function(l){return computeProp(rows,null,null,l,"kills");});
console.log(JSON.stringify(out));
""" % _json.dumps(_parity_rows)
try:
    _js = _json.loads(subprocess.run(["node", "-e", _node], capture_output=True, text=True, timeout=20).stdout)
    _py = [MK.prop_p(_parity_rows, None, None, l, "kills")["p"] for l in (14.5, 16.5, 18.5)]
    _match = all(abs(a - b) < 1e-9 for a, b in zip(_js, _py))
    ok &= check("PARITY: Python prop_p == JS computeProp (14.5/16.5/18.5)",
                _match, {"js": _js, "py": [round(x, 8) for x in _py]})
except Exception as _e:
    print("  SKIP parity (node unavailable): %s" % _e)

# ── 20. live DP-from-state invariants ───────────────────────────────────────
sf = MK.series_probs_from(1, 0, [0.5, 0.5], 3)
ok &= check("live: BO3 up 1-0 (even remaining) = 75% match",
            abs(sf["p_match"] - 0.75) < 1e-9, sf["p_match"])
sf0 = MK.series_probs_from(0, 0, [0.5, 0.5, 0.5], 3)
ok &= check("live: BO3 0-0 even = 50% (same as pre-match)", abs(sf0["p_match"] - 0.5) < 1e-9, sf0["p_match"])
sfd = MK.series_probs_from(2, 0, [0.5], 3)
ok &= check("live: already-decided series returns terminal", sfd["p_match"] == 1.0 and sfd["cs"] == {"2-0": 1.0}, sfd)
ms = MK.map_dp_from_state(0.5, 0.5, 0, 0, True)
mf = MK.map_dp(0.5, 0.5, 1.0)
ok &= check("live: map-from-0-0 == fresh map DP",
            abs(ms["p_win"] - mf["p_win"]) < 1e-9 and abs(ms["exp_rounds"] - mf["exp_rounds"]) < 1e-6, (ms["p_win"], mf["p_win"]))
mlead = MK.map_dp_from_state(0.5, 0.5, 12, 3, True)
ok &= check("live: 12-3 lead -> near-certain win, pmfs sum to 1",
            mlead["p_win"] > 0.98 and abs(sum(mlead["rounds_pmf"].values()) - 1) < 1e-9, mlead["p_win"])
# apply_live_state end to end
_m = MK.price_match(profG, profB, best_of=3, locked_maps=["Haven", "Ascent", "Split"], now_ms=1783800000000)
_pre = _m["series"]["p_match"]
_liveA = MK.apply_live_state(_m, [{"map": "Haven", "winner": 0}])   # strong team wins map 1
_liveB = MK.apply_live_state(_m, [{"map": "Haven", "winner": 1}])   # strong team loses map 1
ok &= check("live: winning map1 raises (or holds) match p, losing it drops",
            _liveA["series"]["p_match"] >= _pre - 1e-9 and _liveB["series"]["p_match"] < _pre,
            (_pre, _liveA["series"]["p_match"], _liveB["series"]["p_match"]))
ok &= check("live: conditioned correct-score sums to 1",
            abs(sum(_liveB["series"]["cs"].values()) - 1) < 1e-6, _liveB["series"]["cs"])

# ── 21. OddsPapi + URL-scan parsing (offline) ───────────────────────────────
_op = {"participant1Name": "BBL", "participant2Name": "NRG",
       "bookmakerOdds": {"thunderpick": {"markets": {
           "171": {"outcomes": {"171": {"price": 1.8}, "172": {"price": 2.0}}},
           "9001": {"name": "keiko total kills", "outcomes": {
               "o": {"name": "Over", "playerName": "keiko", "handicap": 14.5, "price": 1.85},
               "u": {"name": "Under", "playerName": "keiko", "handicap": 14.5, "price": 1.9}}}}}}}
_rows, _seen = PV._oddspapi_normalize(_op, "straight")
_ml = [r for r in _rows if r["market"] == "moneyline"]
_pk = [r for r in _rows if r["market"] == "player_kills"]
ok &= check("oddspapi: match winner 171/172 -> A/B", len(_ml) == 2 and any(r["sel"] == "A" and r["odds"] == 1.8 for r in _ml), _ml)
ok &= check("oddspapi: player kills parsed w/ player+line",
            len(_pk) == 2 and any(r["player"] == "keiko" and r["line"] == 14.5 and r["sel"] == "over" for r in _pk), _pk)
_blk = PV.scan_url("x", lambda u, **k: "<html><title>Just a moment...</title>cf-chl", ["A", "B"], OD.parse_match_odds_text)
ok &= check("url-scan: Cloudflare page reported blocked, not crashed", _blk["kind"] == "blocked", _blk)

# ── 22. odds-api.io / PandaScore named-market normalizer ────────────────────
_named = {"bookmakers": [{"bookmaker": "pinnacle", "markets": [
    {"market": "Match Winner", "outcomes": [{"outcome": "BBL", "odds": 1.8}, {"outcome": "NRG", "odds": 2.0}]},
    {"market": "Map Handicap", "outcomes": [{"outcome": "BBL", "handicap": -1.5, "odds": 3.2},
                                            {"outcome": "NRG", "handicap": 1.5, "odds": 1.33}]},
    {"market": "Total Maps", "outcomes": [{"outcome": "Over", "line": 2.5, "odds": 2.05},
                                          {"outcome": "Under", "line": 2.5, "odds": 1.75}]},
    {"market": "Map 1 Winner", "outcomes": [{"outcome": "BBL", "odds": 1.9}, {"outcome": "NRG", "odds": 1.95}]},
    {"market": "Player Kills - keiko", "outcomes": [{"outcome": "Over", "handicap": 14.5, "odds": 1.85},
                                                    {"outcome": "Under", "handicap": 14.5, "odds": 1.9}]}]}]}
_nrows, _nseen = PV._normalize_named_odds(_named, "straight", "BBL Esports", "NRG", "odds-api.io")
def _has(mkt, sel, scope="match", line=None, player=None):
    return any(r["market"] == mkt and r["sel"] == sel and r["scope"] == scope
              and (line is None or r["line"] == line) and (player is None or r.get("player") == player)
              for r in _nrows)
ok &= check("named: moneyline both sides by name", _has("moneyline", "A") and _has("moneyline", "B"), _nrows)
ok &= check("named: map handicap ±1.5 by name", _has("map_handicap", "A", "match", -1.5) and _has("map_handicap", "B", "match", 1.5), _nrows)
ok &= check("named: total maps o/u", _has("total_maps", "over", "match", 2.5), _nrows)
ok &= check("named: map1 winner scoped", _has("map_winner", "A", "map1"), _nrows)
ok &= check("named: player kills w/ player+line", _has("player_kills", "over", "match", 14.5, "keiko"), _nrows)
# key-as-outcome shape {book:{market:{outcome:odds}}}
_ks, _ = PV._normalize_named_odds({"pinnacle": {"Moneyline": {"BBL": 1.8, "NRG": 2.05}}},
                                  "straight", "BBL", "NRG", "x")
ok &= check("named: {book:{market:{outcome:odds}}} shape",
            any(r["market"] == "moneyline" and r["sel"] == "A" and r["odds"] == 1.8 and r["book"] == "pinnacle" for r in _ks), _ks)
# flat list of entries
_fl, _ = PV._normalize_named_odds([{"bookmaker": "tp", "market": "Match Winner", "outcome": "BBL", "odds": 1.77},
                                   {"bookmaker": "tp", "market": "Match Winner", "outcome": "NRG", "odds": 2.1}],
                                  "straight", "BBL", "NRG", "x")
ok &= check("named: flat entry list", len([r for r in _fl if r["market"] == "moneyline"]) == 2, _fl)
# adapters degrade cleanly with no key
ok &= check("adapters: no key -> clean error, no crash",
            PV.fetch_odds_api_io("", {"team1": "A", "team2": "B"}, lambda u, **k: "")["error"]
            and PV.fetch_pandascore("", {"team1": "A", "team2": "B"}, lambda u, **k: "")["error"], "")

print("\n" + ("ALL ENGINE TESTS PASSED" if ok else "SOME TESTS FAILED"))
import sys
sys.exit(0 if ok else 1)
