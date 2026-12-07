#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
한글 → 漢諺混寫(국한문혼용) 변환기 / Korean Hangul → Hangul–Hanja mixed script

사용법
  python3 ko2hanja.py "대한민국의 경제는 빠르게 발전하였다."
  python3 ko2hanja.py -f 입력.txt -o 결과.txt
  cat 입력.txt | python3 ko2hanja.py
  python3 ko2hanja.py --style paren "경제가 발전했다"    # 經濟(경제)가 發展(발전)했다
  python3 ko2hanja.py --style ruby  "경제가 발전했다"    # 經濟〔경제〕가 …
  python3 ko2hanja.py --rate 0.6    "…"                 # 한자화 비율 상한
  python3 ko2hanja.py --list        "…"                 # 변환 내역·후보·확신도

동작
  1) kiwipiepy(Kiwi) 형태 분석 → 명사·수사만 漢字 후보로, 조사·어미·고유어는 한글 유지.
     (미설치 시 사전 최장일치 휴리스틱)
  2) 사전: libhangul hanja.txt 22만 표제어 + 국립국어원 사전의 빈도 등급·분야 정보.
  3) 붙어 있는 명사는 복합어로 합쳐 다시 찾는다(점유+율 → 占有率).
  4) 동음이의어는 ① 등급(빈도) ② 문맥 분야(지명·언어·경제 …) ③ 이웃과 공유하는 漢字
     로 점수를 매겨 고른다.  예) "역사를 공부한다" → 歷史, "역에 내렸다" → 驛.
  5) 서술어 漢字語(발전하-, 논의되-)도 漢字로 적는다.

데이터: data/ (build_dict.py로 재생성) — libhangul hanja.txt(BSD-3, © Choe Hwanjin),
국립국어원 표준국어대사전·한국어기초사전(CC BY-SA).
"""
import argparse
import copy
import math
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

HANJA_RE = re.compile(r"[\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF]")
HANGUL_RE = re.compile(r"^[가-힣]+$")

CORE_TAGS = ("NNG", "NNP", "NR", "XSN", "XR", "SL", "SH", "SN")   # 의존 명사(NNB: 것·수·거·데)는 수사 뒤 단위일 때만(아래) 漢字
# 수사 뒤에 붙는 단위 명사 — 이때만 漢字로 적는다 (9時, 3月 …)
# 처격 조사가 뒤따르면 그 명사는 장소일 가능성이 매우 높다 → 지명 후보로 좁힌다
VERB_SUFFIX = {"하": "하다", "되": "되다", "시키": "시키다"}   # 서술성 명사 뒤 접미사 (Kiwi 형태소 → 사전형)
PLACE_F = frozenset({"지명"})
PLACE_SUF = {"시": "市", "군": "郡", "구": "區", "도": "道", "읍": "邑", "면": "面", "동": "洞", "리": "里", "역": "驛"}
PLACE_TAIL_RE = re.compile(r"^(시|군|구|도|읍|면|동|역)(?![가-힣]*$)|^(시|군|구|도|읍|면|동|역)(에|의|은|는|이|가|을|를|로|과|와|도)?$")
PROPER_FIELDS = {"인명", "지명"}        # 고유명사(NNP)는 이 분야 후보만 인정한다
LOCATIVE = {"에서", "에", "으로", "로", "까지", "부터", "께", "에서는", "에선", "으론", "론"}
# 고유어 부분을 음역할 때 흔히 쓰는 글자(同音 글자가 많아 우선순위를 둔다)
TRANS_PREFER = {"원": "院", "소": "所", "장": "場", "관": "官", "가": "家", "자": "者",
                "인": "人", "물": "物", "상": "商", "생": "生", "원장": "院長",
                "터": "터", "말": "말", "질": "質", "꾼": "꾼"}
NATIVE_NUM_MM = {"한", "두", "세", "네", "석", "넉", "서", "너", "몇", "열", "스무"}
NUM_WORDS = {"한", "두", "세", "네", "석", "넉", "서", "너", "몇", "열", "스무", "일", "이", "삼", "사", "오",
             "육", "칠", "팔", "구", "십", "백", "천", "만", "억", "조", "영", "공"}
UNITS = {"장": "張", "권": "卷", "대": "臺", "건": "件", "편": "篇", "부": "部", "점": "點", "차": "次",
         "시": "時", "분": "分", "년": "年", "월": "月", "일": "日", "개": "個",
         "명": "名", "원": "圓", "회": "回", "번": "番", "초": "秒", "주": "週",
         "층": "層", "호": "號", "세": "歲", "마리": "馬里"}
# 분야가 서로를 배척하는 묶음(같은 묶음 안의 분야는 문맥 가중치를 주지 않는다)
FIELD_GROUPS = [
    {"지명", "인명", "역사", "민속", "불교", "기독교", "가톨릭", "한의", "문학", "책명", "음악"},
    {"물리", "화학", "생물", "의학", "수학", "정보·통신", "전기·전자", "공업", "건설", "농업"},
]
GROUP_OF = {}
for gi, g in enumerate(FIELD_GROUPS):
    for f in g:
        GROUP_OF[f] = gi

# ---------------------------------------------------------------- 사전
_FS_CACHE = {}


def _fs(text, sep=","):
    """분야·품사 집합은 종류가 몇십 가지뿐이라 하나만 만들어 공유한다(메모리 절약)"""
    fs = _FS_CACHE.get((text, sep))
    if fs is None:
        fs = _FS_CACHE[(text, sep)] = frozenset(x for x in text.split(sep) if x)
    return fs


class Dict:
    def __init__(self, data_dir=DATA):
        self.words = {}      # hangul -> [(hanja, tier, frozenset(fields))]
        self.chars = {}      # 1음절 -> [(hanja, tier)]
        self.native = {}     # 고유어 -> 어휘 등급
        self.meta = {}       # (hangul, hanja) -> (출처 kr/std/freq/lh, 품사 집합)
        self.freq = {}       # (hangul, hanja) -> 현대 국어 사용 빈도 조사의 빈도
        self.loans = {}      # 외래어: hangul -> [(표기, 언어, tier, fields, 원문 라틴, 漢字)]
        self.mixed = {}      # 혼종어: hangul -> [(표기, tier, fields, 구성)]
        with open(os.path.join(data_dir, "ko2hanja.tsv"), encoding="utf-8") as f:
            for line in f:
                if line[0] == "#":
                    continue
                hg, _, rest = line.rstrip("\n").partition("\t")
                out = []
                for item in rest.split(";"):
                    if not item:
                        continue
                    p = item.split("|")
                    hj = p[0]
                    tier = int(p[1]) if len(p) > 1 and p[1].isdigit() else 9
                    fds = _fs(p[2]) if len(p) > 2 else _fs("")
                    if not HANGUL_RE.search(hj):        # 혼종 표기는 mixed.tsv 에서 따로 다룬다
                        out.append((hj, tier, fds))
                        self.meta[(hg, hj)] = (p[3] if len(p) > 3 else "",
                                               _fs(p[4]) if len(p) > 4 else _fs(""))
                        if len(p) > 5 and p[5].isdigit() and int(p[5]):
                            self.freq[(hg, hj)] = int(p[5])
                self.words[hg] = out
        with open(os.path.join(data_dir, "char2hanja.tsv"), encoding="utf-8") as f:
            for line in f:
                if line[0] == "#":
                    continue
                hg, _, rest = line.rstrip("\n").partition("\t")
                self.chars[hg] = [(i.split("|")[0], int(i.split("|")[1]))
                                  for i in rest.split(";") if i]
        p = os.path.join(data_dir, "native.txt")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                for ln in f:
                    if ln.startswith("#"):
                        continue
                    w, _, n = ln.rstrip("\n").partition("\t")
                    self.native[w] = int(n) if n.isdigit() else 0     # n = 빈도조사의 비한자 풀이 항목 빈도
        self.sources = {}
        sp = os.path.join(data_dir, "SOURCES.json")
        if os.path.exists(sp):
            import json
            with open(sp, encoding="utf-8") as f:
                self.sources = json.load(f)
        self._load_foreign(data_dir)
        self.funcs = set()   # 단독 어절로는 명사가 아닌 표제어(하고·해서·마자 …) — 휴리스틱 모드에서만 제외
        fp = os.path.join(data_dir, "function_forms.txt")
        if os.path.exists(fp):
            with open(fp, encoding="utf-8") as f:
                self.funcs = {ln.strip() for ln in f if ln.strip() and ln[0] != "#"}
        self.keep = set()    # 구어·속어라서 사전의 한자 표제어(대박=大舶)와 같아도 한글로 둘 말 — data/keep_hangul.txt
        kp = os.path.join(data_dir, "keep_hangul.txt")
        if os.path.exists(kp):
            with open(kp, encoding="utf-8") as f:
                self.keep = {ln.split("#")[0].strip() for ln in f if ln.split("#")[0].strip()}
        # 지명 — 사전의 한자 풀이가 엉뚱하거나(대전=大戰) 고유어(서울)라서 따로 정한다. data/places.tsv
        self.places, self.place_amb, self.place_strong = {}, set(), set()
        pp = os.path.join(data_dir, "places.tsv")
        if os.path.exists(pp):
            with open(pp, encoding="utf-8") as f:
                for ln in f:
                    ln = ln.split("#")[0].strip()
                    if not ln:
                        continue
                    hg, _, rest = ln.partition("\t")
                    hj, _, flag = rest.strip().partition("\t")
                    hj = hj.strip()
                    self.places[hg.strip()] = "" if hj in ("", "-") else hj
                    if flag.strip() == "!":
                        self.place_strong.add(hg.strip())
            for hg, hj in self.places.items():
                # 보통 낱말과 같은 지명(대전=對戰·여수=女囚·공주=公主 …)은 고유명사로 분석될 때만 적용
                if hj and any(c[0] != hj and c[1] <= 5 and not (c[2] & PROPER_FIELDS)
                              for c in self.words.get(hg, ())):
                    self.place_amb.add(hg)
        self.maxlen = 6

    def _load_foreign(self, data_dir):
        """loan.tsv(외래어)·mixed.tsv(혼종어) — 표준국어대사전의 원어(原語) 정보"""
        p = os.path.join(data_dir, "loan.tsv")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                for line in f:
                    if line[0] == "#":
                        continue
                    hg, _, rest = line.rstrip("\n").partition("\t")
                    out = []
                    for item in rest.split(";"):
                        q = item.split("|")
                        if len(q) < 6:
                            continue
                        latin, lang, tier, fds, flags, hj = q[:6]
                        hanja = hj.split(",")[0] if hj else ""
                        shown = hanja or latin          # 일본·중국계 외래어는 원어 漢字를, 그 외는 로마자 원문
                        if shown:
                            out.append((shown, lang, int(tier) if tier.isdigit() else 9,
                                        _fs(fds), latin, hanja))
                    if out:
                        self.loans[hg] = out
        p = os.path.join(data_dir, "mixed.tsv")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                for line in f:
                    if line[0] == "#":
                        continue
                    hg, _, rest = line.rstrip("\n").partition("\t")
                    out = []
                    for item in rest.split(";"):
                        q = item.split("|")
                        if len(q) >= 4:
                            out.append((q[0], int(q[1]) if q[1].isdigit() else 9, _fs(q[2]), q[3]))
                    if out:
                        self.mixed[hg] = out

    def foreign(self, hg, tag=None):
        """외래어·혼종어 후보 → [(표기, tier, fields, kind, lang)]  kind: loan | mixed
        고유어와 동형인 외래어(나라=Nara, 마치=march, 보기=bogey …)는 오탐이 많아서
        아주 흔한 외래어(tier≤3: 망고·사이다·에러)이거나, 고유명사(NNP)가 지명 후보일 때만 쓴다."""
        out = []
        native = hg in self.native
        for shown, lang, tier, fds, _, _ in self.loans.get(hg, ()):
            if native and not (tier <= 3 or (tag == "NNP" and "지명" in fds)):
                continue
            out.append((shown, tier, fds, "loan", lang))
        for shown, tier, fds, spec in self.mixed.get(hg, ()):
            # 로마자가 들어간 것만 '혼합 표기'(pink色). 고유어+漢字(보라色·서울特別市)는 기존 漢字 혼용과 같은 취급
            latin = any(seg.rsplit("@", 1)[-1] not in ("고유어", "한자") for seg in spec.split("+"))
            out.append((shown, tier, fds, "mixed" if latin else "hanja", spec))
        return out

    def best_tier(self, hg):
        c = self.words.get(hg)
        return min((t for _, t, _ in c), default=9) if c else 9

    def is_native_predicate(self, stem, next_tag):
        """'시원하다·맑다'처럼 고유어 서술어이면 漢字로 적지 않는다"""
        if next_tag in ("XSA", "XSV"):
            return (stem + "하다") in self.native or (stem + "다") in self.native
        return False

    def is_native_only(self, hg):
        """국립국어원 사전에 고유어로 등록되어 있고 흔한 한자어 후보가 없는 말"""
        if hg not in self.native:
            return False
        if len(hg) == 1:             # 1음절 고유어(말·손·눈 …)는 단독 명사로는 漢字로 적지 않는다
            return True
        return self.best_tier(hg) > 3

    def native_blocks(self, hg, hj, tier, fds_hit):
        """고유어와 동형인 한자어 후보를 막을지: 사랑(고유어 521회) vs 舍廊(8회)
        빈도조사에 고유어 쪽 빈도가 있으면 그것과 비교하고, 없으면 흔한 한자어(tier≤3)만 통과."""
        if hg not in self.native or fds_hit:
            return False
        nf = self.native[hg]
        if nf:
            return self.freq.get((hg, hj), 0) < nf
        return tier > 3


# ---------------------------------------------------------------- 형태 분석
class KiwiAnalyzer:
    def __init__(self):
        from kiwipiepy import Kiwi
        self.kiwi = Kiwi()

    def analyze(self, text):
        out = []
        for t in self.kiwi.tokenize(text):
            # Kiwi 는 '블루 스카이'·'아시안 게임' 같은 띄어 쓴 고유명사를 한 토큰으로 묶는다 → 낱말별로 나눠 사전을 찾는다
            if " " in t.form and t.tag in ("NNP", "NNG") and text[t.start:t.start + t.len] == t.form:
                pos = t.start
                for piece in t.form.split(" "):
                    if piece:
                        out.append((piece, t.tag, pos, len(piece)))
                    pos += len(piece) + 1
            else:
                out.append((t.form, t.tag, t.start, t.len))
        return out


LATIN_RE = re.compile(r"[A-Za-z]")
# 어절 끝에 이것만 남으면 앞부분은 명사가 아니라 용언 어간일 가능성이 높다(마시+자, 오세+요, 가자+마자)
VERB_ENDINGS = frozenset({"자", "요", "세요", "어요", "아요", "고", "지", "며", "면", "서", "니", "네", "죠", "다", "까", "나", "어", "아",
                          "는데", "는지", "으니", "으면", "습니다", "ㅂ니다", "니다", "려고", "도록", "마자", "자마자"})
# 명사 바로 뒤에 붙는 조사·접미사·용언 활용 시작부분. 휴리스틱 모드에서 이것이 따라오면 그 어절의 나머지는 건드리지 않는다
SUFFIX_RE = re.compile(r"^(?:은|는|이|가|을|를|의|에|께|로|으로|와|과|랑|도|만|뿐|까지|부터|마다|처럼|보다|조차|밖에|이다|이며|이고|이나|인|임|"
                       r"들|하|되|해|돼|했|됐|한|된|할|될|함|됨|시키|시켜|적|스럽|롭|답|같|있|없|중|상|하고|해서)")
PROPER_FIELDS = frozenset({"지명", "인명"})


# ---------------------------------------------------------------- 변환기
class Converter:
    def __init__(self, data_dir=DATA, analyzer="auto", style="replace",
                 rate=1.0, guess=True, min_tier=8, loan="paren", paren="half", foreign=True, proper_loans=False):
        self.d = Dict(data_dir)
        self.proper_loans = proper_loans  # 지명·인명 외래어(Asia·Iran·New York)도 로마자로 바꿀지(기본: 한글 유지)
        self.style = style
        self.foreign = foreign            # 외래어·혼종어 원문 병기 켜기/끄기
        self.loan = loan                  # paren: pink(핑크) / replace: pink / ruby: pink〔핑크〕
        self.paren = paren                # half: ( ) / full: （ ）
        self.rate = max(0.0, min(1.0, rate))
        self.guess = guess
        self.min_tier = min_tier          # 이 값보다 희귀하면 "확신 낮음" (8까지는 표준국어대사전 표제어, 9=보충·이표기)
        self.analyzer = None
        if analyzer in ("auto", "kiwi"):
            try:
                self.analyzer = KiwiAnalyzer()
            except Exception as e:                      # noqa: BLE001
                if analyzer == "kiwi":
                    raise
                print(f"[i] kiwipiepy 미설치 → 휴리스틱 모드 ({e.__class__.__name__})",
                      file=sys.stderr)
        self.report = []

    # ---- 1. 후보 구간 찾기 ------------------------------------------------
    def spans(self, text):
        raw = self._spans_kiwi(text) if self.analyzer else self._spans_heuristic(text)
        return self._merge_compounds(raw, text)

    def _spans_kiwi(self, text):
        toks = self.analyzer.analyze(text)
        # 접두어(신제품의 '신')를 뒤 명사와 합친다
        merged = []
        for form, tag, start, ln in toks:
            if tag == "XPN" and merged and merged[-1][1] == "XPN":
                f, _, s0, _ = merged[-1]
                merged[-1] = (f + form, "XPN", s0, s0 + ln - s0)
            elif tag == "XPN":
                merged.append((form, tag, start, ln))
            elif merged and merged[-1][1] == "XPN" and tag.startswith("N"):
                f, _, s0, _ = merged[-1]
                merged[-1] = (f + form, "NNG", s0, start + ln - s0)
            else:
                merged.append((form, tag, start, ln))
        # 서울역·부산시·대전역 처럼 Kiwi가 한 고유명사로 묶은 '지명+역/시/군/구'는 나눠서 본다
        split = []
        for form, tag, start, ln in merged:
            if (tag == "NNP" and ln == len(form) >= 3 and HANGUL_RE.match(form) and form[-1] in PLACE_SUF
                    and (form[-1] == "역" or form[:-1] in self.d.places)):
                split += [(form[:-1], "NNP", start, ln - 1), (form[-1], "NNG", start + ln - 1, 1)]
            else:
                split.append((form, tag, start, ln))
        toks = split
        spans = []
        prev_was_num = False
        NOUNISH = ("NNG", "NNP", "XSN", "XR", "NR")
        skip = 0
        for ti, t in enumerate(toks):
            if skip:
                skip -= 1
                continue
            form, tag, start, ln = t
            prv = toks[ti - 1] if ti else None
            adj = prv is not None and prv[2] + prv[3] == start       # 앞 토큰에 붙어 있는가
            if tag in ("NNG", "XSN", "NNB", "XR") and ((adj and form in PLACE_SUF and prv[0] in self.d.places)
                                                      or (adj and form == "역" and prv[1] in ("NNG", "NNP")
                                                          and HANGUL_RE.match(prv[0]))):
                # 대전+시 → 大田市 · 홍대입구+역 → 弘大入口驛: 지명·역 이름 뒤에 붙은 행정 단위
                spans.append({"hg": form, "cands": [(PLACE_SUF[form], 0, PLACE_F)], "alt": [], "tag": tag,
                              "s": start, "e": start + ln, "est": False, "place": True, "next": ""})
                prev_was_num = False
                continue
            amb_ok = (tag == "NNP" or (ti + 1 < len(toks) and toks[ti + 1][2] == start + ln
                                       and toks[ti + 1][0] in PLACE_SUF))     # 예산군: 바로 뒤에 시·군·구
            if tag in NOUNISH and form in self.d.places and (amb_ok or form not in self.d.place_amb):
                hj = self.d.places[form]
                prev_was_num = False
                if hj:
                    nx = toks[ti + 1] if ti + 1 < len(toks) else ("", "", 0, 0)
                    rest = [c for c in self.d.words.get(form, []) if c[0] != hj]
                    spans.append({"hg": form, "cands": [(hj, 0, PLACE_F)] + rest, "alt": [], "tag": tag,
                                  "s": start, "e": start + ln, "est": False, "place": True,
                                  "next": nx[0] if nx[1].startswith("J") else ""})
                continue                      # '-' (서울)는 한글 그대로
            if self.foreign and tag in NOUNISH and HANGUL_RE.match(form):
                # 가가와+현 → 가가와현, 핑크+색 → 핑크색: 이어진 명사 토큰이 외래어·혼종어 표제어면 한 덩어리로
                hit = None
                for L in range(min(4, len(toks) - ti), 1, -1):
                    run = toks[ti:ti + L]
                    if any(r[1] not in NOUNISH or not HANGUL_RE.match(r[0]) for r in run):
                        continue
                    if any(run[k][2] + run[k][3] != run[k + 1][2] for k in range(L - 1)):
                        continue
                    w = "".join(r[0] for r in run)
                    alt = [x for x in self._foreign(w) if x[1] <= self.min_tier]
                    if alt:
                        hit = (w, alt, L)
                        break
                if hit:
                    w, alt, L = hit
                    last = toks[ti + L - 1]
                    nx = toks[ti + L] if ti + L < len(toks) else ("", "", 0, 0)
                    spans.append({"hg": w, "cands": self.d.words.get(w, []), "alt": alt, "tag": "NNG",
                                  "s": start, "e": last[2] + last[3], "est": False, "locked": True,
                                  "next": nx[0] if nx[1].startswith("J") else ""})
                    skip = L - 1
                    prev_was_num = False
                    continue
            nxt = toks[ti + 1] if ti + 1 < len(toks) else ("", "", 0, 0)
            if form.isdigit() or tag == "SN":
                prev_was_num = True
                continue
            if tag in ("NNB", "NNG") and prev_was_num and form in UNITS:
                spans.append({"hg": form, "cands": [(UNITS[form], 6, frozenset())], "unit": True,
                              "s": start, "e": start + ln, "est": False} )
                prev_was_num = False
                continue
            # 한글 수사·수관형사(천·한·두 …)도 뒤따르는 단위 명사를 판단하는 신호가 된다
            # MM(관형사)로는 고유어 수관형사(한·두·세 …)만. '이 일을'의 '이'(this)는 수사 2가 아니다
            was_num_word = (tag == "NR" and form in NUM_WORDS) or (tag == "MM" and form in NATIVE_NUM_MM)
            prev_was_num = was_num_word
            if tag not in CORE_TAGS or not HANGUL_RE.match(form):
                continue
            if tag in ("XR", "XSN") and self.d.is_native_predicate(form, nxt[1]):
                prev_was_num = False
                continue
            if form in self.d.keep:
                prev_was_num = False
                continue
            if len(form) == 1 and tag == "NNG" and self.d.is_native_only(form):
                continue
            cands = self.d.words.get(form)
            alt = self._foreign(form, tag) if (self.foreign and len(form) >= 2) else []
            est = False
            if not cands and not alt and self.guess and len(form) >= 2:
                if tag == "NNP":
                    # 고유명사는 사전에 있을 때만 漢字로 적는다(음절 단위 추측은 인명·기업명에서 틀린다).
                    # 다만 '국립국어원'처럼 漢字語 + 한 글자 고유어 꼴은 허용
                    cands = self._native_compound(form, max_gap=1)
                else:
                    cands = self._native_compound(form) or self._decompose(form)
                est = True
            if cands or alt:
                spans.append({"hg": form, "cands": cands or [], "alt": alt, "tag": tag,
                              "s": start, "e": start + ln, "est": est and not alt,
                              "next": nxt[0] if nxt[1].startswith("J") else "",
                              "verb": self._verb_after(toks, ti)})
        return spans

    @staticmethod
    def _verb_after(toks, ti):
        """서술성 명사 뒤의 하다/되다/시키다: 공부하다 · 공부를 하다 · 공부좀 했다(조사·부사를 사이에 둔 경동사 '하')"""
        j = ti + 1
        if j < len(toks) and toks[j][1] in ("XSV", "XSA") and toks[j][0] in VERB_SUFFIX:
            return toks[j][0]
        hops = 0
        while j < len(toks) and hops < 3 and toks[j][1] in ("JKO", "JX", "MAG"):
            j += 1
            hops += 1
        if hops and j < len(toks) and toks[j][1] == "VV" and toks[j][0] == "하":
            return "하"
        return ""

    def _foreign(self, w, tag=None):
        """외래어 후보. 지명·인명은 기본적으로 한글로 둔다(고유명사는 추정하지 않는다는 원칙)"""
        alts = self.d.foreign(w, tag)
        out = []
        for x in alts:
            latin = bool(LATIN_RE.search(x[0]))
            if latin and not self.proper_loans and x[2] & PROPER_FIELDS:
                continue                  # Asia(아시아)·Iran(이란): 로마자 지명은 기본적으로 한글 유지
            # 일본·중국계 외래어의 원어 漢字: 흔치 않은 2음절(가나→假名)은 오탐이 많아 제외.
            # 3음절 이상(짜장면→炸醬麵)이나 지명(가가와현→香川縣)은 사전 근거가 충분하다.
            if x[3] == "loan" and not latin and x[1] > 6 and len(w) < 3 and not (x[2] & PROPER_FIELDS):
                continue
            out.append(x)
        return out

    def _spans_heuristic(self, text):
        """형태 분석기 없이 어절 앞부분에서 사전 표제어를 찾는다.
        실사(명사)는 어절 앞에 오고 조사·어미는 뒤에 붙으므로, 어절 첫머리에서만 찾고(가운데는 건드리지 않음),
        표제어 뒤에 조사·접미사·활용 어미가 오면 그 어절은 거기서 끝낸다. 붙어 있는 복합어는 이어서 찾는다."""
        spans, i, n = [], 0, len(text)
        while i < n:
            if not HANGUL_RE.match(text[i]):
                i += 1
                continue
            j = i                                  # 어절(한글 연속 구간)의 끝
            while j < n and HANGUL_RE.match(text[j]):
                j += 1
            k = i
            while k < j:
                hit = None
                for L in range(min(self.d.maxlen, j - k), 1, -1):
                    w = text[k:k + L]
                    if w in self.d.places and (w not in self.d.place_amb or w in self.d.place_strong
                                               or PLACE_TAIL_RE.match(text[k + L:j])):
                        hj = self.d.places[w]
                        hit = (w, [(hj, 0, PLACE_F)] + [c for c in self.d.words.get(w, []) if c[0] != hj] if hj else None,
                               [], L)
                        break                      # 지명(data/places.tsv). 보통 낱말과 겹치는 지명은 형태 분석기가 있을 때만
                    if w in self.d.keep or (w in self.d.funcs and k + L == j):
                        continue                   # 하고·해서·마자·원은: 어절(또는 그 끝부분)이 활용형·조사 결합인 말
                    c = self.d.words.get(w)
                    c = c if (c and min(t for _, t, _ in c) <= self.min_tier) else []
                    alt = [x for x in self._foreign(w) if x[1] <= self.min_tier and (L >= 3 or x[1] <= 5)] \
                        if self.foreign else []
                    if L >= 3 and w[-1] in "한된할될" and w[:-1] in self.d.words and w not in self.d.keep and L > 2:
                        continue                   # 이상한 → 二象限 이 아니라 이상(異常)+한: 용언 활용 어미가 붙은 꼴을 먼저 의심
                    tail = text[k + L:j]
                    if (tail and k == i and not SUFFIX_RE.match(tail)
                            and (tail in VERB_ENDINGS or tail in self.d.funcs)):
                        continue                   # 마시+자, 가자+마자: 어절 첫머리가 용언 어간과 우연히 같은 경우
                    if (c or alt) and not (w in self.d.funcs and tail and SUFFIX_RE.match(tail)):
                        hit = (w, c, alt, L)
                        break
                if not hit:
                    break                          # 어절 앞부분이 사전에 없으면 나머지는 조사·활용형이므로 건너뜀
                w, c, alt, L = hit
                if c is not None:
                    spans.append({"hg": w, "cands": c, "alt": alt, "s": k, "e": k + L, "est": False,
                                  "place": w in self.d.places})
                k += L
                if k < j and SUFFIX_RE.match(text[k:j]):
                    break                          # 뒤에 조사·접미사 → 이 어절은 여기까지
            i = j
        return spans

    def _merge_compounds(self, spans, text):
        """붙어 있는 명사들을 합쳐 더 긴 표제어가 있으면 그것을 쓴다.
        점유+율 → 占有率 (한자어) / 핑크+색 → pink色 (혼종어, 표준국어대사전 표제어)
        표제어에 없는 '외래어+한자 접사'는 조합한다: 블루+색 → blue色 (추정)"""
        out = list(spans)
        merged = True
        while merged:
            merged = False
            for i in range(len(out) - 1):
                a, b = out[i], out[i + 1]
                if a["e"] != b["s"] or a.get("locked") or b.get("locked"):
                    continue
                w = text[a["s"]:b["e"]]
                fds = self.d.words.get(w)
                fds = fds if (fds and min(t for _, t, _ in fds) <= self.min_tier) else []
                alt = [x for x in self._foreign(w) if x[1] <= self.min_tier] if self.foreign else []
                new = None
                if fds or alt:
                    new = {"hg": w, "cands": fds, "alt": alt, "s": a["s"], "e": b["e"],
                           "est": a["est"] or b["est"], "locked": True}
                elif self.foreign and self.guess:
                    new = self._compose_mixed(a, b, w)
                if new:
                    new["next"] = b.get("next", "")
                    out[i:i + 2] = [new]
                    merged = True
                    break
        return out

    def _compose_mixed(self, a, b, w):
        """외래어(로마자 원문) + 한자 접사 → 혼합 표기. 접사는 사전에서 '접사'로 확인된 것만."""
        la = next((x for x in a.get("alt", ()) if x[3] == "loan" and x[0].isascii()), None)
        if not la or not b.get("cands") or b.get("alt"):
            return None
        hj = None
        for h, t, _ in b["cands"]:
            src, pos = self.d.meta.get((b["hg"], h), ("", frozenset()))
            if len(b["hg"]) == 1 and "접사" in pos and t <= 6:
                hj = h
                break
        if not hj:
            return None
        spec = f"{a['hg']}={la[0]}@{la[4]}+{b['hg']}={hj}@한자"
        return {"hg": w, "cands": [], "alt": [(la[0] + hj, 7, frozenset(), "mixed", spec)],
                "s": a["s"], "e": b["e"], "est": True, "locked": True}

    def _native_compound(self, form, max_gap=None):
        """고유어가 섞인 복합 명사는 漢字語 부분만 漢字로 적고 나머지는 음역한다:
        국립국어원 → 國立國語院 (국어=國語, 고유어 '원'은 음역 글자)"""
        n = len(form)
        hits = []
        for i in range(n):
            for L in range(min(4, n - i), 1, -1):
                if i == 0 and L == n:
                    continue                     # 전체가 사전에 없다는 것은 이미 확인됨
                sub = form[i:i + L]
                c = self.d.words.get(sub)
                if c and c[0][1] <= 3 and not HANGUL_RE.search(c[0][0]):
                    hits.append((i, i + L, c[0][0]))
                    break
        chosen, pos = [], 0
        for s0, e0, hj in sorted(hits):
            if s0 < pos:
                continue
            chosen.append((s0, e0, hj))
            pos = e0
        if not chosen or sum(e - s for s, e, _ in chosen) * 2 < n:
            return []                            # 漢字語가 절반도 안 되면 음역하지 않는다
        if max_gap is not None:
            # 고유명사: 앞·사이에 모르는 글자가 있으면(박+지성) 인명일 가능성이 높으므로 포기, 끝의 1글자(원·소)만 허용
            contiguous = chosen[0][0] == 0 and all(chosen[k][0] == chosen[k - 1][1] for k in range(1, len(chosen)))
            if not contiguous or n - chosen[-1][1] > max_gap:
                return []
        out, pos = [], 0
        for s0, e0, hj in chosen:
            out.append(self._translit_gap(form[pos:s0]))
            out.append(hj)
            pos = e0
        out.append(self._translit_gap(form[pos:]))
        res = "".join(out)
        return [(res, 7, frozenset())] if HANJA_RE.search(res) else []

    def _translit_gap(self, gap):
        """고유어 부분은 음(音)을 살려 대표 漢字로 적는다 (원 → 院)"""
        out = []
        for ch in gap:
            if ch in TRANS_PREFER:
                out.append(TRANS_PREFER[ch])
                continue
            c = self.d.chars.get(ch)
            out.append(c[0][0] if c else ch)
        return "".join(out)

    def _decompose(self, word):
        """사전에 없는 파생 한자어 재구성: 게임기 → game機"""
        pieces, tiers, i = [], [], 0
        while i < len(word):
            got = None
            for L in range(min(3, len(word) - i), 0, -1):
                sub = word[i:i + L]
                c = self.d.words.get(sub)
                if c and min(t for _, t, _ in c) <= 5:
                    got = (c[0][0], c[0][1], L)
                    break
                if L == 1 and sub in self.d.chars:
                    hj, t = self.d.chars[sub][0]
                    got = (hj, t, 1)
                    break
            if not got:
                return []
            pieces.append(got[0])
            tiers.append(got[1])
            i += got[2]
        if sum(tiers) / len(tiers) > 5:
            return []
        return [("".join(pieces), 6, frozenset())]

    # ---- 2. 동음이의어 선택 ----------------------------------------------
    def _context(self, text, spans, idx, gap=45):
        """이웃 구간의 앞부분(선택된 漢字가 아니라 음절)에서 분야 힌트를 만든다.
        자기 자신은 제외한다(자기 후보의 분야로 자기를 밀어 올리는 순환 방지)."""
        lo = max(0, spans[idx]["s"] - gap)
        hi = min(len(text), spans[idx]["e"] + gap)
        return text[lo:spans[idx]["s"]] + " " + text[spans[idx]["e"]:hi]

    def choose(self, span, ctx_fields, prev_hj, prev2_hj=""):
        """후보 점수화 → [(score, 표기, tier, 분야, kind, 메타)] 내림차순. kind = hanja|loan|mixed"""
        cands = span["cands"]
        tag = span.get("tag", "")
        if tag == "NNP" and not span.get("est"):
            pass            # Kiwi는 인도·한국어 같은 보통 명사도 NNP로 표시하므로 걸러내지 않고 가산점만 준다(아래)
        if tag == "NR":
            nums = [c for c in cands if "수사" in self.d.meta.get((span["hg"], c[0]), ("", ()))[1]]
            cands = nums or cands
        if tag and tag != "NNB":
            # 의존 명사로만 쓰이는 漢字語(末 …)는 의존 명사로 분석될 때만
            cands = [c for c in cands
                     if self.d.meta.get((span["hg"], c[0]), ("", ()))[1] != frozenset({"의존 명사"})]
        # 문맥 규칙: '…에서 / …에 / …로' 앞의 명사 → 지명 후보만 남긴다
        if span.get("next") in LOCATIVE:
            geo = [c for c in cands if "지명" in c[2]] or [c for c in cands if "장소" in c[2]]
            if geo and len(geo) < len(cands):
                cands = geo
        ctx = set(HANJA_RE.findall(prev_hj + prev2_hj))
        # 서술성 명사: 뒤에 하다/되다가 붙으면, 사전에 '○○하다·되다'(漢字+고유어 혼종어)로 실린 漢字를 우선한다
        # 전파+되다 → 傳播 (電波 ✗)
        verb_hanja = set()
        if span.get("verb"):
            suf = VERB_SUFFIX[span["verb"]]
            for shown, _, _, _ in self.d.mixed.get(span["hg"] + suf, ()):
                if shown.endswith(suf) and len(shown) == len(span["hg"]) + len(suf):
                    verb_hanja.add(shown[:len(span["hg"])])
        scored = []
        for order, (hj, tier, fds) in enumerate(cands):
            if len(hj) != len(span["hg"]):
                continue
            if (not span.get("unit") and not span.get("place") and tag != "NR"
                    and self.d.native_blocks(span["hg"], hj, tier, fds & ctx_fields)):
                continue
            bonus = 0
            # ② 문맥 분야 일치
            hit = fds & ctx_fields
            if hit:
                bonus += 20
                groups = {GROUP_OF.get(f) for f in hit}
                if None not in groups and len(groups) == 1:
                    bonus += 8
            # ③ 이웃 漢字와 겹침
            bonus += 22 * sum(1 for ch in hj if ch in ctx)
            # 같은 등급 안에서는 빈도(현대 국어 사용 빈도 조사)로 가른다: 首都 136 > 水道 4
            bonus += min(14.0, 2.2 * math.log2(1 + self.d.freq.get((span["hg"], hj), 0)))
            if hj in verb_hanja:
                bonus += 25
            if tag == "NNP" and not span.get("est") and (fds & PROPER_FIELDS):
                bonus += 25                       # 고유명사로 분석된 말은 인명·지명 후보를 우선
            score = -tier * 10 - order * 0.4 + bonus
            scored.append((score, hj, tier, fds, "hanja", ""))
        # 외래어·혼종어: 같은 등급이면 외래어/혼종어 쪽을 우선(표준국어대사전이 그렇게 분류한 말)
        for order, (shown, tier, fds, kind, meta) in enumerate(span.get("alt", ())):
            bonus = 20 if (fds & ctx_fields) else 0
            if tag == "NNP" and (fds & PROPER_FIELDS):
                bonus += 25                           # 교토·가가와현: 고유명사 + 지명 외래어
            scored.append((-tier * 10 + 4 - order * 0.4 + bonus, shown, tier, fds, kind, meta))
        if not scored:
            # 고유어로 판단 → 원문 유지
            return []
        scored.sort(key=lambda x: -x[0])
        return scored

    @staticmethod
    def _best_tier(sp):
        return min([c[1] for c in sp["cands"]] + [x[1] for x in sp.get("alt", ())] or [9])

    def segments(self, text, guess=None, foreign=None, proper_loans=None):
        """guess/foreign/proper_loans 를 주면 이 호출에만 적용한다(공유 Converter를 바꾸지 않으므로 서버에서 안전)."""
        over = {k: v for k, v in (("guess", guess), ("foreign", foreign), ("proper_loans", proper_loans))
                if v is not None and v != getattr(self, k)}
        if over:
            c = copy.copy(self)
            for k, v in over.items():
                setattr(c, k, v)
            return c.segments(text)
        self.report = []
        spans = self.spans(text)
        if not spans:
            return [{"t": "plain", "text": text}], {}
        if self.rate < 1.0:
            keep = max(1, int(round(len(spans) * self.rate)))
            spans = sorted(spans, key=lambda s: (self._best_tier(s), s["s"]))[:keep]
            spans.sort(key=lambda s: s["s"])

        # 문맥 분야 힌트: 문서에서 흔히 등장하는 분야
        all_fields = Counter()
        for sp in spans:
            for _, _, fds in sp["cands"][:3]:
                all_fields.update(fds)
            for x in sp.get("alt", ())[:2]:
                all_fields.update(x[2])
        doc_fields = {f for f, c in all_fields.items() if c >= 2}

        segs, last = [], 0
        prev_hj = prev2 = ""
        for idx, sp in enumerate(spans):
            ctx_fields = set(doc_fields)
            for w in re.findall(r"[가-힣]{2,}", self._context(text, spans, idx)):
                for _, _, fds in self.d.words.get(w, ())[:2]:
                    ctx_fields |= fds
            scored = self.choose(sp, ctx_fields, prev_hj, prev2)
            if not scored:
                continue
            if self.foreign and any(x[4] != "hanja" for x in scored):
                nxt_ch = text[sp["e"]:sp["e"] + 1]
                if nxt_ch.isascii() and nxt_ch.isalnum():       # 코로나19·아이폰15 처럼 숫자·영문이 바로 붙으면 다른 말
                    scored = [x for x in scored if x[4] == "hanja"]
                    if not scored:
                        continue
            _, hj, tier, fds, kind, meta = scored[0]
            if sp["s"] > last:
                segs.append({"t": "plain", "text": text[last:sp["s"]]})
            segs.append({
                "t": "word", "hg": sp["hg"], "hj": hj, "tier": tier, "est": sp["est"], "kind": kind,
                "cands": [{"h": c[1], "tier": c[2], "f": sorted(c[3]), "kind": c[4]} for c in scored[:8]],
            })
            if kind != "hanja":
                segs[-1]["info"] = meta         # loan: 원어 언어 / mixed: 구성(핑크=pink@영어+색=色@한자)
            last = sp["e"]
            prev2, prev_hj = prev_hj, hj
        if last < len(text):
            segs.append({"t": "plain", "text": text[last:]})
        words = [g for g in segs if g["t"] == "word"]
        stats = {"words": len(words),
                 "hanja": len(HANJA_RE.findall("".join(w["hj"] for w in words))),
                 "loan": sum(1 for w in words if w["kind"] == "loan"),
                 "mixed": sum(1 for w in words if w["kind"] == "mixed"),
                 "low": sum(1 for w in words if w["tier"] > self.min_tier),
                 "est": sum(1 for w in words if w["est"])}
        return segs, stats

    def convert(self, text):
        segs, _ = self.segments(text)
        out = []
        for g in segs:
            if g["t"] == "plain":
                out.append(g["text"])
            else:
                out.append(self._render(g["hg"], g["hj"], g.get("kind", "hanja")))
                self.report.append({
                    "hangul": g["hg"], "hanja": g["hj"], "tier": g["tier"], "kind": g.get("kind", "hanja"),
                    "confidence": "높음" if g["tier"] <= 3 else
                                  ("보통" if g["tier"] <= self.min_tier else "낮음"),
                    "estimated": g["est"],
                    "alternatives": [c["h"] for c in g["cands"][1:5]],
                })
        return "".join(out)

    def _render(self, hg, hj, kind="hanja"):
        if kind != "hanja":                       # 외래어·혼종어: 원문(한글) 병기가 기본
            o, c = ("(", ")") if self.paren == "half" else ("（", "）")
            if self.loan == "replace":
                return hj
            if self.loan == "ruby":
                return f"{hj}〔{hg}〕"
            return f"{hj}{o}{hg}{c}"
        if self.style == "paren":
            return f"{hj}({hg})"
        if self.style == "ruby":
            return f"{hj}〔{hg}〕"
        return hj


# ---------------------------------------------------------------- CLI
def main(argv=None):
    p = argparse.ArgumentParser(
        description="한글 → 국한문혼용(漢諺混寫) 변환기",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument("text", nargs="*", help="변환할 텍스트 (없으면 표준입력)")
    p.add_argument("-f", "--file", help="입력 파일 (UTF-8)")
    p.add_argument("-o", "--output", help="출력 파일")
    p.add_argument("--style", choices=["replace", "paren", "ruby"], default="replace",
                   help="replace=漢字(기본) / paren=經濟(경제) / ruby=經濟〔경제〕")
    p.add_argument("--loan", choices=["paren", "replace", "ruby", "off"], default="paren",
                   help="외래어·혼종어: paren=pink(핑크) / replace=pink / ruby=pink〔핑크〕 / off=변환 안 함")
    p.add_argument("--paren", choices=["half", "full"], default="half",
                   help="괄호 모양: half=( ) / full=（ ）")
    p.add_argument("--rate", type=float, default=1.0, help="한자화할 어절 비율 0~1")
    p.add_argument("--proper-loans", action="store_true",
                   help="지명·인명 외래어도 로마자로(Asia(아시아)). 기본은 한글 유지")
    p.add_argument("--no-kiwi", action="store_true", help="형태 분석기 없이 실행")
    p.add_argument("--no-guess", action="store_true", help="사전에 없는 파생어 추정 안 함")
    p.add_argument("--list", action="store_true", help="변환 내역 출력")
    a = p.parse_args(argv)

    if a.file:
        text = open(a.file, encoding="utf-8").read()
    elif a.text:
        text = " ".join(a.text)
    else:
        text = sys.stdin.read()

    conv = Converter(analyzer="none" if a.no_kiwi else "auto",
                     style=a.style, rate=a.rate, guess=not a.no_guess,
                     loan=a.loan, paren=a.paren, foreign=a.loan != "off", proper_loans=a.proper_loans)
    result = conv.convert(text)
    if a.output:
        open(a.output, "w", encoding="utf-8").write(result)
        print(f"저장: {a.output}", file=sys.stderr)
    else:
        print(result)
    if a.list:
        print("\n--- 변환 내역 ---", file=sys.stderr)
        for r in conv.report:
            note = " (추정)" if r["estimated"] else ""
            if r.get("kind", "hanja") != "hanja":
                note += f" [{'외래어' if r['kind'] == 'loan' else '혼종어'}]"
            alt = (" · 후보: " + ", ".join(r["alternatives"])) if r["alternatives"] else ""
            print(f"  {r['hangul']} → {r['hanja']}  [{r['confidence']}]{note}{alt}",
                  file=sys.stderr)


if __name__ == "__main__":
    main()
