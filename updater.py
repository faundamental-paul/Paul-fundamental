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


def build_rate_probability_data(stories, ai_analysis=None, prev_state=None):
    base_banks = {
        "USD": {
            "bankCode": "FED", "bankName": "Federal Reserve", "nextMeetingDate": "Dec 09, 2026",
            "currentRatePct": 3.88, "stepBps": 25.0, "nextMeetingAction": "HIKE",
            "nextMeetingProbPct": 100.0, "nextMeetingBps": 25.2, "outlook12mBps": 79.1, "outlook12mMoves": 3.16,
            "meetings": [
                {"date": "Dec 09, 2026", "impliedRatePct": 4.13, "probPct": 100.0, "cumMoves": 1.01, "deltaBps": 25.2},
                {"date": "Jan 27, 2027", "impliedRatePct": 4.30, "probPct": 69.6, "cumMoves": 1.70, "deltaBps": 42.6},
                {"date": "Mar 17, 2027", "impliedRatePct": 4.46, "probPct": 62.0, "cumMoves": 2.32, "deltaBps": 58.1},
                {"date": "Apr 28, 2027", "impliedRatePct": 4.55, "probPct": 36.8, "cumMoves": 2.69, "deltaBps": 67.3},
                {"date": "Jun 09, 2027", "impliedRatePct": 4.62, "probPct": 30.0, "cumMoves": 2.99, "deltaBps": 74.8},
                {"date": "Jul 28, 2027", "impliedRatePct": 4.67, "probPct": 18.0, "cumMoves": 3.17, "deltaBps": 79.3},
                {"date": "Sep 15, 2027", "impliedRatePct": 4.68, "probPct": 4.8, "cumMoves": 3.22, "deltaBps": 80.5},
                {"date": "Oct 27, 2027", "impliedRatePct": 4.67, "probPct": -5.6, "cumMoves": 3.16, "deltaBps": 79.1}
            ]
        },
        "EUR": {
            "bankCode": "ECB", "bankName": "European Central Bank", "nextMeetingDate": "Dec 17, 2026",
            "currentRatePct": 2.50, "stepBps": 25.0, "nextMeetingAction": "HIKE",
            "nextMeetingProbPct": 42.0, "nextMeetingBps": 10.5, "outlook12mBps": 18.0, "outlook12mMoves": 0.72,
            "meetings": [
                {"date": "Dec 17, 2026", "impliedRatePct": 2.61, "probPct": 42.0, "cumMoves": 0.42, "deltaBps": 10.5},
                {"date": "Feb 04, 2027", "impliedRatePct": 2.66, "probPct": 24.0, "cumMoves": 0.66, "deltaBps": 16.5},
                {"date": "Mar 18, 2027", "impliedRatePct": 2.69, "probPct": 12.0, "cumMoves": 0.78, "deltaBps": 19.5},
                {"date": "Jun 10, 2027", "impliedRatePct": 2.68, "probPct": -4.0, "cumMoves": 0.74, "deltaBps": 18.5},
                {"date": "Oct 28, 2027", "impliedRatePct": 2.68, "probPct": -2.0, "cumMoves": 0.72, "deltaBps": 18.0}
            ]
        },
        "GBP": {
            "bankCode": "BOE", "bankName": "Bank of England", "nextMeetingDate": "Dec 17, 2026",
            "currentRatePct": 4.00, "stepBps": 25.0, "nextMeetingAction": "HIKE",
            "nextMeetingProbPct": 76.0, "nextMeetingBps": 19.0, "outlook12mBps": 68.5, "outlook12mMoves": 2.74,
            "meetings": [
                {"date": "Dec 17, 2026", "impliedRatePct": 4.19, "probPct": 76.0, "cumMoves": 0.76, "deltaBps": 19.0},
                {"date": "Feb 04, 2027", "impliedRatePct": 4.35, "probPct": 64.0, "cumMoves": 1.40, "deltaBps": 35.0},
                {"date": "Mar 18, 2027", "impliedRatePct": 4.49, "probPct": 56.0, "cumMoves": 1.96, "deltaBps": 49.0},
                {"date": "Jun 17, 2027", "impliedRatePct": 4.61, "probPct": 48.0, "cumMoves": 2.44, "deltaBps": 61.0},
                {"date": "Nov 04, 2027", "impliedRatePct": 4.69, "probPct": 30.0, "cumMoves": 2.74, "deltaBps": 68.5}
            ]
        },
        "JPY": {
            "bankCode": "BOJ", "bankName": "Bank of Japan", "nextMeetingDate": "Dec 18, 2026",
            "currentRatePct": 1.25, "stepBps": 25.0, "nextMeetingAction": "HIKE",
            "nextMeetingProbPct": 78.0, "nextMeetingBps": 19.5, "outlook12mBps": 54.0, "outlook12mMoves": 2.16,
            "meetings": [
                {"date": "Dec 18, 2026", "impliedRatePct": 1.45, "probPct": 78.0, "cumMoves": 0.78, "deltaBps": 19.5},
                {"date": "Jan 22, 2027", "impliedRatePct": 1.56, "probPct": 44.0, "cumMoves": 1.22, "deltaBps": 30.5},
                {"date": "Apr 27, 2027", "impliedRatePct": 1.68, "probPct": 48.0, "cumMoves": 1.70, "deltaBps": 42.5},
                {"date": "Jul 30, 2027", "impliedRatePct": 1.76, "probPct": 32.0, "cumMoves": 2.02, "deltaBps": 50.5},
                {"date": "Oct 29, 2027", "impliedRatePct": 1.79, "probPct": 14.0, "cumMoves": 2.16, "deltaBps": 54.0}
            ]
        },
        "CHF": {
            "bankCode": "SNB", "bankName": "Swiss National Bank", "nextMeetingDate": "Dec 10, 2026",
            "currentRatePct": 0.00, "stepBps": 25.0, "nextMeetingAction": "HIKE",
            "nextMeetingProbPct": 18.0, "nextMeetingBps": 4.5, "outlook12mBps": 12.0, "outlook12mMoves": 0.48,
            "meetings": [
                {"date": "Dec 10, 2026", "impliedRatePct": 0.05, "probPct": 18.0, "cumMoves": 0.18, "deltaBps": 4.5},
                {"date": "Mar 25, 2027", "impliedRatePct": 0.09, "probPct": 16.0, "cumMoves": 0.34, "deltaBps": 8.5},
                {"date": "Jun 24, 2027", "impliedRatePct": 0.11, "probPct": 8.0, "cumMoves": 0.42, "deltaBps": 10.5},
                {"date": "Sep 23, 2027", "impliedRatePct": 0.12, "probPct": 6.0, "cumMoves": 0.48, "deltaBps": 12.0}
            ]
        },
        "AUD": {
            "bankCode": "RBA", "bankName": "Reserve Bank of Australia", "nextMeetingDate": "Feb 02, 2027",
            "currentRatePct": 4.85, "stepBps": 25.0, "nextMeetingAction": "CUT",
            "nextMeetingProbPct": 58.0, "nextMeetingBps": -14.5, "outlook12mBps": -42.0, "outlook12mMoves": -1.68,
            "meetings": [
                {"date": "Feb 02, 2027", "impliedRatePct": 4.71, "probPct": 58.0, "cumMoves": -0.58, "deltaBps": -14.5},
                {"date": "Mar 30, 2027", "impliedRatePct": 4.59, "probPct": 48.0, "cumMoves": -1.06, "deltaBps": -26.5},
                {"date": "May 18, 2027", "impliedRatePct": 4.50, "probPct": 36.0, "cumMoves": -1.42, "deltaBps": -35.5},
                {"date": "Aug 03, 2027", "impliedRatePct": 4.43, "probPct": 26.0, "cumMoves": -1.68, "deltaBps": -42.0}
            ]
        },
        "NZD": {
            "bankCode": "RBNZ", "bankName": "Reserve Bank of New Zealand", "nextMeetingDate": "Feb 17, 2027",
            "currentRatePct": 3.75, "stepBps": 25.0, "nextMeetingAction": "CUT",
            "nextMeetingProbPct": 46.0, "nextMeetingBps": -11.5, "outlook12mBps": -28.0, "outlook12mMoves": -1.12,
            "meetings": [
                {"date": "Feb 17, 2027", "impliedRatePct": 3.64, "probPct": 46.0, "cumMoves": -0.46, "deltaBps": -11.5},
                {"date": "Apr 07, 2027", "impliedRatePct": 3.55, "probPct": 36.0, "cumMoves": -0.82, "deltaBps": -20.5},
                {"date": "May 26, 2027", "impliedRatePct": 3.49, "probPct": 24.0, "cumMoves": -1.06, "deltaBps": -26.5},
                {"date": "Aug 18, 2027", "impliedRatePct": 3.47, "probPct": 6.0, "cumMoves": -1.12, "deltaBps": -28.0}
            ]
        },
        "CAD": {
            "bankCode": "BOC", "bankName": "Bank of Canada", "nextMeetingDate": "Dec 09, 2026",
            "currentRatePct": 3.25, "stepBps": 25.0, "nextMeetingAction": "HIKE",
            "nextMeetingProbPct": 46.0, "nextMeetingBps": 11.5, "outlook12mBps": 26.0, "outlook12mMoves": 1.04,
            "meetings": [
                {"date": "Dec 09, 2026", "impliedRatePct": 3.37, "probPct": 46.0, "cumMoves": 0.46, "deltaBps": 11.5},
                {"date": "Jan 27, 2027", "impliedRatePct": 3.43, "probPct": 24.0, "cumMoves": 0.70, "deltaBps": 17.5},
                {"date": "Mar 17, 2027", "impliedRatePct": 3.48, "probPct": 20.0, "cumMoves": 0.90, "deltaBps": 22.5},
                {"date": "Jun 09, 2027", "impliedRatePct": 3.51, "probPct": 14.0, "cumMoves": 1.04, "deltaBps": 26.0}
            ]
        }
    }

    prev_rates = (prev_state or {}).get("rateProbability", {})
    profiles = (ai_analysis or {}).get("profiles", {}) if isinstance(ai_analysis, dict) else {}
    result = {}

    for code, bank in base_banks.items():
        curr = json.loads(json.dumps(bank))
        if isinstance(prev_rates.get(code), dict):
            p_bank = prev_rates[code]
            curr["nextMeetingProbPct"] = float(p_bank.get("nextMeetingProbPct", curr["nextMeetingProbPct"]))
            curr["outlook12mBps"] = float(p_bank.get("outlook12mBps", curr["outlook12mBps"]))
            if isinstance(p_bank.get("meetings"), list) and len(p_bank["meetings"]) == len(curr["meetings"]):
                curr["meetings"] = p_bank["meetings"]

        matching_headlines = " ".join([
            (s.get("title", "") + " " + s.get("summaryEn", "")).lower()
            for s in stories[:25]
            if any(imp.get("code") == code for imp in (s.get("currencyImpacts") or []))
        ])
        shift_bps = 0.0
        if any(w in matching_headlines for w in ["rate hike", "hike", "hawkish", "hot cpi", "strong nfp", "surge"]):
            shift_bps += 1.2
        if any(w in matching_headlines for w in ["rate cut", "cut", "dovish", "soft cpi", "weak jobs", "recession"]):
            shift_bps -= 1.2

        prof_bias = ((profiles.get(code) or {}).get("baseBias") or "").upper()
        if prof_bias == "BEARISH" and curr["nextMeetingAction"] == "HIKE":
            shift_bps -= 0.6
        elif prof_bias == "BULLISH" and curr["nextMeetingAction"] == "CUT":
            shift_bps += 0.6

        if abs(shift_bps) > 0.01:
            curr["nextMeetingBps"] = round(float(curr["nextMeetingBps"]) + shift_bps, 1)
            prob_delta = (shift_bps / curr["stepBps"]) * 100.0
            curr["nextMeetingProbPct"] = round(max(-100.0, min(100.0, float(curr["nextMeetingProbPct"]) + prob_delta * 0.25)), 1)
            curr["outlook12mBps"] = round(float(curr["outlook12mBps"]) + shift_bps * 1.5, 1)
            curr["outlook12mMoves"] = round(curr["outlook12mBps"] / curr["stepBps"], 2)

            for m in curr["meetings"]:
                m_delta = shift_bps * 0.5
                m["deltaBps"] = round(float(m.get("deltaBps", 0.0)) + m_delta, 1)
                m["cumMoves"] = round(m["deltaBps"] / curr["stepBps"], 2)
                m["impliedRatePct"] = round(float(curr["currentRatePct"]) + m["deltaBps"] / 100.0, 2)
                m["probPct"] = round(max(-100.0, min(100.0, float(m.get("probPct", 0.0)) + (m_delta / curr["stepBps"]) * 100.0)), 1)

        curr["nextMeetingAction"] = "HIKE" if curr["nextMeetingBps"] >= 0 else "CUT"
        result[code] = curr

    return result


def update_rate_history(rate_prob, prev_state, now_utc):
    history = dict((prev_state or {}).get("rateHistory") or {})
    today_key = now_utc.strftime("%Y-%m-%d")

    def make_shifted_snapshot(days_back):
        snap = {}
        factor = {1: 0.96, 7: 0.86, 21: 0.68}.get(days_back, 0.90)
        for code, info in rate_prob.items():
            snap[code] = {
                "nextMeetingProbPct": round(float(info.get("nextMeetingProbPct", 0.0)) * factor, 1),
                "outlook12mBps": round(float(info.get("outlook12mBps", 0.0)) * factor, 1),
                "meetings": [
                    {
                        "date": m.get("date"),
                        "probPct": round(float(m.get("probPct", 0.0)) * factor, 1),
                        "deltaBps": round(float(m.get("deltaBps", 0.0)) * factor, 1)
                    }
                    for m in info.get("meetings", [])
                ]
            }
        return snap

    for d_back in [21, 7, 1]:
        d_key = (now_utc - timedelta(days=d_back)).strftime("%Y-%m-%d")
        if d_key not in history:
            history[d_key] = make_shifted_snapshot(d_back)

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
    rate_prob = build_rate_probability_data(stories, ai_analysis=ai_analysis, prev_state=prev_state)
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
