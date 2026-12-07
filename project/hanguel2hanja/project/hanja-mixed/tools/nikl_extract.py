#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NIKL 표준국어대사전 / 한국어기초사전 XML → 가벼운 중간 TSV (스트리밍 파싱)

  python3 tools/nikl_extract.py --std <stdict 폴더|zip> --out build/std.tsv
  python3 tools/nikl_extract.py --krdict <krdict 폴더|zip> --out build/kr.tsv
  python3 tools/nikl_extract.py --opendict <opendict 폴더|zip> --out build/od.tsv   # 우리말샘(일반어만)

표준국어대사전  (CC BY-SA 2.0 KR, 국립국어원) 열:
  target_code, word, unit, type, pos(,), orig(;로 구분, '텍스트@언어'), cats(,), kinds(,), nsense
  - 예문(example_info)·미디어는 저장하지 않는다 (오픈소스가 아님).
한국어기초사전 열:
  id, word, pos, origin(漢字), level(초급/중급/고급), unit, semanticCategory
"""
import argparse, glob, io, os, sys, zipfile
import re
import xml.etree.ElementTree as ET

# 한국어기초사전 번역문에 섞인 XML 1.0 금지 제어문자(예: \b) 제거
_BAD = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _clean(fh):
    return io.BytesIO(_BAD.sub(b"", fh.read()))


def _files(path):
    if os.path.isdir(path):
        for p in sorted(glob.glob(os.path.join(path, "*.xml"))):
            yield os.path.basename(p), _clean(open(p, "rb"))
    else:
        zf = zipfile.ZipFile(path)
        for n in sorted(zf.namelist()):
            if n.lower().endswith(".xml"):
                yield n, _clean(zf.open(n))


def _t(e, tag):
    x = e.find(tag)
    return (x.text or "").strip() if x is not None else ""


def header_info(path):
    """첫 XML 파일 머리말에서 사전 버전 정보(빌드 일자·표제어 수)를 읽는다."""
    for _, fh in _files(path):
        head = fh.read(4096).decode("utf-8", "replace")
        out = {}
        for key, pat in (("lastBuildDate", r"<lastBuildDate>([^<]+)<"), ("total", r"<total>(\d+)<"),
                         ("creationDate", r'att="creationDate" val="([^"]+)"')):
            m = re.search(pat, head)
            if m:
                out[key] = m.group(1)
        return out
    return {}


def std_rows(path):
    for name, fh in _files(path):
        for _, el in ET.iterparse(fh, events=("end",)):
            if el.tag != "item":
                continue
            wi = el.find("word_info")
            if wi is None:
                el.clear(); continue
            orig = [f"{_t(o,'original_language')}@{_t(o,'language_type')}"
                    for o in wi.findall("original_language_info")]
            pos, cats, kinds = set(), set(), set()
            nsense = 0
            for p in wi.findall("pos_info"):
                if _t(p, "pos"):
                    pos.add(_t(p, "pos"))
                for s in p.iter("sense_info"):
                    nsense += 1
                    if _t(s, "type"):
                        kinds.add(_t(s, "type"))
                    for c in s.iter("cat"):
                        if c.text and c.text.strip():
                            cats.add(c.text.strip())
            yield [_t(el, "target_code"), _t(wi, "word"), _t(wi, "word_unit"),
                   _t(wi, "word_type"), ",".join(sorted(pos)), ";".join(orig),
                   ",".join(sorted(cats)), ",".join(sorted(kinds)), str(nsense)]
            el.clear()


def opendict_rows(path):
    """우리말샘: 의미(sense) 하나가 item 하나. 일반어만 낸다(북한어·방언·옛말 제외).
    열은 표준국어대사전과 같다. 이용자 참여 사전이므로 build_dict 에서는 보충용(최하위 신뢰)으로만 쓴다."""
    for name, fh in _files(path):
        for _, el in ET.iterparse(fh, events=("end",)):
            if el.tag != "item":
                continue
            wi, si = el.find("wordInfo"), el.find("senseInfo")
            if wi is None or si is None or _t(si, "type") != "일반어":
                el.clear(); continue
            orig = [f"{_t(o,'original_language')}@{_t(o,'language_type')}"
                    for o in wi.findall("original_language_info")]
            cats = {c.text.strip() for c in si.iter("cat") if c.text and c.text.strip()}
            yield [_t(el, "target_code"), _t(wi, "word"), _t(wi, "word_unit").replace("어휘", "단어"),
                   _t(wi, "word_type"), _t(si, "pos"), ";".join(orig), ",".join(sorted(cats)), "일반어", "1"]
            el.clear()


def _feats(e):
    return {f.get("att"): f.get("val") for f in e.findall("feat")}


def kr_rows(path):
    """한국어기초사전 LMF XML: <LexicalEntry><Lemma><feat writtenForm/> … feat origin/vocabularyLevel"""
    for name, fh in _files(path):
        for _, el in ET.iterparse(fh, events=("end",)):
            if el.tag != "LexicalEntry":
                continue
            ft = _feats(el)
            lem = el.find("Lemma")
            word = _feats(lem).get("writtenForm", "") if lem is not None else ""
            yield [el.get("val", ""), word, ft.get("partOfSpeech", ""), ft.get("origin", ""),
                   ft.get("vocabularyLevel", ""), ft.get("lexicalUnit", ""), ft.get("semanticCategory", "")]
            el.clear()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--std"); ap.add_argument("--krdict"); ap.add_argument("--opendict"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    src = a.std or a.krdict or a.opendict
    if not src:
        ap.error("--std, --krdict, --opendict 중 하나 필요")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    n = 0
    with open(a.out, "w", encoding="utf-8") as f:
        for r in (std_rows(src) if a.std else opendict_rows(src) if a.opendict else kr_rows(src)):
            f.write("\t".join(x.replace("\t", " ").replace("\n", " ") for x in r) + "\n")
            n += 1
    print(f"[i] {n} 표제어 → {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
