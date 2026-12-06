#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
사전 빌드 v2
  입력: libhangul hanja.txt · 국립국어원 ko_words.tsv · ko_senses.tsv · Unihan_Readings.txt
  출력: data/ko2hanja.tsv   hangul <TAB> hanja|tier|fields;hanja|tier|fields;…
        data/char2hanja.tsv 1음절 음 → 漢字 후보
        data/native.txt     고유어 목록

  tier   : 1(최빈용) ~ 9(희귀)  ← 국립국어원 rank/level
  fields : 국립국어원 뜻풀이의 분야(지명·언어·경제·불교 …) — 문맥 동음이의어 해소에 사용
"""
import argparse
import os
import re
import sys
from collections import defaultdict

HANJA_RE = re.compile(r"[\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF]")
HANGUL_RE = re.compile(r"^[가-힣]+$")


def tier_of(rank, level):
    """국립국어원 rank/level → 1(최빈용) ~ 9(희귀)"""
    t = 9
    if rank and rank.isdigit() and len(rank) >= 7:
        head = int(rank[:2])
        t = head if 1 <= head <= 9 else 9
        if int(rank[:4]) >= 9000:      # 90xx/91xx = 사전 후순위(희귀)
            t = 9
    lv = int(level) if (level and level.isdigit()) else 0
    if lv in (1, 2):
        t = min(t, lv)
    elif lv == 3:
        t = min(t, 4)
    return t


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--hanja", required=True)
    p.add_argument("--kowords")
    p.add_argument("--senses")
    p.add_argument("--unihan")
    p.add_argument("--outdir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
    p.add_argument("--keep", type=int, default=8)
    a = p.parse_args()
    os.makedirs(a.outdir, exist_ok=True)

    # 1) libhangul 후보 ------------------------------------------------------
    cands = defaultdict(list)
    with open(a.hanja, encoding="utf-8") as f:
        for line in f:
            if not line or line[0] == "#":
                continue
            c = line.rstrip("\n").split(":")
            if len(c) < 2:
                continue
            hg, hj = c[0], c[1]
            if HANGUL_RE.match(hg) and HANJA_RE.search(hj):
                cands[hg].append(hj)

    # 2) 국립국어원: tier / fields / 고유어 ---------------------------------
    fields_of_word = {}                 # word_id -> set(fields)
    if a.senses:
        with open(a.senses, encoding="utf-8") as f:
            f.readline()
            for line in f:
                c = line.rstrip("\n").split("\t")
                if len(c) < 4 or not c[3]:
                    continue
                fields_of_word.setdefault(c[0], set()).add(c[3])

    score = {}                          # (word, hanja) -> (tier, fields)
    native = {}                         # word -> min(level)
    if a.kowords:
        with open(a.kowords, encoding="utf-8") as f:
            head = f.readline().rstrip("\n").split("\t")
            ix = {k: i for i, k in enumerate(head)}
            for line in f:
                c = line.rstrip("\n").split("\t")
                if len(c) < len(head):
                    continue
                word = c[ix["headword"]]
                if not HANGUL_RE.match(word):
                    continue
                lv = int(c[ix["level"]]) if c[ix["level"]].isdigit() else 9
                if c[ix["word_type"]] == "고유어":
                    native[word] = min(native.get(word, 9), lv)
                    continue
                hj = c[ix["hanja"]]
                if not hj:
                    continue
                t = tier_of(c[ix["rank"]], c[ix["level"]])
                fds = fields_of_word.get(c[ix["id"]], set())
                n = len(word)
                for i in range(0, len(hj), n):
                    ch = hj[i:i + n]
                    if len(ch) != n or not HANJA_RE.search(ch):
                        continue
                    key = (word, ch)
                    old = score.get(key)
                    if old is None:
                        score[key] = (t, set(fds))
                    elif t < old[0]:
                        score[key] = (t, old[1] | fds)      # 더 흔한 표제어가 이긴다
                    elif t == old[0]:
                        score[key] = (t, old[1] | fds)
        print(f"[i] 국립국어원 한자어 {len(score)}쌍 · 고유어 {len(native)}개 · 분야 {len(fields_of_word)}",
              file=sys.stderr)

    # 3) Unihan 글자 빈도 (hanja.txt에만 있는 표기 걸러내기) ------------------
    char_freq = {}
    if a.unihan:
        with open(a.unihan, encoding="utf-8") as f:
            for line in f:
                if not line.startswith("U+"):
                    continue
                code, field, val = line.split("\t")[:3]
                if field == "kFrequency":
                    char_freq[chr(int(code[2:], 16))] = int(val.strip())

    # 4) 단어 사전 ----------------------------------------------------------
    words = {}
    for hg, lst in cands.items():
        best_native = native.get(hg, 9)
        scored = []
        for h in dict.fromkeys(lst):
            got = score.get((hg, h))
            if got:
                t, fds = got
            else:
                if len(hg) < 2:
                    continue
                cf = [char_freq.get(ch, 0) for ch in h]
                t, fds = (7 if all(x >= 2 for x in cf) else 8), set()
            # 고유어로만 쓰이는 말(예: 어미)이면 한자 후보를 크게 낮춘다
            if best_native <= 3 and t > 3:
                t += 3
            scored.append((t, h, fds))
        if not scored:
            continue
        scored.sort(key=lambda x: (x[0], -len(x[1])))
        words[hg] = scored[:a.keep]

    with open(os.path.join(a.outdir, "ko2hanja.tsv"), "w", encoding="utf-8") as f:
        f.write("# hangul\thanja|tier|fields;…   tier 1=최빈용 ~ 9=희귀, fields=국립국어원 분야\n")
        for hg in sorted(words):
            items = ";".join(f"{h}|{t}|{','.join(sorted(fd))}" for t, h, fd in words[hg])
            f.write(f"{hg}\t{items}\n")

    # 5) 글자 사전 ----------------------------------------------------------
    chars = defaultdict(list)
    for hg, lst in words.items():
        if len(hg) == 1:
            chars[hg] = [(t, h) for t, h, _ in lst]
    with open(os.path.join(a.outdir, "char2hanja.tsv"), "w", encoding="utf-8") as f:
        for hg in sorted(chars):
            f.write(hg + "\t" + ";".join(f"{h}|{t}" for t, h in chars[hg]) + "\n")

    with open(os.path.join(a.outdir, "native.txt"), "w", encoding="utf-8") as f:
        f.write("# 국립국어원 사전의 고유어 표제어 — 한자 변환 금지 목록\n")
        for w in sorted(native):
            if len(w) >= 2:
                f.write(w + "\n")

    print(f"[i] 단어 {len(words)}개 · 글자 {len(chars)}개 → {a.outdir}", file=sys.stderr)


if __name__ == "__main__":
    main()
