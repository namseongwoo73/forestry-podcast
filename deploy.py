#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""산림기능사 기출 팟캐스트 사이트 → GitHub Pages 배포/검증 스크립트.

준비 조건: GitHub 에 공개 저장소 namseongwoo73/forestry-podcast 가 있고,
Pickle GitHub 연결에 그 저장소 접근 권한(Contents: read/write)이 있어야 한다.

사용:
  python3 work/forestry-podcast-site/deploy.py            # 커밋·push → Pages 활성화 → 라이브 URL 검증
  python3 work/forestry-podcast-site/deploy.py --check    # 저장소/Pages/라이브 상태만 확인
  python3 work/forestry-podcast-site/deploy.py --push-only "메시지"   # git add/commit/push 만
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SITE = pathlib.Path(__file__).resolve().parent
REPO = "namseongwoo73/forestry-podcast"
REMOTE = f"https://github.com/{REPO}.git"
LIVE_URL = "https://namseongwoo73.github.io/forestry-podcast/"

GIT_NAME = "namseongwoo73"
GIT_EMAIL = "namseongwoo73@users.noreply.github.com"  # 공개 커밋용 GitHub noreply 주소


def run(cmd: list[str], cwd: pathlib.Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} 실패 ({p.returncode}): {(p.stderr or p.stdout).strip()[:400]}")
    return p


def gh_api(args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return run(["gh", "api"] + args, check=check)


def repo_exists() -> bool:
    p = gh_api([f"repos/{REPO}", "--jq", ".full_name"], check=False)
    return p.returncode == 0 and p.stdout.strip() == REPO


def ensure_git() -> None:
    if not (SITE / ".git").exists():
        run(["git", "init", "-b", "main"], cwd=SITE)
    run(["git", "config", "user.name", GIT_NAME], cwd=SITE)
    run(["git", "config", "user.email", GIT_EMAIL], cwd=SITE)
    run(["git", "config", "commit.gpgsign", "false"], cwd=SITE)
    remotes = run(["git", "remote"], cwd=SITE).stdout.split()
    if "origin" not in remotes:
        run(["git", "remote", "add", "origin", REMOTE], cwd=SITE)
    else:
        run(["git", "remote", "set-url", "origin", REMOTE], cwd=SITE)


def commit_all(msg: str) -> bool:
    """변경분이 있으면 커밋한다. 커밋했으면 True."""
    ensure_git()
    run(["git", "add", "-A"], cwd=SITE)
    st = run(["git", "status", "--porcelain"], cwd=SITE).stdout.strip()
    if not st:
        return False
    run(["git", "commit", "-m", msg], cwd=SITE)
    return True


def push_main() -> None:
    cur = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=SITE).stdout.strip()
    if cur != "main":
        run(["git", "branch", "-M", "main"], cwd=SITE)
    run(["git", "push", "-u", "origin", "main"], cwd=SITE)


def push_site(msg: str) -> dict:
    """커밋 + push. 저장소가 없으면 건너뛴다."""
    if not repo_exists():
        return {"pushed": False, "reason": f"저장소 {REPO} 없음 또는 접근 권한 없음"}
    try:
        committed = commit_all(msg)
        run(["git", "fetch", "origin", "main"], cwd=SITE, check=False)
        run(["git", "rebase", "origin/main"], cwd=SITE, check=False)
        push_main()
        sha = run(["git", "rev-parse", "--short", "HEAD"], cwd=SITE).stdout.strip()
        return {"pushed": True, "committed": committed, "sha": sha}
    except Exception as e:  # noqa: BLE001
        return {"pushed": False, "reason": str(e)[:400]}


def pages_status() -> tuple[bool, str]:
    p = gh_api([f"repos/{REPO}/pages"], check=False)
    if p.returncode != 0:
        return False, (p.stderr or p.stdout).strip()[:200]
    try:
        d = json.loads(p.stdout)
        return True, f"status={d.get('status')} url={d.get('html_url')} branch={d.get('source', {}).get('branch')} path={d.get('source', {}).get('path')}"
    except Exception:  # noqa: BLE001
        return True, p.stdout.strip()[:200]


def enable_pages() -> str:
    ok, info = pages_status()
    if ok:
        return "이미 켜져 있음 · " + info
    p = gh_api([f"repos/{REPO}/pages", "-X", "POST", "-f", "build_type=legacy",
                "-f", "source[branch]=main", "-f", "source[path]=/"], check=False)
    if p.returncode == 0:
        return "Pages 활성화 완료: " + p.stdout.strip()[:200]
    # 이미 있으면 PUT 으로 재설정 시도
    p2 = gh_api([f"repos/{REPO}/pages", "-X", "PUT", "-f", "build_type=legacy",
                 "-f", "source[branch]=main", "-f", "source[path]=/"], check=False)
    if p2.returncode == 0:
        return "Pages 재설정 완료: " + p2.stdout.strip()[:200]
    raise RuntimeError(
        "Pages 활성화 실패: " + (p.stderr or p.stdout).strip()[:300]
        + f"\n→ https://github.com/{REPO}/settings/pages 에서 Source: Deploy from a branch → main / (root) → Save 를 한 번 눌러 주세요."
    )


def http_get(url: str, headers: dict | None = None, timeout: float = 20.0) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read(4096)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), b""
    except Exception as e:  # noqa: BLE001
        return 0, {}, str(e).encode()


def verify_live(episodes: list[dict], wait_s: int = 180) -> bool:
    ok_all = True
    t0 = time.time()
    status = 0
    while time.time() - t0 < wait_s:
        status, _, body = http_get(LIVE_URL)
        if status == 200 and b"<!DOCTYPE html>" in body:
            break
        print(f"  … 대기 중 ({int(time.time() - t0)}s): {LIVE_URL} → HTTP {status}")
        time.sleep(8)
    print(f"\n[라이브 검증] {LIVE_URL}")
    print(f"  · index.html      : HTTP {status} (대기 {int(time.time() - t0)}s)")
    if status != 200:
        ok_all = False
        return ok_all

    status, headers, body = http_get(LIVE_URL + "feed.xml")
    ok = status == 200 and b"<rss" in body and b"<enclosure" in body
    print(f"  · feed.xml        : HTTP {status} {'OK' if ok else 'FAIL'}")
    ok_all &= ok

    status, _, body = http_get(LIVE_URL + "episodes.json")
    ok = status == 200
    try:
        eps = json.loads(body.decode("utf-8"))
        ok = ok and isinstance(eps, list) and len(eps) == len(episodes)
    except Exception:  # noqa: BLE001
        ok = False
    print(f"  · episodes.json   : HTTP {status} {'OK' if ok else 'FAIL'}")
    ok_all &= ok

    status, _, _ = http_get(LIVE_URL + "cover.png")
    print(f"  · cover.png       : HTTP {status} {'OK' if status == 200 else 'FAIL'}")
    ok_all &= status == 200

    first = episodes[0]
    enc_url = LIVE_URL + urllib.parse.quote(first["file"])
    status, headers, body = http_get(enc_url, {"Range": "bytes=0-1023"})
    cr = headers.get("Content-Range") or headers.get("content-range") or ""
    cl = headers.get("Content-Length") or headers.get("content-length") or ""
    ok = status == 206 and len(body) == 1024 and cr.startswith("bytes 0-1023/")
    print(f"  · MP3 Range 0-1023: HTTP {status} Content-Range={cr!r} len={len(body)} ({first['file']}) {'OK' if ok else 'FAIL'}")
    ok_all &= ok

    ok_pages, info = pages_status()
    print(f"  · Pages 상태      : {info}")
    print(f"\nLIVE VERIFY: {'OK' if ok_all else 'FAIL'}")
    return ok_all


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="저장소·Pages·라이브 상태만 확인")
    ap.add_argument("--push-only", metavar="MSG", help="git add/commit/push 만")
    ap.add_argument("--wait", type=int, default=180, help="라이브 반영 대기 최대 초")
    ap.add_argument("--no-wait", action="store_true")
    args = ap.parse_args()

    if not repo_exists():
        print(
            f"BLOCKED: GitHub 저장소 {REPO} 가 없거나 Pickle GitHub 연결에 권한이 없습니다.\n"
            "  → 사용자가 github.com/new 에서 공개 저장소 'forestry-podcast' 를 만들고,\n"
            "    Pickle 앱 → 마이피클 → 연결 → GitHub (또는 https://github.com/apps/pickle/installations/new)에서\n"
            "    그 저장소 접근을 추가한 뒤 다시 실행하세요.",
            file=sys.stderr,
        )
        return 2

    episodes = json.loads((SITE / "episodes.json").read_text(encoding="utf-8"))

    if args.check:
        ok_pages, info = pages_status()
        print(f"repo: {REPO} (OK)")
        print(f"pages: {info}")
        st, _, _ = http_get(LIVE_URL)
        print(f"live: {LIVE_URL} → HTTP {st}")
        return 0 if st == 200 else 1

    if args.push_only is not None:
        res = push_site(args.push_only or "Update podcast site")
        print(json.dumps(res, ensure_ascii=False))
        return 0 if res.get("pushed") else 1

    committed = commit_all("Update podcast site")
    push_main()
    sha = run(["git", "rev-parse", "--short", "HEAD"], cwd=SITE).stdout.strip()
    print(f"PUSH OK: {REPO} main @ {sha} (커밋 생성={committed})")

    print("PAGES:", enable_pages())
    if args.no_wait:
        return 0
    ok = verify_live(episodes, wait_s=args.wait)
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001
        print("ERROR:", e, file=sys.stderr)
        sys.exit(1)
