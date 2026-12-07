#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_dict.py 의 순수 함수 단위 테스트 (대용량 원본 데이터 불필요): python3 tests/test_build.py"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build_dict as b  # noqa: E402


class TestBuild(unittest.TestCase):
    def test_norm_head(self):
        self.assertEqual(b.norm_head("가03"), ("가", False))
        self.assertEqual(b.norm_head("핑크-색"), ("핑크색", False))
        self.assertEqual(b.norm_head("-가"), ("가", True))

    def test_nfkc_compat_hanja(self):
        self.assertEqual(b.nfkc("\uF98C史"), "\u6B77史")        # 호환 한자 → 통합 한자

    def test_split_orig_variants(self):
        g = b.split_orig("呵道@한자;/@/(병기);呵導@한자")
        self.assertEqual(g, [[("呵道", "한자")], [("呵導", "한자")]])

    def test_align_mixed(self):
        self.assertEqual(b.align_mixed("핑크-색", [("pink", "영어"), ("色", "한자")]), ["핑크", "색"])
        self.assertEqual(b.align_mixed("ㄱ자촉-홈", [("ㄱ", "고유어"), ("字鏃", "한자"), ("홈", "고유어")]),
                         ["ㄱ", "자촉", "홈"])
        self.assertEqual(b.align_mixed("가공스레", [("可恐", "한자"), ("스레", "고유어")]), ["가공", "스레"])
        self.assertIsNone(b.align_mixed("가나다", [("a", "영어"), ("b", "영어")]))

    def test_parse_loan_orig(self):
        self.assertEqual(b.parse_loan_orig("pink", "영어"), ("pink", [], ""))
        self.assertEqual(b.parse_loan_orig("Kagawa[香川縣]", "안 밝힘"), ("Kagawa", ["香川縣"], ""))
        self.assertEqual(b.parse_loan_orig("←zhajiangmian[炸醬麵]", "중국어"), ("", ["炸醬麵"], "D"))
        self.assertIsNone(b.parse_loan_orig("←ton[豚]kasu", "일본어"))          # 일부만 漢字
        self.assertIsNone(b.parse_loan_orig("←Cana", "안 밝힘"))                 # 파생 로마자
        self.assertIsNone(b.parse_loan_orig("Gagarin, Yury Alekseevich", "안 밝힘"))
        self.assertIsNone(b.parse_loan_orig("tsunami", "일본어"))                # 일본어는 漢字 필수

    def test_derive_components(self):
        from collections import Counter
        comp = {"아시안": Counter({"Asian": 10}),            # 일관됨 → 채택
                "트립": Counter({"trip": 3, "Tripp": 3}),      # 일관되지 않음 → 버림
                "하나": Counter({"one": 1}),                   # 한 번뿐 → 버림
                "컴퓨터": Counter({"computer": 9})}            # 이미 표제어 → 버림
        got = {hg: (latin, n) for hg, latin, n in b.derive_components(comp, {"컴퓨터"})}
        self.assertEqual(got, {"아시안": ("Asian", 10)})

    def test_opendict_rows_tsv(self):
        import tempfile
        row = "1\t아시안^게임\t구\t외래어\t\tAsian@안 밝힘;games@영어\t체육\t일반어\t1\n"
        with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8") as f:
            f.write(row + "깨진 줄\n")
        rows = list(b.od_rows(f.name))
        os.unlink(f.name)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1], "아시안^게임")

    def test_tiers(self):
        self.assertEqual([b.freq_tier(n) for n in (500, 50, 10, 1)], [1, 2, 3, 4])
        self.assertLess(b.std_tier(True, 2), b.std_tier(True, 1))
        self.assertLess(b.std_tier(True, 1), b.std_tier(False, 5))   # 일반어 > 전문 분야어


if __name__ == "__main__":
    unittest.main(verbosity=2)
