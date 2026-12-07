#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""한글 → 漢諺混寫 변환 웹앱 (FastAPI) · 韩文 → 汉谚混写 转换器"""
import os
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ko2hanja import HANJA_RE, Converter

HERE = os.path.dirname(os.path.abspath(__file__))
app = FastAPI(title="漢諺混寫 變換器 · 국한문혼용 변환기")
conv = Converter()                       # 사전 + 형태소 분석기를 1회 로드


class Req(BaseModel):
    text: str
    guess: bool = True
    foreign: bool = True        # 외래어·혼종어 원문 병기 (pink(핑크), pink色(핑크색))
    proper_loans: bool = False  # 지명·인명 외래어·혼종어도 로마자로 (Asia(아시아), 東Asia(동아시아))
    rate: float = 1.0


@app.post("/api/convert")
def api_convert(req: Req):
    """문장을 '구간(segment)' 목록으로 반환한다. 후보 선택은 브라우저에서 처리."""
    # 공유 Converter 의 상태를 바꾸지 않고 요청별 옵션을 전달한다(스레드 안전)
    segs, stats = conv.segments(req.text, guess=req.guess, foreign=req.foreign,
                              proper_loans=req.proper_loans)
    if req.rate < 1.0:                     # 한자화 비율 제한
        words = [g for g in segs if g["t"] == "word"]
        keep = max(1, int(round(len(words) * req.rate)))
        drop = {id(w) for w in sorted(words, key=lambda w: -w["tier"])[:len(words) - keep]}
        segs = [({"t": "plain", "text": g.get("hg", "")} if id(g) in drop else g) for g in segs]
    return {"segments": segs, "stats": stats}


@app.get("/api/version")
def version():
    return {"engine": "kiwipiepy(Kiwi) + 국립국어원 표준국어대사전·한국어기초사전·현대 국어 사용 빈도 조사",
            "words": len(conv.d.words), "loan": len(conv.d.loans), "mixed": len(conv.d.mixed),
            "kiwi": conv.analyzer is not None, "data": conv.d.sources,
            "sources": ["국립국어원 표준국어대사전·한국어기초사전 (CC BY-SA 2.0 KR)",
                        "국립국어원 우리말샘 일반어 — 보충용 (CC BY-SA 2.0 KR)",
                        "국립국어원 현대 국어 사용 빈도 조사 (공공누리 1유형)",
                        "libhangul hanja.txt (BSD-3, © Choe Hwanjin) — NIKL에 없는 말의 보충용",
                        "kiwipiepy / Kiwi"]}


@app.get("/", response_class=HTMLResponse)
def index():
    with open(os.path.join(HERE, "static", "index.html"), encoding="utf-8") as f:
        return f.read()


app.mount("/static", StaticFiles(directory=os.path.join(HERE, "static")), name="static")

if __name__ == "__main__":
    import os
    import uvicorn
    uvicorn.run(app, host=os.environ.get("HOST", "0.0.0.0"),
                port=int(os.environ.get("PORT", "8000")))
