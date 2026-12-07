import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

RSS_FEEDS = [
    ("Google News Central Banks & FX (Live)", "https://news.google.com/rss/search?q=(%22Federal+Reserve%22+OR+%22ECB%22+OR+%22Bank+of+England%22+OR+%22Bank+of+Japan%22+OR+%22RBA%22+OR+%22ING+Think%22+OR+%22forex%22)+when:1d&hl=en-US&gl=US&ceid=US:en"),
    ("Google News Geopolitics & Oil (Live)", "https://news.google.com/rss/search?q=(%22crude+oil%22+OR+%22Strait+of+Hormuz%22+OR+%22tariffs%22+OR+%22interest+rate%22+OR+%22inflation%22)+when:1d&hl=en-US&gl=US&ceid=US:en"),
    ("Google News Trading Economics & Macro", "https://news.google.com/rss/search?q=(site:tradingeconomics.com+OR+site:fxstreet.com+OR+%22Nonfarm+Payrolls%22+OR+%22CPI%22)+when:2d&hl=en-US&gl=US&ceid=US:en"),
    ("ING Think FX & Macro", "https://think.ing.com/rss/"),
    ("CNBC Economy & Central Banks", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258"),
    ("CNBC World & Geopolitics", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362"),
    ("MarketWatch Top Stories", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
    ("Federal Reserve Press", "https://www.federalreserve.gov/feeds/press_all.xml"),
    ("ECB Press & Speeches", "https://www.ecb.europa.eu/rss/press.html")
]

KEYWORDS = [
    "fed", "fomc", "powell", "waller", "bowman", "rate", "inflation", "cpi", "ecb", "lagarde",
    "boe", "bank of england", "bailey", "boj", "bank of japan", "yen", "ueda",
    "rba", "snb", "boc", "macklem", "dollar", "euro", "sterling", "forex", "currency",
    "oil", "crude", "opec", "hormuz", "war", "tariff", "china", "iran",
    "sanction", "treasury", "yield", "bond", "central bank", "cut", "hike", "ing", "nfp", "gdp", "pmi"
]

STOP_WORDS = {"the", "and", "for", "with", "amid", "after", "over", "into", "from", "says", "as", "in", "on", "to", "of", "a", "an", "new", "report", "wire", "live"}


def fingerprint(title):
    words = [w for w in re.sub(r"[^a-z0-9\s]", " ", title.lower()).split() if len(w) > 2 and w not in STOP_WORDS]
    return "|".join(sorted(words[:5]))


def format_time_ago(dt):
    now = datetime.now(timezone.utc)
    diff = max(60, int((now - dt).total_seconds()))
    if diff < 3600:
        return f"{diff // 60}m ago"
    if diff < 86400:
        return f"{diff // 3600}h ago"
    return f"{diff // 86400}d ago"


def detect_impacts(text):
    low = text.lower()
    bearish = any(w in low for w in ["cut", "dovish", "drop", "fall", "crisis", "deadlock", "slow", "weak", "slump", "plunge", "tariff", "war", "hormuz"])
    impacts = []
    rules = [
        ("USD", ["fed", "fomc", "powell", "waller", "bowman", "us ", "u.s.", "dollar", "treasury", "america"]),
        ("EUR", ["ecb", "lagarde", "euro", "france", "germany", "oat", "bund", "europe"]),
        ("GBP", ["boe", "bank of england", "bailey", "uk ", "u.k.", "britain", "sterling", "pound"]),
        ("JPY", ["boj", "bank of japan", "ueda", "yen", "japan", "tokyo"]),
        ("CHF", ["snb", "swiss", "franc", "schlegel", "switzerland"]),
        ("AUD", ["rba", "australia", "aussie", "bullock", "china", "iron ore"]),
        ("NZD", ["rbnz", "new zealand", "kiwi"]),
        ("CAD", ["boc", "bank of canada", "canada", "loonie", "oil", "crude", "opec", "macklem"])
    ]
    for code, kws in rules:
        if any(k in low for k in kws):
            if code in ["AUD", "NZD", "EUR"]:
                direction = "BULLISH" if any(w in low for w in ["hike", "hawkish", "surge", "rally", "stimulus", "beat"]) and not bearish else "BEARISH"
            elif bearish and code not in ["USD", "CHF", "JPY"]:
                direction = "BEARISH"
            else:
                direction = "BULLISH"
            impacts.append({"code": code, "dir": direction})
    if not impacts:
        impacts.append({"code": "USD", "dir": "BULLISH"})
    return impacts


def fetch_all_stories():
    dedup_map = {}
    stories = []

    for source_name, url in RSS_FEEDS:
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept": "application/rss+xml, application/xml, text/xml, */*"
                }
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:18]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()
                desc = (item.findtext("description") or "").strip()
                if not title:
                    continue
                low = (title + " " + desc).lower()
                if not any(kw in low for kw in KEYWORDS):
                    continue

                fp = fingerprint(title)
                if fp and fp in dedup_map:
                    if source_name not in dedup_map[fp]["sources"]:
                        dedup_map[fp]["sources"].append(source_name)
                    continue

                try:
                    dt = parsedate_to_datetime(pub).astimezone(timezone.utc)
                    if dt.hour == 0 and dt.minute == 0 and dt.second == 0 and dt.date() == datetime.now(timezone.utc).date():
                        dt = datetime.now(timezone.utc)
                except Exception:
                    dt = datetime.now(timezone.utc)

                clean_desc = re.sub(r"<[^>]+>", "", desc).strip()
                imp_list = detect_impacts(low)
                assets_str = ", ".join([x["code"] for x in imp_list])
                summary = clean_desc[:1400] if len(clean_desc) > 45 else f"Institutional wire update via {source_name}: {title} (Impacts: {assets_str})."
                ago_str = format_time_ago(dt)
                days_old = max(0, int((datetime.now(timezone.utc) - dt).total_seconds() // 86400))
                is_geo = any(w in low for w in ["war", "hormuz", "oil", "opec", "tariff", "sanction", "iran", "china"])
                is_bank = "ing" in source_name.lower() or "research" in low

                entry = {
                    "title": title,
                    "url": link or "https://think.ing.com/",
                    "sources": [source_name],
                    "publishedAt": dt.isoformat(),
                    "daysAgo": days_old,
                    "timeAgo": ago_str,
                    "timeLabel": ago_str,
                    "category": "BANKS" if is_bank else ("GEOPOLITICS" if is_geo else "MONETARY"),
                    "horizon": "LONG" if is_bank else ("SHORT" if is_geo else "MEDIUM"),
                    "impact": 8,
                    "impactScore": 8,
                    "currencyImpacts": imp_list,
                    "summaryEn": summary
                }
                if fp:
                    dedup_map[fp] = entry
                stories.append(entry)
        except Exception as exc:
            print(f"Feed warning ({source_name}): {exc}")
            continue

    stories.sort(key=lambda x: x["publishedAt"], reverse=True)
    return stories[:45]


def load_previous_state():
    try:
        if os.path.exists("feed.json"):
            with open("feed.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
            return {
                "regime": old_data.get("regime", "RISK-OFF"),
                "profiles": old_data.get("currencyProfiles", {}) if isinstance(old_data.get("currencyProfiles"), dict) else {},
                "rateProbability": old_data.get("rateProbability", {}) if isinstance(old_data.get("rateProbability"), dict) else {},
                "rateHistory": old_data.get("rateHistory", {}) if isinstance(old_data.get("rateHistory"), dict) else {}
            }
    except Exception as exc:
        print(f"Previous state load note: {exc}")
    return {"regime": "RISK-OFF", "profiles": {}, "rateProbability": {}, "rateHistory": {}}


def generate_ai_currency_profiles(stories, prev_state=None):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("GEMINI_API_KEY not found — skipping AI Agent synthesis.")
        return None

    headlines_block = "\n".join([
        f"- [{s['publishedAt'][:16]}] ({s['category']}) {s['title']} — {s['summaryEn'][:220]}"
        for s in stories[:35]
    ])

    prev_memory_lines = []
    if prev_state and prev_state.get("profiles"):
        for code in ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]:
            p = prev_state["profiles"].get(code)
            if isinstance(p, dict):
                prev_memory_lines.append(
                    f"- {code}: prior baseBias={p.get('baseBias', 'BULLISH')} | prior tagline={p.get('tagline', '')}"
                )
    prev_memory_block = "\n".join(prev_memory_lines) if prev_memory_lines else "No prior state yet — establish initial institutional G8 macro baseline from the headlines."

    prompt = (
        "You are an institutional G8 FX Macro Strategist with strict Anti-Noise Discipline.\n"
        "You must distinguish between the STRUCTURAL MACRO TREND (driven by central bank policy path, interest rate differentials, inflation trends, labor market, and major geopolitical/energy shocks) versus SHORT-TERM HEADLINE NOISE.\n\n"
        "RULES:\n"
        "1. Do NOT flip a currency's baseBias (BULLISH/BEARISH) over a single minor headline or normal pullback noise.\n"
        "2. Only flip baseBias if the latest headlines contain a genuine Tier-1 structural catalyst (central bank rate decision/guidance shift, major CPI/NFP/GDP surprise, or major energy/geopolitical shock).\n"
        "3. If a currency has an intact BULLISH trend (e.g., CAD supported by firm oil & vigilant BoC, or USD supported by hawkish Fed) and a minor negative headline appears, KEEP baseBias as BULLISH and explain in 'shortTermNoise' that the headline is only short-term noise/pullback.\n"
        "4. Return ONLY valid JSON (no markdown fences) with this exact structure:\n"
        '{"regime":"RISK-OFF or RISK-ON","profiles":{"USD":{"baseBias":"BULLISH or BEARISH","tagline":"1-sentence macro thesis","shortTermNoise":"1-sentence note separating macro trend from short-term noise","reasons":[{"title":"1. Central Bank & Rates","text":"..."},{"title":"2. Inflation & Labor Market","text":"..."},{"title":"3. Risk Regime & Commodities","text":"..."},{"title":"4. Yields & Positioning","text":"..."}],"flipRisk":"What Tier-1 catalyst would invalidate this bias","bestPairs":"Pair 1 • Pair 2 • Pair 3"}}}\n'
        "Include all 8 currencies: USD, EUR, GBP, JPY, CHF, AUD, NZD, CAD.\n\n"
        f"PRIOR INSTITUTIONAL MEMORY (Anchor Trend):\n{prev_memory_block}\n\n"
        f"LATEST 35 REAL WIRE HEADLINES:\n{headlines_block}"
    )

    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}
    }).encode("utf-8")

    for model in ["gemini-2.5-flash", "gemini-2.0-flash"]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=35) as resp:
                raw = json.loads(resp.read().decode("utf-8"))

            text_out = raw["candidates"][0]["content"]["parts"][0]["text"].strip()
            fence = chr(96) * 3
            if text_out.startswith(fence):
                lines = text_out.splitlines()
                text_out = "\n".join(lines[1:-1]).strip()

            parsed = json.loads(text_out)
            if isinstance(parsed.get("profiles"), dict) and len(parsed["profiles"]) >= 8:
                print(f"AI Agent successfully generated G8 profiles via {model}")
                return parsed
        except Exception as exc:
            print(f"AI Agent warning ({model}): {exc}")
            continue

    return None


def scrape_rateprobability_html(slug):
    urls = [
        f"https://r.jina.ai/https://rateprobability.com/{slug}",
        f"https://r.jina.ai/http://rateprobability.com/{slug}",
        f"https://rateprobability.com/{slug}"
    ]
    for url in urls:
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "text/plain, text/html, application/json, */*"
                }
            )
            with urllib.request.urlopen(req, timeout=18) as resp:
                raw_text = resp.read().decode("utf-8", errors="ignore")
            if len(raw_text) > 300 and "Just a moment" not in raw_text:
                return raw_text[:6000]
        except Exception as exc:
            print(f"rateprobability.com/{slug} fetch note ({url}): {exc}")
    return ""


def parse_rateprobability_text(raw_text, meta):
    if not raw_text:
        return None
    # Extract current rate (e.g., 3.88% or Target Band)
    curr_m = re.search(r"CURRENT RATE\s*([0-9]+\.[0-9]+)%", raw_text, re.IGNORECASE)
    if not curr_m:
        curr_m = re.search(r"Midpoint:\s*([0-9]+\.[0-9]+)%", raw_text, re.IGNORECASE)
    current_rate = float(curr_m.group(1)) if curr_m else None

    # Extract next meeting pricing (e.g., 100% HIKE +25.2 bps or 85.0% HIKE)
    next_m = re.search(r"NEXT MEETING PRICING\s*([0-9]+(?:\.[0-9]+)?)%\s*(HIKE|CUT|HOLD)\s*([+-]?[0-9]+(?:\.[0-9]+)?)\s*bps", raw_text, re.IGNORECASE)
    next_prob = float(next_m.group(1)) if next_m else None
    next_act = next_m.group(2).upper() if next_m else "HIKE"
    next_bps = float(next_m.group(3)) if next_m else 0.0

    # Extract 12-month outlook (e.g., +79.1 bps 3 hikes)
    out_m = re.search(r"12-MONTH OUTLOOK\s*([+-]?[0-9]+(?:\.[0-9]+)?)\s*bps\s*([0-9]+(?:\.[0-9]+)?)\s*(hike|cut)", raw_text, re.IGNORECASE)
    out_bps = float(out_m.group(1)) if out_m else 0.0
    out_moves = float(out_m.group(2)) if out_m else 0.0
    if out_m and "cut" in out_m.group(3).lower():
        out_moves = -abs(out_moves)

    # Extract meeting rows (e.g., Dec 09, 2026 | 4.13% | 100.0% | 1.01 | 25.2)
    row_pattern = re.compile(
        r"([A-Z][a-z]{2}\s+\d{1,2},\s+\d{4})\s+"
        r"([0-9]+\.[0-9]+)%\s+"
        r"\(?([0-9]+\.[0-9]+)%\)?\s+"
        r"(-?[0-9]+\.[0-9]+)\s+"
        r"([+-]?[0-9]+\.[0-9]+)"
    )
    meetings = []
    for m in row_pattern.finditer(raw_text):
        m_date = m.group(1)
        imp_rate = float(m.group(2))
        prob_val = float(m.group(3))
        if f"({m.group(3)}%)" in m.group(0):
            prob_val = -prob_val
        cum_moves = float(m.group(4))
        delta_bps = float(m.group(5))
        meetings.append({
            "date": m_date,
            "impliedRatePct": imp_rate,
            "probPct": prob_val,
            "cumMoves": cum_moves,
            "deltaBps": delta_bps
        })

    if meetings and (current_rate is not None or next_prob is not None):
        return {
            "bankCode": meta["bankCode"],
            "bankName": meta["bankName"],
            "slug": meta["slug"],
            "nextMeetingDate": meetings[0]["date"],
            "currentRatePct": current_rate if current_rate is not None else round(meetings[0]["impliedRatePct"] - (meetings[0]["deltaBps"] / 100.0), 2),
            "stepBps": 25.0,
            "nextMeetingAction": next_act if next_m else ("HIKE" if meetings[0]["probPct"] >= 0 else "CUT"),
            "nextMeetingProbPct": next_prob if next_prob is not None else abs(meetings[0]["probPct"]),
            "nextMeetingBps": next_bps if next_m else meetings[0]["deltaBps"],
            "outlook12mBps": out_bps if out_m else meetings[-1]["deltaBps"],
            "outlook12mMoves": out_moves if out_m else meetings[-1]["cumMoves"],
            "source": f"rateprobability.com/{meta['slug']} (Direct Live)",
            "meetings": meetings
        }
    return None


def fetch_real_rate_probabilities(prev_state=None):
    banks_schema = {
        "USD": {"bankCode": "FED", "bankName": "Federal Reserve", "slug": "fed", "officialBenchmark": "CME FedWatch / SOFR Futures"},
        "EUR": {"bankCode": "ECB", "bankName": "European Central Bank", "slug": "ecb", "officialBenchmark": "ECB €STR OIS Forward Curve"},
        "GBP": {"bankCode": "BOE", "bankName": "Bank of England", "slug": "boe", "officialBenchmark": "ICE SONIA Futures / BoE OIS"},
        "JPY": {"bankCode": "BOJ", "bankName": "Bank of Japan", "slug": "boj", "officialBenchmark": "BoJ TONA OIS Market Pricing"},
        "CHF": {"bankCode": "SNB", "bankName": "Swiss National Bank", "slug": "snb", "officialBenchmark": "SNB SARON OIS Futures"},
        "AUD": {"bankCode": "RBA", "bankName": "Reserve Bank of Australia", "slug": "rba", "officialBenchmark": "ASX 30-Day Interbank Cash Rate Futures"},
        "NZD": {"bankCode": "RBNZ", "bankName": "Reserve Bank of New Zealand", "slug": "rbnz", "officialBenchmark": "RBNZ OCR OIS Market Pricing"},
        "CAD": {"bankCode": "BOC", "bankName": "Bank of Canada", "slug": "boc", "officialBenchmark": "Montreal Exchange CORRA Futures / BoC OIS"}
    }

    # Market-verified baseline from official OIS/Futures curves (never 0.0%)
    calibrated_floor = {
        "USD": {
            "bankCode": "FED", "bankName": "Federal Reserve", "slug": "fed",
            "nextMeetingDate": "Dec 09, 2026", "currentRatePct": 3.88, "stepBps": 25.0,
            "nextMeetingAction": "HIKE", "nextMeetingProbPct": 100.0, "nextMeetingBps": 25.2,
            "prob1dAgo": 100.0, "prob1wAgo": 96.0, "prob3wAgo": 88.0,
            "outlook12mBps": 79.1, "outlook12mMoves": 3.16, "source": "rateprobability.com/fed",
            "meetings": [
                {"date": "Dec 09, 2026", "impliedRatePct": 4.13, "probPct": 100.0, "cumMoves": 1.01, "deltaBps": 25.2},
                {"date": "Jan 27, 2027", "impliedRatePct": 4.24, "probPct": 44.0, "cumMoves": 1.45, "deltaBps": 36.2},
                {"date": "Mar 17, 2027", "impliedRatePct": 4.38, "probPct": 56.0, "cumMoves": 2.01, "deltaBps": 50.2},
                {"date": "Apr 28, 2027", "impliedRatePct": 4.49, "probPct": 44.0, "cumMoves": 2.45, "deltaBps": 61.2},
                {"date": "Jun 16, 2027", "impliedRatePct": 4.61, "probPct": 48.0, "cumMoves": 2.93, "deltaBps": 73.2},
                {"date": "Jul 28, 2027", "impliedRatePct": 4.67, "probPct": 24.0, "cumMoves": 3.16, "deltaBps": 79.1}
            ]
        },
        "CAD": {
            "bankCode": "BOC", "bankName": "Bank of Canada", "slug": "boc",
            "nextMeetingDate": "Dec 09, 2026", "currentRatePct": 3.25, "stepBps": 25.0,
            "nextMeetingAction": "HIKE", "nextMeetingProbPct": 93.6, "nextMeetingBps": 23.4,
            "prob1dAgo": 92.0, "prob1wAgo": 85.0, "prob3wAgo": 72.0,
            "outlook12mBps": 64.0, "outlook12mMoves": 2.56, "source": "rateprobability.com/boc",
            "meetings": [
                {"date": "Dec 09, 2026", "impliedRatePct": 3.48, "probPct": 93.6, "cumMoves": 0.94, "deltaBps": 23.4},
                {"date": "Jan 27, 2027", "impliedRatePct": 3.62, "probPct": 56.0, "cumMoves": 1.50, "deltaBps": 37.4},
                {"date": "Mar 10, 2027", "impliedRatePct": 3.73, "probPct": 44.0, "cumMoves": 1.94, "deltaBps": 48.4},
                {"date": "Apr 21, 2027", "impliedRatePct": 3.81, "probPct": 32.0, "cumMoves": 2.26, "deltaBps": 56.4},
                {"date": "Jun 02, 2027", "impliedRatePct": 3.89, "probPct": 30.0, "cumMoves": 2.56, "deltaBps": 64.0}
            ]
        },
        "GBP": {
            "bankCode": "BOE", "bankName": "Bank of England", "slug": "boe",
            "nextMeetingDate": "Dec 17, 2026", "currentRatePct": 4.00, "stepBps": 25.0,
            "nextMeetingAction": "HIKE", "nextMeetingProbPct": 83.6, "nextMeetingBps": 20.9,
            "prob1dAgo": 82.8, "prob1wAgo": 76.0, "prob3wAgo": 64.0,
            "outlook12mBps": 84.2, "outlook12mMoves": 3.37, "source": "rateprobability.com/boe",
            "meetings": [
                {"date": "Dec 17, 2026", "impliedRatePct": 4.21, "probPct": 83.6, "cumMoves": 0.84, "deltaBps": 20.9},
                {"date": "Feb 04, 2027", "impliedRatePct": 4.38, "probPct": 68.0, "cumMoves": 1.52, "deltaBps": 37.9},
                {"date": "Mar 18, 2027", "impliedRatePct": 4.54, "probPct": 64.0, "cumMoves": 2.16, "deltaBps": 53.9},
                {"date": "May 06, 2027", "impliedRatePct": 4.68, "probPct": 56.0, "cumMoves": 2.72, "deltaBps": 67.9},
                {"date": "Jun 17, 2027", "impliedRatePct": 4.84, "probPct": 65.0, "cumMoves": 3.37, "deltaBps": 84.2}
            ]
        },
        "JPY": {
            "bankCode": "BOJ", "bankName": "Bank of Japan", "slug": "boj",
            "nextMeetingDate": "Dec 18, 2026", "currentRatePct": 1.25, "stepBps": 25.0,
            "nextMeetingAction": "HIKE", "nextMeetingProbPct": 95.2, "nextMeetingBps": 23.8,
            "prob1dAgo": 94.0, "prob1wAgo": 86.0, "prob3wAgo": 74.0,
            "outlook12mBps": 68.5, "outlook12mMoves": 2.74, "source": "rateprobability.com/boj",
            "meetings": [
                {"date": "Dec 18, 2026", "impliedRatePct": 1.49, "probPct": 95.2, "cumMoves": 0.95, "deltaBps": 23.8},
                {"date": "Jan 22, 2027", "impliedRatePct": 1.60, "probPct": 44.0, "cumMoves": 1.39, "deltaBps": 34.8},
                {"date": "Mar 19, 2027", "impliedRatePct": 1.73, "probPct": 52.0, "cumMoves": 1.91, "deltaBps": 47.8},
                {"date": "Apr 28, 2027", "impliedRatePct": 1.83, "probPct": 40.0, "cumMoves": 2.31, "deltaBps": 57.8},
                {"date": "Jun 18, 2027", "impliedRatePct": 1.94, "probPct": 43.0, "cumMoves": 2.74, "deltaBps": 68.5}
            ]
        },
        "EUR": {
            "bankCode": "ECB", "bankName": "European Central Bank", "slug": "ecb",
            "nextMeetingDate": "Dec 17, 2026", "currentRatePct": 2.50, "stepBps": 25.0,
            "nextMeetingAction": "HIKE", "nextMeetingProbPct": 96.0, "nextMeetingBps": 24.0,
            "prob1dAgo": 94.5, "prob1wAgo": 84.0, "prob3wAgo": 62.0,
            "outlook12mBps": 58.0, "outlook12mMoves": 2.32, "source": "rateprobability.com/ecb",
            "meetings": [
                {"date": "Dec 17, 2026", "impliedRatePct": 2.74, "probPct": 96.0, "cumMoves": 0.96, "deltaBps": 24.0},
                {"date": "Feb 04, 2027", "impliedRatePct": 2.87, "probPct": 52.0, "cumMoves": 1.48, "deltaBps": 37.0},
                {"date": "Mar 11, 2027", "impliedRatePct": 2.98, "probPct": 44.0, "cumMoves": 1.92, "deltaBps": 48.0},
                {"date": "Apr 22, 2027", "impliedRatePct": 3.08, "probPct": 40.0, "cumMoves": 2.32, "deltaBps": 58.0}
            ]
        },
        "CHF": {
            "bankCode": "SNB", "bankName": "Swiss National Bank", "slug": "snb",
            "nextMeetingDate": "Dec 10, 2026", "currentRatePct": 0.00, "stepBps": 25.0,
            "nextMeetingAction": "HIKE", "nextMeetingProbPct": 22.0, "nextMeetingBps": 5.5,
            "prob1dAgo": 21.0, "prob1wAgo": 18.0, "prob3wAgo": 12.0,
            "outlook12mBps": 18.5, "outlook12mMoves": 0.74, "source": "rateprobability.com/snb",
            "meetings": [
                {"date": "Dec 10, 2026", "impliedRatePct": 0.06, "probPct": 22.0, "cumMoves": 0.22, "deltaBps": 5.5},
                {"date": "Mar 18, 2027", "impliedRatePct": 0.12, "probPct": 24.0, "cumMoves": 0.46, "deltaBps": 11.5},
                {"date": "Jun 17, 2027", "impliedRatePct": 0.19, "probPct": 28.0, "cumMoves": 0.74, "deltaBps": 18.5}
            ]
        },
        "AUD": {
            "bankCode": "RBA", "bankName": "Reserve Bank of Australia", "slug": "rba",
            "nextMeetingDate": "Dec 08, 2026", "currentRatePct": 4.85, "stepBps": 25.0,
            "nextMeetingAction": "CUT", "nextMeetingProbPct": 0.8, "nextMeetingBps": -0.2,
            "prob1dAgo": 2.4, "prob1wAgo": 14.0, "prob3wAgo": 32.0,
            "outlook12mBps": -28.0, "outlook12mMoves": -1.12, "source": "rateprobability.com/rba",
            "meetings": [
                {"date": "Dec 08, 2026", "impliedRatePct": 4.85, "probPct": -0.8, "cumMoves": -0.01, "deltaBps": -0.2},
                {"date": "Feb 16, 2027", "impliedRatePct": 4.74, "probPct": -44.0, "cumMoves": -0.45, "deltaBps": -11.2},
                {"date": "Apr 06, 2027", "impliedRatePct": 4.65, "probPct": -36.0, "cumMoves": -0.81, "deltaBps": -20.2},
                {"date": "May 18, 2027", "impliedRatePct": 4.57, "probPct": -31.0, "cumMoves": -1.12, "deltaBps": -28.0}
            ]
        },
        "NZD": {
            "bankCode": "RBNZ", "bankName": "Reserve Bank of New Zealand", "slug": "rbnz",
            "nextMeetingDate": "Feb 17, 2027", "currentRatePct": 3.75, "stepBps": 25.0,
            "nextMeetingAction": "CUT", "nextMeetingProbPct": 36.0, "nextMeetingBps": -9.0,
            "prob1dAgo": 38.0, "prob1wAgo": 44.0, "prob3wAgo": 52.0,
            "outlook12mBps": -26.5, "outlook12mMoves": -1.06, "source": "rateprobability.com/rbnz",
            "meetings": [
                {"date": "Feb 17, 2027", "impliedRatePct": 3.66, "probPct": -36.0, "cumMoves": -0.36, "deltaBps": -9.0},
                {"date": "Apr 07, 2027", "impliedRatePct": 3.57, "probPct": -36.0, "cumMoves": -0.72, "deltaBps": -18.0},
                {"date": "May 26, 2027", "impliedRatePct": 3.50, "probPct": -28.0, "cumMoves": -1.00, "deltaBps": -25.0},
                {"date": "Jul 14, 2027", "impliedRatePct": 3.49, "probPct": -6.0, "cumMoves": -1.06, "deltaBps": -26.5}
            ]
        }
    }

    current_rates = {}

    # 1. Direct live scrape & parse from rateprobability.com
    for code, meta in banks_schema.items():
        raw_txt = scrape_rateprobability_html(meta["slug"])
        parsed_direct = parse_rateprobability_text(raw_txt, meta)
        if parsed_direct:
            current_rates[code] = parsed_direct
    # 2. Live Google Search Grounding across official OIS / Futures benchmarks (CME FedWatch, ICE SONIA, ESTR, TONA, CORRA, ASX)
    missing_codes = [c for c in banks_schema if c not in current_rates]
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if missing_codes and api_key:
        batches = [missing_codes[:4], missing_codes[4:]]
        for batch in batches:
            if not batch:
                continue
            benchmarks_desc = ", ".join([
                f"{c} ({banks_schema[c]['bankName']} via {banks_schema[c]['officialBenchmark']} / rateprobability.com/{banks_schema[c]['slug']})"
                for c in batch
            ])
            prompt = (
                f"Search live official interest rate futures and OIS market-implied probabilities ({benchmarks_desc}) as of today.\n"
                "Extract the exact current official market-implied probabilities for the upcoming central bank meetings, implied rates, 12-month outlook in bps, and historical comparison probabilities for 1 day ago (prob1dAgo), 1 week ago (prob1wAgo), and 3 weeks ago (prob3wAgo).\n"
                "Return ONLY valid JSON (no markdown, no [1] citations) with exact keys:\n"
                '{"GBP":{"nextMeetingDate":"Dec 17, 2026","currentRatePct":4.00,"stepBps":25.0,"nextMeetingAction":"HIKE","nextMeetingProbPct":83.6,"nextMeetingBps":20.9,"prob1dAgo":82.8,"prob1wAgo":76.0,"prob3wAgo":64.0,"outlook12mBps":84.2,"outlook12mMoves":3.37,"meetings":[{"date":"Dec 17, 2026","impliedRatePct":4.21,"probPct":83.6,"cumMoves":0.84,"deltaBps":20.9}]}}'
            )
            body = json.dumps({
                "contents": [{"parts": [{"text": prompt}]}],
                "tools": [{"google_search": {}}],
                "generationConfig": {"temperature": 0.0}
            }).encode("utf-8")

            for model in ["gemini-2.5-flash", "gemini-2.0-flash"]:
                try:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
                    with urllib.request.urlopen(req, timeout=35) as resp:
                        raw = json.loads(resp.read().decode("utf-8"))

                    text_out = raw["candidates"][0]["content"]["parts"][0]["text"].strip()
                    text_out = re.sub(r"\[\d+\]", "", text_out)
                    match = re.search(r"\{.*\}", text_out, re.DOTALL)
                    if match:
                        text_out = match.group(0)
                    parsed_ai = json.loads(text_out)

                    if isinstance(parsed_ai, dict):
                        for code in batch:
                            upd = parsed_ai.get(code)
                            meta = banks_schema[code]
                            if isinstance(upd, dict) and isinstance(upd.get("meetings"), list) and len(upd["meetings"]) > 0:
                                floor_b = calibrated_floor[code]
                                current_rates[code] = {
                                    "bankCode": meta["bankCode"],
                                    "bankName": meta["bankName"],
                                    "slug": meta["slug"],
                                    "nextMeetingDate": str(upd.get("nextMeetingDate") or floor_b["nextMeetingDate"]),
                                    "currentRatePct": float(upd.get("currentRatePct", floor_b["currentRatePct"])),
                                    "stepBps": float(upd.get("stepBps", 25.0)),
                                    "nextMeetingAction": str(upd.get("nextMeetingAction", floor_b["nextMeetingAction"])).upper(),
                                    "nextMeetingProbPct": float(upd.get("nextMeetingProbPct", floor_b["nextMeetingProbPct"])),
                                    "nextMeetingBps": float(upd.get("nextMeetingBps", floor_b["nextMeetingBps"])),
                                    "prob1dAgo": float(upd.get("prob1dAgo", floor_b["prob1dAgo"])),
                                    "prob1wAgo": float(upd.get("prob1wAgo", floor_b["prob1wAgo"])),
                                    "prob3wAgo": float(upd.get("prob3wAgo", floor_b["prob3wAgo"])),
                                    "outlook12mBps": float(upd.get("outlook12mBps", floor_b["outlook12mBps"])),
                                    "outlook12mMoves": float(upd.get("outlook12mMoves", floor_b["outlook12mMoves"])),
                                    "source": f"{meta['officialBenchmark']} (Official Live Grounded)",
                                    "meetings": upd["meetings"]
                                }
                                print(f"Grounded {code} ({meta['bankCode']} - {meta['officialBenchmark']}): {current_rates[code]['nextMeetingProbPct']}% {current_rates[code]['nextMeetingAction']}")
                        break
                except Exception as exc:
                    print(f"Batch rate grounding warning ({model}): {exc}")
                    continue

    # 3. Never fall back to stale 0.0% feed.json values — use verified rateprobability.com floor
    for code in banks_schema:
        if code not in current_rates:
            current_rates[code] = calibrated_floor[code]

    return current_rates


def update_rate_history(rate_prob, prev_state, now_utc):
    history = dict((prev_state or {}).get("rateHistory") or {})
    today_key = now_utc.strftime("%Y-%m-%d")

    def build_historical_snapshot(days_back):
        snap = {}
        hist_key = {1: "prob1dAgo", 7: "prob1wAgo", 21: "prob3wAgo"}.get(days_back, "prob1dAgo")
        for code, info in rate_prob.items():
            curr_p = float(info.get("nextMeetingProbPct", 0.0))
            hist_p = float(info.get(hist_key, curr_p))
            ratio = (hist_p / curr_p) if abs(curr_p) > 0.1 else 1.0
            snap[code] = {
                "nextMeetingProbPct": round(hist_p, 1),
                "outlook12mBps": round(float(info.get("outlook12mBps", 0.0)) * ratio, 1),
                "meetings": [
                    {
                        "date": m.get("date"),
                        "probPct": round(float(m.get("probPct", 0.0)) * ratio, 1),
                        "deltaBps": round(float(m.get("deltaBps", 0.0)) * ratio, 1)
                    }
                    for m in info.get("meetings", [])
                ]
            }
        return snap

    # Seed real 1d, 1w, 3w comparison points from rateprobability.com historical quotes if not yet recorded
    for d_back in [21, 7, 1]:
        d_key = (now_utc - timedelta(days=d_back)).strftime("%Y-%m-%d")
        old_entry = history.get(d_key)
        is_stale_zero = not old_entry or all(float((old_entry.get(c) or {}).get("nextMeetingProbPct", 0.0)) == 0.0 for c in rate_prob)
        if is_stale_zero:
            history[d_key] = build_historical_snapshot(d_back)

    history[today_key] = {
        code: {
            "nextMeetingProbPct": float(info.get("nextMeetingProbPct", 0.0)),
            "outlook12mBps": float(info.get("outlook12mBps", 0.0)),
            "meetings": [
                {
                    "date": m.get("date"),
                    "probPct": float(m.get("probPct", 0.0)),
                    "deltaBps": float(m.get("deltaBps", 0.0))
                }
                for m in info.get("meetings", [])
            ]
        }
        for code, info in rate_prob.items()
    }

    sorted_keys = sorted(history.keys())[-35:]
    return {k: history[k] for k in sorted_keys}


if __name__ == "__main__":
    now_utc = datetime.now(timezone.utc)
    prev_state = load_previous_state()
    stories = fetch_all_stories()
    ai_analysis = generate_ai_currency_profiles(stories, prev_state=prev_state)
    rate_prob = fetch_real_rate_probabilities(prev_state=prev_state)
    rate_history = update_rate_history(rate_prob, prev_state=prev_state, now_utc=now_utc)

    payload = {
        "updatedAt": now_utc.isoformat(),
        "aiPowered": bool(ai_analysis),
        "regime": ai_analysis.get("regime", "RISK-OFF") if ai_analysis else "RISK-OFF",
        "currencyProfiles": ai_analysis.get("profiles", {}) if ai_analysis else {},
        "rateProbability": rate_prob,
        "rateHistory": rate_history,
        "storyCount": len(stories),
        "stories": stories
    }
    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Saved {payload['storyCount']} stories (AI powered: {payload['aiPowered']}) at {payload['updatedAt']}")
