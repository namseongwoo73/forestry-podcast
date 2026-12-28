#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""산림기능사 기출 팟캐스트 사이트 빌더 (GitHub Pages 용 정적 사이트)

입력(이 폴더):
  - episodes.json  : 에피소드 목록 (맨 위 = 가장 최근 편). 단일 원본.
  - audio/*.mp3    : 오디오 파일
  - index.template.html : 웹 플레이어 템플릿 (에피소드 fallback 자리표시자 포함)
  - cover.png      : 커버 이미지 (있으면 RSS/아트워크에 사용)

출력(같은 폴더):
  - feed.xml       : Podcast RSS 2.0 피드 (절대 URL, enclosure 포함)
  - index.html     : index.template.html + 에피소드 JSON fallback
  - episodes.json  : 오디오 파일에서 용량·길이를 다시 재어 정규화

사용: python3 work/forestry-podcast-site/build_site.py
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

SITE = pathlib.Path(__file__).resolve().parent
BASE_URL = "https://namseongwoo73.github.io/forestry-podcast/"
EPISODES_JSON = SITE / "episodes.json"
TEMPLATE = SITE / "index.template.html"
INDEX_HTML = SITE / "index.html"
FEED_XML = SITE / "feed.xml"

CHANNEL_TITLE = "산림기능사 기출 팟캐스트"
CHANNEL_DESC = (
    "산림기능사 필기 기출문제를 지우와 민호가 문제·보기·정답·핵심 해설 순으로 읽어 주는 팟캐스트입니다. "
    "매일 오전 새 편이 추가됩니다."
)
CHANNEL_AUTHOR = "지우와 민호"
PLACEHOLDER = "/*__EPISODES_FALLBACK__*/null"

WD = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MO = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def fmt_duration_text(sec: float) -> str:
    s = int(sec)  # 내림 (17:04.93 → 17분 4초)
    m, s = divmod(s, 60)
    return f"{m}분 {s}초" if m else f"{s}초"


def fmt_itunes_duration(sec: float) -> str:
    s = int(sec)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def rfc822(iso: str) -> str:
    d = dt.datetime.fromisoformat(iso)
    off = d.utcoffset() or dt.timedelta(0)
    total = int(off.total_seconds())
    sign = "+" if total >= 0 else "-"
    total = abs(total)
    oh, om = divmod(total // 60, 60)
    return (
        f"{WD[d.weekday()]}, {d.day:02d} {MO[d.month - 1]} {d.year} "
        f"{d.hour:02d}:{d.minute:02d}:{d.second:02d} {sign}{oh:02d}{om:02d}"
    )


def probe_mp3(path: pathlib.Path) -> tuple[float, int]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe 실패: {path.name}: {out.stderr.strip()[:200]}")
    fmt = json.loads(out.stdout)["format"]
    return float(fmt["duration"]), int(fmt["size"])


def load_episodes() -> list[dict]:
    data = json.loads(EPISODES_JSON.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("episodes"), list):
        data = data["episodes"]
    if not isinstance(data, list):
        raise SystemExit("episodes.json 은 배열이어야 합니다.")
    return data


def normalize(episodes: list[dict]) -> list[dict]:
    seen = set()
    for i, ep in enumerate(episodes):
        for key in ("id", "title", "file"):
            if not ep.get(key):
                raise SystemExit(f"episodes.json[{i}] 에 {key} 가 없습니다.")
        if ep["id"] in seen:
            raise SystemExit(f"episodes.json 에 중복 id: {ep['id']}")
        seen.add(ep["id"])
        if not ep.get("pub_date"):
            raise SystemExit(f"{ep['id']}: pub_date 가 없습니다.")
        dt.datetime.fromisoformat(ep["pub_date"])  # 형식 검증
        p = SITE / ep["file"]
        if not p.is_file():
            raise SystemExit(f"오디오 파일 없음: {ep['file']}")
        if p.suffix.lower() != ".mp3":
            raise SystemExit(f"MP3 가 아님: {ep['file']}")
        dur, size = probe_mp3(p)
        ep["duration_sec"] = round(dur, 2)
        ep["size_bytes"] = size
        ep["duration_text"] = fmt_duration_text(dur)
        if ep.get("count"):
            ep["subtitle"] = f"{ep['count']}문항 · {ep['duration_text']}"
        elif not ep.get("subtitle"):
            ep["subtitle"] = ep["duration_text"]
    return episodes


def build_feed(episodes: list[dict]) -> str:
    has_cover = (SITE / "cover.png").is_file()
    desc = escape(CHANNEL_DESC)
    lines: list[str] = []
    a = lines.append
    a('<?xml version="1.0" encoding="UTF-8"?>')
    a('<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">')
    a("  <channel>")
    a(f"    <title>{escape(CHANNEL_TITLE)}</title>")
    a(f"    <link>{BASE_URL}</link>")
    a(f'    <atom:link href="{BASE_URL}feed.xml" rel="self" type="application/rss+xml"/>')
    a("    <language>ko</language>")
    a(f"    <description>{desc}</description>")
    a(f"    <itunes:author>{escape(CHANNEL_AUTHOR)}</itunes:author>")
    a(f"    <itunes:summary>{desc}</itunes:summary>")
    a("    <itunes:type>episodic</itunes:type>")
    a("    <itunes:explicit>false</itunes:explicit>")
    a('    <itunes:category text="Education"/>')
    if has_cover:
        a(f'    <itunes:image href="{BASE_URL}cover.png"/>')
        a("    <image>")
        a(f"      <url>{BASE_URL}cover.png</url>")
        a(f"      <title>{escape(CHANNEL_TITLE)}</title>")
        a(f"      <link>{BASE_URL}</link>")
        a("    </image>")
    if episodes:
        latest = max(episodes, key=lambda e: dt.datetime.fromisoformat(e["pub_date"]))
        a(f"    <lastBuildDate>{rfc822(latest['pub_date'])}</lastBuildDate>")
    for ep in episodes:
        url = BASE_URL + urllib.parse.quote(ep["file"])
        title = ((ep.get("episode_label") + " · ") if ep.get("episode_label") else "") + ep["title"]
        edesc = ep.get("description") or f"{ep['title']} — {ep['subtitle']}"
        a("    <item>")
        a(f"      <title>{escape(title)}</title>")
        a(f"      <link>{BASE_URL}</link>")
        a(f'      <guid isPermaLink="true">{escape(url)}</guid>')
        a(f"      <pubDate>{rfc822(ep['pub_date'])}</pubDate>")
        a(f"      <description>{escape(edesc)}</description>")
        a(f'      <enclosure url={quoteattr(url)} length="{int(ep["size_bytes"])}" type="audio/mpeg"/>')
        a(f"      <itunes:duration>{fmt_itunes_duration(ep['duration_sec'])}</itunes:duration>")
        a("      <itunes:episodeType>full</itunes:episodeType>")
        a(f"      <itunes:author>{escape(CHANNEL_AUTHOR)}</itunes:author>")
        a("      <itunes:explicit>false</itunes:explicit>")
        a("    </item>")
    a("  </channel>")
    a("</rss>")
    return "\n".join(lines) + "\n"


def build_index(episodes: list[dict]) -> str:
    tpl = TEMPLATE.read_text(encoding="utf-8")
    if PLACEHOLDER not in tpl:
        raise SystemExit("index.template.html 에 자리표시자(/*__EPISODES_FALLBACK__*/null)가 없습니다.")
    fallback = json.dumps(episodes, ensure_ascii=False).replace("</", "<\\/")
    return tpl.replace(PLACEHOLDER, fallback)


def validate(feed: str) -> None:
    root = ET.fromstring(feed.encode("utf-8"))
    assert root.tag == "rss" and root.attrib.get("version") == "2.0"
    ch = root.find("channel")
    assert ch is not None and ch.findtext("title")
    items = ch.findall("item")
    assert len(items) >= 1, "feed.xml 에 item 이 없습니다"
    for it in items:
        enc = it.find("enclosure")
        assert enc is not None, "enclosure 누락"
        assert enc.attrib["url"].startswith("https://namseongwoo73.github.io/forestry-podcast/audio/"), enc.attrib["url"]
        assert enc.attrib["type"] == "audio/mpeg"
        int(enc.attrib["length"])
        assert it.findtext("pubDate")
        assert it.findtext("guid")


def build() -> list[dict]:
    episodes = normalize(load_episodes())
    EPISODES_JSON.write_text(json.dumps(episodes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    feed = build_feed(episodes)
    validate(feed)
    FEED_XML.write_text(feed, encoding="utf-8")
    html = build_index(episodes)
    assert PLACEHOLDER not in html
    INDEX_HTML.write_text(html, encoding="utf-8")
    for ep in episodes:
        print(
            f"  · {ep['id']}: {ep['subtitle']} · {ep['size_bytes']} bytes · {ep['pub_date']} · {ep['file']}"
        )
    print(f"BUILT: {len(episodes)} episodes → index.html, feed.xml, episodes.json")
    return episodes


if __name__ == "__main__":
    try:
        build()
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"BUILD FAILED: {e}", file=sys.stderr)
        sys.exit(1)
