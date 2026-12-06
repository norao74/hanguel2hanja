# 변경 기록

## v1.0.0 — 2026-12-07

첫 공개 버전.

### 기능
- 한글 → 국한문혼용 변환 엔진 (`ko2hanja.py`)
  - kiwipiepy(Kiwi) 형태 분석 기반, 미설치 시 사전 최장일치 휴리스틱
  - 사전 22.2만 표제어(한자어) + 고유어 1.7만 보호 목록
  - 동음이의어 문맥 해소: 빈도 등급 · 분야 태그 · 이웃 漢字 공유 점수
  - 처격 조사 앞 지명 우선, 복합어 결합, 수 단위(9時) 처리, 고유어 서술어 보호
- 웹 UI (`server.py` + `static/index.html`)
  - 실시간 변환, 세 가지 표기(치환 / 괄호병기 / 루비)
  - 어절 클릭 → 동음 후보 선택 + 외부 사전 링크(표준국어대사전·우리말샘·네이버·다음·위키낱말·zdic)
  - 한국어 / 中文 / English UI
- CLI: `--style`, `--rate`, `--list`, `--no-kiwi`, 파일 입출력
- 파이썬 API: `Converter.convert()`, `Converter.segments()`
- HTTP API: `POST /api/convert`, `GET /api/version`
- 사전 빌드 스크립트 `build_dict.py` (libhangul + 국립국어원 + Unihan)
- 회귀 테스트 및 GitHub Actions CI

### 라이선스
- 코드 MIT / 데이터는 libhangul BSD-3-Clause, 국립국어원 CC BY-SA (`NOTICE.md`)
