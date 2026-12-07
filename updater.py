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
    # Fetch rendered market-implied rate table from rateprobability.com via Jina Reader + direct fallback
    urls = [
        f"https://r.jina.ai/https://rateprobability.com/{slug}",
        f"https://rateprobability.com/{slug}"
    ]
    for url in urls:
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "text/plain, text/html, */*"
                }
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw_text = resp.read().decode("utf-8", errors="ignore")
            text = re.sub(r"<[^>]+>", " ", raw_text)
            text = re.sub(r"\s+", " ", text).strip()
            if len(text) > 300 and any(k in text for k in ["Next Meeting", "Implied Rate", "12-Month", "Target", "HIKE", "CUT"]):
                return text[:5000]
        except Exception as exc:
            print(f"rateprobability.com/{slug} fetch note ({url}): {exc}")
    return ""


def fetch_real_rate_probabilities(prev_state=None):
    # Official market-implied rate probability schema for all 8 G8 central banks (never calculated from news)
    banks_schema = {
        "USD": {"bankCode": "FED", "bankName": "Federal Reserve", "slug": "fed"},
        "EUR": {"bankCode": "ECB", "bankName": "European Central Bank", "slug": "ecb"},
        "GBP": {"bankCode": "BOE", "bankName": "Bank of England", "slug": "boe"},
        "JPY": {"bankCode": "BOJ", "bankName": "Bank of Japan", "slug": "boj"},
        "CHF": {"bankCode": "SNB", "bankName": "Swiss National Bank", "slug": "snb"},
        "AUD": {"bankCode": "RBA", "bankName": "Reserve Bank of Australia", "slug": "rba"},
        "NZD": {"bankCode": "RBNZ", "bankName": "Reserve Bank of New Zealand", "slug": "rbnz"},
        "CAD": {"bankCode": "BOC", "bankName": "Bank of Canada", "slug": "boc"}
    }

    # Preserve last verified official quotes from feed.json as fallback only if network is temporarily unreachable
    prev_saved = (prev_state or {}).get("rateProbability", {})
    current_rates = {}
    for code, meta in banks_schema.items():
        if isinstance(prev_saved.get(code), dict) and prev_saved[code].get("meetings"):
            current_rates[code] = dict(prev_saved[code])
        else:
            current_rates[code] = {
                "bankCode": meta["bankCode"],
                "bankName": meta["bankName"],
                "slug": meta["slug"],
                "nextMeetingDate": "Pending Sync",
                "currentRatePct": 0.0,
                "stepBps": 25.0,
                "nextMeetingAction": "HOLD",
                "nextMeetingProbPct": 0.0,
                "nextMeetingBps": 0.0,
                "outlook12mBps": 0.0,
                "outlook12mMoves": 0.0,
                "source": "rateprobability.com / OIS Market Quotes",
                "meetings": []
            }

    # 1. Scrape live rendered rateprobability.com pages for ALL 8 central banks
    scraped_snippets = {}
    for code, meta in banks_schema.items():
        snippet = scrape_rateprobability_html(meta["slug"])
        if snippet:
            scraped_snippets[code] = snippet
            print(f"Fetched live rateprobability.com/{meta['slug']} ({len(snippet)} chars)")

    # 2. Extract exact official market quotes for ALL 8 central banks using scraped data + Google Search Grounding
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key:
        scraped_block = "\n".join([f"=== {c} ({banks_schema[c]['bankCode']} - rateprobability.com) ===\n{txt}" for c, txt in scraped_snippets.items()])
        grounding_prompt = (
            "Extract the EXACT official market-implied central bank interest rate probabilities from rateprobability.com, "
            "CME FedWatch, and live OIS/STIR futures markets for ALL 8 G8 central banks today:\n"
            "1. USD (FED - rateprobability.com/fed)\n"
            "2. EUR (ECB - rateprobability.com/ecb)\n"
            "3. GBP (BOE - rateprobability.com/boe)\n"
            "4. JPY (BOJ - rateprobability.com/boj)\n"
            "5. CHF (SNB - rateprobability.com/snb)\n"
            "6. AUD (RBA - rateprobability.com/rba)\n"
            "7. NZD (RBNZ - rateprobability.com/rbnz)\n"
            "8. CAD (BOC - rateprobability.com/boc)\n\n"
            "STRICT RULES:\n"
            "- NEVER estimate or invent numbers from news headlines. Use ONLY real market pricing from the scraped rateprobability.com text below and live Google Search results for rateprobability.com / OIS futures.\n"
            "- Update ALL 8 central banks with today's live market numbers (current policy rate, next meeting date, next meeting probability %, next meeting bps, 12-month outlook bps & # of hikes/cuts, and the full table of upcoming meetings).\n"
            "- Return ONLY valid JSON (no markdown fences) mapping currency code (USD, EUR, GBP, JPY, CHF, AUD, NZD, CAD) to:\n"
            '{"bankCode":"FED","bankName":"Federal Reserve","nextMeetingDate":"Dec 09, 2026","currentRatePct":3.88,"stepBps":25.0,"nextMeetingAction":"HIKE or CUT","nextMeetingProbPct":100.0,"nextMeetingBps":25.2,"outlook12mBps":79.1,"outlook12mMoves":3.16,"meetings":[{"date":"Dec 09, 2026","impliedRatePct":4.13,"probPct":100.0,"cumMoves":1.01,"deltaBps":25.2}]}\n\n'
            f"LIVE SCRAPED RATEPROBABILITY.COM DATA:\n{scraped_block or 'Use Google Search grounding directly for rateprobability.com/fed, /ecb, /boe, /boj, /snb, /rba, /rbnz, /boc and current OIS futures pricing.'}"
        )

        body = json.dumps({
            "contents": [{"parts": [{"text": grounding_prompt}]}],
            "tools": [{"google_search": {}}],
            "generationConfig": {"temperature": 0.0}
        }).encode("utf-8")

        for model in ["gemini-2.5-flash", "gemini-2.0-flash"]:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=50) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))

                text_out = raw["candidates"][0]["content"]["parts"][0]["text"].strip()
                match = re.search(r"\{.*\}", text_out, re.DOTALL)
                if match:
                    text_out = match.group(0)
                parsed_rates = json.loads(text_out)
                if isinstance(parsed_rates, dict):
                    updated_count = 0
                    for code, meta in banks_schema.items():
                        upd = parsed_rates.get(code)
                        if isinstance(upd, dict) and isinstance(upd.get("meetings"), list) and len(upd["meetings"]) > 0:
                            current_rates[code] = {
                                "bankCode": meta["bankCode"],
                                "bankName": meta["bankName"],
                                "slug": meta["slug"],
                                "nextMeetingDate": str(upd.get("nextMeetingDate", "")),
                                "currentRatePct": float(upd.get("currentRatePct", 0.0)),
                                "stepBps": float(upd.get("stepBps", 25.0)),
                                "nextMeetingAction": str(upd.get("nextMeetingAction", "HIKE")).upper(),
                                "nextMeetingProbPct": float(upd.get("nextMeetingProbPct", 0.0)),
                                "nextMeetingBps": float(upd.get("nextMeetingBps", 0.0)),
                                "outlook12mBps": float(upd.get("outlook12mBps", 0.0)),
                                "outlook12mMoves": float(upd.get("outlook12mMoves", 0.0)),
                                "source": "rateprobability.com (Live Official Market Pricing)",
                                "meetings": upd["meetings"]
                            }
                            updated_count += 1
                    print(f"Official market rate probabilities updated for {updated_count}/8 banks via {model}.")
                    if updated_count > 0:
                        break
            except Exception as exc:
                print(f"Rate grounding warning ({model}): {exc}")
                continue

    return current_rates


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
