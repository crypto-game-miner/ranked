#!/usr/bin/env python3
"""Накопительный сборщик для RankedPick: официальный Brawl Stars API -> data.json (окно 7 дней).
Env: BS_KEY (ключ с IP 45.79.218.79), BS_BASE (по умолчанию прокси RoyaleAPI). Аргумент: макс. игроков."""
import os, sys, json, time, hashlib, urllib.request, urllib.parse
from collections import defaultdict, deque
KEY = os.environ["BS_KEY"]; MAXP = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
API = os.environ.get("BS_BASE", "https://bsproxy.royaleapi.dev/v1")
MODES = {"gemGrab": "Gem Grab", "brawlBall": "Brawl Ball", "heist": "Heist",
         "bounty": "Bounty", "hotZone": "Hot Zone", "knockout": "Knockout"}
CLS = {"Damage Dealer": "Damage", "Artillery": "Thrower"}
KEEP_DAYS, ROT_DAYS = 7, 2

def get(url, auth=True):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + KEY} if auth else {})
    try:
        with urllib.request.urlopen(req, timeout=25) as r: return json.load(r)
    except Exception as e:
        print("skip", url[-45:], e); return None

try: st = json.load(open("state.json"))
except Exception: st = {}
st.setdefault("seen", {}); st.setdefault("days", {}); st.setdefault("players", [])

seeds = (get(API + "/rankings/global/players?limit=200") or {"items": []})["items"]
diag = {"types": {}}
if seeds:
    prof = get(API + "/players/" + urllib.parse.quote(seeds[0]["tag"])) or {}
    diag["profile_keys"] = sorted(prof.keys())
    diag["profile_rank_like"] = {k: v for k, v in prof.items() if any(w in k.lower() for w in ("rank", "ladder", "tier", "league"))}
    diag["profile_brawler_sample"] = (prof.get("brawlers") or [None])[0]
queue = deque(dict.fromkeys([p["tag"] for p in seeds] + st["players"]))
seen_p = set(queue); n = 0; new = 0
while queue and n < MAXP:
    tag = queue.popleft(); n += 1
    log = get(API + "/players/" + urllib.parse.quote(tag) + "/battlelog"); time.sleep(0.05)
    for it in (log or {}).get("items", []):
        b = it.get("battle", {}); ev = it.get("event", {}); teams = b.get("teams")
        mode = MODES.get(ev.get("mode"))
        diag["types"][str(b.get("type"))] = diag["types"].get(str(b.get("type")), 0) + 1
        if not mode or not teams or len(teams) != 2 or b.get("type") not in ("ranked", "soloRanked"): continue
        if b.get("result") not in ("victory", "defeat"): continue
        diag.setdefault("ranked_battle", it)
        tags = sorted(p["tag"] for t in teams for p in t)
        h = hashlib.md5((it["battleTime"] + "".join(tags)).encode()).hexdigest()[:12]
        day = it["battleTime"][:8]
        if h in st["seen"]: continue
        st["seen"][h] = day; new += 1
        for t in tags:
            if t not in seen_p: seen_p.add(t); queue.append(t)
        mine = [i for i, t in enumerate(teams) if any(p["tag"] == tag for p in t)]
        if not mine: continue
        win = mine[0] if b["result"] == "victory" else 1 - mine[0]
        m = ev.get("map") or "?"; d = st["days"].setdefault(day, {"w": {}, "c": {}})
        d["c"].setdefault(mode, {}); d["c"][mode][m] = d["c"][mode].get(m, 0) + 1
        for i, t in enumerate(teams):
            for p in t:
                c = d["w"].setdefault(m, {}).setdefault(p["brawler"]["name"].title(), [0, 0])
                c[1] += 1; c[0] += int(i == win)
        d.setdefault("v", {}); d.setdefault("t", {})
        for i, t in enumerate(teams):
            for p in t:
                a_ = p["brawler"]["name"].title(); won = int(i == win)
                for q in teams[1 - i]:
                    x = d["v"].setdefault(a_ + "|" + q["brawler"]["name"].title(), [0, 0]); x[1] += 1; x[0] += won
                for q in t:
                    if q is not p:
                        x = d["t"].setdefault(a_ + "|" + q["brawler"]["name"].title(), [0, 0]); x[1] += 1; x[0] += won
    if n % 50 == 0: print(n, "players,", new, "new battles")

keep = sorted(st["days"])[-KEEP_DAYS:]
st["days"] = {k: st["days"][k] for k in keep}
st["seen"] = {h: d for h, d in st["seen"].items() if d in st["days"]}
st["players"] = list(seen_p)[:3000]
wr = defaultdict(lambda: defaultdict(lambda: [0, 0])); cnt = defaultdict(lambda: defaultdict(int))
for k in keep:
    for m, bs in st["days"][k]["w"].items():
        for bn, (w, g) in bs.items(): wr[m][bn][0] += w; wr[m][bn][1] += g
for k in keep[-ROT_DAYS:]:
    for mode, ms in st["days"][k]["c"].items():
        for m, c in ms.items(): cnt[mode][m] += c
maps = {mode: [m for m, g in sorted(d.items(), key=lambda x: -x[1]) if g >= 20][:8] for mode, d in cnt.items()}
vs = defaultdict(dict); tw = defaultdict(dict)
for k in keep:
    for src, dst in (("v", vs), ("t", tw)):
        for key, (w, g) in st["days"][k].get(src, {}).items():
            x1, x2 = key.split("|"); x = dst[x1].setdefault(x2, [0, 0]); x[0] += w; x[1] += g
cut = lambda T: {a: {b: v for b, v in d.items() if v[1] >= 3} for a, d in T.items()}
out = {"updated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "maps": maps,
       "wr": {m: dict(v) for m, v in wr.items()}, "vs": cut(vs), "with": cut(tw)}
off = get(API + "/brawlers") or {"items": []}
cl = {}
bro = get("https://api.brawlify.com/v1/brawlers", auth=False)
for b in (bro or {}).get("list", []):
    cl[b["name"].title()] = CLS.get(b["class"]["name"], b["class"]["name"])
names = sorted({b["name"].title() for b in off["items"]} | set(cl))
out["brawlers"] = [{"n": n, "c": cl.get(n, "Damage")} for n in names]
print("бойцов:", len(names), "| с известным классом:", len(cl))
json.dump(out, open("data.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump(st, open("state.json", "w"), separators=(",", ":"))
json.dump(diag, open("diag.json", "w"), ensure_ascii=False, indent=1)
print("готово:", new, "новых боёв, всего в окне", len(st["seen"]))
