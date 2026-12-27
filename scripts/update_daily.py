#!/usr/bin/env python3
"""
온비아랑 데이터창고 자동 데이터 수집기 (GitHub Actions용)
- 5대 거시 비중 필터 (미국채 10년물, 원/달러 환율, WTI 유가, 비트코인, VIX)
- 주요 지수 (KOSPI, KOSDAQ, S&P500, NASDAQ, SOX, GOLD)
- 글로벌 10대 섹터 ETF 히트맵
- 핵심 10종목 딥다이브 & 단기 스윙 6대 기준 자동 채점 + TOP 3 선정
- 실시간 금융 뉴스 RSS (Google News KR)
- 텔레그램 요약 브리핑 발송 (Secrets 설정 시)
"""

import os
import json
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

import numpy as np
import pandas as pd
import requests
import yfinance as yf

KST = timezone(timedelta(hours=9))
DATA_PATH = os.path.join("data", "daily.json")

COMPANY_PROFILES = [
    {
        "ticker": "005930.KS", "name": "삼성전자", "sector": "반도체 · 종합전자", "market": "KRX", "currency": "KRW",
        "swing_eligible": True, "catalyst_base": 38,
        "thesis": "HBM3E 공급 확대 및 범용 메모리 재고 정상화. 역사적 PBR 하단 구간으로 하방 경직성과 안전마진 확보.",
        "catalyst": "AI 서버 메모리 출하량 반등, HBM 고객사 퀄 모멘텀 및 주주환원(자사주)",
        "redteam": "과거 'PBR 1.1배 = 무조건 반등' 공식은 HBM 기술 격차가 구조화되면 깨질 수 있음. 퀄 지연 시 가치함정 경계."
    },
    {
        "ticker": "000660.KS", "name": "SK하이닉스", "sector": "반도체 · HBM 리더", "market": "KRX", "currency": "KRW",
        "swing_eligible": True, "catalyst_base": 44,
        "thesis": "AI 가속기용 HBM 시장 지배력과 높은 영업이익률 지속. 글로벌 AI CAPEX 증가의 최대 직접 수혜.",
        "catalyst": "차세대 HBM4 조기 양산 로드맵 및 빅테크 분기 설비투자 가이던스 상향",
        "redteam": "이익 사이클 피크아웃 우려가 선반영될 때 멀티플 축소 속도가 매우 빠름. 고객사 CapEx 둔화 신호 시 즉시 비중 축소."
    },
    {
        "ticker": "009150.KS", "name": "삼성전기", "sector": "IT부품 · MLCC/기판", "market": "KRX", "currency": "KRW",
        "swing_eligible": True, "catalyst_base": 37,
        "thesis": "AI 서버용 고부가 MLCC 및 FC-BGA 기판 비중 확대. 전장·서버 믹스 개선으로 실적 체질 전환 중.",
        "catalyst": "AI 서버·전장용 MLCC 가동률 상승 및 환율 우호적 수혜",
        "redteam": "스마트폰·PC 등 IT 세트 수요 회복이 지연되면 실적 반등 탄력이 기대치에 못 미칠 수 있음."
    },
    {
        "ticker": "454910.KS", "name": "두산로보틱스", "sector": "로봇 · 자동화", "market": "KRX", "currency": "KRW",
        "swing_eligible": True, "catalyst_base": 35,
        "thesis": "협동로봇 글로벌 톱티어 라인업 보유 및 북미·유럽 유통망 확장. 피지컬 AI 테마 핵심 모멘텀.",
        "catalyst": "글로벌 제조 자동화 수주 확대 및 AI 기반 로봇 솔루션 상용화",
        "redteam": "전통 밸류에이션(PER/PBR) 기준 고평가 영역으로 금리 상승 시 변동성 급확대. 철저히 손절선 준수 필수."
    },
    {
        "ticker": "NVDA", "name": "NVIDIA", "sector": "AI 반도체 · GPU", "market": "NASDAQ", "currency": "USD",
        "swing_eligible": True, "catalyst_base": 45,
        "thesis": "CUDA 생태계와 차세대 AI 아키텍처로 데이터센터 AI 칩 사실상 독점. 압도적 마진과 현금창출력.",
        "catalyst": "차세대 GPU 출하 가속화, 소버린 AI 수요, 데이터센터 매출 서프라이즈",
        "redteam": "빅테크 자체 ASIC 칩 비중 확대 및 AI 수익화(ROI) 의구심 부각 시 높은 기대치가 조정의 빌미가 됨."
    },
    {
        "ticker": "ASML", "name": "ASML", "sector": "반도체 장비 · EUV 독점", "market": "NASDAQ", "currency": "USD",
        "swing_eligible": True, "catalyst_base": 40,
        "thesis": "첨단 노광장비(EUV·High-NA EUV) 글로벌 유일 독점 기업. 장기 반도체 미세화의 필수 관문.",
        "catalyst": "파운드리 선단 공정 수주 회복 및 High-NA EUV 매출 본격 인식",
        "redteam": "대중 수출 규제 강화 및 파운드리 고객사 설비투자 지연 시 분기 수주액 급감 리스크."
    },
    {
        "ticker": "MU", "name": "Micron", "sector": "메모리 반도체 · HBM", "market": "NASDAQ", "currency": "USD",
        "swing_eligible": True, "catalyst_base": 39,
        "thesis": "미국 유일 메모리 제조사로 HBM 시장 점유율 급상승 중. AI 데이터센터 SSD 및 DRAM 가격 상승 수혜.",
        "catalyst": "HBM 매출 비중 확대 및 데이터센터용 고용량 메모리 마진 개선",
        "redteam": "메모리 업황 특유의 높은 사이클 변동성. PC/모바일 재고 조정 재발 시 주가 급락 가능."
    },
    {
        "ticker": "SCHD", "name": "SCHD (미국 배당성장)", "sector": "가치 · 배당성장 ETF", "market": "NYSE", "currency": "USD",
        "swing_eligible": False, "catalyst_base": 35,
        "thesis": "10년 이상 연속 배당 및 현금흐름·ROE가 검증된 미국 우량 가치주 100종목 분산 투자.",
        "catalyst": "금리 안정화 및 기술주→가치주 순환매 시 방어력과 배당 성장 동시 확보",
        "redteam": "AI 빅테크 강세장에서는 지수 대비 상대 수익률이 크게 소외될 수 있어 핵심 방어 자산으로만 활용."
    },
    {
        "ticker": "JEPI", "name": "JEPI (저변동 월배당)", "sector": "커버드콜 · 인컴 ETF", "market": "NYSE", "currency": "USD",
        "swing_eligible": False, "catalyst_base": 32,
        "thesis": "저변동 대형주 + ELN 커버드콜 전략으로 횡보·완만한 하락장에서 월간 현금흐름 극대화.",
        "catalyst": "시장 변동성(VIX) 상승 시 옵션 프리미엄 증가로 분배금 매력 확대",
        "redteam": "급등장에서는 상방이 막혀(Cap) 원금 상승이 제한되고, 급락장에서는 원금 손실을 그대로 맞음."
    },
    {
        "ticker": "JEPQ", "name": "JEPQ (나스닥 월배당)", "sector": "나스닥 커버드콜 ETF", "market": "NASDAQ", "currency": "USD",
        "swing_eligible": False, "catalyst_base": 34,
        "thesis": "나스닥 100 성장주 기반 커버드콜 전략으로 높은 월 분배율과 일부 기술주 성장성 병행.",
        "catalyst": "나스닥 완만한 우상향 또는 박스권 등락 구간에서 최적의 현금흐름 창출",
        "redteam": "나스닥 급락 시 원금 방어가 취약하며, 배당락 회복 속도가 느릴 수 있어 현금 대체재로 착각 금물."
    }
]

SECTORS = [
    ("반도체 (SOXX)", "SOXX"),
    ("빅테크/IT (XLK)", "XLK"),
    ("커뮤니케이션 (XLC)", "XLC"),
    ("금융 (XLF)", "XLF"),
    ("산업재 (XLI)", "XLI"),
    ("헬스케어 (XLV)", "XLV"),
    ("에너지 (XLE)", "XLE"),
    ("임의소비재 (XLY)", "XLY"),
    ("유틸리티 (XLU)", "XLU"),
    ("소재 (XLB)", "XLB"),
]

INDICES = [
    ("KOSPI", "^KS11", "pt"),
    ("KOSDAQ", "^KQ11", "pt"),
    ("S&P 500", "^GSPC", "pt"),
    ("NASDAQ", "^IXIC", "pt"),
    ("필라델피아 반도체", "^SOX", "pt"),
    ("금 선물 (Gold)", "GC=F", "$"),
]

STATIC_CALENDAR = [
    {"date": "매월 첫째주 금", "time": "22:30 KST", "country": "US", "importance": "상", "event": "미국 비농업 고용지표 (NFP) & 실업률", "note": "국채 10년물 금리 및 연준 금리 경로의 핵심 방향타"},
    {"date": "매월 중순", "time": "22:30 KST", "country": "US", "importance": "상", "event": "미국 소비자물가지수 (CPI)", "note": "인플레이션 재점화 여부 확인. 예상치 상회 시 성장주 변동성 주의"},
    {"date": "연 8회 (수→목)", "time": "04:00 KST", "country": "US", "importance": "상", "event": "미 연준 FOMC 기준금리 결정 & 점도표", "note": "파월 의장 기자회견 톤에 따라 달러·비트코인·증시 동시 반응"},
    {"date": "매월 하순 (목)", "time": "10:00 KST", "country": "KR", "importance": "중", "event": "한국은행 금융통화위원회 (기준금리)", "note": "원/달러 환율 방어 및 국내 유동성 스탠스 점검"},
    {"date": "매월 1일", "time": "09:00 KST", "country": "KR", "importance": "상", "event": "한국 월간 수출입동향 (반도체 수출)", "note": "삼성전자·SK하이닉스 실적 선행지표. 전년 대비 증감률 핵심 체크"},
    {"date": "분기 실적시즌", "time": "장마감 후", "country": "US", "importance": "상", "event": "NVIDIA · ASML · 빅테크 실적 & CapEx 가이던스", "note": "AI 투자 사이클 지속 여부를 판단하는 가장 강력한 미시 촉매"},
]

STATIC_REPORTS = [
    {
        "id": "rep-1",
        "date": "정기 업데이트",
        "house": "온비아랑 전략 리서치",
        "category": "거시/전략",
        "title": "거시 5대 비중 필터 운용 매뉴얼: 잃지 않는 분할 매수의 정석",
        "rating": "필독",
        "key_points": [
            "미시 펀더멘털(업종·재무·성장성·안전마진)이 통과된 종목만 매수 후보로 올린다.",
            "거시 5대 지표(금리·환율·유가·비트코인·VIX)는 매수 거부가 아닌 '투입 비중 및 분할 속도' 조절 필터로 쓴다.",
            "역풍 국면(Red)에서도 최소 현금 30% 하한선을 절대 깨지 않아 강제 청산과 심리적 붕괴를 원천 차단한다."
        ],
        "redteam": "거시 지표가 전부 초록불일 때는 이미 주가가 상당 부분 오른 뒤일 가능성이 높음. 혼조(Yellow) 구간 분할 진입이 실전 기대수익률이 가장 높음."
    },
    {
        "id": "rep-2",
        "date": "정기 업데이트",
        "house": "반도체 섹터 딥다이브",
        "category": "반도체/AI",
        "title": "AI 메모리 슈퍼사이클 점검: 과거 메모리 공식과 달라진 점 vs 똑같은 점",
        "rating": "비중확대",
        "key_points": [
            "HBM은 주문형(B2B) 성격이 강해 과거 범용 DRAM보다 이익 가시성이 높아진 구조적 변화가 존재.",
            "단, 빅테크 AI CapEx 증가율이 둔화되는 순간 시장은 2분기 앞서 피크아웃을 선반영함.",
            "매월 1일 한국 반도체 수출 증가율과 NVIDIA/ASML 분기 가이던스를 핵심 촉매 훼손 기준으로 설정."
        ],
        "redteam": "과거 'PER이 낮아 보여서 매수'하는 실수는 반도체 고점에서 가장 치명적인 가치함정. 매출 성장률과 마진 방향을 반드시 함께 확인."
    },
    {
        "id": "rep-3",
        "date": "정기 업데이트",
        "house": "자산배분 리서치",
        "category": "자산배분",
        "title": "가치 감정사(BITI AJUT) 맞춤형 5대 바스켓 포트폴리오 설계",
        "rating": "핵심전략",
        "key_points": [
            "직접 비교한 저평가 종목 35% + 현금 30% + 대표지수 ETF 15% + 가치/배당 ETF 10% + 단기채권 10%.",
            "개별 종목 진입 전 확인 조건은 2~3개로 압축하고, 진입 상한가격과 촉매 훼손 시 일부 회수 규칙을 사전 명문화.",
            "현금 30% + 단기채권 10%(총 40% 방어 자산)가 폭락장에서 저평가 우량주를 줍는 유일한 무기."
        ],
        "redteam": "현금 30% 비중은 강세장에서 상대적 박탈감(FOMO)을 유발함. 이 때문에 '현금은 놀고 있는 돈이 아니라 변동성 매수 옵션'이라는 원칙을 유지해야 함."
    }
]


def load_previous():
    if os.path.exists(DATA_PATH):
        try:
            with open(DATA_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def get_slot_label(now_kst):
    h = now_kst.hour
    wd = now_kst.weekday()
    if wd >= 5:
        return "주말 주간 복기 · 다음주 준비"
    if h < 8:
        return "07:30 미국장 마감 브리핑"
    if h < 11:
        return "09:00 한국장 개장 점검"
    if h < 15:
        return "12:30 한국장 점심 중간점검"
    if h < 20:
        return "16:00 한국장 마감 정리"
    return "23:30 미국장 개장 점검"


def fetch_history(ticker, period="6mo"):
    try:
        t = yf.Ticker(ticker)
        df = t.history(period=period, auto_adjust=True)
        if df is None or df.empty or len(df) < 2:
            return None, {}
        info = {}
        try:
            fi = t.fast_info
            info = {
                "market_cap": getattr(fi, "market_cap", None),
                "year_high": getattr(fi, "year_high", None),
                "year_low": getattr(fi, "year_low", None),
            }
        except Exception:
            pass
        try:
            raw_info = t.info or {}
            info["per"] = raw_info.get("trailingPE") or raw_info.get("forwardPE")
            info["pbr"] = raw_info.get("priceToBook")
            dy = raw_info.get("dividendYield")
            info["div_yield"] = round(dy * 100, 2) if isinstance(dy, (int, float)) and dy < 0.5 else (round(dy, 2) if isinstance(dy, (int, float)) else None)
            if not info.get("market_cap"):
                info["market_cap"] = raw_info.get("marketCap")
        except Exception:
            pass
        time.sleep(0.25)
        return df, info
    except Exception as e:
        print(f"[WARN] fetch failed for {ticker}: {e}")
        return None, {}


def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(window=period).mean()
    loss = (-delta.clip(upper=0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return round(float(val), 1) if pd.notna(val) else 50.0


def format_mcap(mcap, currency):
    if not mcap or not isinstance(mcap, (int, float)):
        return "-"
    if currency == "KRW":
        jo = mcap / 1e12
        return f"{jo:,.1f}조원" if jo >= 1 else f"{mcap/1e8:,.0f}억원"
    else:
        tril = mcap / 1e12
        if tril >= 1:
            return f"${tril:,.2f}T"
        return f"${mcap/1e9:,.1f}B"


def build_macro(prev):
    prev_map = {x["id"]: x for x in prev.get("macro", {}).get("indicators", [])}
    specs = [
        ("us10y", "미국채 10년물", "^TNX", "밸류에이션 할인율 기준. 4.5% 돌파 시 성장주 압박."),
        ("usdkrw", "원/달러 환율", "KRW=X", "외국인 수급 핵심 변수. 1,430원 상회 시 국내 증시 경계."),
        ("wti", "WTI 국제유가", "CL=F", "인플레이션 선행 변수. 배럴당 $88 돌파 시 금리 인하 제약."),
        ("btc", "비트코인 (유동성)", "BTC-USD", "글로벌 위험선호·유동성 바로미터. 20일선 상회 여부 점검."),
        ("vix", "VIX (변동성·변수)", "^VIX", "시장 공포·돌발 변수 지수. 24 이상 급등 시 방어 태세 전환."),
    ]
    indicators = []
    green_cnt = 0
    red_cnt = 0

    for mid, name, sym, desc in specs:
        df, _ = fetch_history(sym, period="3mo")
        if df is not None and len(df) >= 2:
            closes = df["Close"].dropna()
            val = float(closes.iloc[-1])
            prev_val = float(closes.iloc[-2])
            chg_pct = ((val - prev_val) / prev_val * 100) if prev_val else 0.0
            ma20 = float(closes.rolling(20).mean().iloc[-1]) if len(closes) >= 20 else val

            if mid == "us10y":
                display = f"{val:.2f}%"
                chg_text = f"{val - prev_val:+.2f}%p"
                if val < 4.05:
                    status, slabel = "green", "안정 (<4.05%)"
                elif val < 4.50:
                    status, slabel = "yellow", "경계 (4.05~4.5%)"
                else:
                    status, slabel = "red", "역풍 (≥4.50%)"
            elif mid == "usdkrw":
                display = f"{val:,.1f}원"
                chg_text = f"{chg_pct:+.2f}%"
                if val < 1360:
                    status, slabel = "green", "우호 (<1,360)"
                elif val < 1430:
                    status, slabel = "yellow", "경계 (1,360~1,430)"
                else:
                    status, slabel = "red", "역풍 (≥1,430)"
            elif mid == "wti":
                display = f"${val:.2f}"
                chg_text = f"{chg_pct:+.2f}%"
                if val < 75:
                    status, slabel = "green", "안정 (<$75)"
                elif val < 88:
                    status, slabel = "yellow", "중립 ($75~88)"
                else:
                    status, slabel = "red", "인플레 우려 (≥$88)"
            elif mid == "btc":
                display = f"${val:,.0f}"
                chg_text = f"{chg_pct:+.2f}%"
                if val >= ma20:
                    status, slabel = "green", "유동성 순풍 (>20MA)"
                elif val >= ma20 * 0.94:
                    status, slabel = "yellow", "유동성 숨고르기"
                else:
                    status, slabel = "red", "위험선호 위축"
            else:  # vix
                display = f"{val:.2f}"
                chg_text = f"{chg_pct:+.2f}%"
                if val < 17:
                    status, slabel = "green", "평온 (<17)"
                elif val < 24:
                    status, slabel = "yellow", "변동성 주의 (17~24)"
                else:
                    status, slabel = "red", "공포 급등 (≥24)"

            indicators.append({
                "id": mid, "name": name, "symbol": sym, "value": round(val, 2),
                "display": display, "change_pct": round(chg_pct, 2), "change_text": chg_text,
                "status": status, "signal_label": slabel, "desc": desc
            })
        elif mid in prev_map:
            indicators.append(prev_map[mid])

    for ind in indicators:
        if ind["status"] == "green":
            green_cnt += 1
        elif ind["status"] == "red":
            red_cnt += 1

    if red_cnt >= 2:
        regime = "red"
        regime_title = "역풍 국면 (Red · 현금 방어 우선)"
        entry_ratio, split_count = 15, 4
        analyst_comment = f"거시 5대 지표 중 {red_cnt}개에서 역풍 신호가 감지되었습니다. 펀더멘털이 우수한 종목이라도 정찰병(목표 비중 15%)으로만 4회 분할 접근하고 현금 30% 하한선을 엄수하세요."
        redteam_warning = "시스템 리스크 구간에서는 우량주도 멀티플이 한 단계 더 내려앉습니다. 싸 보인다는 이유로 현금 하한선(30%)을 깨는 물타기는 절대 금물입니다."
    elif green_cnt >= 4 and red_cnt == 0:
        regime = "green"
        regime_title = "순풍 국면 (Green · 적극 분할 진입)"
        entry_ratio, split_count = 50, 2
        analyst_comment = f"거시 5대 지표 중 {green_cnt}개가 우호적입니다. 미시 조건을 통과한 저평가·모멘텀 종목에 1차 50% 비중으로 2회 분할 진입하기 좋은 환경입니다."
        redteam_warning = "모든 거시 지표가 평온할 때 시장의 경계심이 가장 낮아집니다. 진입 상한가격을 넘는 추격 매수만 피하면 승률이 높습니다."
    else:
        regime = "yellow"
        regime_title = "혼조 국면 (Yellow · 신중 3분할)"
        entry_ratio, split_count = 30, 3
        analyst_comment = f"거시 5대 지표가 혼조세(안정 {green_cnt} / 경계 {5 - green_cnt - red_cnt} / 역풍 {red_cnt})입니다. 종목별 차별화 장세이므로 미시 실적이 확실한 종목만 1차 30% 비중, 3회 분할로 접근하세요."
        redteam_warning = "혼조장에서는 하루 등락에 흔들려 잦은 매매를 하기 쉽습니다. 진입 전 정한 2~3개 촉매가 훼손되지 않았다면 노이즈에 반응하지 마세요."

    return {
        "regime": regime,
        "regime_title": regime_title,
        "entry_ratio": entry_ratio,
        "split_count": split_count,
        "cash_floor": 30,
        "green_count": green_cnt,
        "red_count": red_cnt,
        "analyst_comment": analyst_comment,
        "redteam_warning": redteam_warning,
        "indicators": indicators
    }


def build_indices(prev):
    prev_map = {x["symbol"]: x for x in prev.get("indices", [])}
    out = []
    for name, sym, unit in INDICES:
        df, _ = fetch_history(sym, period="1mo")
        if df is not None and len(df) >= 2:
            c = df["Close"].dropna()
            val = float(c.iloc[-1])
            pv = float(c.iloc[-2])
            chg = ((val - pv) / pv * 100) if pv else 0.0
            out.append({"name": name, "symbol": sym, "value": round(val, 2), "change_pct": round(chg, 2), "currency": unit})
        elif sym in prev_map:
            out.append(prev_map[sym])
    return out


def build_sectors(prev):
    prev_map = {x["ticker"]: x for x in prev.get("sectors", [])}
    out = []
    for name, sym in SECTORS:
        df, _ = fetch_history(sym, period="1mo")
        if df is not None and len(df) >= 6:
            c = df["Close"].dropna()
            v0, v1, v5 = float(c.iloc[-1]), float(c.iloc[-2]), float(c.iloc[-6])
            c1 = (v0 - v1) / v1 * 100 if v1 else 0.0
            c5 = (v0 - v5) / v5 * 100 if v5 else 0.0
            trend = "강세" if c5 >= 1.5 else ("약세" if c5 <= -1.5 else "보합")
            out.append({"name": name, "ticker": sym, "change_1d": round(c1, 2), "change_5d": round(c5, 2), "trend": trend})
        elif sym in prev_map:
            out.append(prev_map[sym])
    out.sort(key=lambda x: x["change_5d"], reverse=True)
    return out


def build_companies_and_swing(prev):
    prev_comp_map = {x["ticker"]: x for x in prev.get("companies", [])}
    companies = []
    swing_candidates = []

    for prof in COMPANY_PROFILES:
        tk = prof["ticker"]
        df, info = fetch_history(tk, period="6mo")
        if df is not None and len(df) >= 20:
            c = df["Close"].dropna()
            price = float(c.iloc[-1])
            prev_p = float(c.iloc[-2])
            chg_pct = (price - prev_p) / prev_p * 100 if prev_p else 0.0
            ma20 = float(c.rolling(20).mean().iloc[-1])
            ma60 = float(c.rolling(60).mean().iloc[-1]) if len(c) >= 60 else ma20
            rsi14 = calc_rsi(c, 14)
            high52 = float(info.get("year_high") or c.max())
            low52 = float(info.get("year_low") or c.min())
            recent = c.tail(30)
            prices_30d = [round(float(x), 2) for x in recent.values]
            dates_30d = [d.strftime("%m-%d") for d in recent.index]

            # Round prices neatly
            rnd = 0 if prof["currency"] == "KRW" else 2
            price_r = round(price, rnd)
            ma20_r = round(ma20, rnd)
            ma60_r = round(ma60, rnd)

            # Valuation & checks
            pos_52w = (price - low52) / max(high52 - low52, 1e-6)
            checks = [
                {"label": "안전마진 (52주 고점 대비 여력)", "pass": pos_52w < 0.85},
                {"label": "20일선 추세/눌림 지지", "pass": price >= ma20 * 0.95},
                {"label": "과매수 회피 (RSI < 68)", "pass": rsi14 < 68}
            ]

            comp_obj = {
                "ticker": tk, "name": prof["name"], "sector": prof["sector"],
                "market": prof["market"], "currency": prof["currency"],
                "price": price_r, "change_pct": round(chg_pct, 2),
                "per": round(float(info["per"]), 1) if isinstance(info.get("per"), (int, float)) else None,
                "pbr": round(float(info["pbr"]), 2) if isinstance(info.get("pbr"), (int, float)) else None,
                "div_yield": info.get("div_yield"),
                "market_cap_str": format_mcap(info.get("market_cap"), prof["currency"]),
                "high_52w": round(high52, rnd), "low_52w": round(low52, rnd),
                "ma20": ma20_r, "ma60": ma60_r, "rsi14": rsi14,
                "prices_30d": prices_30d, "dates_30d": dates_30d,
                "thesis": prof["thesis"], "catalyst": prof["catalyst"], "redteam": prof["redteam"],
                "checks": checks
            }
            companies.append(comp_obj)

            # Swing 6-Criteria Scoring (재료 50 : 차트 50)
            if prof["swing_eligible"]:
                dist_ma20 = (price - ma20) / ma20 * 100
                # Chart score (max 50)
                chart_score = 20
                # U-shape / near 20MA sweet spot (-4% to +4%)
                if -4.0 <= dist_ma20 <= 4.0:
                    chart_score += 14
                elif -7.0 <= dist_ma20 <= 7.0:
                    chart_score += 8
                else:
                    chart_score += 3
                # RSI sweet spot (38 ~ 60)
                if 38 <= rsi14 <= 60:
                    chart_score += 10
                elif 30 <= rsi14 < 38 or 60 < rsi14 <= 68:
                    chart_score += 6
                else:
                    chart_score += 2
                # MA60 structural support
                if price >= ma60 * 0.96:
                    chart_score += 6
                else:
                    chart_score += 2
                chart_score = min(50, chart_score)

                # Catalyst score (max 50)
                cat_score = prof["catalyst_base"]
                if 0.15 <= pos_52w <= 0.80:
                    cat_score += 4
                if chg_pct > 0:
                    cat_score += 1
                cat_score = min(50, cat_score)

                total_score = chart_score + cat_score

                # 🟢 1차 / 🔵 2차 / 🔴 손절 / 🎯 목표
                entry1 = round(min(price, ma20 * 1.01), rnd) if price > ma20 else round(price, rnd)
                entry2 = round(entry1 * 0.955, rnd)
                stop = round(entry2 * 0.95, rnd)
                target = round(entry1 * 1.13, rnd)
                risk = max(entry1 - stop, 1e-6)
                reward = max(target - entry1, 0)
                rr_ratio = round(reward / risk, 2)

                chart_note = f"20일선 대비 {dist_ma20:+.1f}% 위치, RSI {rsi14}. " + (
                    "20일선 부근 U자형 눌림목 지지 구간." if -4 <= dist_ma20 <= 4 else (
                    "단기 이격 확대 구간, 1차 타점 눌림 대기 권장." if dist_ma20 > 4 else "바닥 다지기 구간, 20일선 회복 확인 필요.")
                )

                swing_candidates.append({
                    "name": prof["name"], "ticker": tk, "market": prof["market"], "currency": prof["currency"],
                    "price": price_r, "change_pct": round(chg_pct, 2),
                    "score_total": total_score, "score_catalyst": cat_score, "score_chart": chart_score,
                    "ma20": ma20_r, "rsi14": rsi14,
                    "entry1": entry1, "entry2": entry2, "stop": stop, "target": target, "rr_ratio": rr_ratio,
                    "catalyst": prof["catalyst"], "chart_note": chart_note, "redteam": prof["redteam"]
                })
        elif tk in prev_comp_map:
            companies.append(prev_comp_map[tk])

    swing_candidates.sort(key=lambda x: x["score_total"], reverse=True)
    for idx, item in enumerate(swing_candidates, 1):
        item["rank"] = idx

    swing = {
        "criteria": [
            "1. U자형 눌림목 형성",
            "2. 1~2주 단기 모멘텀",
            "3. 20일선·바닥 지지",
            "4. 재료 50 : 차트 50",
            "5. 상위 TOP 3 압축",
            "6. 🟢1차 · 🔵2차 · 🔴손절 타점"
        ],
        "top3": swing_candidates[:3] if swing_candidates else prev.get("swing", {}).get("top3", []),
        "watchlist": swing_candidates if swing_candidates else prev.get("swing", {}).get("watchlist", [])
    }
    return companies, swing


def fetch_rss_news(prev):
    queries = [
        ("거시경제", "미국 국채 금리 환율 연준 유가"),
        ("반도체/AI", "삼성전자 SK하이닉스 엔비디아 HBM AI반도체"),
        ("국내증시", "코스피 외국인 수급 증시 마감"),
        ("미국증시", "나스닥 S&P500 월가 빅테크")
    ]
    news_items = []
    seen_titles = set()
    headers = {"User-Agent": "Mozilla/5.0 (compatible; OnbiarangBot/1.0)"}

    for cat, q in queries:
        try:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=ko&gl=KR&ceid=KR:ko"
            resp = requests.get(url, headers=headers, timeout=12)
            if resp.status_code != 200:
                continue
            root = ET.fromstring(resp.content)
            count = 0
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()
                src_el = item.find("source")
                source = src_el.text.strip() if src_el is not None and src_el.text else "Google News"

                # Clean source suffix from title
                clean_title = title.rsplit(" - ", 1)[0].strip() if " - " in title else title
                if not clean_title or clean_title in seen_titles:
                    continue
                seen_titles.add(clean_title)

                # Simple impact tagger
                pos_kw = ["상승", "급등", "호조", "최대", "수주", "확대", "반등", "돌파", "강세", "서프라이즈"]
                neg_kw = ["하락", "급락", "우려", "둔화", "리스크", "규제", "충격", "약세", "적자", "경고"]
                impact = "중립"
                if any(k in clean_title for k in pos_kw) and not any(k in clean_title for k in neg_kw):
                    impact = "긍정"
                elif any(k in clean_title for k in neg_kw):
                    impact = "경계"

                news_items.append({
                    "id": f"news-{len(news_items)+1}",
                    "category": cat,
                    "title": clean_title,
                    "source": source,
                    "published": pub[:22] if pub else "",
                    "link": link,
                    "impact": impact,
                    "summary": f"[{cat}] {source} 보도. 원문 기사에서 세부 수치와 시장 컨센서스 대비 변화를 직접 확인하세요."
                })
                count += 1
                if count >= 4:
                    break
        except Exception as e:
            print(f"[WARN] RSS fetch error ({cat}): {e}")

    return news_items if news_items else prev.get("news", [])


def send_telegram(payload):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    dash_url = os.environ.get("DASHBOARD_URL", "https://skyfuture333-arch.github.io/onbiarang/").strip()
    if not token or not chat_id:
        print("[INFO] Telegram secrets not configured. Skipping notification.")
        return

    meta = payload["meta"]
    macro = payload["macro"]
    top3 = payload["swing"]["top3"]

    regime_emoji = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(macro["regime"], "🟡")
    lines = [
        f"📊 *온비아랑 데이터창고 자동 브리핑*",
        f"🕒 {meta['updated_at']} ({meta['slot_label']})",
        "",
        f"{regime_emoji} *거시 비중 필터:* {macro['regime_title']}",
        f"• 1차 진입 비중: *{macro['entry_ratio']}%* ({macro['split_count']}회 분할) | 현금 하한선: *{macro['cash_floor']}%*",
    ]
    for ind in macro["indicators"]:
        dot = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(ind["status"], "⚪")
        lines.append(f"  {dot} {ind['name']}: {ind['display']} ({ind['change_text']})")

    lines.append("")
    lines.append("🎯 *Swing Board TOP 3*")
    for s in top3:
        cur = "원" if s["currency"] == "KRW" else "$"
        p_str = f"{s['price']:,.0f}{cur}" if s["currency"] == "KRW" else f"${s['price']:,.2f}"
        e1 = f"{s['entry1']:,.0f}" if s["currency"] == "KRW" else f"${s['entry1']:,.2f}"
        st = f"{s['stop']:,.0f}" if s["currency"] == "KRW" else f"${s['stop']:,.2f}"
        lines.append(f"  {s['rank']}. *{s['name']}* ({s['score_total']}점) | 현재 {p_str} ({s['change_pct']:+.1f}%)")
        lines.append(f"     🟢1차 {e1} · 🔴손절 {st} · 손익비 {s['rr_ratio']}x")

    lines.append("")
    lines.append(f"🔗 대시보드 바로가기: {dash_url}")

    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        r = requests.post(url, json={
            "chat_id": chat_id,
            "text": "\n".join(lines),
            "parse_mode": "Markdown",
            "disable_web_page_preview": True
        }, timeout=15)
        print(f"[INFO] Telegram status: {r.status_code}")
    except Exception as e:
        print(f"[WARN] Telegram send failed: {e}")


def main():
    now_kst = datetime.now(KST)
    prev = load_previous()

    print(f"[INFO] Starting Onbiarang daily update at {now_kst.strftime('%Y-%m-%d %H:%M KST')}")
    macro = build_macro(prev)
    indices = build_indices(prev)
    sectors = build_sectors(prev)
    companies, swing = build_companies_and_swing(prev)
    news = fetch_rss_news(prev)

    payload = {
        "meta": {
            "updated_at": now_kst.strftime("%Y-%m-%d %H:%M KST"),
            "slot_label": get_slot_label(now_kst),
            "version": "v0.3 Live",
            "data_source": "GitHub Actions · Yahoo Finance & Google News RSS"
        },
        "macro": macro,
        "indices": indices,
        "sectors": sectors,
        "swing": swing,
        "companies": companies,
        "news": news,
        "calendar": STATIC_CALENDAR,
        "reports": STATIC_REPORTS
    }

    os.makedirs("data", exist_ok=True)
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"[INFO] Saved {DATA_PATH} successfully ({len(companies)} companies, {len(news)} news).")
    send_telegram(payload)


if __name__ == "__main__":
    main()
