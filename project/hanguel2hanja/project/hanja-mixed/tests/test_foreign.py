#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""외래어·혼종어 전사 + 이번 개선에서 고친 결함의 회귀 테스트: python3 tests/test_foreign.py"""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ko2hanja import Converter  # noqa: E402

LOAN = [
    ("핑크색 컴퓨터로 게임을 한다.", "pink色(핑크색) computer(컴퓨터)로 game(게임)을 한다."),
    ("피자를 먹었다", "pizza(피자)를 먹었다"),                 # 예전: 被子 (libhangul 오탐)
    ("호텔 로비에서 만나자", "hotel(호텔) lobby(로비)에서 만나자"),
    ("디지털화 시대의 프로그램", "digital化(디지털화) 時代의 program(프로그램)"),
    ("서울특별시 강남구", "서울特別市 江南區"),                   # 고유어+漢字 혼종어는 기존 漢字 혼용과 같은 취급
    ("가가와현에서 만났다", "香川縣(가가와현)에서 만났다"),        # 일본계 외래어는 원어 漢字
    ("가라테와 짜장면", "唐手(가라테)와 炸醬麵(짜장면)"),
    ("KTX역에서 내렸다", "KTX驛에서 내렸다"),
    ("아시안 게임에서 우승했다", "Asian(아시안) game(게임)에서 優勝했다"),   # 우리말샘 구 표제어에서 도출한 구성요소
    ("스마트 폰과 사이버 공격", "smart(스마트) 폰과 cyber(사이버) 攻擊"),
    ("블루 스카이", "blue(블루) SKY(스카이)"),                         # Kiwi가 한 토큰으로 묶은 띄어쓴 고유명사도 낱말별로
]
GUARD = [
    "나라를 사랑한다",          # 나라=Nara 같은 고유어 동형 외래어 금지
    "마치 꿈 같다",
    "코로나19 대책",            # 숫자가 바로 붙으면 다른 말
    "삼성전자 박지성",          # 고유명사는 사전에 없으면 한글 유지
    "그는 말이 없고 눈이 맑다.",  # 1음절 고유어 (예전: 末)
    "손을 잡았다",              # (예전: 損)
]
HOMONYM = [
    ("사과를 먹었다", "沙果"), ("수도 서울", "首都 서울"), ("역에서 내렸다", "驛에서"),
    ("국립국어원은 공공 기관이다", "機關"), ("전파되었다", "傳播되었다"), ("그는 이순신 장군", "李舜臣"),
    ("천 원짜리", "千 圓짜리"), ("한 장", "張"), ("인공지능", "人工知能"),
]


class TestForeign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = Converter()

    def test_loan_and_mixed(self):
        for src, want in LOAN:
            with self.subTest(src=src):
                self.assertEqual(self.c.convert(src), want)

    def test_guards(self):
        for src in GUARD:
            with self.subTest(src=src):
                out = self.c.convert(src)
                self.assertNotRegex(out, r"[A-Za-z]{3,}\(", out)
                if src in ("나라를 사랑한다",):
                    self.assertTrue(out.startswith("나라를"), out)
                if src == "마치 꿈 같다" or src == "손을 잡았다" or src == "그는 말이 없고 눈이 맑다.":
                    self.assertEqual(out, src)
                if src == "코로나19 대책":
                    self.assertTrue(out.startswith("코로나19"), out)
                if src == "삼성전자 박지성":
                    self.assertEqual(out, src)

    def test_homonyms_and_numbers(self):
        for src, want in HOMONYM:
            with self.subTest(src=src):
                self.assertIn(want, self.c.convert(src))

    def conv(self, **kw):
        """사전·형태소 분석기를 공유하는 사본(Converter를 여러 개 새로 만들면 메모리가 크다)"""
        c = copy.copy(self.c)
        for k, v in kw.items():
            setattr(c, k, v)
        return c

    def test_styles(self):
        self.assertEqual(self.conv(paren="full").convert("핑크"), "pink（핑크）")
        self.assertEqual(self.conv(paren="half").convert("핑크"), "pink(핑크)")
        self.assertEqual(self.conv(loan="replace").convert("핑크색"), "pink色")
        self.assertEqual(self.conv(loan="ruby").convert("핑크"), "pink〔핑크〕")
        self.assertEqual(self.conv(foreign=False).convert("핑크색 컴퓨터"), "핑크색 컴퓨터")   # 끄면 한글 그대로

    def test_segments_api(self):
        segs, stats = self.c.segments("핑크색 컴퓨터와 경제")
        kinds = [g["kind"] for g in segs if g["t"] == "word"]
        self.assertEqual(kinds, ["mixed", "loan", "hanja"])
        self.assertEqual((stats["loan"], stats["mixed"]), (1, 1))
        self.assertIn("pink@영어", segs[0]["info"])

    def test_per_call_override_does_not_mutate(self):
        """서버가 요청마다 옵션을 바꿔도 공유 Converter 상태가 변하지 않는다(스레드 안전)"""
        segs, _ = self.c.segments("컴퓨터", foreign=False)
        self.assertEqual([g for g in segs if g["t"] == "word"], [])
        self.assertTrue(self.c.foreign)
        self.assertEqual(self.c.convert("컴퓨터"), "computer(컴퓨터)")

    def test_heuristic_only_word_heads(self):
        """형태 분석기 없는 모드: 어절 첫머리의 실사만 바꾸고, 조사·활용형(하고·해서·마자·원은)은 건드리지 않는다"""
        h = self.conv(analyzer=None)
        for src, want in [
            ("만나자 그리고 마시자", "만나자 그리고 마시자"),        # 예전: 만儺者, 馬市자
            ("가자마자 나는 아니다", "가자마자 나는 아니다"),        # 예전: 嫁資마자
            ("어서 오세요", "어서 오세요"),                          # 예전: 汚世요
            ("공부하고 역에서 기차를 탔다", "工夫하고 역에서 汽車를 탔다"),   # 하고 → 下考 금지
            ("시작해서 끝났다", "始作해서 끝났다"),                   # 해서 → 海西 금지
            ("연구했다 발전하여", "硏究했다 發展하여"),
            ("대한민국의 경제는 빠르게 발전하였다", "大韓民國의 經濟는 빠르게 發展하였다"),
        ]:
            with self.subTest(src=src):
                self.assertEqual(h.convert(src), want)

    def test_heuristic_mode(self):
        h = self.conv(analyzer=None)
        self.assertIn("pizza(피자)", h.convert("피자를 먹었다"))
        self.assertNotIn("manna", h.convert("내일 만나자"))      # 부분 일치 오탐 방지

    def test_data_integrity(self):
        d = self.c.d
        self.assertNotIn("피자", d.words)             # 외래어는 한자 사전에 들어가면 안 된다
        self.assertIn("핑크", d.loans)
        self.assertIn("핑크색", d.mixed)
        self.assertEqual(d.sources["stdict"]["total"], "436578")
        self.assertIn("freq", {m[0] for m in d.meta.values()})


if __name__ == "__main__":
    unittest.main(verbosity=2)
