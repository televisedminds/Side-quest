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

DEFAULT_CFG = {
    "enabled": False,
    "interval_min": 12,          # scan cadence
    "lookahead_h": 30,           # price matches starting within this window
    "tiers": ["EWC", "VCT", "CHL"],
    "max_matches_per_scan": 6,   # politeness budget (new, uncached matches)
    "prefetch_players": True,    # also warm player logs for the kill-prop board
    "min_ev": 0.03,
    "min_conf": "MEDIUM",        # MEDIUM or HIGH gate for the queue
    "kelly_frac": 0.25,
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
        self.store = OD.OddsStore(os.path.join(ctx["cache_dir"], "odds_store.json"))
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
            if m.get("status") not in ("upcoming", "live"):
                continue
            if m.get("ts") and (m["ts"] - now_ms) > window:
                continue
            if MK.classify_tier(m.get("event")) not in cfg["tiers"]:
                continue
            if m.get("team1") in ("TBD", "") or m.get("team2") in ("TBD", ""):
                continue
            targets.append(m)
        targets = targets[: max(1, int(cfg["max_matches_per_scan"]))]
        log.append("scan: %d target match(es) in window" % len(targets))

        matches_out, queue = [], []
        for m in targets:
            try:
                entry = self._price_one(m, log)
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
            "scans": (self.state.get("scans") or 0) + 1,
        })
        self._alert_new(queue)
        log.append("scan done: %d priced, %d EV+ row(s)" % (len(matches_out), len(queue)))
        return {"ok": True, "priced": len(matches_out), "queue": len(queue)}

    def _price_one(self, sched_row, log):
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

        # odds: provider fetch (if configured) merges into the store, then join
        prov = OD.fetch_provider(cfg.get("providers"), {
            "id": mid, "team1": teams[0]["name"], "team2": teams[1]["name"],
            "ts": md.get("ts")}, ctx["http_get"])
        if prov["rows"]:
            self.store.put(mid, prov["rows"], "provider")
            log.append("match %s: provider gave %d odds rows" % (mid, len(prov["rows"])))
        for e in prov["errors"]:
            log.append("match %s provider: %s" % (mid, e))
        stored = self.store.get(mid)

        ev_rows = []
        min_rank = _CONF_RANK.get(cfg.get("min_conf") or "MEDIUM", 2)
        for r in stored.get("rows", []):
            got = OD.market_model_p(model, r)
            if not got:
                continue
            p, conf, note = got
            ev = MK.calc_ev(p, r.get("odds"))
            if ev is None or ev < cfg["min_ev"]:
                continue
            if _CONF_RANK.get(conf or "LOW", 1) < min_rank:
                continue
            sel_label = r.get("sel_name") or r.get("sel")
            if r["sel"] == "A":
                sel_label = teams[0]["name"]
            elif r["sel"] == "B":
                sel_label = teams[1]["name"]
            ev_rows.append({
                "match_id": mid,
                "match": "%s vs %s" % (teams[0]["name"], teams[1]["name"]),
                "event": md.get("event") or "",
                "ts": md.get("ts"),
                "market": r["market"], "scope": r["scope"], "sel": r["sel"],
                "sel_label": sel_label, "line": r.get("line"),
                "odds": r["odds"], "book": r.get("book"),
                "model_p": round(p, 4), "fair": round(1.0 / p, 3) if p > 0 else None,
                "ev": round(ev, 4), "conf": conf, "note": note,
                "kelly": round(max(0.0, (p * r["odds"] - 1) / (r["odds"] - 1))
                               * cfg.get("kelly_frac", 0.25), 4) if r["odds"] > 1 else 0,
            })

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
            "odds_sources": stored.get("sources") or [],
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
        lines = ["VALEV autopilot — %d new EV+ find(s):" % len(fresh)]
        for r in fresh[:8]:
            lines.append("• %s | %s %s %s%s @ %.2f — model %.0f%%, EV %+.1f%%, %s"
                         % (r["match"], r["scope"], r["market"], r["sel_label"],
                            (" %+g" % r["line"]) if r.get("line") is not None else "",
                            r["odds"], r["model_p"] * 100, r["ev"] * 100, r["conf"]))
        lines.append("Open VALEV to verify the receipts before betting.")
        NT.send_all(ncfg, "\n".join(lines))
