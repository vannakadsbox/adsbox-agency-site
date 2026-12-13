#!/usr/bin/env python3
"""Schedule the daily tip posters as Facebook photo posts at 19:00 Asia/Phnom_Penh.
  python3 tools/reel/fb_poster_schedule.py POSTER_DIR_PARENT [--only YYYY-MM-DD] [--hour 19] | --check
Reads <parent>/posters/schedule.json {date: {n, file, caption}}; records results in <parent>/posters/log.json
(committed to the video-queue branch by the workflow). Uses facebook.py's Page token (FB_PAGE_ID, FB_PAGE_TOKEN)."""
import datetime, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facebook as F  # noqa: E402

TZ = datetime.timezone(datetime.timedelta(hours=7))

def main():
    a = sys.argv[1:]
    base = a[0]
    sched = json.load(open(os.path.join(base, "posters/schedule.json")))
    logp = os.path.join(base, "posters/log.json")
    log = json.load(open(logp)) if os.path.exists(logp) else {}
    name, pt = F.page_token()
    if "--check" in a:
        x = F.graph("GET", f"{F.PAGE_ID}/scheduled_posts", {"fields": "id,scheduled_publish_time,message", "limit": "100", "access_token": pt})
        if x.get("error"):
            print("check error:", x["error"].get("message"))
        for r in x.get("data", []):
            print("scheduled:", r.get("scheduled_publish_time"), r.get("id"), (r.get("message") or "")[:40].replace("\n", " "))
        print("total scheduled posts on the Page:", len(x.get("data", [])))
        return 0
    only = a[a.index("--only") + 1] if "--only" in a else None
    hour = int(a[a.index("--hour") + 1]) if "--hour" in a else 19
    now, ok, bad = datetime.datetime.now(TZ), 0, 0
    for d, p in sorted(sched.items()):
        if (only and d != only) or d in log:
            continue
        when = datetime.datetime.fromisoformat(d).replace(hour=hour, tzinfo=TZ)
        if when - now < datetime.timedelta(minutes=20):
            continue
        r = F.curl(["-X", "POST", f"{F.GRAPH}/{F.PAGE_ID}/photos", "-F", f"access_token={pt}", "-F", "published=false",
                    "-F", f"scheduled_publish_time={int(when.timestamp())}", "--form-string", f"caption={p['caption']}",
                    "-F", f"source=@{os.path.join(base, p['file'])}"])
        pid = r.get("post_id") or r.get("id")
        if r.get("error") or not pid:
            F.note("error", f"{d} poster {p['n']}: {(r.get('error') or {}).get('message', r)}")
            bad += 1
            continue
        log[d] = {"n": p["n"], "post_id": pid, "photo_id": r.get("id"), "scheduled_for": when.isoformat()}
        json.dump(log, open(logp, "w"), indent=1)
        print(f"{d} poster #{p['n']:02d}: scheduled {pid} for {when:%Y-%m-%d %H:%M} (+07)")
        ok += 1
    F.note("notice", f"scheduled {ok} poster(s) on {name}; {bad} problem(s)")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
