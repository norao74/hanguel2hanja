# 기여하기

## 개발 환경

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python tests/test_convert.py          # 회귀 테스트
python server.py                      # http://localhost:8000
```

## 자주 하는 작업

**변환이 틀렸을 때** — `tests/test_convert.py` 의 `CASES` 에 문장을 추가하고,
실패하는 것을 확인한 뒤 `ko2hanja.py` 를 고칩니다. (회귀 테스트가 곧 명세입니다.)

**사전에 단어가 없을 때** — `build_dict.py` 는 원본 TSV에서 사전을 만듭니다.
`data/ko2hanja.tsv` 를 직접 손대도 되지만, 다음 재빌드 때 덮어써지므로
가능하면 원본 데이터나 `build_dict.py` 를 고쳐 주세요.

**새 규칙 아이디어** — `Converter.choose()` 의 점수식, `_spans_kiwi()` 의 필터,
`UNITS`·`LOCATIVE` 표를 보세요. 규칙을 넣으면 반드시 테스트를 함께 추가합니다.

## 코드 스타일

- 표준 라이브러리 위주, 외부 의존성은 `fastapi`·`uvicorn`·`kiwipiepy` 세 개만.
- 형태 분석기는 **선택 사항**이어야 합니다(없으면 휴리스틱 모드로 동작).
- 사용자에게 보이는 문구는 한국어·중국어·영어 세 벌을 함께 갱신합니다 (`static/index.html` 의 `I18N`).

## 이슈에 포함하면 좋은 것

입력 문장 / 기대 결과 / 실제 결과 / `python3 ko2hanja.py --list "문장"` 출력
