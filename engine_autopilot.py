#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VALEV v8 — autopilot
====================
The background worker that makes the tool "as automatic as it can honestly be":

  every N minutes
    -> pull the schedule
    -> pick upcoming matches inside your lookahead window + tier filter
    -> prefetch everything (rosters, player logs, team round data)
    -> run the match/map market models
    -> join any odds it has (provider API and/or your pastes)
    -> keep a ranked EV+ queue, ping Telegram/Discord on NEW finds

It never places a bet. Placing is the human step, on purpose: books ban and
confiscate for automation, and the manual trigger is your discipline stop.

All heavy work goes through the server's cached fetchers, so a scan is mostly
cache hits; vlr.gg sees the same polite throttled traffic as a manual session.
"""

import json
import os
import threading
import time
import traceback

import engine_markets as MK
import engine_odds as OD
import engine_notify as NT
import engine_providers as PV

DEFAULT_CFG = {
    "enabled": False,
    "interval_min": 12,          # scan cadence
    "lookahead_h": 30,           # price matches starting within this window
    "tiers": ["EWC", "VCT", "CHL"],
    "max_matches_per_scan": 6,   # politeness budget (new, uncached matches)
    "prefetch_players": True,    # also warm player logs for the kill-prop board
    "min_ev": 0.03,
    "min_conf": "MEDIUM",        # MEDIUM or HIGH gate for the queue
    "max_odds": 4.5,             # skip longshot tails (implied <22%): model noisy,
                                 # sharp books sharpest there — apparent edge is usually error
    "sharp_flag_pp": 8,          # flag when the model disagrees with the sharp
                                 # book by more than this (pp) on a 2-way market
    "market_trust": 0.5,         # regress model->sharp-fair by this much before
                                 # pricing EV (0 = pure model, 1 = never fight the book)
    "kelly_frac": 0.25,
    "bankroll": 0,               # set from the UI so phone alerts show a stake amount
    "currency": "",
    "use_pinnacle": True,        # auto-pull Pinnacle's public odds board (every market)
    "use_vlr_odds": True,        # use the sponsor moneylines vlr embeds (free)
    "providers": {"custom_url": ""},
    "notify": {"telegram_token": "", "telegram_chat": "", "discord_url": "",
               "on_new_ev": True},
}

_CONF_RANK = {"VERY LOW": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}


class Autopilot(object):
    """ctx supplies the server's data functions so there are no circular imports:
    dict(get_schedule, get_match, get_team_rounds, get_player_log, http_get,
         cache_dir). State + settings live in cache/ as plain JSON."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.cfg_path = os.path.join(ctx["cache_dir"], "autopilot_cfg.json")
        self.state_path = os.path.join(ctx["cache_dir"], "autopilot_state.json")
        # shared with the interactive match view when the server passes one in
        self.store = ctx.get("odds_store") or OD.OddsStore(
            os.path.join(ctx["cache_dir"], "odds_store.json"))
        self.lock = threading.Lock()
        self.busy = False
        self.last_error = None
        self._seen_alerts = set()
        self._load()
        t = threading.Thread(target=self._loop, daemon=True)
        t.start()

    # ── config / state persistence ─────────────────────────────────────────
    def _load(self):
        self.cfg = dict(DEFAULT_CFG)
        try:
            with open(self.cfg_path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            for k, v in saved.items():
                if k in ("providers", "notify") and isinstance(v, dict):
                    d = dict(DEFAULT_CFG[k]); d.update(v); self.cfg[k] = d
                else:
                    self.cfg[k] = v
        except Exception:
            pass
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                self.state = json.load(f)
        except Exception:
            self.state = {"scanned_at": None, "matches": [], "queue": [],
                          "log": [], "scans": 0}
        self._seen_alerts = set(self.state.get("alerted_keys") or [])

    def save_cfg(self, patch):
        with self.lock:
            for k, v in (patch or {}).items():
                if k not in DEFAULT_CFG:
                    continue
                if k in ("providers", "notify") and isinstance(v, dict):
                    d = dict(self.cfg.get(k) or {}); d.update(v); self.cfg[k] = d
                else:
                    self.cfg[k] = v
            with open(self.cfg_path, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, indent=1)
            return self.cfg

    def _save_state(self):
        self.state["alerted_keys"] = sorted(self._seen_alerts)[-400:]
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.state, f)
        os.replace(tmp, self.state_path)

    def public_cfg(self):
        c = json.loads(json.dumps(self.cfg))
        n = c.get("notify") or {}
        if n.get("telegram_token"):
            n["telegram_token"] = n["telegram_token"][:6] + "…(saved)"
        return c

    # ── the loop ────────────────────────────────────────────────────────────
    def _loop(self):
        time.sleep(8)  # let the server finish booting
        while True:
            try:
                due = (self.cfg.get("enabled")
                       and not self.busy
                       and (self.state.get("scanned_at") or 0)
                       < (time.time() - self.cfg["interval_min"] * 60) * 1000)
                if due:
                    self.scan()
            except Exception as e:
                self.last_error = "%s: %s" % (type(e).__name__, e)
            time.sleep(20)

    # ── one scan ────────────────────────────────────────────────────────────
    def scan(self, force_match_ids=None):
        with self.lock:
            if self.busy:
                return {"busy": True}
            self.busy = True
        started = time.time()
        log = []
        try:
            result = self._scan_inner(force_match_ids, log)
            self.last_error = None
            return result
        except Exception as e:
            self.last_error = "%s: %s" % (type(e).__name__, e)
            log.append("scan crashed: " + self.last_error)
            traceback.print_exc()
            return {"error": self.last_error}
        finally:
            with self.lock:
                self.busy = False
                self.state["log"] = (log + (self.state.get("log") or []))[:40]
                self.state["last_scan_s"] = round(time.time() - started, 1)
                self._save_state()

    def _scan_inner(self, force_match_ids, log):
        ctx, cfg = self.ctx, self.cfg
        now_ms = time.time() * 1000
        sched = ctx["get_schedule"](2)
        window = cfg["lookahead_h"] * 3600e3
        targets = []
        for m in sched.get("matches", []):
            if force_match_ids and str(m["id"]) in [str(x) for x in force_match_ids]:
                targets.append(m)
                continue
            if force_match_ids:
                continue
            # only PRE-MATCH: the match-market model prices from a standing start,
            # so a live match (maps already played) would be mispriced. Skip live.
            if m.get("status") != "upcoming":
                continue
            if m.get("ts") and (m["ts"] - now_ms) > window:
                continue
            if m.get("ts") and (m["ts"] - now_ms) < -20 * 60e3:
                continue                      # already started ~20min+ ago
            if MK.classify_tier(m.get("event")) not in cfg["tiers"]:
                continue
            if m.get("team1") in ("TBD", "") or m.get("team2") in ("TBD", ""):
                continue
            targets.append(m)
        targets = targets[: max(1, int(cfg["max_matches_per_scan"]))]
        log.append("scan: %d target match(es) in window" % len(targets))

        # ONE Pinnacle board pull covers every match this scan (public guest API)
        board, prov_status = None, {}
        if cfg.get("use_pinnacle"):
            board = (ctx["pinnacle_board"]() if ctx.get("pinnacle_board")
                     else PV.fetch_pinnacle_board(ctx["http_get"]))
            if board.get("error"):
                prov_status["pinnacle"] = {"ok": False, "detail": board["error"]}
                log.append("pinnacle: " + board["error"])
            else:
                prov_status["pinnacle"] = {"ok": True,
                                           "matchups": len(board.get("matchups") or [])}
                log.append("pinnacle: %d valorant matchup(s) live" % len(board.get("matchups") or []))
        self._pin_board = board

        matches_out, queue = [], []
        for m in targets:
            try:
                entry = self._price_one(m, log, board=board)
                if entry:
                    matches_out.append(entry)
                    queue.extend(entry.get("ev_rows") or [])
            except Exception as e:
                log.append("match %s failed: %s" % (m.get("id"), e))

        queue.sort(key=lambda r: -(r.get("ev") or 0))
        self.state.update({
            "scanned_at": int(now_ms),
            "matches": matches_out,
            "queue": queue,
            "provider_status": prov_status,
            "scans": (self.state.get("scans") or 0) + 1,
        })
        self._alert_new(queue)
        log.append("scan done: %d priced, %d EV+ row(s)" % (len(matches_out), len(queue)))
        return {"ok": True, "priced": len(matches_out), "queue": len(queue)}

    def _price_one(self, sched_row, log, board=None):
        ctx, cfg = self.ctx, self.cfg
        mid = str(sched_row["id"])
        md = ctx["get_match"](mid)
        teams = md.get("teams") or []
        if len(teams) < 2:
            return None
        bo = 3
        if md.get("bo"):
            b = "".join(c for c in md["bo"] if c.isdigit())
            bo = int(b) if b in ("1", "3", "5") else 3

        trA = ctx["get_team_rounds"](teams[0]["id"], teams[0].get("slug") or "x")
        trB = ctx["get_team_rounds"](teams[1]["id"], teams[1].get("slug") or "x")
        profA, profB = MK.build_profile(trA), MK.build_profile(trB)
        model = MK.price_match(profA, profB, best_of=bo,
                               veto_steps=md.get("veto"), seed=int(mid) if mid.isdigit() else 1)

        # ── odds ingestion (auto sources first, then your custom URL) ─────────
        # 1. Pinnacle: find this match in the board pulled once for the scan
        if cfg.get("use_pinnacle") and board and not board.get("error"):
            mu, ori = PV.pinnacle_find(board, teams[0]["name"], teams[1]["name"],
                                       md.get("ts"))
            if mu:
                rows = PV.pinnacle_rows_for(mu, ori)
                if rows:
                    self.store.put(mid, rows, "pinnacle")
                    log.append("match %s: pinnacle %d market(s)" % (mid, len(rows)))
        # 2. vlr's embedded sponsor moneylines (free — came with the match page)
        if cfg.get("use_vlr_odds") and md.get("book_odds"):
            self.store.put(mid, md["book_odds"], "vlr-embed")
        # 3. your own odds URL, if set
        prov = OD.fetch_provider(cfg.get("providers"), {
            "id": mid, "team1": teams[0]["name"], "team2": teams[1]["name"],
            "ts": md.get("ts")}, ctx["http_get"])
        if prov["rows"]:
            self.store.put(mid, prov["rows"], "provider")
            log.append("match %s: custom provider gave %d odds rows" % (mid, len(prov["rows"])))
        for e in prov["errors"]:
            log.append("match %s provider: %s" % (mid, e))
        stored = self.store.get(mid)

        ev_rows = []
        min_rank = _CONF_RANK.get(cfg.get("min_conf") or "MEDIUM", 2)
        max_odds = float(cfg.get("max_odds") or 4.5)
        sharp_pp = float(cfg.get("sharp_flag_pp") or 8) / 100.0
        market_trust = float(cfg.get("market_trust", 0.5))
        fair = OD.fair_prob_map(stored.get("rows", []))
        # dedupe: one signal per (market,scope,sel,line) — keep the best price
        seen_best = {}
        for r in stored.get("rows", []):
            got = OD.market_model_p(model, r)
            if not got:
                continue
            p_model, conf, note = got
            odds = r.get("odds")
            if not odds or odds > max_odds:
                continue                       # longshot tail: model noisy, book sharp
            # regress the model toward the sharp no-vig fair price before pricing:
            # a big disagreement with a sharp book is usually a wrong input, not value
            fp = OD.fair_lookup(fair, r)
            p = OD.temper_toward_market(p_model, fp, market_trust)
            ev = MK.calc_ev(p, odds)
            if ev is None or ev < cfg["min_ev"]:
                continue
            if _CONF_RANK.get(conf or "LOW", 1) < min_rank:
                continue
            if fp is not None and abs(p_model - fp) > sharp_pp:
                note = ((note + " · ") if note else "") + \
                       "model %+.0fpp vs sharp — tempered to %.0f%%" % ((p_model - fp) * 100, p * 100)
            sel_label = r.get("sel_name") or r.get("sel")
            if r["sel"] == "A":
                sel_label = teams[0]["name"]
            elif r["sel"] == "B":
                sel_label = teams[1]["name"]
            key = (r["market"], r.get("scope") or "match", r["sel"], r.get("line"))
            row = {
                "match_id": mid,
                "match": "%s vs %s" % (teams[0]["name"], teams[1]["name"]),
                "event": md.get("event") or "",
                "ts": md.get("ts"),
                "market": r["market"], "scope": r["scope"], "sel": r["sel"],
                "sel_label": sel_label, "line": r.get("line"),
                "odds": odds, "book": r.get("book"),
                "model_p": round(p_model, 4), "used_p": round(p, 4),
                "fair": round(1.0 / p, 3) if p > 0 else None,
                "book_fair": round(fp, 4) if fp is not None else None,
                "ev": round(ev, 4), "conf": conf, "note": note,
                "kelly": round(max(0.0, (p * odds - 1) / (odds - 1))
                               * cfg.get("kelly_frac", 0.25), 4) if odds > 1 else 0,
            }
            if key not in seen_best or row["ev"] > seen_best[key]["ev"]:
                seen_best[key] = row
        ev_rows = list(seen_best.values())

        # warm player logs so the kill-prop board is instant when you open the match
        prefetched = 0
        if cfg.get("prefetch_players"):
            for t in teams:
                for p in (t.get("roster") or [])[:6]:
                    role = (p.get("role") or "").lower()
                    if role and ("coach" in role or "manager" in role or "inactive" in role or "sub" in role):
                        continue
                    try:
                        ctx["get_player_log"](p["player_id"], p.get("slug") or "x", 40, 24)
                        prefetched += 1
                    except Exception:
                        pass
        return {
            "match_id": mid, "teams": [teams[0]["name"], teams[1]["name"]],
            "event": md.get("event") or "", "ts": md.get("ts"), "bo": bo,
            "series_pA": round(model["series"]["p_match"], 4),
            "conf": model["conf"],
            "maps_order": model.get("maps_order"),
            "locked": model.get("locked_maps"),
            "odds_rows": len(stored.get("rows", [])),
            "odds_sources": stored.get("books") or stored.get("sources") or [],
            "ev_rows": ev_rows,
            "players_prefetched": prefetched,
        }

    # ── alerts on new EV+ finds ─────────────────────────────────────────────
    def _alert_new(self, queue):
        ncfg = self.cfg.get("notify") or {}
        if not ncfg.get("on_new_ev"):
            return
        fresh = []
        for r in queue:
            key = "%s|%s|%s|%s|%s" % (r["match_id"], r["market"], r["scope"],
                                      r["sel"], r.get("line"))
            if key in self._seen_alerts:
                continue
            self._seen_alerts.add(key)
            fresh.append(r)
        if not fresh:
            return
        bank = float(self.cfg.get("bankroll") or 0)
        cur = self.cfg.get("currency") or ""
        lines = ["\U0001F3AF VALEV — %d new EV+ signal%s:" % (len(fresh), "" if len(fresh) == 1 else "s")]
        for r in fresh[:8]:
            usedp = r.get("used_p", r.get("model_p"))
            scope = "" if r["scope"] == "match" else (r["scope"] + " ")
            line = (" %+g" % r["line"]) if r.get("line") is not None else ""
            stake = ""
            if bank > 0 and r.get("kelly"):
                stake = " · stake %s%s" % (cur, int(round(r["kelly"] * bank)))
            sharp = ""
            if r.get("book_fair") is not None:
                sharp = " (sharp %.0f%%)" % (r["book_fair"] * 100)
            lines.append("• %s\n  %s%s %s%s @ %.2f (%s) — %.0f%%%s, EV %+.1f%%, %s%s"
                         % (r["match"], scope, r["market"].replace("_", " "), r["sel_label"], line,
                            r["odds"], r.get("book") or "book", usedp * 100, sharp,
                            r["ev"] * 100, r["conf"], stake))
        lines.append("↳ open VALEV, check the receipts, then place it on your book.")
        NT.send_all(ncfg, "\n".join(lines))
