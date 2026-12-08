#!/usr/bin/env python3
"""Накопительный сборщик RankedPick: Brawl Stars API -> data.json с разбивкой по рангам Ranked (окно 7 дней).
Env: BS_KEY (обяз.), BS_BASE (прокси), SEED_TAGS (твои теги через запятую — стартовые игроки). Аргумент: лимит логов."""
import os, sys, json, time, random, hashlib, urllib.request, urllib.parse
from collections import defaultdict, deque
KEY = os.environ["BS_KEY"]; MAXP = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
API = os.environ.get("BS_BASE", "https://bsproxy.royaleapi.dev/v1")
SEEDS = ["#" + t.strip().lstrip("#").upper() for t in os.environ.get("SEED_TAGS", "").split(",") if t.strip()]
MODES = {"gemGrab": "Gem Grab", "brawlBall": "Brawl Ball", "heist": "Heist",
         "bounty": "Bounty", "hotZone": "Hot Zone", "knockout": "Knockout"}
CLS = {"Damage Dealer": "Damage", "Artillery": "Thrower"}
MAPPAIR = {x.strip() for x in os.environ.get("MAP_PAIR_RANKS", "legendary").split(",") if x.strip()}
BUILTIN = {"Shelly": "Damage", "Colt": "Marksman", "Bull": "Tank", "Brock": "Marksman", "Rico": "Marksman", "Spike": "Damage", "Barley": "Thrower", "Jessie": "Support", "Nita": "Damage", "Dynamike": "Thrower", "El Primo": "Tank", "Mortis": "Assassin", "Crow": "Assassin", "Poco": "Support", "Bo": "Controller", "Piper": "Marksman", "Pam": "Support", "Tara": "Damage", "Darryl": "Tank", "Penny": "Thrower", "Frank": "Tank", "Gene": "Controller", "Tick": "Thrower", "Leon": "Assassin", "Rosa": "Tank", "Carl": "Damage", "Bibi": "Tank", "8-Bit": "Damage", "Sandy": "Controller", "Bea": "Marksman", "Emz": "Controller", "Mr. P": "Thrower", "Max": "Support", "Jacky": "Tank", "Gale": "Controller", "Nani": "Marksman", "Surge": "Damage", "Colette": "Damage", "Amber": "Damage", "Lou": "Controller", "Byron": "Support", "Edgar": "Assassin", "Stu": "Assassin", "Belle": "Marksman", "Squeak": "Controller", "Grom": "Thrower", "Buzz": "Assassin", "Griff": "Damage", "Ash": "Tank", "Lola": "Damage", "Fang": "Assassin", "Eve": "Thrower", "Mandy": "Marksman"}
KEEP_DAYS, ROT_DAYS, RK_TTL = 7, 2, 3 * 86400
CAPS = {"mythic": 0.2, "legendary": 0.5, "masters": 0.3}
BUCKETS = ("mythic", "legendary", "masters")
bucket = lambda r: "low" if r <= 12 else "mythic" if r <= 15 else "legendary" if r <= 18 else "masters"

def add(d, k, won):
    x = d.setdefault(k, [0, 0]); x[1] += 1; x[0] += won

def get(url, auth=True):
    req = urllib.request.Request(url, headers=({"Authorization": "Bearer " + KEY} if auth else {}) | {"User-Agent": "Mozilla/5.0 RankedPick"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r: return json.load(r)
    except Exception as e:
        print("skip", url[-45:], e); return None

try: st = json.load(open("state.json"))
except Exception: st = {}
if st.get("ver") != 2: st = {"ver": 2}
for k, v in (("seen", {}), ("days", {}), ("rk", {}), ("last", {})): st.setdefault(k, v)
now = int(time.time()); stats = {"pairbattles": 0, "profiles": 0, "reads": defaultdict(int), "battles": defaultdict(int)}

def rank_of(tag):
    e = st["rk"].get(tag)
    if e and now - e[1] < RK_TTL: return e[0] or None
    p = get(API + "/players/" + urllib.parse.quote(tag)); stats["profiles"] += 1; time.sleep(0.05)
    if not p: return (e[0] or None) if e else None
    r = p.get("rankedRank")
    if r is None: r = p.get("highestSeasonRankedRank")
    st["rk"][tag] = [r or 0, now]
    return r or None

top = [p["tag"] for p in (get(API + "/rankings/global/players?limit=200") or {"items": []})["items"]]
known = list(st["rk"]); random.shuffle(known)
queue = deque(dict.fromkeys(SEEDS + top + known)); seen_p = set(queue)
reads = 0; calls_cap = MAXP * 3
while queue and reads < MAXP and stats["profiles"] < calls_cap:
    tag = queue.popleft()
    r = rank_of(tag)
    if r is None: continue
    bk = bucket(r)
    if bk not in CAPS or stats["reads"][bk] >= MAXP * CAPS[bk]: continue
    log = get(API + "/players/" + urllib.parse.quote(tag) + "/battlelog"); time.sleep(0.05)
    reads += 1; stats["reads"][bk] += 1
    for it in (log or {}).get("items", []):
        b = it.get("battle", {}); ev = it.get("event", {}); teams = b.get("teams")
        mode = MODES.get(ev.get("mode"))
        if not mode or not teams or len(teams) != 2 or b.get("type") not in ("ranked", "soloRanked"): continue
        if b.get("result") not in ("victory", "defeat"): continue
        tags = sorted(p["tag"] for t in teams for p in t)
        h = hashlib.md5((it["battleTime"] + "".join(tags)).encode()).hexdigest()[:12]
        day = it["battleTime"][:8]
        if h in st["seen"]: continue
        st["seen"][h] = day
        for t in tags:
            if t not in seen_p: seen_p.add(t); queue.append(t)
        mine = [i for i, t in enumerate(teams) if any(p["tag"] == tag for p in t)]
        if not mine: continue
        win = mine[0] if b["result"] == "victory" else 1 - mine[0]
        m = ev.get("map") or "?"
        dd = st["days"].setdefault(day, {"c": {}, "b": {}})
        dd["c"].setdefault(mode, {}); dd["c"][mode][m] = dd["c"][mode].get(m, 0) + 1
        lk = mode + "|" + m; st.setdefault("last", {})[lk] = max(st["last"].get(lk, ""), it["battleTime"])
        bb = dd["b"].setdefault(bk, {"w": {}, "v": {}, "t": {}, "n": 0}); bb["n"] += 1; stats["battles"][bk] += 1
        mp = bk in MAPPAIR
        if mp: stats["pairbattles"] += 1
        vm = bb.setdefault("vm", {}).setdefault(m, {}) if mp else None
        tm = bb.setdefault("tm", {}).setdefault(m, {}) if mp else None
        for i, t in enumerate(teams):
            for p in t:
                a = p["brawler"]["name"].title(); won = int(i == win)
                c = bb["w"].setdefault(m, {}).setdefault(a, [0, 0]); c[1] += 1; c[0] += won
                for q in teams[1 - i]:
                    key = a + "|" + q["brawler"]["name"].title(); add(bb["v"], key, won)
                    if mp: add(vm, key, won)
                for q in t:
                    if q is not p:
                        key = a + "|" + q["brawler"]["name"].title(); add(bb["t"], key, won)
                        if mp: add(tm, key, won)
    if reads % 50 == 0: print(reads, "логов,", stats["profiles"], "профилей,", dict(stats["battles"]))

keep = sorted(st["days"])[-KEEP_DAYS:]
st["days"] = {k: st["days"][k] for k in keep}
st["seen"] = {h: d for h, d in st["seen"].items() if d in st["days"]}
if len(st["rk"]) > 30000: st["rk"] = dict(sorted(st["rk"].items(), key=lambda x: -x[1][1])[:30000])

def build(target):
    wr = defaultdict(lambda: defaultdict(lambda: [0, 0])); vs = defaultdict(dict); tw = defaultdict(dict); n = 0; vm = {}; tm = {}
    for k in keep:
        for bn, bb in st["days"][k]["b"].items():
            if bn not in BUCKETS or (target != "all" and bn != target): continue
            n += bb.get("n", 0)
            for m, bs in bb["w"].items():
                for br, (w, g) in bs.items(): wr[m][br][0] += w; wr[m][br][1] += g
            for src, dst in (("v", vs), ("t", tw)):
                for key, (w, g) in bb[src].items():
                    x1, x2 = key.split("|"); x = dst[x1].setdefault(x2, [0, 0]); x[0] += w; x[1] += g
            if target in MAPPAIR:
                for src, dst in (("vm", vm), ("tm", tm)):
                    for m, pairs in bb.get(src, {}).items():
                        for key, (w, g) in pairs.items():
                            x1, x2 = key.split("|"); x = dst.setdefault(m, {}).setdefault(x1, {}).setdefault(x2, [0, 0]); x[0] += w; x[1] += g
    cut = lambda T: {a: {b: v for b, v in d.items() if v[1] >= 3} for a, d in T.items()}
    res = {"wr": {m: dict(v) for m, v in wr.items()}, "vs": cut(vs), "with": cut(tw)}
    if target in MAPPAIR:
        cm = lambda T: {m: {a: {b: v for b, v in d.items() if v[1] >= 4} for a, d in A.items()} for m, A in T.items()}
        res["vm"], res["tm"] = cm(vm), cm(tm)
        def tomode(T):
            o = {}
            for m, A in T.items():
                md = map2mode.get(m)
                if not md: continue
                for a, d in A.items():
                    for b, (w, g) in d.items():
                        x = o.setdefault(md, {}).setdefault(a, {}).setdefault(b, [0, 0]); x[0] += w; x[1] += g
            return {md: {a: {b: v for b, v in d.items() if v[1] >= 3} for a, d in A.items()} for md, A in o.items()}
        res["vo"], res["to"] = tomode(vm), tomode(tm)
    return res, n

map2mode = {}
for k in keep:
    for mode, ms in st["days"][k]["c"].items():
        for m in ms: map2mode[m] = mode
ranks, counts = {}, {}
for tg in ("all",) + BUCKETS: ranks[tg], counts[tg] = build(tg)
cnt = defaultdict(lambda: defaultdict(int))
for k in keep[-ROT_DAYS:]:
    for mode, ms in st["days"][k]["c"].items():
        for m, c in ms.items(): cnt[mode][m] += c
from datetime import datetime, timedelta
tp = lambda x: datetime.strptime(x[:15], "%Y%m%dT%H%M%S")
last = st.get("last", {}); lim = tp(max(last.values())) - timedelta(hours=12) if last else None
maps = {mode: [m for m, g in sorted(d.items(), key=lambda x: -x[1]) if g >= 5 and (lim is None or tp(last.get(mode + "|" + m, "19700101T000000")) >= lim)][:8]
        for mode, d in cnt.items()}
out = {"updated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "maps": maps, "ranks": ranks, "counts": counts}

off = get(API + "/brawlers") or {"items": []}
cl = {}
bro = get("https://api.brawlify.com/v1/brawlers", auth=False)
for b in (bro or {}).get("list", []): cl[b["name"].title()] = CLS.get(b["class"]["name"], b["class"]["name"])
print("классов из Brawlify:", len(cl))
names = sorted({b["name"].title() for b in off["items"]} | set(cl))
FIX = {"Rey": "Marksman", "Ruby": "Damage"}  # новые бойцы, которых может не быть в Brawlify
out["brawlers"] = [{"n": n, "c": cl.get(n) or BUILTIN.get(n) or FIX.get(n, "?")} for n in names]
json.dump(out, open("data.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump(st, open("state.json", "w"), separators=(",", ":"))
json.dump({"profiles": stats["profiles"], "reads": stats["reads"], "new_battles": stats["battles"], "window_battles": counts,
           "known_players": len(st["rk"]),
           "pair_battles_this_run": stats["pairbattles"],
           "pair_entries": {tg: {k: sum(len(d) for A in ranks[tg].get(k, {}).values() for d in A.values()) for k in ("vm", "vo")} for tg in MAPPAIR if tg in ranks}}, open("diag.json", "w"), ensure_ascii=False, indent=1)
print("готово. новых боёв по рангам:", dict(stats["battles"]), "| в окне:", counts)
