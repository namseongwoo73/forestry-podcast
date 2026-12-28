# 산림기능사 기출 팟캐스트 — 웹 플레이어

산림기능사 필기 기출 복원 문제를 지우·민호 두 사람이 **문제 → 보기 → 정답 → 핵심 해설** 순으로 읽어 주는 팟캐스트입니다.
공개 시험 대비용 학습 오디오이며, 개인 정보는 들어 있지 않습니다.

- 웹 플레이어: https://namseongwoo73.github.io/forestry-podcast/
- RSS 피드: https://namseongwoo73.github.io/forestry-podcast/feed.xml

## 쓰는 법

- 크롬·삼성 인터넷에서 위 주소를 열고 **재생**을 누른 뒤 화면을 꺼도 소리가 이어집니다.
  잠금화면·블루투스·차량 핸들의 재생/일시정지·±15초·이전/다음 편 조작을 지원합니다.
- 재생 속도 1x · 1.25x · 1.5x · 1.75x · 2x, −15초 / +15초, **다음 편 자동 재생**, 편별 **이어듣기 위치**를 기억합니다.
- 에피소드 카드의 `⬇ MP3 다운로드` 로 파일을 저장할 수 있고, `RSS 피드 주소 복사` 로 받은 주소를 팟캐스트 앱에 넣을 수 있습니다.
- 매일 오전 9시 무렵 새 편이 목록 맨 위에 추가됩니다.

## 구성

| 파일 | 설명 |
| --- | --- |
| `index.html` | 단독 웹 플레이어 (외부 요청·트래커 0건, 라이트/다크 대응, 모바일 최적화) |
| `episodes.json` | 에피소드 목록 (맨 위가 가장 최신 편) |
| `feed.xml` | Podcast RSS 2.0 피드 (절대 URL, enclosure 포함) |
| `audio/` | MP3 오디오 (모노 24kHz · 약 64kbps) |
| `cover.png` | 커버 이미지 (RSS 아트워크·아이콘) |

## 다시 만들기

```bash
python3 build_site.py                                   # episodes.json → feed.xml · index.html
python3 add_episode.py --mp3 <파일.mp3> --title "새 편 제목" --count 30   # 새 편 추가
python3 deploy.py                                       # 커밋·push → GitHub Pages 활성화 → 라이브 검증
```
