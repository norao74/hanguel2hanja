#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""변환 품질 회귀 테스트: python3 tests/test_convert.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ko2hanja import Converter      # noqa: E402

CASES = [
    # (입력, 기대 결과)  — 흔한 문장에서 틀리면 안 되는 것들
    ("대한민국의 경제는 빠르게 발전하였다.", "大韓民國의 經濟는 빠르게 發展하였다."),
    ("그는 역사를 공부하고 역에서 기차를 탔다.", "그는 歷史를 工夫하고 驛에서 汽車를 탔다."),
    ("내일 오전 9시에 회의가 시작됩니다.", "來日 午前 9時에 會議가 始作됩니다."),
    ("한국어는 교착어로서 조사와 어미가 발달한 언어이다.",
     "韓國語는 膠着語로서 調査와 語尾가 發達한 言語이다."),
    # 고유어·조사는 그대로
    ("아버지는 서울에서 사업을 하신다.", "아버지는 서울에서 事業을 하신다."),
    ("하늘이 맑고 바람이 시원하다.", "하늘이 맑고 바람이 시원하다."),
]

EXTRA = [
    ("경제", "經濟"), ("역사", "歷史"), ("시간", "時間"), ("학교", "學校"),
    ("과학", "科學"), ("실험", "實驗"), ("점유율", "占有率"),
    ("국립국어원", "國立國語院"),      # 고유어 '원' + 漢字語 결합
    ("인공지능", "人工知能"),
]


class TestConvert(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = Converter()

    def test_sentences(self):
        for src, want in CASES:
            with self.subTest(src=src):
                self.assertEqual(self.c.convert(src), want)

    def test_words(self):
        for src, want in EXTRA:
            with self.subTest(src=src):
                self.assertIn(want, self.c.convert(src))

    def test_styles(self):
        out = self.c.convert("경제가 발전했다")
        self.assertIn("經濟", out)
        self.c.style = "paren"
        self.assertIn("經濟(경제)", self.c.convert("경제"))
        self.c.style = "replace"

    def test_homonym_context(self):
        """처격 조사 앞에서는 지명 후보(印度)를 고른다"""
        self.assertIn("印度에서", self.c.convert("불교는 인도에서 시작되었다."))
        self.assertIn("人道", self.c.convert("인도는 사람이 지켜야 할 도리이다."))

    def test_unknown_passthrough(self):
        src = "abc 123 !!!"
        self.assertEqual(self.c.convert(src), src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
