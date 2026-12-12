# GENIUS Lab website

Kangwon National University, Department of Real Estate — GENIUS Lab 홈페이지

- 주소: https://cheonjaelee.github.io/knu-genius/
- 디자인: `index.html` 한 파일
- 내용: `data/` 폴더의 JSON 파일 4개 (디자인은 건드리지 않고 내용만 수정)

## 파일 구성

| 파일 | 내용 |
|---|---|
| `data/lab.json` | 연구실 소개, 연구분야, 교수 정보(경력·학력·대외활동·강의) |
| `data/members.json` | 구성원, 졸업생 |
| `data/publications.json` | 논문·저서·학술대회 발표·심사 중·진행 중 연구 |
| `data/news.json` | 소식 (영문 요약 + 한글 원문 + 사진) |
| `images/news/` | 소식 사진 |

## 자주 하는 수정

**소식 추가** — `data/news.json` 맨 위에 한 항목 추가, 사진은 `images/news/`에 업로드

```json
{"date":"2026-12-10","tag":"talk","title":"한글 제목","summary":"한글 한 줄 요약","body":"한글 본문",
 "title_en":"English title","text_en":"One or two sentences.","people":["정진태"],
 "images":["images/news/2026-12-10-1.jpg"],"link":""}
```

`tag`: `award` 수상, `talk` 발표, `conference` 학회, `lecture` 강의, `lab` 연구실, `exchange` 교류, `media` 미디어
`link`: 언론 기사 주소(있을 때만)

**논문 추가** — `data/publications.json`에 한 항목 추가

```json
{"type":"dom","year":2027,"authors":"정진태, 이천재","title":"한글 원제","title_en":"Official English title",
 "venue":"국토계획, 62(1), 1–20","index":"KCI","doi":"10.xxxx/xxxx"}
```

`type`: `intl` 국제 학술지, `dom` 국내 학술지, `book` 저서·워킹페이퍼, `iconf`/`dconf` 국제·국내 발표, `review` 심사 중, `wip` 진행 중

`review`·`wip`은 직접 고치지 않음: Genius Lab 노션 **연구·논문** 표에서 `홈페이지 게시`에 체크한 행을 하루 세 번 가져옴. `단계`가 투고·심사 중/수정 중이면 Under review, 게재 확정이면 Journal articles에 실릴 때까지 Under review에 (accepted)로 표시, 초고 작성/교수 검토면 Work in progress. 저자는 `저자 표기` 열에 홈페이지에 보일 그대로 입력
게재된 논문은 ORCID 자동 업데이트(Pull request)로 Journal articles에 추가되고, 그때 Under review에서 자동으로 빠짐

## 자동화 (Actions 탭)

- **Update publications** — 매주 월요일 오전 ORCID(0000-0001-9149-2714)로 새 논문을 찾아 Pull request 생성. 내용 확인 후 Merge하면 홈페이지에 반영
- **Fetch news photos** — 구글 사이트의 소식 사진 43장을 한 번에 가져오기 (처음 한 번만 실행)

## 미리보기

`data/` 파일을 읽어 오기 때문에 파일을 더블클릭하면 내용이 비어 보임. 로컬에서 볼 때는 폴더에서 `python3 -m http.server` 실행 후 http://localhost:8000
