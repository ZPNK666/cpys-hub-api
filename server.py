"""
C.P.Y.S Hub — Discord Stats API Server
Деплой на Render: токен и ID берутся из переменных окружения.
"""

import os
import requests
from flask import Flask, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
GUILD_ID  = os.environ.get("GUILD_ID", "")

HEADERS = {"Authorization": f"Bot {BOT_TOKEN}"}
BASE    = "https://discord.com/api/v10"


def api(path):
    r = requests.get(BASE + path, headers=HEADERS, timeout=10)
    r.raise_for_status()
    return r.json()


@app.route("/api/discord")
def discord_stats():
    if not BOT_TOKEN or not GUILD_ID:
        return jsonify({"ok": False, "error": "BOT_TOKEN или GUILD_ID не заданы"}), 500
    try:
        guild = api(f"/guilds/{GUILD_ID}?with_counts=true")
        online_count = guild.get("approximate_presence_count", 0)
        total_count  = guild.get("approximate_member_count", 0)

        roles_data = api(f"/guilds/{GUILD_ID}/roles")
        role_map = {r["id"]: r for r in roles_data}

        members_raw = api(f"/guilds/{GUILD_ID}/members?limit=1000")

        role_counts = {}
        for m in members_raw:
            for rid in m.get("roles", []):
                role_counts[rid] = role_counts.get(rid, 0) + 1

        def get_role_label(member_role_ids):
            member_roles = [role_map[rid] for rid in member_role_ids if rid in role_map]
            member_roles.sort(key=lambda r: -r.get("position", 0))
            for r in member_roles:
                n = r["name"].lower()
                if any(w in n for w in ["admin","owner","владелец"]):
                    return "admin"
                if any(w in n for w in ["mod","модер"]):
                    return "mod"
                if "vip" in n:
                    return "vip"
            return "member"

        members_out = []
        for m in members_raw[:80]:
            u = m["user"]
            if u.get("bot"):
                continue
            mr = m.get("roles", [])
            top_roles = sorted([role_map[rid] for rid in mr if rid in role_map],
                               key=lambda r: -r.get("position", 0))
            color = f"#{top_roles[0]['color']:06x}" if top_roles and top_roles[0].get("color") else "#5865f2"
            members_out.append({
                "name":     m.get("nick") or u.get("global_name") or u["username"],
                "color":    color,
                "role":     get_role_label(mr),
                "on":       False,
                "joined":   (m.get("joined_at") or "")[:10].replace("-", "."),
                "joins":    0,
                "msgs":     0, "images": 0, "gifs": 0,
                "stickers": 0, "voice":  0, "files": 0,
            })

        roles_out = []
        for r in sorted(roles_data, key=lambda x: -role_counts.get(x["id"], 0)):
            if r["name"] == "@everyone" or not role_counts.get(r["id"], 0):
                continue
            roles_out.append({
                "name":  r["name"],
                "color": f"#{r['color']:06x}" if r.get("color") else "#5865f2",
                "count": role_counts.get(r["id"], 0),
            })

        channels = api(f"/guilds/{GUILD_ID}/channels")
        voice_channels = [
            {"name": c["name"], "members": []}
            for c in channels if c["type"] == 2
        ][:6]

        return jsonify({
            "ok": True,
            "summary": {
                "total":       total_count,
                "online":      online_count,
                "in_voice":    0,
                "boost_level": guild.get("premium_tier", 0),
                "boost_count": guild.get("premium_subscription_count", 0),
            },
            "members":        members_out,
            "roles":          roles_out[:8],
            "voice_channels": voice_channels,
        })

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/ping")
def ping():
    return jsonify({"ok": True})


if __name__ == "__main__":
    print("Сервер: http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
