# 漢諺混寫 變換器 · 한글 → 국한문혼용 변환기

> 한글 문장을 **漢字와 한글을 섞은 표기(國漢文混用體)** 로 바꿔 주는 로컬 도구.
> 웹 UI · CLI · 파이썬 라이브러리. 인터넷도 LLM API도 필요 없습니다.

```
입력  대한민국의 경제는 빠르게 발전하였다. 그는 역사를 공부하고 역에서 기차를 탔다.
출력 大韓民國의 經濟는 빠르게 發展하였다. 그는 歷史를 工夫하고 驛에서 汽車를 탔다.
```

![웹 UI](assets/screenshot.png)

번역기가 **아닙니다.** 어순·문법은 그대로 두고 한자어만 漢字로 적습니다.
조사·어미·고유어(`우리`, `하늘`, `시원하다` …)는 한글로 남습니다.

**이런 때 씁니다** — 국한문혼용체로 읽기 연습, 한자어의 漢字 표기 확인,
고전·법률·학술 문장의 漢字 복원, 同音異義語 비교.

---

## 빠른 시작

```bash
git clone https://github.com/<your-account>/hanja-mixed.git
cd hanja-mixed
pip install -r requirements.txt       # fastapi · uvicorn · kiwipiepy
python server.py                      # → http://localhost:8000
```

사전(22만 표제어)이 저장소에 들어 있어서 **받자마자 변환됩니다.** 별도 데이터 내려받기 없음.

### 웹 UI

- 입력하면 실시간 변환, 여러 문단 지원
- **세 가지 표기**: `漢字 치환` · `經濟(경제)` · `經濟〔경제〕`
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

c = Converter()                     # 사전 + 형태 분석기 로드 (약 2초, 650MB)
c.convert("경제가 발전했다")          # '經濟가 發展했다'

Converter(style="paren").convert("경제")   # '經濟(경제)'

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
  -d '{"text":"대한민국의 경제는 빠르게 발전하였다.","guess":true,"rate":1.0}'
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
  "stats": {"words":3,"hanja":8,"low":0,"est":0}
}
```

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| POST | `/api/convert` | 구간·후보·통계 반환 (`text`, `guess`, `rate`) |
| GET | `/api/version` | 사전 규모·의존성 상태 |
| GET | `/` | 웹 UI |

---

## 정확도는 어떻게 확보했나

| 단계 | 내용 |
| --- | --- |
| **형태 분석** | kiwipiepy(Kiwi)로 어절을 형태소로 분해 → 명사·수사만 후보. 조사·어미는 한글 유지 (`경제는` → `經濟는`) |
| **사전** | libhangul `hanja.txt` 30만 → 필터 후 **22.2만** 한자어. 사전에 없는 파생어는 글자 단위로 재구성 (`게임기` → `game機`) |
| **동음이의어** | ① 빈도 등급 ② **문맥 분야**(지명·언어·경제·불교 …) ③ 이웃 어절과 공유하는 漢字 로 점수화 → `역사`를 `歷史/驛舍/力士` 중에서 문맥으로 선택 |
| **문법 규칙** | 처격 조사(`에서/에/로`) 앞 명사는 지명 후보로 좁힘 → `인도에서` → `印度에서` (人道 ✗) |
| **고유어 보호** | 국립국어원 사전의 고유어 표제어 1.7만 + 서술어 판별 → `우리·하늘·시원하다` 는 그대로 |
| **복합어** | 붙어 있는 명사는 다시 합쳐 탐색 → `점유+율` → `占有率` |
| **수 단위** | 수사 뒤 단위 명사만 漢字 → `9時`, `3月` (단독 `시`는 한글) |

### 한계

- **同音異義語는 원리상 100% 자동화가 불가능합니다.** 확신도가 낮은 어절에 밑줄을 긋고
  후보를 제시하니, 마지막 확인은 사람이 하는 워크플로를 권합니다.
- 관형사형(`발달한`)은 한글로 남습니다. `發達한` 으로 적고 싶으면 후처리가 필요합니다.
- 두음법칙·사이시옷 같은 표기 세부 규칙은 다루지 않습니다(표제어 표기를 그대로 사용).
- 고유명사·신조어는 사전에 따라 결과가 달라집니다.

---

## 구조

```
hanja-mixed/
├── ko2hanja.py            변환 엔진 + CLI
├── build_dict.py          사전 빌드 (원본 데이터 → data/)
├── server.py              FastAPI 서버 (/api/convert)
├── static/index.html      웹 UI (한/중/영, 외부 사전 링크)
├── tests/test_convert.py  회귀 테스트
├── samples/sample.txt     예문
├── assets/screenshot.png
├── data/
│   ├── ko2hanja.tsv       22.2만 표제어 (한글 → 漢字 후보·등급·분야)
│   ├── char2hanja.tsv     1음절 글자 사전
│   ├── native.txt         고유어 1.7만 (변환 금지 목록)
│   └── hanja.txt          libhangul 원본
├── NOTICE.md              데이터 출처·라이선스
└── .github/workflows/ci.yml
```

### 사전 재생성 (선택)

```bash
# 원본 데이터
#  libhangul hanja.txt   https://github.com/libhangul/libhangul (data/hanja/hanja.txt)
#  국립국어원 사전         https://github.com/ongocompany/hanjadict-data  (ko_words.tsv, ko_senses.tsv)
#  Unihan                 https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip
python3 build_dict.py --hanja data/hanja.txt \
  --kowords ko_words.tsv --senses ko_senses.tsv --unihan Unihan_Readings.txt
```

---

## GitHub에 올리기

```bash
cd hanja-mixed
git init -b main
git add .
git commit -m "feat: 한글 → 국한문혼용 변환기 (웹 UI · CLI · 라이브러리)"
# GitHub에서 빈 저장소를 만든 뒤
git remote add origin https://github.com/<your-account>/hanja-mixed.git
git push -u origin main
```

- `.gitignore` 에 `__pycache__`, `.venv`, 로그 등을 제외해 두었습니다.
- `data/` 는 약 13MB 로 GitHub 파일 크기 제한(100MB)에 여유가 있습니다.
  22만 표제어 TSV는 압축하면 1MB 수준이라, 필요하면 `git lfs` 없이도 충분합니다.
- 저장소 설명(About) 추천:
  `한글 → 국한문혼용(漢諺混寫) 변환기 · Hangul → Hanja mixed script converter (web UI, CLI, Python)`
- Topics 추천: `korean`, `hangul`, `hanja`, `국한문혼용`, `nlp`, `dictionary`, `fastapi`, `kiwipiepy`

## 라이선스

- **코드**: MIT (`LICENSE`)
- **사전 데이터**: 각 원저작물 라이선스 — libhangul BSD-3-Clause, 국립국어원 CC BY-SA.
  **재배포 시 `NOTICE.md`를 반드시 포함**하세요.

## 참고: 관련 도구

| 도구 | 방향 | 비고 |
| --- | --- | --- |
| **이 프로젝트** | 한글 → 국한문혼용 | 로컬·오프라인, 사전 내장, 웹+CLI+라이브러리 |
| [Arrow36/Hangul-Hanja-mixed-script](https://github.com/Arrow36/Hangul-Hanja-mixed-script) | 한글 → 국한문혼용 | kiwi + 한국어기초사전 웹앱. 사전 ZIP을 직접 import 해야 함 |
| [hydrangea111/korean-text-tools](https://github.com/hydrangea111/korean-text-tools) | 한자 ↔ 한글 | 설치 없는 정적 웹도구, 글자 단위 후보 선택 |
| [no-more-cn-in-ko](https://github.com/keonho-kim/no-more-cn-in-ko) | 漢字 → 한글 | 반대 방향. 중국어 한자를 한국 한자음으로 교정 |
| [Gukhanmun](https://gukhanmun.org/ko-KR/) | 국한문혼용 → 한글 | 반대 방향. 표준국어대사전 기반 Rust/JS |
