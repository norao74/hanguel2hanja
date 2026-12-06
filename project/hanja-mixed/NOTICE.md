# 데이터 출처와 라이선스

이 저장소의 **코드는 MIT**이지만, `data/` 의 사전 데이터는 아래 원저작물의
라이선스를 그대로 따릅니다. 재배포·수정 배포 시 이 문서를 함께 포함하세요.

## 1. libhangul `hanja.txt` — `data/hanja.txt`

- 원본: https://github.com/libhangul/libhangul (`data/hanja/hanja.txt`)
- 라이선스: **BSD-3-Clause**, Copyright (c) 2005,2006 Choe Hwanjin
- 가공: 표제어만 사용(주석 제거, 형식 유지)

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

## 2. 국립국어원 사전 — `data/ko2hanja.tsv`, `data/native.txt` 일부

- 원저작물: **표준국어대사전**, **한국어기초사전** (국립국어원)
  - https://stdict.korean.go.kr · https://krdict.korean.go.kr
- 경유 데이터: https://github.com/ongocompany/hanjadict-data (CC BY-SA 4.0)
- 라이선스: **CC BY-SA 2.0 KR** (원저작물) / 파생물은 **CC BY-SA 4.0** 조건 승계
- 사용한 필드: 표제어, 한자 표기, 어휘 등급, 빈도 등급, 뜻풀이의 분야(領域) 태그
- 따라서 `ko2hanja.tsv`·`native.txt` 를 수정해 재배포하려면
  ① 출처를 밝히고 ② **동일 조건(CC BY-SA)** 으로 배포해야 합니다.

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
