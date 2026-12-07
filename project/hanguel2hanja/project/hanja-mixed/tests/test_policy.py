#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""변환 정책 회귀 테스트(고유명사·지명·처격·수 단위·표기 옵션): python3 tests/test_policy.py"""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ko2hanja import Converter  # noqa: E402

# (입력, 출력) — Kiwi 설치 환경 기준
EXACT = [
    # 지명·처격
    ("교토에 갔다", "京都(교토)에 갔다"),
    ("도쿄에서 오사카까지", "東京(도쿄)에서 大阪(오사카)까지"),
    ("불교는 인도에서 시작되었다", "佛敎는 印度에서 始作되었다"),
    ("은행에서 돈을 찾았다", "銀行에서 돈을 찾았다"),
    ("병원에서 만났다", "病院에서 만났다"),
    ("서울특별시 강남구", "서울特別市 江南區"),
    # 고유명사는 사전에 없으면 한글 유지
    ("삼성전자는 성장했다", "삼성전자는 成長했다"),
    ("박지성과 김연아", "박지성과 김연아"),
    ("세종대왕", "世宗大王"),
    # 로마자 지명은 기본값에서 한글 유지
    ("아시아와 유럽", "아시아와 유럽"),
    ("이란은 중동 국가다", "이란은 中東 國家다"),
    ("그는 가나에서 왔다", "그는 가나에서 왔다"),
    # 수 단위
    ("9시에 만나자", "9時에 만나자"),
    ("3월 5일", "3月 5日"),
    ("천 원짜리 지폐", "千 圓짜리 紙幣"),
    # 외래어
    # 구어체: 의존 명사(수·거·것)와 속어는 한글 유지
    ("그럴수도 있지 어쩔수 없어 할수있다", "그럴수도 있지 어쩔수 없어 할수있다"),   # 예전: 그럴水도
    ("좋은거지 할거야 먹을거 있어", "좋은거지 할거야 먹을거 있어"),                  # 예전: 좋은距지
    ("진짜 대박이다", "진짜 대박이다"),                                              # 大舶 아님
    ("이 일을 할 수 있는 사람은 3명이다", "이 일을 할 수 있는 사람은 3名이다"),      # '이'(this)는 수사 2가 아님 → 日 금지
    ("두 시에 만났다", "두 時에 만났다"),
    ("코로나19 대책", "코로나19 對策"),
    ("피자와 커피", "pizza(피자)와 coffee(커피)"),
    ("핑크색 옷", "pink色(핑크색) 옷"),
]
SAME = [   # 그대로여야 하는 문장
    "나라를 사랑한다", "마치 꿈 같다", "하늘이 맑다", "우리는 시원하다", "손을 잡았다",
    "아이가 웃었다", "바람이 분다", "그는 말이 없다",
]
CONTAIN = [  # (입력, 포함해야 할 부분)
    ("역사를 공부한다", "歷史"), ("대한민국의 경제", "大韓民國"), ("회의를 한다", "會議"),
    ("정책을 논의했다", "政策"), ("사회와 문화", "社會"), ("교육과 학교", "敎育"),
    ("국제 관계", "國際"), ("정치와 경제", "政治"), ("과학 기술", "科學"),
    ("전파가 약하다", "電波"), ("전파되었다", "傳播"), ("사과를 먹었다", "沙果"),
]


class TestPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = Converter()
        if cls.c.analyzer is None:
            raise unittest.SkipTest("kiwipiepy 필요")

    def conv(self, **kw):
        c = copy.copy(self.c)
        for k, v in kw.items():
            setattr(c, k, v)
        return c

    def test_exact(self):
        for src, want in EXACT:
            with self.subTest(src=src):
                self.assertEqual(self.c.convert(src), want)

    def test_same(self):
        for src in SAME:
            with self.subTest(src=src):
                self.assertEqual(self.c.convert(src), src)

    def test_contain(self):
        for src, part in CONTAIN:
            with self.subTest(src=src):
                self.assertIn(part, self.c.convert(src))

    def test_proper_loans_optin(self):
        c = self.conv(proper_loans=True)
        self.assertEqual(c.convert("아시아와 유럽"), "Asia(아시아)와 Europe(유럽)")
        self.assertEqual(self.c.convert("아시아와 유럽"), "아시아와 유럽")

    def test_proper_loans_per_call_override(self):
        before = self.c.proper_loans
        segs, _ = self.c.segments("동아시아의 경제", proper_loans=True)
        hj = [g["hj"] for g in segs if g["t"] == "word"]
        self.assertEqual(hj[0], "東Asia")
        self.assertEqual(self.c.convert("동아시아의 경제"), "동아시아의 經濟")   # 공유 상태는 그대로
        self.assertEqual(self.c.proper_loans, before)

    def test_proper_loans_api(self):
        try:
            from fastapi.testclient import TestClient
            import ko2hanja
            real, ko2hanja.Converter = ko2hanja.Converter, (lambda *a, **k: self.c)   # 사전을 한 번 더 올리지 않는다(메모리)
            try:
                import server
            finally:
                ko2hanja.Converter = real
        except Exception as e:                         # noqa: BLE001
            self.skipTest(f"서버 의존성 없음: {e}")
        cl = TestClient(server.app)
        on = cl.post("/api/convert", json={"text": "동아시아의 경제", "proper_loans": True}).json()
        off = cl.post("/api/convert", json={"text": "동아시아의 경제"}).json()
        self.assertEqual(on["segments"][0]["hj"], "東Asia")
        self.assertEqual(off["segments"][0]["hj"], "동아시아") if off["segments"][0]["t"] == "word" \
            else self.assertEqual(off["segments"][0]["text"][:4], "동아시아")

    def test_place_names(self):
        """data/places.tsv — 서울(고유어 지명)은 한글 유지, 대전·여수 등 낱말과 겹치는 지명은 고유명사일 때"""
        cases = [
            ("서울에서 서울을 서울의", "서울에서 서울을 서울의"),               # 暑鬱 오탐
            ("대전에서 광주로 갔다", "大田에서 光州로 갔다"),                      # 大戰
            ("수원 여수 포항 창원", "水原 麗水 浦項 昌原"),                         # 女囚·浦港
            ("홍대 이태원 명동 한라산", "弘大 梨泰院 明洞 漢拏山"),
            ("서울역 부산역 강남역", "서울驛 釜山驛 江南驛"),
            ("예산군에 갔다", "禮山郡에 갔다"),
            ("예산이 부족하다", "豫算이 不足하다"),                                # 보통 낱말은 그대로
            ("공주님이 왔다", "公主님이 왔다"),
            ("이천 원이다", "二千 원이다"),
        ]
        for src, want in cases:
            with self.subTest(src):
                self.assertEqual(self.c.convert(src), want)

    def test_place_names_heuristic(self):
        h = copy.copy(self.c)
        h.analyzer = None
        self.assertEqual(h.convert("서울에서 서울을 서울의"), "서울에서 서울을 서울의")
        self.assertEqual(h.convert("부산 대구 대전 경주 제주도"), "釜山 大邱 大田 慶州 濟州島")
        self.assertEqual(h.convert("수원 홍대 명동 마포"), "水原 弘大 明洞 麻浦")

    def test_idempotent_on_non_hangul(self):
        for s in ["Hello, world!", "経済 and 経済", "12345", ""]:
            self.assertEqual(self.c.convert(s), s)

    def test_rate_reduces_conversion(self):
        text = open(os.path.join(os.path.dirname(__file__), "..", "samples", "sample.txt"), encoding="utf-8").read()
        cnt = lambda t: sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")      # noqa: E731
        self.assertLess(cnt(self.conv(rate=0.3).convert(text)), cnt(self.c.convert(text)))

    def test_whitespace_and_newlines_preserved(self):
        src = "경제가  발전했다.\n\n  역사를\t공부한다"
        out = self.c.convert(src)
        self.assertEqual(out.count("\n"), 2)
        self.assertIn("  ", out)
        self.assertIn("\t", out)

    def test_paren_style(self):
        self.assertEqual(self.conv(style="paren").convert("경제가 발전했다"), "經濟(경제)가 發展(발전)했다")
        self.assertEqual(self.conv(style="ruby").convert("경제"), "經濟〔경제〕")


if __name__ == "__main__":
    unittest.main(verbosity=2)
