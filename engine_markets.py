#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VALEV v8 — match / map market models
====================================
Pure math on the round-level team data the server fetched (get_team_rounds).
No HTTP in this file; every probability traces back to counted rounds, and
every priced market carries the numbers it was derived from ("receipts").

The chain:
  team round data  ->  attack/defense round-win rates (shrunk, time-decayed)
                   ->  per-round P(A wins) vs THIS opponent (env-adjusted log5)
                   ->  exact first-to-13 (+OT pairs) dynamic program
                   ->  map winner, total rounds, round handicap, team rounds,
                       OT yes/no, pistols
                   ->  BO3/BO5 series DP over the (predicted or locked) maps
                   ->  match winner, correct score, total maps, map handicap
"""

import math
import random

# ── tunables (documented in receipts) ───────────────────────────────────────
HALF_LIFE_DAYS = 60.0     # a map played 60 days ago counts half
K_OVERALL      = 30.0     # pseudo-rounds pulling a team's side rate toward league 0.5
K_MAP          = 24.0     # pseudo-rounds pulling a map-specific rate toward the team's overall
K_PISTOL       = 14.0     # pistols are noisy: heavy shrink toward overall round rate
H2H_CAP        = 0.03     # max shift from head-to-head rounds
MU_ATT         = 0.50     # league attack-round share prior
TIER_W         = {"EWC": 1.0, "VCT": 1.0, "CHL": 0.8, "GC": 0.7, "OTH": 0.6}
OT_PAIR_CAP    = 10       # OT modeled in win-by-2 pairs, capped + renormalized
VETO_SIMS      = 2000

ROUND_TOTAL_LINES   = [19.5, 20.5, 21.5, 22.5, 23.5, 24.5]
ROUND_HCAP_LINES    = [-8.5, -7.5, -6.5, -5.5, -4.5, -3.5, -2.5, -1.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5]
TEAM_ROUNDS_LINES   = [8.5, 9.5, 10.5, 11.5, 12.5]


def classify_tier(event):
    e = (event or "").lower()
    if "esports world cup" in e or "ewc" in e:
        return "EWC"
    if "champions tour" in e or "vct" in e or "masters" in e or "champions " in e or e.endswith("champions"):
        return "VCT"
    if "challengers" in e or "ascension" in e:
        return "CHL"
    if "game changers" in e:
        return "GC"
    return "OTH"


def _logit(p):
    p = min(1 - 1e-6, max(1e-6, p))
    return math.log(p / (1 - p))


def _sig(x):
    return 1.0 / (1.0 + math.exp(-x))


def _nrm(s):
    return "".join(c for c in (s or "").lower() if c.isalnum())


# ── team profile aggregation ────────────────────────────────────────────────
def build_profile(team_rounds, now_ms=None):
    """team_rounds = get_team_rounds() payload. Aggregates with exponential time
    decay and event-tier weighting. Returns rates + samples, overall and per map."""
    now_ms = now_ms or _now_ms()
    maps = [m for m in (team_rounds.get("maps") or []) if m.get("atk_n") or m.get("def_n")]
    def _zero():
        return {"atk_w": 0.0, "atk_n": 0.0, "def_w": 0.0, "def_n": 0.0,
                "pis_w": 0.0, "pis_n": 0.0, "ot": 0.0, "close": 0.0, "mw": 0.0, "mn": 0.0}
    agg = _zero()
    per_map, opps = {}, {}
    # empirical (value, weight) samples — used to calibrate the round-count
    # markets, where the independent-round DP under-models economic blowouts
    emp = {"total": [], "own": [], "opp": [], "ot": 0.0, "ot_n": 0.0}
    per_map_emp = {}
    for m in maps:
        age_d = max(0.0, (now_ms - (m.get("ts") or now_ms)) / 86400e3)
        w = (0.5 ** (age_d / HALF_LIFE_DAYS)) * TIER_W.get(classify_tier(m.get("event")), 0.6)
        pm = per_map.setdefault(m.get("map") or "?", _zero())
        for tgt in (agg, pm):
            tgt["atk_w"] += w * (m.get("atk_w") or 0); tgt["atk_n"] += w * (m.get("atk_n") or 0)
            tgt["def_w"] += w * (m.get("def_w") or 0); tgt["def_n"] += w * (m.get("def_n") or 0)
            tgt["pis_w"] += w * (m.get("pistols_won") or 0); tgt["pis_n"] += w * (m.get("pistols_n") or 0)
            tgt["ot"] += w * (1 if (m.get("ot_rounds") or 0) > 0 else 0)
            tgt["close"] += w * (1 if abs((m.get("score_for") or 0) - (m.get("score_against") or 0)) <= 3 else 0)
            tgt["mw"] += w * (1 if m.get("won") else 0); tgt["mn"] += w
        sf, sa = m.get("score_for"), m.get("score_against")
        if sf is not None and sa is not None:
            emp["total"].append((sf + sa, w)); emp["own"].append((sf, w)); emp["opp"].append((sa, w))
            emp["ot"] += w * (1 if (m.get("ot_rounds") or 0) > 0 else 0); emp["ot_n"] += w
            pme = per_map_emp.setdefault(m.get("map") or "?", {"total": [], "own": [], "opp": []})
            pme["total"].append((sf + sa, w)); pme["own"].append((sf, w)); pme["opp"].append((sa, w))
        o = _nrm(m.get("opponent"))
        if o:
            e = opps.setdefault(o, {"name": m.get("opponent"), "rw": 0.0, "rn": 0.0, "maps": 0})
            e["rw"] += w * ((m.get("atk_w") or 0) + (m.get("def_w") or 0))
            e["rn"] += w * ((m.get("atk_n") or 0) + (m.get("def_n") or 0))
            e["maps"] += 1
    raw_n = len(maps)
    newest = max((m.get("ts") or 0) for m in maps) if maps else None
    return {"name": team_rounds.get("name"), "team_id": team_rounds.get("team_id"),
            "agg": agg, "per_map": per_map, "opps": opps, "veto": team_rounds.get("veto") or {},
            "emp": emp, "per_map_emp": per_map_emp,
            "maps_n": raw_n, "eff_n": agg["mn"], "newest_ts": newest,
            "wr": (agg["mw"] / agg["mn"]) if agg["mn"] else None,
            "round_share": ((agg["atk_w"] + agg["def_w"]) / (agg["atk_n"] + agg["def_n"]))
                           if (agg["atk_n"] + agg["def_n"]) else None}


def _now_ms():
    import time
    return int(time.time() * 1000)


def _shrunk_rates(prof, map_name):
    """Two-stage empirical Bayes: map rate -> team overall -> league prior."""
    a = prof["agg"]
    ov_atk = (a["atk_w"] + K_OVERALL * MU_ATT) / (a["atk_n"] + K_OVERALL) if (a["atk_n"] + K_OVERALL) else MU_ATT
    ov_def = (a["def_w"] + K_OVERALL * (1 - MU_ATT)) / (a["def_n"] + K_OVERALL) if (a["def_n"] + K_OVERALL) else (1 - MU_ATT)
    pm = prof["per_map"].get(map_name)
    if pm:
        m_atk = (pm["atk_w"] + K_MAP * ov_atk) / (pm["atk_n"] + K_MAP)
        m_def = (pm["def_w"] + K_MAP * ov_def) / (pm["def_n"] + K_MAP)
        n_map = pm["atk_n"] + pm["def_n"]
    else:
        m_atk, m_def, n_map = ov_atk, ov_def, 0.0
    pis = prof["agg"]
    ov_round = ((a["atk_w"] + a["def_w"]) + K_OVERALL * 0.5) / ((a["atk_n"] + a["def_n"]) + K_OVERALL)
    p_pistol = (pis["pis_w"] + K_PISTOL * ov_round) / (pis["pis_n"] + K_PISTOL) if (pis["pis_n"] + K_PISTOL) else 0.5
    return {"atk": m_atk, "def": m_def, "ov_atk": ov_atk, "ov_def": ov_def,
            "n_map_rounds": round(n_map, 1), "pistol": p_pistol}


def _h2h_shift(profA, profB):
    """Round share A took off B directly, blended in with a hard cap."""
    o = profA["opps"].get(_nrm(profB.get("name")))
    if not o or not o["rn"]:
        return 0.0, None
    share = o["rw"] / o["rn"]
    wt = o["rn"] / (o["rn"] + 40.0)
    shift = max(-H2H_CAP, min(H2H_CAP, (share - 0.5) * wt))
    return shift, {"maps": o["maps"], "round_share": round(share, 3), "shift_pp": round(shift * 100, 1)}


def map_round_probs(profA, profB, map_name):
    """P(A wins a round) attacking and defending, vs THIS opponent, on this map.
    Environment-adjusted log5 on the logit scale + capped head-to-head nudge."""
    ra, rb = _shrunk_rates(profA, map_name), _shrunk_rates(profB, map_name)
    p_att = _sig(_logit(ra["atk"]) + _logit(1 - rb["def"]) - _logit(MU_ATT))
    p_def = _sig(_logit(ra["def"]) + _logit(1 - rb["atk"]) - _logit(1 - MU_ATT))
    shift, h2h = _h2h_shift(profA, profB)
    p_att = min(0.95, max(0.05, p_att + shift))
    p_def = min(0.95, max(0.05, p_def + shift))
    p_pistol = _sig(_logit(ra["pistol"]) + _logit(1 - rb["pistol"]))
    return {"p_att": p_att, "p_def": p_def, "p_pistol": p_pistol,
            "receipt": {"A": ra, "B": rb, "h2h": h2h, "map": map_name}}


# ── exact map dynamic program ───────────────────────────────────────────────
def _map_dp_one(p_att, p_def, a_starts_attack):
    """First to 13, halves swap at 12, 12-12 -> OT in win-by-2 pairs.
    Exact regulation DP (state = current score), OT via pair geometry."""
    states = {(0, 0): 1.0}
    absorbed = []                                # (prob, a_rounds, b_rounds)
    for r in range(1, 25):
        a_att = a_starts_attack if r <= 12 else (not a_starts_attack)
        p = p_att if a_att else p_def
        nxt = {}
        for (a, b), pr in states.items():
            wa, wb = pr * p, pr * (1 - p)
            if a + 1 == 13:
                absorbed.append((wa, a + 1, b))
            else:
                nxt[(a + 1, b)] = nxt.get((a + 1, b), 0.0) + wa
            if b + 1 == 13:
                absorbed.append((wb, a, b + 1))
            else:
                nxt[(a, b + 1)] = nxt.get((a, b + 1), 0.0) + wb
        states = nxt
    p_ot = states.get((12, 12), 0.0)

    p_win = sum(pr for pr, a, b in absorbed if a == 13)
    rounds_pmf, margin_pmf, a_rounds_pmf, b_rounds_pmf = {}, {}, {}, {}
    for pr, a, b in absorbed:
        rounds_pmf[a + b] = rounds_pmf.get(a + b, 0.0) + pr
        margin_pmf[a - b] = margin_pmf.get(a - b, 0.0) + pr
        a_rounds_pmf[a] = a_rounds_pmf.get(a, 0.0) + pr
        b_rounds_pmf[b] = b_rounds_pmf.get(b, 0.0) + pr

    if p_ot > 0:
        # each OT pair: A plays one attack + one defense round
        paw, pbw = p_att * p_def, (1 - p_att) * (1 - p_def)
        psplit = max(0.0, 1 - paw - pbw)
        pa_ot = paw / (paw + pbw) if (paw + pbw) > 0 else 0.5
        end_probs = []
        for k in range(1, OT_PAIR_CAP + 1):
            end_probs.append((psplit ** (k - 1)) * (paw + pbw))
        z = sum(end_probs) or 1.0
        for k, ep in enumerate(end_probs, start=1):
            share = p_ot * ep / z
            total = 24 + 2 * k
            rounds_pmf[total] = rounds_pmf.get(total, 0.0) + share
            # winner takes the pair: margin +2 / -2; loser rounds = 12 + (k-1)
            margin_pmf[2] = margin_pmf.get(2, 0.0) + share * pa_ot
            margin_pmf[-2] = margin_pmf.get(-2, 0.0) + share * (1 - pa_ot)
            aw = 12 + (k - 1) + 2
            al = 12 + (k - 1)
            a_rounds_pmf[aw] = a_rounds_pmf.get(aw, 0.0) + share * pa_ot
            a_rounds_pmf[al] = a_rounds_pmf.get(al, 0.0) + share * (1 - pa_ot)
            # symmetric for B: when A wins the pair B is the loser (al) and vice versa
            b_rounds_pmf[al] = b_rounds_pmf.get(al, 0.0) + share * pa_ot
            b_rounds_pmf[aw] = b_rounds_pmf.get(aw, 0.0) + share * (1 - pa_ot)
        p_win += p_ot * pa_ot

    exp_rounds = sum(t * p for t, p in rounds_pmf.items())
    return {"p_win": p_win, "p_ot": p_ot, "rounds_pmf": rounds_pmf,
            "margin_pmf": margin_pmf, "a_rounds_pmf": a_rounds_pmf,
            "b_rounds_pmf": b_rounds_pmf, "exp_rounds": exp_rounds}


def map_dp(p_att, p_def, p_a_starts_attack=0.5):
    """Mixture over who starts on attack (side pick is the map-loser's choice;
    without side data we mix). All pmfs stay exact."""
    w = min(1.0, max(0.0, p_a_starts_attack))
    r1 = _map_dp_one(p_att, p_def, True)
    r2 = _map_dp_one(p_att, p_def, False) if w < 1.0 else None
    if r2 is None:
        return r1
    if w == 0.0:
        return r2
    out = {"p_win": w * r1["p_win"] + (1 - w) * r2["p_win"],
           "p_ot": w * r1["p_ot"] + (1 - w) * r2["p_ot"],
           "exp_rounds": w * r1["exp_rounds"] + (1 - w) * r2["exp_rounds"]}
    for key in ("rounds_pmf", "margin_pmf", "a_rounds_pmf", "b_rounds_pmf"):
        d = {}
        for src, ww in ((r1, w), (r2, 1 - w)):
            for k, v in src[key].items():
                d[k] = d.get(k, 0.0) + ww * v
        out[key] = d
    return out


def pmf_over(pmf, line):
    return sum(p for k, p in pmf.items() if k > line)


def _emp_pmf(samples, lo, hi):
    """Weighted samples [(value, weight)] -> smoothed pmf over integers lo..hi.
    Triangular kernel (±1) so a single 20-round game also supports 19 and 21;
    real round counts are noisy, this stops empirical spikes/holes."""
    if not samples:
        return None, 0.0
    pmf, tot = {}, 0.0
    for v, w in samples:
        v = int(round(v))
        for dv, kw in ((-1, 0.25), (0, 0.5), (1, 0.25)):
            k = min(hi, max(lo, v + dv))
            pmf[k] = pmf.get(k, 0.0) + w * kw
        tot += w
    z = sum(pmf.values()) or 1.0
    return {k: v / z for k, v in pmf.items()}, tot


def _blend_pmf(dp_pmf, samples, k_shrink=18.0):
    """Blend the DP round pmf with the empirical one, weighted by effective
    sample size: w_emp = n/(n+k). The DP gives the matchup-specific shape; the
    empirical correction pulls in the economic blowouts an independent-round
    model misses. Returns (blended_pmf, w_emp)."""
    if not dp_pmf:
        return dp_pmf, 0.0
    dp = {int(float(k)): v for k, v in dp_pmf.items()}
    if not samples:
        return dp, 0.0
    # union support so empirical values outside the DP's range aren't clamped away
    sv = [int(round(v)) for v, _ in samples]
    lo, hi = min(min(dp), min(sv)), max(max(dp), max(sv))
    emp, n = _emp_pmf(samples, lo, hi)
    if not emp or n <= 0:
        return dp, 0.0
    w = n / (n + k_shrink)
    out = {}
    for k in set(list(dp.keys()) + list(emp.keys())):
        out[k] = (1 - w) * dp.get(k, 0.0) + w * emp.get(k, 0.0)
    s = sum(out.values()) or 1.0
    return {k: v / s for k, v in out.items()}, w


def _combined_samples(a, b):
    """Merge two (value, weight) sample lists."""
    return list(a or []) + list(b or [])


# ── series DP ───────────────────────────────────────────────────────────────
def series_probs(p_maps, best_of=3):
    """p_maps = P(A wins map i) in play order (len >= ceil(bo/2)... bo).
    Returns match p, correct-score dict, maps-played pmf."""
    need = best_of // 2 + 1
    cs, states = {}, {(0, 0): 1.0}
    for i in range(best_of):
        p = p_maps[i] if i < len(p_maps) else (p_maps[-1] if p_maps else 0.5)
        nxt = {}
        for (a, b), pr in states.items():
            for won, q in ((1, p), (0, 1 - p)):
                na, nb = a + won, b + (1 - won)
                if na == need or nb == need:
                    key = "%d-%d" % (na, nb)
                    cs[key] = cs.get(key, 0.0) + pr * q
                else:
                    nxt[(na, nb)] = nxt.get((na, nb), 0.0) + pr * q
        states = nxt
    p_match = sum(v for k, v in cs.items() if int(k.split("-")[0]) == need)
    maps_pmf = {}
    for k, v in cs.items():
        n = sum(int(x) for x in k.split("-"))
        maps_pmf[n] = maps_pmf.get(n, 0.0) + v
    return {"p_match": p_match, "cs": cs, "maps_pmf": maps_pmf}


# ── veto prediction ─────────────────────────────────────────────────────────
def _veto_weights(prof, pool, p_win_by_map, mode):
    """A team's pick/ban propensity per map: history counts x how good the map
    is for them (teams pick strength, ban weakness)."""
    hist = (prof.get("veto") or {}).get("picks" if mode == "pick" else "bans") or {}
    out = {}
    for m in pool:
        h = hist.get(m, 0) + 0.5
        edge = (p_win_by_map.get(m, 0.5) - 0.5)
        tilt = math.exp((2.2 if mode == "pick" else -2.2) * edge)
        out[m] = h * tilt
    return out


def simulate_veto(profA, profB, pool, p_a_by_map, best_of=3, sims=VETO_SIMS, seed=1):
    """Monte Carlo over the standard veto (bo3: ban ban pick pick ban ban decider;
    bo5: ban ban pick pick pick pick decider). Who steps first is 50/50 (seeding
    unknown). Returns play-slot map distributions + P(map appears at all)."""
    rng = random.Random(seed)
    p_b_by_map = {m: 1 - p for m, p in p_a_by_map.items()}
    wA = {"pick": _veto_weights(profA, pool, p_a_by_map, "pick"),
          "ban": _veto_weights(profA, pool, p_a_by_map, "ban")}
    wB = {"pick": _veto_weights(profB, pool, p_b_by_map, "pick"),
          "ban": _veto_weights(profB, pool, p_b_by_map, "ban")}
    order3 = [("ban", 0), ("ban", 1), ("pick", 0), ("pick", 1), ("ban", 0), ("ban", 1)]
    order5 = [("ban", 0), ("ban", 1), ("pick", 0), ("pick", 1), ("pick", 0), ("pick", 1)]
    steps = order3 if best_of == 3 else order5
    slot_counts = [dict() for _ in range(best_of)]
    played_counts, triple_counts = {}, {}
    for _ in range(sims):
        first = rng.random() < 0.5           # does A act first?
        remaining = list(pool)
        picks = []
        for action, who in steps:
            team_is_a = (who == 0) == first
            w = (wA if team_is_a else wB)[action]
            weights = [w.get(m, 0.5) for m in remaining]
            tot = sum(weights) or 1.0
            x, acc, chosen = rng.random() * tot, 0.0, remaining[-1]
            for m, wt in zip(remaining, weights):
                acc += wt
                if x <= acc:
                    chosen = m
                    break
            remaining.remove(chosen)
            if action == "pick":
                picks.append(chosen)
        if remaining:
            picks.append(rng.choice(remaining))  # decider
        picks = picks[:best_of]
        for i, m in enumerate(picks):
            slot_counts[i][m] = slot_counts[i].get(m, 0) + 1
        for m in set(picks[:3 if best_of == 3 else 5]):
            played_counts[m] = played_counts.get(m, 0) + 1
        key = "|".join(picks[:3])
        triple_counts[key] = triple_counts.get(key, 0) + 1
    slot_dists = [{m: c / sims for m, c in sc.items()} for sc in slot_counts]
    top = sorted(triple_counts.items(), key=lambda kv: -kv[1])[:6]
    return {"slots": slot_dists,
            "played": {m: c / sims for m, c in played_counts.items()},
            "top_vetoes": [{"maps": k.split("|"), "p": v / sims} for k, v in top],
            "sims": sims}


# ── confidence grading ──────────────────────────────────────────────────────
def grade_conf(profA, profB, map_name=None, now_ms=None):
    now_ms = now_ms or _now_ms()
    why, order = [], ["VERY LOW", "LOW", "MEDIUM", "HIGH"]
    nA, nB = profA["maps_n"], profB["maps_n"]
    if map_name:
        ra = profA["per_map"].get(map_name, {})
        rb = profB["per_map"].get(map_name, {})
        mapsA = ra.get("mn", 0.0)
        mapsB = rb.get("mn", 0.0)
        if min(nA, nB) >= 14 and min(mapsA, mapsB) >= 2.5:
            conf = "HIGH"; why.append("deep logs (%d/%d maps) incl. real samples on %s" % (nA, nB, map_name))
        elif min(nA, nB) >= 10 and min(mapsA, mapsB) >= 1.2:
            conf = "MEDIUM"; why.append("solid logs, some %s data both sides" % map_name)
        elif min(nA, nB) >= 8:
            conf = "LOW"; why.append("thin %s-specific data — leaning on overall round rates" % map_name)
        else:
            conf = "VERY LOW"; why.append("short logs (%d/%d maps)" % (nA, nB))
    else:
        if min(nA, nB) >= 16:
            conf = "HIGH"; why.append("deep logs both teams (%d/%d maps)" % (nA, nB))
        elif min(nA, nB) >= 10:
            conf = "MEDIUM"; why.append("%d/%d recent maps" % (nA, nB))
        elif min(nA, nB) >= 6:
            conf = "LOW"; why.append("only %d/%d recent maps" % (nA, nB))
        else:
            conf = "VERY LOW"; why.append("almost no recent maps")
    def down(reason):
        nonlocal conf
        i = order.index(conf)
        if i > 0:
            conf = order[i - 1]
            why.append("downgraded: " + reason)
    for prof, lbl in ((profA, "A"), (profB, "B")):
        if prof["newest_ts"] and now_ms - prof["newest_ts"] > 30 * 86400e3:
            down("team %s newest map is %d days old" % (lbl, (now_ms - prof["newest_ts"]) / 86400e3))
            break
    return conf, why


# ── the full match board ────────────────────────────────────────────────────
def price_match(profA, profB, best_of=3, pool=None, locked_maps=None,
                veto_steps=None, now_ms=None, seed=1):
    """Everything, priced. locked_maps: maps already known (post-veto), in play
    order. veto_steps: the match page's live veto (partial ok) — locked picks
    are honored, remaining slots simulated."""
    now_ms = now_ms or _now_ms()
    pool = pool or ["Ascent", "Breeze", "Corrode", "Haven", "Split", "Summit", "Sunset"]
    best_of = best_of if best_of in (1, 3, 5) else 3

    # per-map round model + DP for every candidate map
    per_map, p_a_by_map = {}, {}
    cand = list(dict.fromkeys((locked_maps or []) + pool))
    empA, empB = profA.get("emp") or {}, profB.get("emp") or {}
    pmeA, pmeB = profA.get("per_map_emp") or {}, profB.get("per_map_emp") or {}
    for m in cand:
        rp = map_round_probs(profA, profB, m)
        dp = map_dp(rp["p_att"], rp["p_def"])
        conf, why = grade_conf(profA, profB, m, now_ms)

        # calibrate round counts against real data (independent-round DP alone
        # under-models economic blowouts, biasing totals high). Prefer this
        # map's samples both teams; fall back to their overall pace.
        mapA, mapB = pmeA.get(m) or {}, pmeB.get(m) or {}
        tot_s = _combined_samples(mapA.get("total"), mapB.get("total"))
        if sum(w for _, w in tot_s) < 4:
            tot_s = _combined_samples(empA.get("total"), empB.get("total"))
        aown_s = mapA.get("own") if sum(w for _, w in (mapA.get("own") or [])) >= 4 else empA.get("own")
        bown_s = mapB.get("own") if sum(w for _, w in (mapB.get("own") or [])) >= 4 else empB.get("own")
        rounds_b, w_tot = _blend_pmf(dp["rounds_pmf"], tot_s)
        a_b, _ = _blend_pmf(dp["a_rounds_pmf"], aown_s)
        b_b, _ = _blend_pmf(dp["b_rounds_pmf"], bown_s)
        exp_rounds = sum(k * v for k, v in rounds_b.items())
        # OT probability: blend the DP's with the empirical OT rate of both teams
        ot_emp, ot_n = 0.0, 0.0
        for e in (empA, empB):
            ot_emp += e.get("ot", 0.0); ot_n += e.get("ot_n", 0.0)
        if ot_n > 0:
            we = ot_n / (ot_n + 18.0)
            p_ot = (1 - we) * dp["p_ot"] + we * (ot_emp / ot_n)
        else:
            p_ot = dp["p_ot"]

        per_map[m] = {
            "p_win": dp["p_win"], "p_ot": p_ot, "exp_rounds": exp_rounds,
            "p_att": rp["p_att"], "p_def": rp["p_def"], "p_pistol": rp["p_pistol"],
            "cal_w": round(w_tot, 3),   # how much the round lines lean on real data
            "rounds_pmf": {str(k): round(v, 6) for k, v in sorted(rounds_b.items())},
            "margin_pmf": {str(k): round(v, 6) for k, v in sorted(dp["margin_pmf"].items())},
            "a_rounds_pmf": {str(k): round(v, 6) for k, v in sorted(a_b.items())},
            "b_rounds_pmf": {str(k): round(v, 6) for k, v in sorted(b_b.items())},
            "round_totals": {str(l): round(pmf_over(rounds_b, l), 4) for l in ROUND_TOTAL_LINES},
            # "A l" covers iff A's margin + l > 0, i.e. margin > -l (works for ±)
            "round_hcap": {str(l): round(pmf_over(dp["margin_pmf"], -l), 4) for l in ROUND_HCAP_LINES},
            "team_rounds": {str(l): round(pmf_over(a_b, l), 4) for l in TEAM_ROUNDS_LINES},
            "team_rounds_b": {str(l): round(pmf_over(b_b, l), 4) for l in TEAM_ROUNDS_LINES},
            "conf": conf, "conf_why": why, "receipt": rp["receipt"],
        }
        p_a_by_map[m] = dp["p_win"]

    # which maps actually get played?
    locked = list(locked_maps or [])
    if not locked and veto_steps:
        locked = [s["map"] for s in veto_steps if s.get("action") in ("pick", "remains")]
    veto_pred = None
    if len(locked) >= best_of:
        maps_order = locked[:best_of]
        p_maps = [p_a_by_map.get(m, 0.5) for m in maps_order]
        series = series_probs(p_maps, best_of)
        played_w = {m: 1.0 for m in maps_order}
        slot_maps = [{m: 1.0} for m in maps_order]   # each slot certain post-veto
    else:
        veto_pred = simulate_veto(profA, profB, pool, {m: p_a_by_map.get(m, 0.5) for m in pool},
                                  best_of, seed=seed)
        # honor partial locks: overwrite predicted slots with known picks
        slots = [dict(s) for s in veto_pred["slots"]]
        for i, m in enumerate(locked[:len(slots)]):
            slots[i] = {m: 1.0}
        # series probability = expectation over slot distributions (independent approx)
        p_maps = []
        for s in slots[:best_of]:
            tot = sum(s.values()) or 1.0
            p_maps.append(sum(p_a_by_map.get(m, 0.5) * w for m, w in s.items()) / tot)
        series = series_probs(p_maps, best_of)
        played_w = veto_pred["played"]
        slot_maps = [dict(s) for s in slots[:best_of]]   # full per-slot map distribution
        # display order: most likely map per slot, greedy without replacement
        maps_order = list(locked)
        for s in slots[len(locked):best_of]:
            for m in sorted(s, key=s.get, reverse=True):
                if m not in maps_order:
                    maps_order.append(m)
                    break
            else:
                if s:
                    maps_order.append(max(s, key=s.get))

    need = best_of // 2 + 1
    handicap = {}
    if best_of == 3:
        handicap = {"A:-1.5": series["cs"].get("2-0", 0.0),
                    "B:-1.5": series["cs"].get("0-2", 0.0),
                    "A:+1.5": 1.0 - series["cs"].get("0-2", 0.0),
                    "B:+1.5": 1.0 - series["cs"].get("2-0", 0.0)}
    elif best_of == 5:
        cs = series["cs"]
        def pa_marg(md):
            return sum(v for k, v in cs.items()
                       if int(k.split("-")[0]) == need and (need - int(k.split("-")[1])) > md)
        def pb_marg(md):
            return sum(v for k, v in cs.items()
                       if int(k.split("-")[1]) == need and (need - int(k.split("-")[0])) > md)
        handicap = {"A:-1.5": pa_marg(1.5), "B:-1.5": pb_marg(1.5),
                    "A:-2.5": pa_marg(2.5), "B:-2.5": pb_marg(2.5),
                    "A:+1.5": 1 - pb_marg(1.5), "B:+1.5": 1 - pa_marg(1.5),
                    "A:+2.5": 1 - pb_marg(2.5), "B:+2.5": 1 - pa_marg(2.5)}

    conf_match, why_match = grade_conf(profA, profB, None, now_ms)
    return {
        "best_of": best_of,
        "teams": [profA.get("name"), profB.get("name")],
        "profiles": [profile_summary(profA), profile_summary(profB)],
        "per_map": per_map,
        "maps_order": maps_order,
        "slot_maps": [{m: round(w, 4) for m, w in s.items()} for s in slot_maps],
        "locked_maps": locked or None,
        "veto_pred": veto_pred,
        "played_weight": played_w,
        "series": {"p_match": series["p_match"], "cs": series["cs"],
                   "maps_pmf": {str(k): v for k, v in series["maps_pmf"].items()},
                   "handicap": handicap,
                   "total_maps": {"o2.5": (1.0 - series["maps_pmf"].get(2, 0.0)) if best_of == 3 else None,
                                  "o3.5": (series["maps_pmf"].get(4, 0.0) + series["maps_pmf"].get(5, 0.0)) if best_of == 5 else None,
                                  "o4.5": series["maps_pmf"].get(5, 0.0) if best_of == 5 else None}},
        "conf": conf_match, "conf_why": why_match,
        "computed_at": now_ms,
    }


def profile_summary(prof):
    a = prof["agg"]
    rn = a["atk_n"] + a["def_n"]
    return {"name": prof.get("name"), "maps_n": prof["maps_n"],
            "eff_n": round(prof["eff_n"], 1),
            "round_share": round(prof["round_share"], 4) if prof.get("round_share") is not None else None,
            "atk_share": round(a["atk_w"] / a["atk_n"], 4) if a["atk_n"] else None,
            "def_share": round(a["def_w"] / a["def_n"], 4) if a["def_n"] else None,
            "pistol_share": round(a["pis_w"] / a["pis_n"], 4) if a["pis_n"] else None,
            "ot_rate": round(a["ot"] / a["mn"], 4) if a["mn"] else None,
            "close_rate": round(a["close"] / a["mn"], 4) if a["mn"] else None,
            "map_wr": round(a["mw"] / a["mn"], 4) if a["mn"] else None,
            "newest_ts": prof.get("newest_ts"),
            "per_map_wr": {m: {"wr": round(v["mw"] / v["mn"], 3) if v["mn"] else None,
                               "n": round(v["mn"], 1)}
                           for m, v in prof["per_map"].items()}}


def apply_live_state(model, decided, current=None):
    """Re-price a computed match model given the CURRENT live state, so live
    (softer) odds can be judged against the real remaining picture.

    decided: list of {"map": name, "winner": 0|1}  (completed maps; 0 = team A)
    current: optional {"map": name, "a_rounds": int, "b_rounds": int,
                       "a_on_attack": bool}  (the in-progress map)

    Returns a shallow-updated copy: series markets re-run from the current map
    score via series_probs_from, and the in-progress map's own markets re-run
    from its round score via map_dp_from_state. Everything traces to real data;
    nothing about the pre-match model's per-map strengths is invented."""
    import copy
    m = copy.deepcopy(model)
    best_of = m.get("best_of") or 3
    per_map = m.get("per_map") or {}
    a_won = sum(1 for d in decided if d.get("winner") == 0)
    b_won = sum(1 for d in decided if d.get("winner") == 1)
    decided_names = {(d.get("map") or "").lower() for d in decided}

    # remaining maps, in play order, using the model's own ordering
    remaining = [mm for mm in (m.get("maps_order") or [])
                 if (mm or "").lower() not in decided_names]
    if current and current.get("map"):
        # the in-progress map leads the remaining list
        remaining = [current["map"]] + [r for r in remaining
                                        if (r or "").lower() != (current["map"] or "").lower()]

    # current-map conditional win prob (else the pre-match p_win)
    p_maps = []
    cur_dp = None
    for i, mm in enumerate(remaining):
        pm = per_map.get(mm)
        if i == 0 and current and pm:
            cur_dp = map_dp_from_state(pm["p_att"], pm["p_def"],
                                       current.get("a_rounds", 0), current.get("b_rounds", 0),
                                       bool(current.get("a_on_attack", True)))
            p_maps.append(cur_dp["p_win"])
        elif pm:
            p_maps.append(pm["p_win"])
        else:
            p_maps.append(0.5)

    series = series_probs_from(a_won, b_won, p_maps, best_of)
    need = best_of // 2 + 1
    handicap = {}
    if best_of == 3:
        handicap = {"A:-1.5": series["cs"].get("2-0", 0.0), "B:-1.5": series["cs"].get("0-2", 0.0),
                    "A:+1.5": 1 - series["cs"].get("0-2", 0.0), "B:+1.5": 1 - series["cs"].get("2-0", 0.0)}
    m["series"] = {"p_match": series["p_match"], "cs": series["cs"],
                   "maps_pmf": {str(k): v for k, v in series["maps_pmf"].items()},
                   "handicap": handicap,
                   "total_maps": {"o2.5": (1 - series["maps_pmf"].get(2, 0.0)) if best_of == 3 else None,
                                  "o3.5": (series["maps_pmf"].get(4, 0.0) + series["maps_pmf"].get(5, 0.0)) if best_of == 5 else None,
                                  "o4.5": series["maps_pmf"].get(5, 0.0) if best_of == 5 else None}}
    # rewrite the in-progress map's own markets from the live round score
    if cur_dp and current.get("map") in per_map:
        pm = per_map[current["map"]]
        pm["p_win"] = cur_dp["p_win"]; pm["p_ot"] = cur_dp["p_ot"]; pm["exp_rounds"] = cur_dp["exp_rounds"]
        pm["round_totals"] = {str(l): round(pmf_over(cur_dp["rounds_pmf"], l), 4) for l in ROUND_TOTAL_LINES}
        pm["round_hcap"] = {str(l): round(pmf_over(cur_dp["margin_pmf"], -l), 4) for l in ROUND_HCAP_LINES}
        pm["team_rounds"] = {str(l): round(pmf_over(cur_dp["a_rounds_pmf"], l), 4) for l in TEAM_ROUNDS_LINES}
        pm["team_rounds_b"] = {str(l): round(pmf_over(cur_dp["b_rounds_pmf"], l), 4) for l in TEAM_ROUNDS_LINES}
        pm["live"] = True
    m["live"] = {"decided": decided, "current": current, "score": [a_won, b_won],
                 "remaining": remaining}
    m["maps_order"] = [d["map"] for d in decided] + remaining
    return m


# ── player-prop model (v6 engine — faithful Python port of the frontend) ────
# Ported line-for-line from public/index.html computeProp/calcConf so the
# autopilot's kill-prop signals are IDENTICAL to the manual checker. Every
# number traces to real box-score rows. Opponent-strength (±8pp) and pace
# (±6pp) nudges are applied exactly as the UI does, and both are optional so
# the core is testable in isolation against the JS.

def _nrmS(s):
    return (s or "").lower().strip()

def _tier_stats(lst, line, field):
    n = len(lst)
    if not n:
        return {"n": 0, "hits": 0, "rate": None, "avg": None}
    vals = [(r.get(field) if r.get(field) is not None else r.get("kills")) or 0 for r in lst]
    hits = sum(1 for v in vals if v > line)
    return {"n": n, "hits": hits, "rate": hits / n, "avg": sum(vals) / n}

def recency_agent(rows):
    srt = sorted(rows, key=lambda r: -(r.get("ts") or 0))
    c = {}
    for r in srt[:3]:
        if r.get("agent"):
            c[r["agent"]] = c.get(r["agent"], 0) + 1
    rec = max(c, key=c.get) if c else None
    return rec or most_frequent_agent(rows)

def most_frequent_agent(rows):
    c = {}
    for r in rows:
        if r.get("agent"):
            c[r["agent"]] = c.get(r["agent"], 0) + 1
    return max(c, key=c.get) if c else None

# opponent strength learned from the logs (mirror of the JS buildStrengthTable)
_TIER_PTS = {"EWC": 3, "VCT": 3, "CHL": 1.6, "GC": 1.2, "OTH": 1}

def build_strength_table(logs):
    """logs: iterable of {'team': str, 'rows': [row,...]} (one per player).
    Scores every team that appears 0..100 from win rate (60%) + stage tier
    (40%); needs >=4 maps to rate. Identical method to the UI."""
    T, seen = {}, {}
    def ensure(n):
        return T.setdefault(n, {"mw": 0, "ml": 0, "tier": 0.0, "tn": 0})
    for L in logs:
        my = L.get("team") or ""
        for r in L.get("rows") or []:
            if not r.get("opponent") or r.get("won") is None:
                continue
            key = "%s|%s|%s" % (r.get("match_id"), r.get("map"), my)
            if key in seen:
                continue
            seen[key] = 1
            me, opp = ensure(my), ensure(r["opponent"])
            if r["won"]:
                me["mw"] += 1; opp["ml"] += 1
            else:
                me["ml"] += 1; opp["mw"] += 1
            tp = _TIER_PTS.get(classify_tier(r.get("event")), 1)
            me["tier"] += tp; me["tn"] += 1
            opp["tier"] += tp; opp["tn"] += 1
    scored = {}
    for n, t in T.items():
        games = t["mw"] + t["ml"]
        if games < 4:
            scored[n] = {"score": None, "games": games}
            continue
        wr = t["mw"] / games
        tier_avg = t["tier"] / t["tn"] if t["tn"] else 1
        tier_norm = max(0.0, min(1.0, (tier_avg - 1) / 2))
        scored[n] = {"score": round(100 * (0.6 * wr + 0.4 * tier_norm)), "games": games, "wr": wr}
    return scored

def opponent_rating(table, name):
    if not name or not table:
        return None
    if table.get(name) and table[name].get("score") is not None:
        return {"name": name, "score": table[name]["score"], "games": table[name]["games"]}
    lk, best = _nrmS(name), None
    for n, v in table.items():
        if v.get("score") is None:
            continue
        nn = _nrmS(n)
        if nn == lk or lk in nn or nn in lk:
            if best is None or v["games"] > best["games"]:
                best = {"name": n, "score": v["score"], "games": v["games"]}
    return best

def strength_split(rows, line, field, table):
    def rate(opp):
        if not opp:
            return None
        if table.get(opp) and table[opp].get("score") is not None:
            return table[opp]["score"]
        lk, best, bg = _nrmS(opp), None, -1
        for n, v in table.items():
            if v.get("score") is None:
                continue
            nn = _nrmS(n)
            if (nn == lk or lk in nn or nn in lk) and v["games"] > bg:
                bg, best = v["games"], v["score"]
        return best
    strong, weak = [], []
    for r in rows:
        sc = rate(r.get("opponent"))
        if sc is None:
            continue
        (strong if sc >= 55 else weak).append(r)
    def agg(a):
        return _tier_stats(a, line, field) if a else None
    return {"strong": agg(strong), "weak": agg(weak)}

def prop_p(rows, map_sel, agent_sel, line, field="kills",
           opp_name=None, exp_rounds=None, strength_table=None):
    """The v6 hit-rate model. Returns model %, confidence, effective sample, the
    agent used, tier breakdown, and the receipts for any strength/pace nudge —
    everything the signal needs to show its data backing."""
    if not rows or line is None:
        return None
    agent_use = agent_sel if (agent_sel and agent_sel != "(auto)") else recency_agent(rows)
    srt = sorted(rows, key=lambda r: -(r.get("ts") or 0))

    all_t = _tier_stats(rows, line, field)
    a_rows = [r for r in rows if agent_use and _nrmS(r.get("agent")) == _nrmS(agent_use)]
    A = _tier_stats(a_rows, line, field)
    m_rows = [r for r in rows if map_sel and _nrmS(r.get("map")) == _nrmS(map_sel)]
    M = _tier_stats(m_rows, line, field)
    c_rows = [r for r in a_rows if map_sel and _nrmS(r.get("map")) == _nrmS(map_sel)]
    C = _tier_stats(c_rows, line, field)
    pO = (all_t["hits"] + 1) / (all_t["n"] + 2)
    pA = (A["hits"] + 4 * pO) / (A["n"] + 4) if A["n"] else pO
    pM = (M["hits"] + 4 * pO) / (M["n"] + 4) if M["n"] else None
    pC = (C["hits"] + 3 * pA) / (C["n"] + 3) if C["n"] else None
    if C["n"] > 0:
        p, effN, basis = pC, C["n"], "map+agent combo (%d maps)" % C["n"]
    elif map_sel and M["n"] > 0 and A["n"] > 0:
        p, effN, basis = 0.6 * pA + 0.4 * pM, min(A["n"], M["n"]), "agent(60%)+map(40%) blend"
    elif A["n"] > 0:
        p, effN, basis = pA, A["n"], "agent-wide (%d maps)" % A["n"]
    elif pM is not None:
        p, effN, basis = pM, M["n"], "map-wide (%d maps)" % M["n"]
    else:
        p, effN, basis = pO, all_t["n"], "overall form"
    last5 = _tier_stats(srt[:5], line, field)
    p5 = (last5["hits"] + 1) / (last5["n"] + 2)
    p = 0.85 * p + 0.15 * p5

    # opponent-strength nudge (capped ±8pp) — identical to the UI
    str_adj = None
    if opp_name and strength_table:
        rate2 = opponent_rating(strength_table, opp_name)
        split = strength_split(rows, line, field, strength_table)
        if rate2 and rate2.get("score") is not None and split["strong"] and split["weak"] \
                and split["strong"]["n"] >= 4 and split["weak"]["n"] >= 4:
            facing = split["strong"] if rate2["score"] >= 55 else split["weak"]
            if facing and facing["rate"] is not None:
                target = (facing["hits"] + 1) / (facing["n"] + 2)
                shift = max(-0.08, min(0.08, (target - p) * 0.5))
                p += shift
                str_adj = {"opp": rate2["name"], "score": rate2["score"],
                           "facing": "strong" if rate2["score"] >= 55 else "weak",
                           "shift_pp": round(shift * 100, 1)}
    # pace nudge (capped ±6pp)
    pace_adj = None
    if exp_rounds:
        hr = [r["rounds"] for r in rows if r.get("rounds")]
        if len(hr) >= 5:
            hist = sum(hr) / len(hr)
            shift = max(-0.06, min(0.06, 0.5 * (exp_rounds / hist - 1)))
            if abs(shift) >= 0.005:
                p += shift
                pace_adj = {"exp_rounds": round(exp_rounds, 1), "hist_rounds": round(hist, 1),
                            "shift_pp": round(shift * 100, 1)}
    p = min(0.97, max(0.03, p))

    share = (A["n"] / all_t["n"]) if all_t["n"] else 0
    if map_sel:
        if C["n"] >= 6:
            conf = "HIGH"
        elif C["n"] >= 3 or (C["n"] >= 2 and A["n"] >= 12):
            conf = "MEDIUM"
        elif C["n"] >= 1 or (A["n"] >= 10 and M["n"] >= 4):
            conf = "LOW"
        else:
            conf = "VERY LOW"
    else:
        if A["n"] >= 16 and share >= 0.6:
            conf = "HIGH"
        elif A["n"] >= 9:
            conf = "MEDIUM"
        elif A["n"] >= 4:
            conf = "LOW"
        else:
            conf = "VERY LOW"
    return {"p": p, "conf": conf, "effN": effN, "agent_use": agent_use, "basis": basis,
            "tiers": {"all": all_t, "A": A, "M": M, "C": C},
            "str_adj": str_adj, "pace_adj": pace_adj,
            "min_over": (1 / p) * 1.03, "min_under": (1 / (1 - p)) * 1.03}


def prop_robust_ev(side, p, effN, dec_odds):
    """EV using the Wilson lower bound on the model % (shrunk by the decisive
    sample) — the 'solid' check: if the edge only exists at the point estimate,
    thin data may be faking it. Mirrors the UI's robustEV."""
    if p is None or not dec_odds:
        return None
    q = p if side == "OVER" else 1 - p
    q_lo = wilson_lo(q, effN or 1)
    return None if q_lo is None else calc_ev(q_lo, dec_odds)


# ── live: dynamic programs conditioned on the current state ─────────────────
def series_probs_from(a_won, b_won, p_maps_remaining, best_of=3):
    """Series probabilities given maps already decided (a_won-b_won), simulating
    only the remaining maps. p_maps_remaining[i] = P(A wins the i-th REMAINING
    map). Same shape as series_probs."""
    need = best_of // 2 + 1
    if a_won >= need or b_won >= need:            # already over
        done = "%d-%d" % (a_won, b_won)
        return {"p_match": 1.0 if a_won >= need else 0.0, "cs": {done: 1.0},
                "maps_pmf": {a_won + b_won: 1.0}}
    cs, states = {}, {(a_won, b_won): 1.0}
    i = 0
    while states:
        nxt = {}
        p = p_maps_remaining[i] if i < len(p_maps_remaining) else (
            p_maps_remaining[-1] if p_maps_remaining else 0.5)
        for (a, b), pr in states.items():
            for won, q in ((1, p), (0, 1 - p)):
                na, nb = a + won, b + (1 - won)
                if na == need or nb == need:
                    cs["%d-%d" % (na, nb)] = cs.get("%d-%d" % (na, nb), 0.0) + pr * q
                else:
                    nxt[(na, nb)] = nxt.get((na, nb), 0.0) + pr * q
        states = nxt
        i += 1
    p_match = sum(v for k, v in cs.items() if int(k.split("-")[0]) == need)
    maps_pmf = {}
    for k, v in cs.items():
        n = sum(int(x) for x in k.split("-"))
        maps_pmf[n] = maps_pmf.get(n, 0.0) + v
    return {"p_match": p_match, "cs": cs, "maps_pmf": maps_pmf}


def map_dp_from_state(p_att, p_def, a_rounds, b_rounds, a_on_attack_now):
    """Remaining-map DP conditioned on the current round score. a_on_attack_now:
    is team A on attack for the NEXT round? First to 13, halves swap at 12,
    12-12 -> OT pairs. Returns the same pmfs as map_dp but for the FINAL totals
    given where the map already stands. Used for live in-progress maps."""
    a_rounds, b_rounds = int(a_rounds), int(b_rounds)
    if a_rounds >= 13 or b_rounds >= 13:
        m = a_rounds - b_rounds
        return {"p_win": 1.0 if a_rounds > b_rounds else 0.0, "p_ot": 0.0,
                "rounds_pmf": {a_rounds + b_rounds: 1.0}, "margin_pmf": {m: 1.0},
                "a_rounds_pmf": {a_rounds: 1.0}, "b_rounds_pmf": {b_rounds: 1.0},
                "exp_rounds": a_rounds + b_rounds}
    states = {(a_rounds, b_rounds): 1.0}
    absorbed = []
    played = a_rounds + b_rounds
    # exactly the regulation rounds left (24 total); at 12-12 this is 0 -> straight
    # to OT, never a bogus 25th round resolving 13-12
    for step in range(0, 24 - played):
        rnd = played + step + 1
        if not states:
            break
        a_att = a_on_attack_now if rnd <= 12 else (not a_on_attack_now)
        pr_win = p_att if a_att else p_def
        nxt = {}
        for (a, b), pr in states.items():
            wa, wb = pr * pr_win, pr * (1 - pr_win)
            if a + 1 == 13:
                absorbed.append((wa, a + 1, b))
            else:
                nxt[(a + 1, b)] = nxt.get((a + 1, b), 0.0) + wa
            if b + 1 == 13:
                absorbed.append((wb, a, b + 1))
            else:
                nxt[(a, b + 1)] = nxt.get((a, b + 1), 0.0) + wb
        states = nxt
    p_ot = states.get((12, 12), 0.0)
    p_win = sum(pr for pr, a, b in absorbed if a == 13)
    rounds_pmf, margin_pmf, a_pmf, b_pmf = {}, {}, {}, {}
    for pr, a, b in absorbed:
        rounds_pmf[a + b] = rounds_pmf.get(a + b, 0.0) + pr
        margin_pmf[a - b] = margin_pmf.get(a - b, 0.0) + pr
        a_pmf[a] = a_pmf.get(a, 0.0) + pr
        b_pmf[b] = b_pmf.get(b, 0.0) + pr
    if p_ot > 0:
        paw, pbw = p_att * p_def, (1 - p_att) * (1 - p_def)
        psplit = max(0.0, 1 - paw - pbw)
        pa_ot = paw / (paw + pbw) if (paw + pbw) > 0 else 0.5
        ends = [(psplit ** (k - 1)) * (paw + pbw) for k in range(1, OT_PAIR_CAP + 1)]
        z = sum(ends) or 1.0
        for k, ep in enumerate(ends, start=1):
            share = p_ot * ep / z
            total = 24 + 2 * k
            rounds_pmf[total] = rounds_pmf.get(total, 0.0) + share
            margin_pmf[2] = margin_pmf.get(2, 0.0) + share * pa_ot
            margin_pmf[-2] = margin_pmf.get(-2, 0.0) + share * (1 - pa_ot)
            aw, al = 12 + (k - 1) + 2, 12 + (k - 1)
            a_pmf[aw] = a_pmf.get(aw, 0.0) + share * pa_ot
            a_pmf[al] = a_pmf.get(al, 0.0) + share * (1 - pa_ot)
            b_pmf[al] = b_pmf.get(al, 0.0) + share * pa_ot
            b_pmf[aw] = b_pmf.get(aw, 0.0) + share * (1 - pa_ot)
        p_win += p_ot * pa_ot
    return {"p_win": p_win, "p_ot": p_ot, "rounds_pmf": rounds_pmf,
            "margin_pmf": margin_pmf, "a_rounds_pmf": a_pmf, "b_rounds_pmf": b_pmf,
            "exp_rounds": sum(t * pv for t, pv in rounds_pmf.items())}


def wilson_lo(p, n, z=0.84):
    if p is None or not n or n < 1:
        return None
    z2 = z * z
    return max(0.0, (p + z2 / (2 * n) - z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))) / (1 + z2 / n))


def calc_ev(p, dec_odds):
    if p is None or not dec_odds:
        return None
    return p * (dec_odds - 1) - (1 - p)
