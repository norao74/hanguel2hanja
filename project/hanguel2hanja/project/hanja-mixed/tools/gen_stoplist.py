#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""사전 표제어 중 '단독으로 쓰이면 명사가 아닌 것으로 분석되는 말'(하고·해서·나자·마자 …)을 뽑아 data/function_forms.txt 로 저장.
형태 분석기가 없는 휴리스틱 모드에서 조사·어미·활용형이 한자어로 오인되는 것을 막는 데 쓴다(런타임에는 kiwipiepy 불필요).

  python3 tools/gen_stoplist.py            # data/ 의 ko2hanja.tsv·loan.tsv·mixed.tsv 기준, 약 1~2분
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")
NOUNISH = ("NNG", "NNP", "NR", "XR", "XSN", "NNB", "SL", "SN")


def heads(maxlen):
    """{표제어: 가장 좋은 tier}. 빈도 조사에서 흔한 말(tier≤3: 결국·계속·대학교 …)은 Kiwi 가 쪼개 분석해도 정상 단어로 둔다."""
    best = {}
    for name in ("ko2hanja.tsv", "loan.tsv", "mixed.tsv"):
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            for ln in f:
                if ln[0] == "#":
                    continue
                hg, _, rest = ln.rstrip("\n").partition("\t")
                if not 2 <= len(hg) <= maxlen:
                    continue
                tiers = []
                for item in rest.split(";"):
                    q = item.split("|")
                    # ko2hanja: 漢字|tier|…  loan: 원문|언어|tier|…  mixed: 표기|tier|…
                    t = q[2] if name == "loan.tsv" and len(q) > 2 else q[1] if len(q) > 1 else "9"
                    if t.isdigit():
                        tiers.append(int(t))
                best[hg] = min([best.get(hg, 9)] + tiers)
    return best


def main():
    from kiwipiepy import Kiwi
    kiwi = Kiwi()
    best = heads(3)          # 활용형·조사 결합은 대부분 2~3음절
    words = sorted(best)
    bad = []
    for i in range(0, len(words), 20000):
        chunk = words[i:i + 20000]
        for w, toks in zip(chunk, kiwi.tokenize(chunk)):
            # 명사(복합어 포함)로만 분석되면 정상. 조사·어미·동사·형용사가 하나라도 섞이면(하고=하+고, 원은=원+은) 활용형·조사 결합으로 보고 제외
            if best[w] > 3 and (toks[0].tag not in NOUNISH or any(t.tag[0] in "VEJ" for t in toks)):
                bad.append(w)
        print(f"[i] {min(i + 20000, len(words))}/{len(words)}", file=sys.stderr)
    with open(os.path.join(DATA, "function_forms.txt"), "w", encoding="utf-8") as f:
        f.write("# 단독 어절로는 명사가 아닌 것으로 분석되는 표제어(Kiwi). 휴리스틱 모드에서 변환 제외. tools/gen_stoplist.py 로 생성\n")
        f.write("\n".join(bad) + "\n")
    print(f"[i] {len(bad)} / {len(words)} → data/function_forms.txt", file=sys.stderr)


if __name__ == "__main__":
    main()
