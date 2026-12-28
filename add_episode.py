#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""매일 새 팟캐스트 편을 웹 플레이어 사이트에 추가한다 (아침 알림 작업용).

사용 예:
  python3 work/forestry-podcast-site/add_episode.py \
      --mp3 downloads/forestry-podcast/2026-12-29_기출30문항.mp3 \
      --title "12월 29일 기출 30문항" --count 30 --push

동작:
  1) MP3 → work/forestry-podcast-site/audio/ 로 복사
  2) episodes.json 맨 위에 새 편 추가 (같은 id/file 이 있으면 교체)
  3) build_site.py 실행 → feed.xml · index.html · episodes.json 갱신
  4) --push 이면 git add/commit/push (저장소가 아직 없으면 건너뛰고 알려 준다)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_site  # noqa: E402
import deploy  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp3", required=True, help="추가할 MP3 경로 (workspace 기준 상대경로 또는 절대경로)")
    ap.add_argument("--title", required=True, help='에피소드 제목 예: "12월 29일 기출 30문항"')
    ap.add_argument("--count", type=int, default=None, help="문항 수 (예: 30)")
    ap.add_argument("--label", default=None, help="배지 표시 (기본: 날짜 M.D 예 12.29)")
    ap.add_argument("--id", dest="ep_id", default=None, help="에피소드 id (기본: 파일 이름)")
    ap.add_argument("--pub-date", default=None, help="ISO 8601 발행 시각 (기본: 지금 KST)")
    ap.add_argument("--description", default=None)
    ap.add_argument("--push", action="store_true", help="빌드 후 git commit & push")
    ap.add_argument("--commit-msg", default=None)
    args = ap.parse_args()

    src = pathlib.Path(args.mp3)
    if not src.is_absolute():
        cands = [pathlib.Path("/workspace") / src, pathlib.Path.cwd() / src]
        src = next((c for c in cands if c.is_file()), src)
    if not src.is_file():
        print(f"ERROR: MP3 파일 없음: {args.mp3}", file=sys.stderr)
        return 1
    if src.suffix.lower() != ".mp3":
        print("ERROR: .mp3 파일이 아닙니다", file=sys.stderr)
        return 1

    audio_dir = build_site.SITE / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    dst = audio_dir / src.name
    if src.resolve() != dst.resolve():
        shutil.copy2(src, dst)

    if args.pub_date:
        pub = dt.datetime.fromisoformat(args.pub_date)
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=KST)
    else:
        pub = dt.datetime.now(KST).replace(microsecond=0)
    pub_iso = pub.isoformat()

    ep_id = args.ep_id or dst.stem
    dur, size = build_site.probe_mp3(dst)
    ep: dict = {
        "id": ep_id,
        "episode_label": args.label or f"{pub.month}.{pub.day:02d}",
        "title": args.title,
        "duration_sec": round(dur, 2),
        "duration_text": build_site.fmt_duration_text(dur),
        "size_bytes": size,
        "file": f"audio/{dst.name}",
        "pub_date": pub_iso,
        "description": args.description
        or f"{args.title} — 지우와 민호가 문제, 보기, 정답, 핵심 해설 순으로 읽어 줍니다.",
    }
    if args.count:
        ep["count"] = args.count
        ep["subtitle"] = f"{args.count}문항 · {ep['duration_text']}"

    episodes = build_site.load_episodes()
    episodes = [e for e in episodes if e.get("id") != ep_id and e.get("file") != ep["file"]]
    episodes.insert(0, ep)
    build_site.EPISODES_JSON.write_text(json.dumps(episodes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    build_site.build()
    print(f"ADDED: {ep_id} → {ep['file']} ({ep['duration_text']}, {size} bytes, {pub_iso})")

    if args.push:
        msg = args.commit_msg or f"Add episode: {args.title} ({ep_id})"
        res = deploy.push_site(msg)
        print("PUSH:", json.dumps(res, ensure_ascii=False))
        if not res.get("pushed"):
            print("PUSH_SKIPPED:", res.get("reason"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
