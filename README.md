# 漢諺混寫 變換器 · 한글 → 국한문혼용 변환기

> 한글 문장을 **漢字와 한글을 섞은 표기(國漢文混用體)** 로 바꿔 주는 로컬 도구.
> 웹 UI · CLI · 파이썬 라이브러리. 인터넷도 LLM API도 필요 없습니다.

```
입력  대한민국의 경제는 빠르게 발전하였다. 그는 역사를 공부하고 역에서 기차를 탔다.
출력 大韓民國의 經濟는 빠르게 發展하였다. 그는 歷史를 工夫하고 驛에서 汽車를 탔다.
```

![웹 UI](assets/screenshot.png)

외래어·혼종어는 **원어 병기**로 적을 수 있습니다 (v1.1):

```
입력  핑크색 컴퓨터로 피자를 주문했다.
출력  pink色(핑크색) computer(컴퓨터)로 pizza(피자)를 注文했다.
```

번역기가 **아닙니다.** 어순·문법은 그대로 두고 한자어만 漢字로 적습니다.
조사·어미·고유어(`우리`, `하늘`, `시원하다` …)는 한글로 남습니다.

**이런 때 씁니다** — 국한문혼용체로 읽기 연습, 한자어의 漢字 표기 확인,
고전·법률·학술 문장의 漢字 복원, 同音異義語 비교.

---

## 빠른 시작

```bash
git clone https://github.com/norao74/hanguel2hanja.git
cd hanguel2hanja/project/hanja-mixed
pip install -r requirements.txt       # fastapi · uvicorn · kiwipiepy
python server.py                      # → http://localhost:8000
```

사전(한자어 21.4만 · 외래어 1.4만 · 혼종어 6.4만, 국립국어원 원본에서 빌드)이 저장소에 들어 있어서 **받자마자 변환됩니다.** 별도 데이터 내려받기 없음.

### 웹 UI

- 입력하면 실시간 변환, 여러 문단 지원
- **세 가지 표기**: `漢字 치환` · `經濟(경제)` · `經濟〔경제〕`
- **외래어·혼종어 전사** 체크박스: `핑크` → `pink(핑크)`, `핑크색` → `pink色(핑크색)` (끄면 한글 그대로)
- 밑줄 친 어절은 **확신도가 낮거나 추정한 말** → 클릭하면 동음 후보 선택 + **외부 사전 링크**
  - 한글: 표준국어대사전 · 우리말샘 · 네이버 국어 · 다음 국어 · 위키낱말사전
  - 漢字: 네이버 한자 · zdic(중국어 자전) · 위키낱말사전
- UI 언어: 한국어 / 中文 / English

### CLI

```bash
python3 ko2hanja.py "대한민국의 경제는 빠르게 발전하였다."
python3 ko2hanja.py -f samples/sample.txt -o out.txt
cat samples/sample.txt | python3 ko2hanja.py

python3 ko2hanja.py --style paren "경제가 발전했다"   # 經濟(경제)가 發展(발전)했다
python3 ko2hanja.py --style ruby  "경제가 발전했다"   # 經濟〔경제〕가 發展〔발전〕했다
python3 ko2hanja.py --rate 0.6    samples/sample.txt  # 흔한 단어 위주로 60%만
python3 ko2hanja.py --list        "역사를 공부한다"    # 어절별 선택·후보·확신도
python3 ko2hanja.py --no-kiwi     "…"                # 형태 분석기 없이

# 외래어·혼종어 (기본: 켜짐, 반각 괄호 병기)
python3 ko2hanja.py "핑크색 컴퓨터"                      # pink色(핑크색) computer(컴퓨터)
python3 ko2hanja.py --paren full "핑크"                 # pink（핑크）
python3 ko2hanja.py --loan replace "핑크색 컴퓨터"       # pink色 computer  (한글 원문 생략)
python3 ko2hanja.py --loan ruby "핑크"                  # pink〔핑크〕
python3 ko2hanja.py --loan off "핑크색 컴퓨터"           # 외래어 전사 끄기
python3 ko2hanja.py --proper-loans "아시아와 유럽"       # Asia(아시아)와 Europe(유럽) — 기본은 한글 유지
```

`--list` 출력 예:

```
--- 변환 내역 ---
  역사 → 歷史  [높음] · 후보: 役使, 驛舍, 役事
  공부 → 工夫  [높음] · 후보: 貢賦, 工部, 公府
  역   → 驛    [높음] · 후보: 逆, 役, 力
```

### 파이썬

```python
from ko2hanja import Converter

c = Converter()                     # 사전 + 형태 분석기 로드 (약 2초, 메모리 약 450MB)
c.convert("경제가 발전했다")          # '經濟가 發展했다'

Converter(style="paren").convert("경제")   # '經濟(경제)'
Converter().convert("핑크색 컴퓨터")        # 'pink色(핑크색) computer(컴퓨터)'
Converter(loan="replace", paren="full")     # 옵션: loan, paren, foreign, proper_loans

segs, stats = c.segments("역사와 경제")     # 구간 + 동음 후보 + 통계
for g in segs:
    if g["t"] == "word":
        print(g["hg"], "→", g["hj"], [x["h"] for x in g["cands"]])
# 역사 → 歷史 ['役使', '驛舍', '役事']
# 경제 → 經濟 ['京制', '經題', '京第']
```

### HTTP API

```bash
curl -X POST localhost:8000/api/convert \
  -H 'Content-Type: application/json' \
  -d '{"text":"대한민국의 경제는 빠르게 발전하였다.","guess":true,"foreign":true,"proper_loans":false,"rate":1.0}'
```

```jsonc
{
  "segments": [
    {"t":"word","hg":"대한민국","hj":"大韓民國","tier":2,"est":false,
     "cands":[{"h":"大韓民國","tier":2,"f":["지명"]}]},
    {"t":"plain","text":"의 "},
    {"t":"word","hg":"경제","hj":"經濟","tier":2,"est":false,
     "cands":[{"h":"經濟","tier":2,"f":["경제"]}, …]}
  ],
  "stats": {"words":3,"hanja":8,"loan":0,"mixed":0,"low":0,"est":0}
}
```

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| POST | `/api/convert` | 구간·후보·통계 반환 (`text`, `guess`, `foreign`, `proper_loans`, `rate`) |
| GET | `/api/version` | 사전 규모·데이터 출처·의존성 상태 |
| GET | `/` | 웹 UI |

---

## 데이터 출처 (권위 있는 원본)

| 데이터 | 출처 | 쓰임 |
| --- | --- | --- |
| **표준국어대사전** (43.6만 표제어) | 국립국어원, CC BY-SA 2.0 KR | 한자어의 漢字 표기·품사·분야, 고유어 목록, **외래어 원어**(`핑크 ← pink`), **혼종어 구성**(`핑크색 = pink+色`) |
| **한국어기초사전** | 국립국어원, CC BY-SA 2.0 KR | 어휘 등급, 의미 범주(장소·시설 → 驛, 病院) |
| **현대 국어 사용 빈도 조사** (2002) | 국립국어원, 공공누리 제1유형 | 동음이의어 빈도 순위 (수도: 首都 > 水道 …) |
| **우리말샘** 일반어 (101만 의미) | 국립국어원, CC BY-SA 2.0 KR (이용자 참여 사전 → **보충용, 최하위 신뢰**) | 두 사전에 없는 외래어 2.6만·혼종어 2.1만·한자어 7.7만, 그리고 **구 표제어에서 도출한 외래어 구성요소**(`아시안 ← 아시안 게임`, `블루`, `사이버` …) |
| libhangul `hanja.txt` | BSD-3-Clause | NIKL에 없는 말의 **최하위 보조 후보**(출처 표시 `lh`) |

빌드 때 사용한 버전·건수는 `data/SOURCES.json`(`/api/version`에도 표시)에 기록됩니다.
뜻풀이·예문·멀티미디어는 CC BY-SA 대상이 아니거나 재배포가 불가하므로 **사용하지도, 포함하지도 않습니다.**

## 정확도는 어떻게 확보했나

| 단계 | 내용 |
| --- | --- |
| **형태 분석** | kiwipiepy(Kiwi)로 어절을 형태소로 분해 → 명사·수사만 후보. 조사·어미는 한글 유지 (`경제는` → `經濟는`) |
| **사전** | NIKL 한자어 **21.4만** 표제어(후보 26.5만 쌍). 사전에 없는 파생어는 사전 단어 조합으로만 재구성 (`게임기` → `game機`) |
| **동음이의어** | ① **빈도 조사 순위** ② 한국어기초사전 등급 ③ **문맥 분야**(지명·언어·경제·불교 …) ④ 이웃 어절과 공유하는 漢字 ⑤ 서술성 명사+`하다/되다` 사전 정보(`전파되다` → 傳播) 로 점수화 |
| **문법 규칙** | 처격 조사(`에서/에/로`) 앞 명사는 지명 → 장소·시설 후보 순 (`인도에서` → 印度, `역에서` → 驛) |
| **고유어 보호** | 고유어 6.9만(1음절 포함) + 빈도 비교 → `사랑`(고유어 521회 vs 舍廊 8회), `말`, `손`, `눈` 은 그대로 |
| **고유명사** | 사전에 있을 때만 漢字 (`세종대왕`, `이순신`). 없으면 **한글 유지** (`삼성전자`, `박지성`) — 음절 단위 추측으로 생기는 오류를 막음 |
| **조사·활용형 보호** | 변환 대상은 **명사류 형태소뿐**입니다(조사·어미·용언은 후보에서 제외). 형태 분석기가 없는 휴리스틱 모드에서도 어절 **첫머리의 실사만** 찾고, 뒤에 조사·접미사·활용 어미가 오면 거기서 끝냅니다. `하고·해서·마자·원은` 같이 활용형·조사 결합과 같은 표제어 2.7만 개는 `data/function_forms.txt`로 제외 → `만나자`, `공부하고` 의 `하고`, `시작해서` 의 `해서` 안전 |
| **지명** | `data/places.tsv`(약 290개: 광역시·시군·서울 구·동네·산·강·북한)에서 漢字를 직접 지정. `서울`은 한글 유지(`暑鬱` 방지), `대전→大田`(`大戰` 아님), `여수→麗水`, `홍대입구역→弘大入口驛`. `예산`·`공주`처럼 보통 낱말과 겹치는 지명은 고유명사로 분석될 때·`군/시` 앞에서만 |
| **구어체** | 의존 명사(`수`·`거`·`것`·`데`)는 수사 뒤 단위(`3명`·`5분`)일 때만 漢字, 관형사 `이`(this)는 수사로 보지 않음. 속어는 `data/keep_hangul.txt`로 한글 유지(`대박`) |
| **복합어** | 붙어 있는 명사는 다시 합쳐 탐색 → `점유+율` → `占有率`, `핑크+색` → `pink色` |
| **수 단위** | 수사 뒤 단위 명사만 漢字 → `9時`, `3月`, `千 圓` (단독 `시`는 한글) |

### 외래어·혼종어 전사

- **외래어**: 표준국어대사전의 원어 표기를 그대로 사용 (`핑크 → pink`, `컴퓨터 → computer`).
  원어가 로마자인 것만 `pink(핑크)`로, 일본·중국계 외래어는 원어 漢字로 적습니다 (`가라테 → 唐手(가라테)`).
- **혼종어**: 구성 정보에서 로마자가 들어간 것만 혼합 표기 (`핑크색 → pink色(핑크색)`, `디지털화 → digital化(디지털화)`).
  고유어+漢字(`서울특별시 → 서울特別市`)는 기존 국한문혼용과 같이 처리합니다.
- **오탐 방지**: 고유어와 같은 모양(`나라 = Nara`, `마치 = march`)은 쓰지 않고, 숫자·영문이 바로 붙은 말(`코로나19`, `KTX역`)은 건드리지 않습니다.
- **지명·인명 외래어·혼종어**(`아시아`, `이란`, `뉴욕`, `동아시아`)는 기본값에서 한글 유지. 웹 UI의 「지명·인명도 전사」 체크박스,
  API의 `"proper_loans": true`, CLI `--proper-loans`, `Converter(proper_loans=True)` 로 켜면 `Asia(아시아)`, `東Asia(동아시아)`, `New York(뉴욕)` 처럼 바뀝니다.
- **우리말샘 보충**: 표준국어대사전·한국어기초사전에 없는 말만 tier 8~9로 채웁니다(`flags` O). `아시안`처럼 단독 표제어는
  없고 `아시안 게임·아시안 컵…`에만 나오는 말은, 구 표제어의 구성요소 수와 원어 수가 같을 때 1:1 대응을 모아
  **2회 이상·60% 이상 일관된 것만** 낱말로 승격합니다(`P`, 10회 이상이면 tier 7). 이용자 참여 사전이므로 우리말샘의 구(句)·전문 용어·고유어는 쓰지 않습니다.
- 사전에 없는 `외래어+한자 접사`는 조합해서 추정합니다 (`블루색 → blue色`, 밑줄 표시 = 확신 낮음).

### 한계

- **同音異義語는 원리상 100% 자동화가 불가능합니다.** 확신도가 낮은 어절에 밑줄을 긋고
  후보를 제시하니, 마지막 확인은 사람이 하는 워크플로를 권합니다.
- 고유명사가 **일반 명사와 같은 모양**이면 틀릴 수 있습니다 (`경주는 신라의 수도였다` → `競走`). 지명 사전이 없어서입니다.
- 관형사형(`발달한`)은 한글로 남습니다. 두음법칙·사이시옷 같은 표기 세부 규칙은 다루지 않습니다.
- 외래어 원어는 사전 표기를 따르므로 사전(우리말샘 포함)에 없는 말(`폰`, `컵` 등 일부 신어·축약형)은 한글로 남습니다.
  우리말샘 유래 항목은 이용자 기여라 간혹 약어 표기(`SKY`)가 나옵니다 — 클릭해서 후보를 확인하세요.
- 국립국어원 「외래어 표기 용례집」(일반용어·인명·지명)은 **비상업적 이용만 허용(공공누리 2유형)** 이라 MIT·CC BY-SA 배포물에 넣지 않았습니다.
  형태 분석기가 없는 휴리스틱 모드는 부분 일치 오탐을 막으려고 외래어를 3음절 이상 또는 아주 흔한 말로 제한합니다.

---

## 구조

```
hanja-mixed/
├── ko2hanja.py            변환 엔진 + CLI
├── build_dict.py          사전 빌드 v3 (NIKL 원본 → data/)
├── tools/nikl_extract.py  NIKL XML(ZIP/폴더) → TSV 추출기
├── server.py              FastAPI 서버 (/api/convert)
├── static/index.html      웹 UI (한/중/영, 외부 사전 링크)
├── tests/                 test_convert · test_foreign · test_policy · test_build
├── samples/sample.txt     예문
├── data/
│   ├── ko2hanja.tsv       한자어 (한글 → 漢字 후보·등급·분야·출처·품사·빈도)
│   ├── loan.tsv           외래어 (한글 → 원문·언어·등급·분야)
│   ├── mixed.tsv          혼종어 (한글 → 표기·구성)
│   ├── char2hanja.tsv     1음절 글자 사전
│   ├── function_forms.txt 활용형·조사 결합과 같은 표제어(휴리스틱 모드에서 제외, tools/gen_stoplist.py)
│   ├── places.tsv         한국 지명 漢字(서울=한글 유지) — 직접 추가·수정 가능
│   ├── keep_hangul.txt    구어·속어라서 한글로 둘 말(대박 …) — 직접 추가·삭제 가능
│   ├── native.txt         고유어 6.9만 (변환 금지 목록 + 빈도)
│   ├── SOURCES.json       빌드에 쓴 원본 버전·건수
│   └── hanja.txt          libhangul 원본 (보조 후보용 빌드 입력)
└── NOTICE.md              데이터 출처·라이선스
```

CI 설정은 저장소 루트의 `.github/workflows/ci.yml` 입니다.

### 테스트

```bash
python3 tests/test_convert.py && python3 tests/test_foreign.py \
  && python3 tests/test_policy.py && python3 tests/test_build.py
```

### 사전 재생성 (선택)

NIKL 전체 내려받기 ZIP(로그인 필요)이 있으면 그대로 쓸 수 있고, 없으면 원본 XML을 그대로 미러링한
[spellcheck-ko/korean-dict-nikl](https://github.com/spellcheck-ko/korean-dict-nikl) 의 `stdict/`·`krdict/` 폴더를 씁니다.

```bash
# 1) 한국어기초사전의 의미 범주(장소·시설)는 별도 추출 (표준국어대사전 폴더/ZIP도 같은 방식)
python3 tools/nikl_extract.py --krdict <krdict 폴더|ZIP> --out /tmp/kr.tsv
python3 tools/nikl_extract.py --opendict <opendict 폴더|ZIP> --out /tmp/od.tsv   # 우리말샘(선택, 일반어만 추출. 10분 안팎)

# 2) 빌드: 표준국어대사전 · 한국어기초사전 · (선택) 빈도 조사 ZIP · (선택) libhangul
python3 build_dict.py --std <stdict 폴더|ZIP> --krdict <krdict 폴더|ZIP> \
  --freq <빈도조사.zip> --opendict /tmp/od.tsv --hanja data/hanja.txt --outdir data

# 3) (선택) 휴리스틱 모드용 제외 목록 — kiwipiepy 필요, 몇 초
python3 tools/gen_stoplist.py
```

빈도 조사 ZIP: 국립국어원 누리집 「자료 마당 > 어휘 자료」의 *현대 국어 사용 빈도 조사*.
빌드는 약 1분이며, 결과는 `data/SOURCES.json`에 기록됩니다.

---

## 라이선스

- **코드**: MIT (`LICENSE`)
- **사전 데이터**: 각 원저작물 라이선스 — 국립국어원 CC BY-SA 2.0 KR(파생 데이터는 동일 조건), 빈도 조사 공공누리 제1유형, libhangul BSD-3-Clause.
  **재배포 시 `NOTICE.md`를 반드시 포함**하세요.

## 참고: 관련 도구

| 도구 | 방향 | 비고 |
| --- | --- | --- |
| **이 프로젝트** | 한글 → 국한문혼용 | 로컬·오프라인, 사전 내장, 웹+CLI+라이브러리 |
| [Arrow36/Hangul-Hanja-mixed-script](https://github.com/Arrow36/Hangul-Hanja-mixed-script) | 한글 → 국한문혼용 | kiwi + 한국어기초사전 웹앱. 사전 ZIP을 직접 import 해야 함 |
| [hydrangea111/korean-text-tools](https://github.com/hydrangea111/korean-text-tools) | 한자 ↔ 한글 | 설치 없는 정적 웹도구, 글자 단위 후보 선택 |
| [no-more-cn-in-ko](https://github.com/keonho-kim/no-more-cn-in-ko) | 漢字 → 한글 | 반대 방향. 중국어 한자를 한국 한자음으로 교정 |
| [Gukhanmun](https://gukhanmun.org/ko-KR/) | 국한문혼용 → 한글 | 반대 방향. 표준국어대사전 기반 Rust/JS |
