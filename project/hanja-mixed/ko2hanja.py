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
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

HANJA_RE = re.compile(r"[\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF]")
HANGUL_RE = re.compile(r"^[가-힣]+$")

CORE_TAGS = ("NNG", "NNP", "NNB", "NR", "XSN", "XR", "SL", "SH", "SN")
# 수사 뒤에 붙는 단위 명사 — 이때만 漢字로 적는다 (9時, 3月 …)
# 처격 조사가 뒤따르면 그 명사는 장소일 가능성이 매우 높다 → 지명 후보로 좁힌다
LOCATIVE = {"에서", "에", "으로", "로", "까지", "부터", "께", "에서는", "에선", "으론", "론"}
# 고유어 부분을 음역할 때 흔히 쓰는 글자(同音 글자가 많아 우선순위를 둔다)
TRANS_PREFER = {"원": "院", "소": "所", "장": "場", "관": "官", "가": "家", "자": "者",
                "인": "人", "물": "物", "상": "商", "생": "生", "원장": "院長",
                "터": "터", "말": "말", "질": "質", "꾼": "꾼"}
UNITS = {"시": "時", "분": "分", "년": "年", "월": "月", "일": "日", "개": "個",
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
class Dict:
    def __init__(self, data_dir=DATA):
        self.words = {}      # hangul -> [(hanja, tier, frozenset(fields))]
        self.chars = {}      # 1음절 -> [(hanja, tier)]
        self.native = {}     # 고유어 -> 어휘 등급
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
                    fds = frozenset(p[2].split(",")) if len(p) > 2 and p[2] else frozenset()
                    if not HANGUL_RE.search(hj):        # 혼종 표기(東아시아) 제외
                        out.append((hj, tier, fds))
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
                self.native = {ln.rstrip("\n"): 0 for ln in f if not ln.startswith("#")}
        self.maxlen = 6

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
        return self.best_tier(hg) > 4


# ---------------------------------------------------------------- 형태 분석
class KiwiAnalyzer:
    def __init__(self):
        from kiwipiepy import Kiwi
        self.kiwi = Kiwi()

    def analyze(self, text):
        return [(t.form, t.tag, t.start, t.len) for t in self.kiwi.tokenize(text)]


# ---------------------------------------------------------------- 변환기
class Converter:
    def __init__(self, data_dir=DATA, analyzer="auto", style="replace",
                 rate=1.0, guess=True, min_tier=7):
        self.d = Dict(data_dir)
        self.style = style
        self.rate = max(0.0, min(1.0, rate))
        self.guess = guess
        self.min_tier = min_tier          # 이 값보다 희귀하면 "확신 낮음"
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
        toks = merged
        spans = []
        prev_was_num = False
        for ti, t in enumerate(toks):
            form, tag, start, ln = t
            nxt = toks[ti + 1] if ti + 1 < len(toks) else ("", "", 0, 0)
            if form.isdigit() or tag == "SN":
                prev_was_num = True
                continue
            if tag in ("NNB", "NNG") and prev_was_num and form in UNITS:
                spans.append({"hg": form, "cands": [(UNITS[form], 6, frozenset())],
                              "s": start, "e": start + ln, "est": False} )
                prev_was_num = False
                continue
            prev_was_num = False
            if tag not in CORE_TAGS or not HANGUL_RE.match(form):
                continue
            if tag in ("XR", "XSN") and self.d.is_native_predicate(form, nxt[1]):
                prev_was_num = False
                continue
            if len(form) == 1 and tag in ("NNG", "NR") and self.d.is_native_only(form):
                continue
            cands = self.d.words.get(form)
            est = False
            if not cands and self.guess and len(form) >= 2:
                cands = self._native_compound(form) or self._decompose(form)
                est = True
            if cands:
                spans.append({"hg": form, "cands": cands, "s": start, "e": start + ln,
                              "est": est, "next": nxt[0] if nxt[1].startswith("J") else ""})
        return spans

    def _spans_heuristic(self, text):
        spans, i, n = [], 0, len(text)
        while i < n:
            if not HANGUL_RE.match(text[i]):
                i += 1
                continue
            hit = None
            for L in range(min(self.d.maxlen, n - i), 1, -1):
                w = text[i:i + L]
                c = self.d.words.get(w)
                if c and min(t for _, t, _ in c) <= self.min_tier:
                    hit = (w, c, L)
                    break
            if hit:
                w, c, L = hit
                spans.append({"hg": w, "cands": c, "s": i, "e": i + L, "est": False})
                i += L
            else:
                i += 1
        return spans

    def _merge_compounds(self, spans, text):
        """붙어 있는 명사들을 합쳐 더 긴 표제어가 있으면 그것을 쓴다 (점유+율 → 占有率)."""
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
                if not fds or min(t for _, t, _ in fds) > self.min_tier:
                    continue
                out[i:i + 2] = [{"hg": w, "cands": fds, "s": a["s"], "e": b["e"],
                                 "est": a["est"] or b["est"], "locked": True}]
                merged = True
                break
        return out

    def _native_compound(self, form):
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
        """이웃 구간의 앞부분(선택된 漢字가 아니라 음절)에서 분야 힌트를 만든다"""
        lo = max(0, spans[idx]["s"] - gap)
        hi = min(len(text), spans[idx]["e"] + gap)
        return text[lo:hi]

    def choose(self, span, ctx_fields, prev_hj, prev2_hj=""):
        cands = span["cands"]
        # 문맥 규칙: '…에서 / …에 / …로' 앞의 명사 → 지명 후보만 남긴다
        if span.get("next") in LOCATIVE:
            geo = [c for c in cands if "지명" in c[2]]
            if geo and len(geo) < len(cands):
                cands = geo
        ctx = set(HANJA_RE.findall(prev_hj + prev2_hj))
        scored = []
        for order, (hj, tier, fds) in enumerate(cands):
            if len(hj) != len(span["hg"]):
                continue
            if self.d.is_native_only(span["hg"]) and tier > 4 and not (fds & ctx_fields):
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
            score = -tier * 10 - order * 0.4 + bonus
            scored.append((score, hj, tier, fds))
        if not scored:
            # 고유어로 판단 → 원문 유지
            return []
        scored.sort(key=lambda x: -x[0])
        return scored

    def segments(self, text):
        self.report = []
        spans = self.spans(text)
        if not spans:
            return [{"t": "plain", "text": text}], {}
        if self.rate < 1.0:
            keep = max(1, int(round(len(spans) * self.rate)))
            spans = sorted(spans, key=lambda s: (s["cands"][0][1], s["s"]))[:keep]
            spans.sort(key=lambda s: s["s"])

        # 문맥 분야 힌트: 문서에서 흔히 등장하는 분야
        all_fields = Counter()
        for sp in spans:
            for _, _, fds in sp["cands"][:3]:
                all_fields.update(fds)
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
            _, hj, tier, fds = scored[0]
            if sp["s"] > last:
                segs.append({"t": "plain", "text": text[last:sp["s"]]})
            segs.append({
                "t": "word", "hg": sp["hg"], "hj": hj, "tier": tier, "est": sp["est"],
                "cands": [{"h": c[1], "tier": c[2], "f": sorted(c[3])} for c in scored[:8]],
            })
            last = sp["e"]
            prev2, prev_hj = prev_hj, hj
        if last < len(text):
            segs.append({"t": "plain", "text": text[last:]})
        words = [g for g in segs if g["t"] == "word"]
        stats = {"words": len(words),
                 "hanja": len(HANJA_RE.findall("".join(w["hj"] for w in words))),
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
                out.append(self._render(g["hg"], g["hj"]))
                self.report.append({
                    "hangul": g["hg"], "hanja": g["hj"], "tier": g["tier"],
                    "confidence": "높음" if g["tier"] <= 3 else
                                  ("보통" if g["tier"] <= self.min_tier else "낮음"),
                    "estimated": g["est"],
                    "alternatives": [c["h"] for c in g["cands"][1:5]],
                })
        return "".join(out)

    def _render(self, hg, hj):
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
    p.add_argument("--rate", type=float, default=1.0, help="한자화할 어절 비율 0~1")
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
                     style=a.style, rate=a.rate, guess=not a.no_guess)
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
            alt = (" · 후보: " + ", ".join(r["alternatives"])) if r["alternatives"] else ""
            print(f"  {r['hangul']} → {r['hanja']}  [{r['confidence']}]{note}{alt}",
                  file=sys.stderr)


if __name__ == "__main__":
    main()
