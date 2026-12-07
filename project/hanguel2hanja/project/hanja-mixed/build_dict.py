#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
사전 빌드 v3 — 국립국어원(NIKL) 원본 데이터에서 직접 생성한다.

  입력(권위 데이터)
    --std      표준국어대사전 XML (폴더 또는 전체 내려받기 ZIP)       [필수]
    --krdict   한국어기초사전 XML (폴더 또는 전체 내려받기 ZIP)       [권장: 어휘 등급]
    --freq     현대 국어 사용 빈도 조사(국립국어원 2002) 텍스트 ZIP/폴더 [권장: 동음이의어 빈도]
  입력(보조, 선택)
    --hanja    libhangul hanja.txt  — NIKL에 없는 말에 한해 '최하위 후보'로만 사용

  출력(data/)
    ko2hanja.tsv    한글 <TAB> 漢字|tier|분야|출처|품사|빈도 ; …     (순수 한자어)
    char2hanja.tsv  1음절 → 漢字 후보
    native.txt      고유어 표제어(변환 금지 목록, 1음절 포함)
    loan.tsv        외래어:  한글 <TAB> 원문|언어|tier|분야|플래그|漢字표기 ; …
    mixed.tsv       혼종어:  한글 <TAB> 표기|tier|분야|구성 ; …   구성 = 핑크=pink@영어+색=色@한자
    SOURCES.json    출처·버전·건수 (재현성)

  tier (1=매우 흔함 … 9=최후 수단) — 아래 중 가장 좋은 값
    빈도조사 풀이에 漢字가 적힌 항목:  빈도 ≥100 → 1, ≥30 → 2, ≥8 → 3, 그 밖 → 4
    한국어기초사전:  초급 1 · 중급 2 · 고급 4 · 등급 없음 5
    표준국어대사전:  일반어(뜻풀이 2개 이상) 6 · (1개) 7 · 전문 분야어 8   (띄어 쓰는 연어는 +1, 최대 8)
    libhangul 보충:  9 (NIKL에 없는 말)
  병기 이표기(呵導 등)는 +2 (최대 9).
  빈도(freq): 같은 tier 안에서, 그리고 고유어 동형어(사랑=舍廊 vs 사랑)와의 비교에 쓰인다.

  NIKL 사전은 CC BY-SA 2.0 KR. 예문·미디어는 읽지도 저장하지도 않는다.
"""
import argparse
import datetime
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import nikl_extract as nx  # noqa: E402

HANJA_ONLY = re.compile(r"^[\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF]+$")
HANJA_RE = re.compile(r"[\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF]")
HANGUL_RE = re.compile(r"^[가-힣]+$")
LATIN_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .'’&\-/]*$")   # 쉼표(성, 이름)·발음부호 문자는 제외
LATIN_LANGS = {"영어", "프랑스어", "독일어", "이탈리아어", "에스파냐어", "네덜란드어",
               "포르투갈어", "라틴어", "러시아어", "스웨덴어", "덴마크어", "노르웨이어",
               "폴란드어", "체코어", "헝가리어", "터키어", "핀란드어", "안 밝힘"}
LEVEL_TIER = {"초급": 1, "중급": 2, "고급": 4, "없음": 5}
IGNORE_CATS = {"", "없음"}
# 한국어기초사전 의미 범주에 이 낱말이 들어 있으면 '장소' 분야를 붙인다(역에서·병원에서 …의 처격 판단용)
PLACE_MARK = ("장소", "시설", "기관")
KR_PLACE = set()


def nfkc(s):
    """호환 한자(歷 U+F9C3 → 歷 U+6B77)를 통합 한자로 — 출처마다 코드 포인트가 달라 같은 글자가 둘로 갈라지는 것을 막는다"""
    return unicodedata.normalize("NFKC", s)


def norm_head(w):
    """'가03' → '가', '핑크-색' → '핑크색'. 접사(-가, 가-)는 (본문, True)."""
    affix = w.startswith("-") or w.endswith("-")
    w = re.sub(r"\d+$", "", w)
    w = w.replace("-", "")
    return w, affix


def std_tier(general, nsense):
    if not general:
        return 8
    return 6 if nsense >= 2 else 7


def freq_tier(n):
    return 1 if n >= 100 else 2 if n >= 30 else 3 if n >= 8 else 4


def load_freq(path):
    """현대 국어 사용 빈도 조사 '단어' 빈도색인 → ({(단어, 漢字): 빈도}, {단어: 漢字 풀이 없는 항목의 빈도 합})
    '풀이' 열에 漢字가 적힌 항목만 漢字쌍으로 쓴다(동음이의어 번호는 표준국어대사전 개정으로 어긋날 수 있어 쓰지 않음)."""
    import io, zipfile
    data = None
    if os.path.isdir(path):
        for fn in os.listdir(path):
            if fn.endswith(".txt") and os.path.getsize(os.path.join(path, fn)) > 2_000_000:
                data = open(os.path.join(path, fn), "rb").read()
                break
    elif zipfile.is_zipfile(path):
        zf = zipfile.ZipFile(path)
        for i in zf.infolist():
            name = i.filename.encode("cp437", "replace").decode("cp949", "replace")
            if "단어" in name and "빈도" in name:
                data = zf.read(i)
                break
    else:
        data = open(path, "rb").read()
    if data is None:
        raise SystemExit("빈도 조사 '단어_빈도색인.txt' 를 찾지 못했습니다")
    pair, other = defaultdict(int), defaultdict(int)
    for line in data.decode("cp949", "replace").split("\n")[1:]:
        c = line.rstrip("\r").split("\t")
        if len(c) < 5:
            continue
        w = re.sub(r"\d+$", "", c[1])
        try:
            n = int(c[4].replace(",", "").strip())
        except ValueError:
            continue
        gloss = nfkc(c[2].strip())
        if HANGUL_RE.match(w) and HANJA_ONLY.match(gloss) and len(gloss) == len(w):
            pair[(w, gloss)] += n
        elif HANGUL_RE.match(w) and c[3] in ("명", "의", "수", "고"):
            other[w] += n
    return dict(pair), dict(other)


def split_orig(orig_field):
    """'A@한자;/@/(병기);B@한자' → [[(A,한자)], [(B,한자)]]  (병기 구분자로 대안 묶음 분리)"""
    groups, cur = [], []
    for it in orig_field.split(";"):
        if not it:
            continue
        txt, _, lang = it.rpartition("@")
        if lang == "/(병기)" or txt == "/":
            if cur:
                groups.append(cur)
            cur = []
        else:
            cur.append((txt, lang))
    if cur:
        groups.append(cur)
    return groups


def align_mixed(headword, items):
    """혼종어의 한글 표제어를 구성 요소별로 나눈다.
    1) 하이픈 경계 수 == 요소 수  → 그대로
    2) 가변 길이 요소(외래어)가 1개 이하 → 고정 길이(한자=글자 수, 고유어=글자 수)로 계산
    실패하면 None."""
    base = re.sub(r"\d+$", "", headword).replace("^", "")
    segs = base.split("-")
    if len(segs) == len(items):
        return segs
    flat = base.replace("-", "")
    fixed, var = [], 0
    for txt, lang in items:
        if lang in ("한자",):
            fixed.append(len(txt))
        elif lang == "고유어":
            fixed.append(len(txt))
        else:
            fixed.append(None)
            var += 1
    if var > 1:
        return None
    rest = len(flat) - sum(x for x in fixed if x)
    if rest < 0 or (var == 1 and rest <= 0) or (var == 0 and rest != 0):
        return None
    out, pos = [], 0
    for f in fixed:
        n = rest if f is None else f
        out.append(flat[pos:pos + n])
        pos += n
    return out if pos == len(flat) else None


def parse_loan_orig(raw, lang):
    """외래어 원어 문자열 → (latin, [hanja], flags). 쓸 수 없으면 None.
      pink                      → ('pink', [], '')
      Kagawa[香川縣]            → ('Kagawa', ['香川縣'], '')      (괄호 漢字가 표제어 전체일 때만)
      ←zhajiangmian[炸醬麵]     → ('', ['炸醬麵'], 'D')          (← = 로마자는 원어가 아님)
      ←ton[豚]kasu, ←Cana       → None                           (일부만 漢字 / 파생 로마자)
      Gagarin, Yury Alekseevich → None                           (성·이름 순서 모호)"""
    s = raw.strip()
    derived = s.startswith("←")
    if derived:
        s = s[1:]
    hanja = []
    m = re.match(r"^([^\[\]]*)\[([^\[\]]+)\]$", s)
    if m and HANJA_ONLY.match(m.group(2)):
        s, hanja = m.group(1).strip(), [m.group(2)]
    elif "[" in s:
        return None
    if "," in s:
        return None
    latin = s if (s and LATIN_OK.match(s) and not derived) else ""
    if derived and not hanja:
        return None
    if lang in ("일본어", "중국어") and not hanja:
        return None
    if not latin and not hanja:
        return None
    return latin, hanja, ("D" if derived else "")


def od_rows(path):
    """우리말샘 행 (추출 TSV 또는 원본 XML/ZIP)"""
    if path.endswith(".tsv"):
        with open(path, encoding="utf-8") as f:
            for ln in f:
                c = ln.rstrip("\n").split("\t")
                if len(c) == 9:
                    yield c
    else:
        yield from nx.opendict_rows(path)


def derive_components(comp, known, min_count=2, min_share=0.6):
    """우리말샘 '구' 표제어(아시안^게임 = Asian@안 밝힘;games@영어)에서 낱말 단위 대응을 모은다.
    사전에 단독 표제어가 없는 외래어 구성요소(아시안·블루·사이버 …)를 여러 구에서 일관되게 나타난 것만 쓴다."""
    out = []
    for hg, cnt in comp.items():
        if hg in known:
            continue
        (latin, n), total = cnt.most_common(1)[0], sum(cnt.values())
        if n >= min_count and n / total >= min_share:
            out.append((hg, latin, n))
    return out


def load_krdict(path):
    """(한글, 漢字) → tier, 한글 → 고유어 여부(origin 없음)"""
    pair_tier, native, known = {}, set(), set()
    global KR_PLACE
    KR_PLACE = set()
    for _id, word, pos, origin, level, unit, sem in nx.kr_rows(path):
        if unit not in ("단어", ""):
            continue
        w, affix = norm_head(word)
        if not HANGUL_RE.match(w):
            continue
        t = LEVEL_TIER.get(level, 4)
        known.add(w)
        if not origin:
            if not affix:
                native.add(w)
            continue
        for o in re.split(r"[/,]", nfkc(origin)):
            o = o.strip()
            if o:
                k = (w, o)
                pair_tier[k] = min(pair_tier.get(k, 9), t)
                if any(m in sem for m in PLACE_MARK):
                    KR_PLACE.add(k)
    return pair_tier, native, known


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--std", required=True)
    ap.add_argument("--krdict")
    ap.add_argument("--opendict", help="우리말샘 XML(폴더/ZIP) 또는 nikl_extract.py --opendict 로 뽑은 TSV [보충: 이용자 참여 사전 → 최하위 신뢰]")
    ap.add_argument("--freq")
    ap.add_argument("--hanja")
    ap.add_argument("--outdir", default=os.path.join(HERE, "data"))
    ap.add_argument("--keep", type=int, default=8)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    log = lambda m: print("[i] " + m, file=sys.stderr)   # noqa: E731

    # ---- 1. 한국어기초사전: 등급 ------------------------------------------------
    kr_pair, kr_native, kr_known = ({}, set(), set())
    if a.krdict:
        kr_pair, kr_native, kr_known = load_krdict(a.krdict)
        log(f"krdict: 漢字쌍 {len(kr_pair)} · 고유어 {len(kr_native)}")

    fr_pair, fr_other = ({}, {})
    if a.freq:
        fr_pair, fr_other = load_freq(a.freq)
        log(f"빈도조사: 漢字쌍 {len(fr_pair)} · 비한자 풀이 항목 {len(fr_other)}")

    # ---- 2. 표준국어대사전 ------------------------------------------------------
    hanja_acc = {}                  # (hg, hj) -> dict(tier, cats, n, variant)
    native = set(kr_native)
    std_known = set()               # 표준국어대사전에 어떤 형태로든 있는 말
    loan_acc = {}                   # (hg, latin, lang, hanja) -> dict
    mixed_acc = {}                  # (hg, render, spec) -> dict
    counts = defaultdict(int)

    od_known = set()                # 우리말샘에서 보충한 표제어 (NIKL 두 사전에 없는 것만)
    comp = defaultdict(Counter)     # 우리말샘 구에서 모은 외래어 구성요소: 한글 → {원문: 횟수}

    def all_rows():
        for r in nx.std_rows(a.std):
            yield False, r
        if a.opendict:
            for r in od_rows(a.opendict):
                yield True, r

    for od, (tc, word, unit, wtype, pos, orig, cats, kinds, nsense) in all_rows():
        if od and unit == "구" and wtype in ("외래어", "혼종어") and "^" in word:
            parts = word.split("^")
            items = [x.rsplit("@", 1) for x in orig.split(";") if "@" in x]
            if len(parts) == len(items):             # 구성요소 수가 같을 때만 1:1 대응으로 본다
                for part, (txt, lang) in zip(parts, items):
                    if HANGUL_RE.match(part) and len(part) >= 2 and lang in LATIN_LANGS and LATIN_OK.match(txt):
                        comp[part][txt] += 1
            continue
        phrase = (not od) and unit == "구" and wtype == "한자어" and "^" in word   # 인공^지능 → 인공지능 (우리말샘의 구는 전문 용어가 많아 제외)
        if (unit != "단어" and not phrase) or ("^" in word and not phrase):
            continue
        hg, affix = norm_head(word.replace("^", "") if phrase else word)
        if not HANGUL_RE.match(hg):
            continue
        if od:
            if hg in std_known or hg in kr_known:        # 국립국어원 두 사전의 표제어가 우선
                continue
            od_known.add(hg)
            counts["od_" + (wtype or "none")] += 1
        else:
            counts["std_" + (wtype or "none")] += 1
            std_known.add(hg)
        cs = {c for c in cats.split(",") if c not in IGNORE_CATS}
        ns = int(nsense or 0)
        base = 9 if od else min(8, std_tier(not cs, ns) + (1 if phrase else 0))
        if phrase:
            counts["phrase_compound"] += 1

        if wtype == "고유어":
            if od:
                continue                      # 이용자 참여 고유어(일부 신조어·속어)로 변환 금지 목록을 넓히지 않는다
            if not affix:
                native.add(hg)
            continue

        groups = split_orig(orig)
        if wtype == "한자어" or (wtype == "혼종어" and groups and all(l == "한자" for g in groups[:1] for _, l in g)):
            for gi, g in enumerate(groups):
                hj = nfkc("".join(t for t, l in g if l == "한자"))
                if not HANJA_ONLY.match(hj) or len(hj) != len(hg):
                    counts["hanja_len_mismatch"] += 1
                    continue
                t = min(base + (2 if gi else 0), 9)
                k = (hg, hj)
                e = hanja_acc.setdefault(k, {"tier": 9, "cats": set(), "src": "od" if od else "std", "pos": set(), "freq": 0})
                kt = kr_pair.get(k)
                if kt is not None and gi == 0:
                    t = min(t, kt)
                    e["src"] = "kr"
                if k in fr_pair and gi == 0:
                    t = min(t, freq_tier(fr_pair[k]))
                    e["src"] = "freq" if e["src"] == "std" else e["src"]
                e["freq"] = fr_pair.get(k, 0)
                e["tier"] = min(e["tier"], t)
                e["cats"] |= cs
                if k in KR_PLACE:
                    e["cats"].add("장소")
                e["pos"] |= {x for x in pos.split(",") if x and x != "품사 없음"}
            continue

        if wtype == "외래어":
            lang = groups[0][0][1] if groups and groups[0] else ""
            raw = groups[0][0][0] if groups and groups[0] else ""
            if not raw:
                continue
            p = parse_loan_orig(raw, lang)
            if not p:
                counts["loan_skipped"] += 1
                continue
            latin, hj_list, flags = p
            if latin and not hj_list and lang not in LATIN_LANGS:
                counts["loan_skipped_lang"] += 1
                continue
            k = (hg, latin, lang, ",".join(hj_list))
            e = loan_acc.setdefault(k, {"tier": 9, "cats": set(), "flags": flags + ("O" if od else "")})
            t = min(base, 8)
            kt = kr_pair.get((hg, latin))
            if kt is not None:
                t = min(t, kt)
            e["tier"] = min(e["tier"], t)
            e["cats"] |= cs
            continue

        if wtype == "혼종어":
            items = groups[0] if groups else []
            if not items or affix:
                continue
            if any(l == "안 밝힘" and not LATIN_OK.match(t) for t, l in items):
                counts["mixed_skipped"] += 1
                continue
            parts = align_mixed(word, items)
            if not parts:
                counts["mixed_unaligned"] += 1
                continue
            render, spec, ok = [], [], True
            for part, (txt, lang) in zip(parts, items):
                if lang == "고유어":
                    s = part
                    spec.append(f"{part}={part}@고유어")
                elif lang == "한자":
                    if not HANJA_ONLY.match(txt):
                        ok = False
                        break
                    s = txt
                    spec.append(f"{part}={txt}@한자")
                else:
                    pr = parse_loan_orig(txt, lang)
                    if not pr:
                        ok = False
                        break
                    if pr[1]:
                        s = pr[1][0]
                        lang = "한자"
                    elif pr[0] and lang in LATIN_LANGS:
                        s = pr[0]
                    else:
                        ok = False
                        break
                    spec.append(f"{part}={s}@{lang}")
                render.append(s)
            if not ok:
                counts["mixed_skipped"] += 1
                continue
            r = "".join(render)
            if r == hg:
                continue
            k = (hg, r, "+".join(spec))
            e = mixed_acc.setdefault(k, {"tier": 9, "cats": set()})
            e["tier"] = min(e["tier"], min(base, 8))
            e["cats"] |= cs
    # 우리말샘 구성요소 → 낱말 외래어 (아시안 → Asian)
    n_comp = 0
    for hg, latin, n in derive_components(comp, std_known | kr_known):
        same = [kk for kk in loan_acc if kk[0] == hg and kk[1].lower() == latin.lower()]
        if same and not (n >= 10 and all(loan_acc[kk]["flags"].endswith("O") and kk[1] != latin for kk in same)):
            continue
        for kk in same:                       # 스마트: 우리말샘 단독 항목은 약어 SMART 뿐 → 여러 구에서 일관된 smart 를 우선
            del loan_acc[kk]
        k = (hg, latin, "영어", "")
        loan_acc[k] = {"tier": 7 if n >= 10 else 8, "cats": set(), "flags": "P"}   # 여러 구에서 일관되게 나온 것은 한 단계 위
        n_comp += 1
    counts["od_component_loans"] = n_comp
    # 표준국어대사전에는 없고 한국어기초사전에만 있는 한자어(가공성·간편화 …)
    n_kr = 0
    for (hg, hj), t in kr_pair.items():
        if (hg, hj) not in hanja_acc and HANJA_ONLY.match(hj) and len(hj) == len(hg):
            hanja_acc[(hg, hj)] = {"tier": min(t, freq_tier(fr_pair[(hg, hj)])) if (hg, hj) in fr_pair else t,
                                   "cats": ({"장소"} if (hg, hj) in KR_PLACE else set()), "src": "kr", "pos": set(), "freq": fr_pair.get((hg, hj), 0)}
            n_kr += 1
    counts["kr_only_pairs"] = n_kr
    log("표준국어대사전: " + " · ".join(f"{k}={v}" for k, v in sorted(counts.items())))

    n_fr = 0
    for (hg, hj), n in fr_pair.items():
        if (hg, hj) not in hanja_acc and len(hg) >= 1:
            hanja_acc[(hg, hj)] = {"tier": freq_tier(n), "cats": ({"장소"} if (hg, hj) in KR_PLACE else set()),
                                   "src": "freq", "pos": set(), "freq": n}
            n_fr += 1
    counts["freq_only_pairs"] = n_fr

    # ---- 3. libhangul 보충 (NIKL에 전혀 없는 말, 같은 글자 수의 순수 한자 표기만) -------
    lh_chars = {}
    n_lh = 0
    if a.hanja and os.path.exists(a.hanja):
        known = std_known | kr_known | od_known
        with open(a.hanja, encoding="utf-8") as f:
            for line in f:
                if not line or line[0] == "#":
                    continue
                c = line.rstrip("\n").split(":")
                if len(c) < 2 or not HANGUL_RE.match(c[0]) or not HANJA_ONLY.match(c[1]):
                    continue
                hg, hj = c[0], nfkc(c[1])
                if len(hg) == 1 and len(hj) == 1:
                    lh_chars.setdefault(hg, []).append(hj)
                if len(hg) < 2 or len(hj) != len(hg) or hg in known:
                    continue
                if (hg, hj) not in hanja_acc:
                    hanja_acc[(hg, hj)] = {"tier": 9, "cats": set(), "src": "lh", "pos": set(), "freq": 0}
                    n_lh += 1
        log(f"libhangul 보충 {n_lh}쌍 (NIKL에 없는 말)")

    # ---- 4. 쓰기 ----------------------------------------------------------------
    words = defaultdict(list)
    for (hg, hj), e in hanja_acc.items():
        words[hg].append((e["tier"], hj, e["cats"], e["src"], e["pos"], e["freq"]))
    for hg in words:
        words[hg].sort(key=lambda x: (x[0], -x[5], x[1]))
        words[hg] = words[hg][:a.keep]

    src_note = "# source: 국립국어원 표준국어대사전·한국어기초사전" + ("·우리말샘(보충)" if a.opendict else "") + " (CC BY-SA 2.0 KR); 보충: libhangul hanja.txt (BSD-3)\n"
    with open(os.path.join(a.outdir, "ko2hanja.tsv"), "w", encoding="utf-8") as f:
        f.write("# hangul\thanja|tier|fields|src|pos|freq;…   tier 1=최빈용 … 9=보충, src=kr(기초사전)/std(표준국어대사전)/freq(빈도조사)/od(우리말샘)/lh(libhangul)\n")
        f.write(src_note)
        for hg in sorted(words):
            f.write(hg + "\t" + ";".join(f"{h}|{t}|{','.join(sorted(fd))}|{s}|{','.join(sorted(ps))}|{fq}" for t, h, fd, s, ps, fq in words[hg]) + "\n")

    chars = {}
    for hg, lst in words.items():
        if len(hg) == 1:
            chars[hg] = [(t, h) for t, h, _, _, _, _ in lst]
    for hg, lst in lh_chars.items():
        if hg not in chars:
            chars[hg] = [(9, h) for h in dict.fromkeys(lst)][:a.keep]
    with open(os.path.join(a.outdir, "char2hanja.tsv"), "w", encoding="utf-8") as f:
        f.write(src_note)
        for hg in sorted(chars):
            f.write(hg + "\t" + ";".join(f"{h}|{t}" for t, h in chars[hg]) + "\n")

    with open(os.path.join(a.outdir, "native.txt"), "w", encoding="utf-8") as f:
        f.write("# 국립국어원 사전의 고유어 표제어(1음절 포함) — 한자 변환 금지 목록. 2열(선택)=빈도조사의 비한자 풀이 항목 빈도 합\n")
        for w in sorted(native):
            f.write(w + (f"\t{fr_other[w]}" if fr_other.get(w) else "") + "\n")

    loans = defaultdict(list)
    for (hg, latin, lang, hj), e in loan_acc.items():
        loans[hg].append((e["tier"], latin, lang, e["cats"], e["flags"], hj))
    with open(os.path.join(a.outdir, "loan.tsv"), "w", encoding="utf-8") as f:
        f.write("# hangul\torig|lang|tier|fields|flags|hanja;…   flags: D=이차 파생(←), O=우리말샘 보충, P=우리말샘 구에서 도출. hanja=원어 병기 漢字(일본·중국계 외래어)\n")
        f.write(src_note)
        for hg in sorted(loans):
            lst = sorted(loans[hg], key=lambda x: (x[0], x[1]))[:a.keep]
            f.write(hg + "\t" + ";".join(f"{l}|{lang}|{t}|{','.join(sorted(c))}|{fl}|{hj}"
                                         for t, l, lang, c, fl, hj in lst) + "\n")

    mixed = defaultdict(list)
    for (hg, r, spec), e in mixed_acc.items():
        mixed[hg].append((e["tier"], r, e["cats"], spec))
    with open(os.path.join(a.outdir, "mixed.tsv"), "w", encoding="utf-8") as f:
        f.write("# hangul\t표기|tier|fields|구성(한글=표기@언어 + …)\n")
        f.write(src_note)
        for hg in sorted(mixed):
            lst = sorted(mixed[hg], key=lambda x: (x[0], x[1]))[:a.keep]
            f.write(hg + "\t" + ";".join(f"{r}|{t}|{','.join(sorted(c))}|{s}" for t, r, c, s in lst) + "\n")

    def hdr(path):
        try:
            return nx.header_info(path)
        except Exception:                               # noqa: BLE001
            return {}
    meta = {
        "built": datetime.date.today().isoformat(),
        "builder": "build_dict.py v3",
        "stdict": {"input": os.path.basename(os.path.abspath(a.std)), **hdr(a.std)},
        "krdict": ({"input": os.path.basename(os.path.abspath(a.krdict)), **hdr(a.krdict)} if a.krdict else None),
        "frequency": ("현대 국어 사용 빈도 조사(국립국어연구원 2002), 공공누리 제1유형" if a.freq else None),
        "opendict": ({"input": os.path.basename(os.path.abspath(a.opendict)), **hdr(a.opendict)} if a.opendict and not a.opendict.endswith(".tsv") else ({"input": os.path.basename(a.opendict)} if a.opendict else None)),
        "libhangul_fallback": bool(a.hanja),
        "counts": {"hanja_words": len(words), "hanja_pairs": sum(len(v) for v in words.values()),
                   "hanja_pairs_by_src": {s: sum(1 for v in words.values() for x in v if x[3] == s)
                                          for s in ("kr", "std", "freq", "od", "lh")},
                   "chars": len(chars), "native": len(native),
                   "loan_words": len(loans), "mixed_words": len(mixed), **dict(counts)},
        "license": "NIKL dictionaries: CC BY-SA 2.0 KR (examples and media not used)",
    }
    with open(os.path.join(a.outdir, "SOURCES.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    log(f"한자어 {len(words)}어 · 고유어 {len(native)} · 외래어 {len(loans)} · 혼종어 {len(mixed)} → {a.outdir}")


if __name__ == "__main__":
    main()
