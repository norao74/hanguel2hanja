# 데이터 출처와 라이선스

이 저장소의 **코드는 MIT**이지만, `data/` 의 사전 데이터는 아래 원저작물의
라이선스를 그대로 따릅니다. 재배포·수정 배포 시 이 문서를 함께 포함하세요.

## 1. libhangul `hanja.txt` — `data/hanja.txt`

- 원본: https://github.com/libhangul/libhangul (`data/hanja/hanja.txt`)
- 라이선스: **BSD-3-Clause**, Copyright (c) 2005,2006 Choe Hwanjin
- 가공: 표제어만 사용. 현재는 **국립국어원 사전에 없는 말의 최하위 보조 후보**(출처 `lh`)로만 반영

```
Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:
1. Redistributions of source code must retain the above copyright notice,
   this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.
3. Neither the name of the copyright holder nor the names of its contributors
   may be used to endorse or promote products derived from this software
   without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## 2. 국립국어원 사전 — `data/ko2hanja.tsv`, `loan.tsv`, `mixed.tsv`, `native.txt`, `char2hanja.tsv`

- 원저작물: **표준국어대사전**, **한국어기초사전** (국립국어원) — 2019-03-11부터 **CC BY-SA 2.0 KR**
  - https://stdict.korean.go.kr · https://krdict.korean.go.kr
- 입수 경로: 국립국어원 공식 XML을 그대로 미러링한 https://github.com/spellcheck-ko/korean-dict-nikl
  (stdict 2026-06-05판, krdict 2026-06-19판). 전체 내려받기 ZIP으로 대체 가능하며
  빌드 스크립트는 둘을 동일하게 처리합니다.
- 사용한 정보: 표제어, 한자 표기(원어 풀이), 품사, 구성 단위(고유어/한자어/외래어/혼종어), 외래어의 원어 표기와 언어,
  분야 태그, 한국어기초사전의 어휘 등급·의미 범주, **원어 구성 정보**(혼종어)
- **사용하지 않은 것**: 뜻풀이 본문, 용례(예문), 멀티미디어 — 이들은 CC BY-SA 대상이 아니거나 재배포가 허용되지 않습니다.
- 변경 사항: 위 항목을 추출·정규화(NFKC)하고 표제어별로 합쳐 TSV로 재구성했습니다.
- **변경·재배포 조건**: ① 출처(국립국어원)를 밝히고 ② 변경 사실을 표시하며 ③ **동일 조건(CC BY-SA)** 으로 배포해야 합니다.
  `data/` 의 위 파일들은 이 조건을 따릅니다. (참고: 이전 판은 ongocompany/hanjadict-data 경유 데이터를 썼으나, 현재는 쓰지 않습니다.)

## 2-0. 우리말샘 (보충) — `data/ko2hanja.tsv`(src=od), `loan.tsv`(flags O·P), `mixed.tsv` 일부

- 원저작물: **우리말샘** (국립국어원, 이용자 참여 사전) — **CC BY-SA 2.0 KR**. 입수 경로는 2번과 동일(spellcheck-ko/korean-dict-nikl `opendict/`, 2026-06-02판).
- 사용 범위: 「일반어」 의미 항목 중 표준국어대사전·한국어기초사전에 **없는** 낱말의 표제어·품사·분야·원어(外來語 원문·漢字). 북한어·방언·옛말·구(句)·고유어는 쓰지 않음.
- 뜻풀이·용례·멀티미디어는 사용·포함하지 않음. 변경·재배포 조건은 2번과 같음(출처 표시, 변경 표시, 동일 조건 CC BY-SA).
- 참고: 국립국어원 「외래어 표기 용례집」·「한국어 어문 규범 용례 찾기」는 공공누리 제2유형(상업적 이용 금지)이라 사용하지 않았습니다.

## 2-1. 현대 국어 사용 빈도 조사 — `data/ko2hanja.tsv` 의 빈도 열, `native.txt` 빈도 열

- 원저작물: 국립국어연구원(2002) 「현대 국어 사용 빈도 조사」 — 한국에서 사용 허락 **공공누리 제1유형**(출처표시)
- 사용한 정보: 단어 + 풀이 漢字 별 빈도(숫자 통계). 원문 코퍼스는 포함하지 않습니다.

## 3. Unicode Unihan — 사전 빌드 시에만 사용

- https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip
- 라이선스: Unicode License v3. `kFrequency`(한자 빈도)만 사용하며
  저장소에 원본을 포함하지 않습니다.

## 4. kiwipiepy / Kiwi — 런타임 의존성

- https://github.com/bab2min/kiwipiepy
- 라이선스: LGPL-3.0. 코드에 포함하지 않고 의존성으로만 사용합니다
  (`pip install kiwipiepy`). 미설치 시 휴리스틱 모드로 동작합니다.

## 5. 외부 사전 링크

UI의 "사전에서 보기" 링크는 표준국어대사전·우리말샘·네이버 사전·다음 사전·
위키낱말사전·zdic 으로 이동하는 **단순 링크**이며, 해당 사이트의 콘텐츠를
복제하거나 저장하지 않습니다. 링크 대상 사이트의 이용약관을 따릅니다.
