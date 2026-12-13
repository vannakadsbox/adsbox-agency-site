#!/usr/bin/env python3
"""Schedule the content-studio Reels natively on Facebook (11:00 Asia/Phnom_Penh on their date), so posting time
no longer depends on GitHub's cron, which can run hours late.

  python3 tools/reel/fb_schedule.py SCHEDULE_JSON QUEUE_DIR [--only YYYY-MM-DD] [--hour 11]

For every date in schedule.json that is at least 20 minutes in the future and whose video is not yet scheduled or
published (videos/log.json → facebook.state), it uploads queue/<slug>.mp4 as a Reel with video_state=SCHEDULED and
scheduled_publish_time, sets the thumbnail as cover, and records facebook.state = "scheduled" in the log.
Uses facebook.py's helpers and secrets (FB_PAGE_ID, FB_PAGE_TOKEN); nothing else on the site changes.
"""
import datetime, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import facebook as F  # noqa: E402

TZ = datetime.timezone(datetime.timedelta(hours=7))


def schedule_one(slug, mp4, thumb, when, name, pt):
    script = C.read_json(os.path.join(C.SCRIPTS, f"{slug}.json")) or {}
    caption = str(script.get("facebook_caption") or script.get("description") or "").strip()
    if not caption:
        raise SystemExit(f"no caption for {slug}")
    s = F.graph("POST", f"{F.PAGE_ID}/video_reels", {"upload_phase": "start", "access_token": pt})
    vid = s.get("video_id")
    if not vid:
        raise SystemExit(f"start failed: {(s.get('error') or {}).get('message', s)}")
    up = F.curl(["-X", "POST", s.get("upload_url") or f"https://rupload.facebook.com/video-upload/v23.0/{vid}",
                 "-H", f"Authorization: OAuth {pt}", "-H", "offset: 0", "-H", f"file_size: {os.path.getsize(mp4)}",
                 "--data-binary", f"@{mp4}"])
    if not up.get("success"):
        raise SystemExit(f"upload failed: {(up.get('error') or {}).get('message', up)}")
    ts = int(when.timestamp())
    f = F.graph("POST", f"{F.PAGE_ID}/video_reels", {"upload_phase": "finish", "video_id": vid, "access_token": pt,
                                                     "video_state": "SCHEDULED", "scheduled_publish_time": str(ts),
                                                     "description": caption})
    if not f.get("success"):
        raise SystemExit(f"finish failed: {(f.get('error') or {}).get('message', f)}")
    status = {}
    for _ in range(30):
        status = (F.graph("GET", vid, {"fields": "status", "access_token": pt}).get("status") or {})
        if status.get("video_status") in ("ready", "error") or (status.get("processing_phase") or {}).get("status") == "error":
            break
        time.sleep(10)
    cover = F.set_cover(vid, pt, thumb)
    entry = {"video_id": vid, "url": f"https://www.facebook.com/reel/{vid}", "state": "scheduled",
             "scheduled_for": when.isoformat(), "at": C.iso(), "page": name, "status": status.get("video_status"),
             "publish_phase": (status.get("publishing_phase") or {}), "cover": "set" if cover.get("success") or cover.get("id") else "default"}
    F.save_fb(slug, entry)
    return vid, status


def main():
    args = sys.argv[1:]
    if args and args[0] == "--check":  # --check VIDEO_ID: show whether Facebook holds it as scheduled
        name, pt = F.page_token()
        for vid in args[1:]:
            r = F.graph("GET", vid, {"fields": "published,scheduled_publish_time,status,created_time", "access_token": pt})
            st = r.get("status") or {}
            print(f"{vid}: published={r.get('published')} scheduled_publish_time={r.get('scheduled_publish_time')} "
                  f"video={st.get('video_status')} publishing={st.get('publishing_phase')} err={(r.get('error') or {}).get('message')}")
        return 0
    sched, qdir = json.load(open(args[0])), args[1]
    only = args[args.index("--only") + 1] if "--only" in args else None
    hour = int(args[args.index("--hour") + 1]) if "--hour" in args else 11
    now = datetime.datetime.now(TZ)
    name, pt = F.page_token()
    log = {v.get("slug"): v for v in C.log().get("videos", [])}
    done = failed = 0
    for d, slug in sorted(sched.items()):
        if only and d != only:
            continue
        when = datetime.datetime.fromisoformat(d).replace(hour=hour, tzinfo=TZ)
        if when - now < datetime.timedelta(minutes=20):
            continue
        state = ((log.get(slug) or {}).get("facebook") or {}).get("state")
        if state in ("scheduled", "published"):
            print(f"{d} {slug}: already {state}")
            continue
        mp4, thumb = os.path.join(qdir, f"{slug}.mp4"), os.path.join(qdir, f"{slug}-thumb.jpg")
        if not os.path.exists(mp4):
            F.note("warning", f"{d} {slug}: {mp4} missing")
            failed += 1
            continue
        try:
            vid, st = schedule_one(slug, mp4, thumb if os.path.exists(thumb) else None, when, name, pt)
            print(f"{d} {slug}: scheduled Reel {vid} for {when:%Y-%m-%d %H:%M} (+07) · {st.get('video_status')} · {(st.get('publishing_phase') or {}).get('status')}")
            done += 1
        except SystemExit as e:
            F.note("error", f"{d} {slug}: {e}")
            failed += 1
    F.note("notice", f"scheduled {done} Reel(s) on {name}; {failed} problem(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
