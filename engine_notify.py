#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VALEV v8 — alerts
=================
Pushes autopilot finds to YOUR endpoints (a Telegram bot you created, or a
Discord webhook on your own server). Both are plain HTTPS POSTs — stdlib only.
Nothing is sent anywhere unless you paste a token/URL into settings.
"""

import json
import urllib.request


def _post_json(url, payload, timeout=15):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "User-Agent": "VALEV/8.0 (self-hosted alerts)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status


def send_telegram(bot_token, chat_id, text):
    """Create a bot with @BotFather, put the token + your chat id in settings."""
    if not bot_token or not chat_id:
        return False, "telegram not configured"
    try:
        url = "https://api.telegram.org/bot%s/sendMessage" % bot_token
        code = _post_json(url, {"chat_id": chat_id, "text": text[:4000],
                                "disable_web_page_preview": True})
        return code == 200, "HTTP %d" % code
    except Exception as e:
        return False, str(e)


def send_discord(webhook_url, text):
    """Server Settings -> Integrations -> Webhooks -> copy the URL into settings."""
    if not webhook_url:
        return False, "discord not configured"
    try:
        code = _post_json(webhook_url, {"content": text[:1900]})
        return code in (200, 204), "HTTP %d" % code
    except Exception as e:
        return False, str(e)


def send_all(cfg, text):
    """cfg = settings['notify']. Returns a result per configured channel."""
    cfg = cfg or {}
    out = {}
    if cfg.get("telegram_token") and cfg.get("telegram_chat"):
        ok, why = send_telegram(cfg["telegram_token"], cfg["telegram_chat"], text)
        out["telegram"] = {"ok": ok, "detail": why}
    if cfg.get("discord_url"):
        ok, why = send_discord(cfg["discord_url"], text)
        out["discord"] = {"ok": ok, "detail": why}
    return out
