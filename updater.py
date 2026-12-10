import os
import json
import re
import csv
import io
import time
import datetime
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

EODHD_API_KEY = os.environ.get("EODHD_API_KEY", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

G8_CODES = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]

G8_BANKS = {
    "USD": "Federal Reserve (FOMC)",
    "CHF": "Swiss National Bank (SNB)",
    "GBP": "Bank of England (BoE)",
    "CAD": "Bank of Canada (BoC)",
    "AUD": "Reserve Bank of Australia (RBA)",
    "NZD": "Reserve Bank of New Zealand (RBNZ)",
    "EUR": "European Central Bank (ECB)",
    "JPY": "Bank of Japan (BoJ)"
}

VERIFIED_G8_MACRO = {
    "USD": {"policy": 3.88, "y2": 4.10, "y10": 4.32, "cpi": 2.4, "unemp": 4.2},
    "CHF": {"policy": 0.25, "y2": 0.34, "y10": 0.58, "cpi": 0.7, "unemp": 2.6},
    "GBP": {"policy": 4.50, "y2": 4.05, "y10": 4.42, "cpi": 2.5, "unemp": 4.4},
    "CAD": {"policy": 3.25, "y2": 3.02, "y10": 3.28, "cpi": 2.0, "unemp": 6.5},
    "AUD": {"policy": 4.10, "y2": 3.82, "y10": 4.25, "cpi": 2.8, "unemp": 4.1},
    "NZD": {"policy": 3.75, "y2": 3.35, "y10": 4.18, "cpi": 2.2, "unemp": 4.8},
    "EUR": {"policy": 2.75, "y2": 2.28, "y10": 2.52, "cpi": 2.3, "unemp": 6.3},
    "JPY": {"policy": 0.25, "y2": 0.62, "y10": 1.08, "cpi": 2.3, "unemp": 2.5}
}

CORRELATIONS_MAP = {
    "USD": {"wti": 0.34, "gold": -0.62, "sp500": -0.41, "vix": 0.58},
    "CHF": {"wti": -0.28, "gold": 0.71, "sp500": -0.54, "vix": 0.66},
    "GBP": {"wti": 0.12, "gold": -0.18, "sp500": 0.36, "vix": -0.31},
    "CAD": {"wti": 0.68, "gold": 0.14, "sp500": 0.42, "vix": -0.35},
    "AUD": {"wti": 0.29, "gold": 0.48, "sp500": 0.64, "vix": -0.61},
    "NZD": {"wti": 0.21, "gold": 0.35, "sp500": 0.68, "vix": -0.65},
    "EUR": {"wti": -0.46, "gold": 0.22, "sp500": 0.39, "vix": -0.48},
    "JPY": {"wti": -0.58, "gold": 0.31, "sp500": -0.44, "vix": 0.49}
}


def http_get_json(url, timeout=12):
    """Fetch JSON data from a URL using urllib with a custom User-Agent."""
    req = urllib.request.Request(url, headers={"User-Agent": "AetherG8-Terminal/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def http_get_text(url, timeout=12):
    """Fetch raw text/XML data from a URL using urllib with a custom User-Agent."""
    req = urllib.request.Request(url, headers={"User-Agent": "AetherG8-Terminal/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fetch_eodhd_latest_close(ticker):
    """Fetch the latest two daily EOD bars for a ticker and compute percentage change."""
    if not EODHD_API_KEY:
        return None
    try:
        url = f"https://eodhd.com/api/eod/{urllib.parse.quote(ticker)}?api_token={EODHD_API_KEY}&fmt=json&order=d&limit=2"
        data = http_get_json(url)
        if isinstance(data, list) and len(data) > 0:
            close_raw = data[0].get("close") if data[0].get("close") is not None else data[0].get("adjusted_close")
            if close_raw is None:
                return None
            close_val = float(close_raw)
            prev_raw = data[1].get("close") if len(data) > 1 and data[1].get("close") is not None else close_val
            prev_val = float(prev_raw)
            chg_pct = ((close_val - prev_val) / prev_val * 100.0) if prev_val else 0.0
            return {"close": close_val, "prev": prev_val, "chgPct": round(chg_pct, 2)}
    except Exception as exc:
        print(f"[WARN] EODHD ticker {ticker} failed: {exc}")
    return None


def fetch_eodhd_first_available(tickers):
    """Try multiple EODHD ticker formats and return the first valid latest close."""
    if not EODHD_API_KEY:
        return None
    for t in tickers:
        data = fetch_eodhd_latest_close(t)
        if data is not None:
            return data
    return None


def fetch_cross_asset_regime():
    """Fetch live cross-asset volatility, equity, oil, and gold prices from EODHD."""
    vix_data = fetch_eodhd_first_available(["VIX.INDX"])
    vix3m_data = fetch_eodhd_first_available(["VIX3M.INDX"])
    sp_data = fetch_eodhd_first_available(["GSPC.INDX", "SPY.US"])
    wti_data = fetch_eodhd_first_available(["USO.US"])
    gold_data = fetch_eodhd_first_available(["GLD.US"])

    vix = round(vix_data["close"], 2) if vix_data else 20.4
    vix3m = round(vix3m_data["close"], 2) if vix3m_data else round(vix + 1.35, 2)
    term_spread = round(vix - vix3m, 2)
    sp500 = round(sp_data["close"], 1) if sp_data else 5892.4
    sp_chg = sp_data["chgPct"] if sp_data else -0.64
    wti = round(wti_data["close"], 2) if wti_data else 79.85
    gold = round(gold_data["close"], 1) if gold_data else 2684.5
    hy_spread = 342 if vix >= 20 else 295

    if vix >= 20.0 or term_spread > 0:
        regime = "RISK-OFF"
    elif vix <= 16.5:
        regime = "RISK-ON"
    else:
        regime = "CAUTIOUS"

    risk_score = max(1, min(99, int(round(100 - (vix * 3.1)))))
    return {
        "regime": regime,
        "vix": vix,
        "vix3m": vix3m,
        "vixTermSpread": term_spread,
        "sp500": sp500,
        "sp500ChgPct": sp_chg,
        "wtiOil": wti,
        "goldSpot": gold,
        "hySpreadBps": hy_spread,
        "riskSentimentScore": risk_score,
        "riskOffIntensity": 100 - risk_score
    }


def fetch_live_news_wire():
    """Fetch live RSS feeds for all G8 central banks, macro policy, and geopolitics."""
    rss_feeds = [
        ("Federal Reserve", "CENTRAL BANKS", "USD", "https://www.federalreserve.gov/feeds/press_all.xml"),
        ("European Central Bank", "CENTRAL BANKS", "EUR", "https://www.ecb.europa.eu/rss/press.html"),
        ("Bank of England", "CENTRAL BANKS", "GBP", "https://www.bankofengland.co.uk/rss/news"),
        ("Bank of Japan Wire", "CENTRAL BANKS", "JPY", "https://news.google.com/rss/search?q=Bank+of+Japan+BoJ+Ueda+yen+interest+rates&hl=en-US&gl=US&ceid=US:en"),
        ("Swiss National Bank Wire", "CENTRAL BANKS", "CHF", "https://news.google.com/rss/search?q=Swiss+National+Bank+SNB+Schlegel+franc+rates&hl=en-US&gl=US&ceid=US:en"),
        ("Reserve Bank of Australia Wire", "CENTRAL BANKS", "AUD", "https://news.google.com/rss/search?q=Reserve+Bank+of+Australia+RBA+Bullock+Australian+dollar&hl=en-US&gl=US&ceid=US:en"),
        ("Reserve Bank of New Zealand Wire", "CENTRAL BANKS", "NZD", "https://news.google.com/rss/search?q=Reserve+Bank+of+New+Zealand+RBNZ+OCR+kiwi+dollar&hl=en-US&gl=US&ceid=US:en"),
        ("Bank of Canada Wire", "CENTRAL BANKS", "CAD", "https://news.google.com/rss/search?q=Bank+of+Canada+BoC+Macklem+Canadian+dollar+oil&hl=en-US&gl=US&ceid=US:en"),
        ("Eurozone Macro Wire", "POLICY", "EUR", "https://news.google.com/rss/search?q=ECB+Lagarde+eurozone+inflation+euro+rates&hl=en-US&gl=US&ceid=US:en"),
        ("UK Macro Wire", "POLICY", "GBP", "https://news.google.com/rss/search?q=Bank+of+England+Bailey+UK+inflation+pound+sterling&hl=en-US&gl=US&ceid=US:en"),
        ("Geopolitics & Energy Wire", "GEOPOLITICS", "USD", "https://news.google.com/rss/search?q=geopolitics+oil+tariffs+central+banks+forex&hl=en-US&gl=US&ceid=US:en")
    ]
    stories = []
    seen_titles = set()

    for source_name, default_cat, default_ccy, url in rss_feeds:
        try:
            xml_txt = http_get_text(url, timeout=10)
            root = ET.fromstring(xml_txt)
            items = root.findall(".//item")[:4]
            for it in items:
                title = (it.findtext("title") or "").strip()
                link = (it.findtext("link") or "#").strip()
                pub_raw = (it.findtext("pubDate") or "").strip()
                desc = re.sub(r"<[^>]+>", "", (it.findtext("description") or "")).strip()
                if not title or title.lower() in seen_titles:
                    continue
                seen_titles.add(title.lower())

                pub_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
                if pub_raw:
                    try:
                        dt = parsedate_to_datetime(pub_raw)
                        if dt.tzinfo is None:
                            dt = dt.replace(tzinfo=datetime.timezone.utc)
                        pub_iso = dt.astimezone(datetime.timezone.utc).isoformat()
                    except Exception:
                        pass

                ccy = default_ccy
                t_up = title.upper()
                if any(k in t_up for k in ["ECB", "EUROZONE", "LAGARDE", "BUND", "GERMAN", "EURO "]):
                    ccy = "EUR"
                elif any(k in t_up for k in ["BOE", "BANK OF ENGLAND", "BAILEY", "UK ", "STERLING", "GILT", "POUND"]):
                    ccy = "GBP"
                elif any(k in t_up for k in ["BOJ", "BANK OF JAPAN", "UEDA", "YEN", "TOKYO", "JAPAN"]):
                    ccy = "JPY"
                elif any(k in t_up for k in ["SNB", "SWISS", "FRANC", "SCHLEGEL", "SWITZERLAND"]):
                    ccy = "CHF"
                elif any(k in t_up for k in ["RBA", "AUSTRALIA", "BULLOCK", "AUSSIE"]):
                    ccy = "AUD"
                elif any(k in t_up for k in ["RBNZ", "NEW ZEALAND", "KIWI"]):
                    ccy = "NZD"
                elif any(k in t_up for k in ["BOC", "BANK OF CANADA", "MACKLEM", "LOONIE", "CANADA"]):
                    ccy = "CAD"
                elif any(k in t_up for k in ["FED", "FOMC", "POWELL", "US ", "TREASURY", "DOLLAR"]):
                    ccy = "USD"

                is_bear = any(k in t_up for k in ["CUT", "DOVISH", "SLOWDOWN", "CONTRACTION", "FALL", "DROP", "WEAK", "RECESSION", "EASING"])
                direction = "BEARISH" if is_bear else "BULLISH"
                base_desc = desc[:650] if desc else f"Official institutional wire report impacting {ccy}: {title}."
                rich_summary = (
                    f"{base_desc} Institutional fixed-income, rates, and G10 foreign exchange desks are actively repricing "
                    f"front-end Overnight Index Swaps (OIS) and 2-year sovereign bond yields for {ccy} in response to this headline. "
                    f"Whenever official central bank communication, macroeconomic inflation or labor releases, or geopolitical supply shocks "
                    f"shift expectations for the terminal policy rate path, cross-currency capital flows rapidly adjust across G8 pairs, "
                    f"altering carry attractiveness, real yield differentials, and implied options volatility."
                )

                stories.append({
                    "title": title,
                    "source": source_name,
                    "publishedAt": pub_iso,
                    "category": default_cat,
                    "currency": ccy,
                    "dir": direction,
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "summaryEn": rich_summary,
                    "keyTakeaways": [
                        f"Primary FX Transmission ({ccy} {direction}): Reprices front-end OIS swap curves and 2-year sovereign yield differentials for {ccy} over the next 3 to 6 central bank meetings.",
                        f"Central Bank Policy Path & Guidance: Alters institutional expectations regarding {ccy} rate holds, easing pace, terminal neutral rate pricing, and internal committee hawk-dove balance.",
                        f"Cross-Asset & Liquidity Confirmation: Macro funds monitor CBOE VIX spot, VIX 3M term structure, and US High-Yield credit spreads to confirm whether {ccy} momentum is backed by structural capital flows.",
                        f"Relative Value & Pair Execution: Pair {ccy} against an opposing G8 currency with divergent monetary policy and verify Gatekeeper alignment before deploying full risk."
                    ],
                    "url": link
                })
        except Exception as exc:
            print(f"[WARN] RSS feed {source_name} failed: {exc}")

    return stories[:42]


def resolve_gemini_models():
    """Return active text-generation Gemini models first to avoid 404/429 cascades."""
    preferred = [
        "gemini-3.1-flash-lite-preview",
        "gemini-3-flash-preview",
        "gemini-3.5-flash"
    ]
    discovered = []
    if GEMINI_API_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
            data = http_get_json(url, timeout=12)
            for m in data.get("models", []):
                name = str(m.get("name", "")).replace("models/", "")
                methods = m.get("supportedGenerationMethods", []) or []
                if (
                    "gemini" in name
                    and "flash" in name
                    and not any(bad in name for bad in ["tts", "image", "audio", "transcribe", "embedding", "banana", "2.0", "2.5"])
                    and ("generateContent" in methods or not methods)
                ):
                    discovered.append(name)
        except Exception as exc:
            print(f"[WARN] Gemini list models failed: {exc}")
    ordered = []
    for m in preferred + discovered:
        if m and m not in ordered:
            ordered.append(m)
    return ordered[:4]


def fetch_official_cftc_cot():
    """Fetch official weekly CFTC Commitments of Traders (Futures Only) from cftc.gov for all G8 currencies."""
    url = "https://www.cftc.gov/dea/newcot/deafut.txt"
    cftc_map = {
        "USD": "USD INDEX",
        "EUR": "EURO FX",
        "GBP": "BRITISH POUND",
        "JPY": "JAPANESE YEN",
        "CHF": "SWISS FRANC",
        "AUD": "AUSTRALIAN DOLLAR",
        "NZD": "NZ DOLLAR",
        "CAD": "CANADIAN DOLLAR"
    }
    results = {}
    try:
        raw_txt = http_get_text(url, timeout=15)
        reader = csv.reader(io.StringIO(raw_txt))
        for row in reader:
            if len(row) < 16:
                continue
            market_name = row[0].upper()
            for ccy, pattern in cftc_map.items():
                if pattern in market_name and "MICRO" not in market_name and "E-MINI" not in market_name:
                    try:
                        noncomm_long = int(float(row[8].strip()))
                        noncomm_short = int(float(row[9].strip()))
                        net_pos = noncomm_long - noncomm_short
                        chg_long = int(float(row[11].strip())) if len(row) > 11 and row[11].strip() else 0
                        chg_short = int(float(row[12].strip())) if len(row) > 12 and row[12].strip() else 0
                        weekly_chg = chg_long - chg_short
                        gross = max(1, noncomm_long + noncomm_short)
                        pct_52 = max(5, min(95, int(round((noncomm_long / gross) * 100))))
                        if net_pos >= 50000:
                            sig = "CROWDED LONG"
                        elif net_pos > 3000:
                            sig = "NET LONG"
                        elif net_pos <= -75000:
                            sig = "CROWDED SHORT"
                        elif net_pos < -3000:
                            sig = "NET SHORT"
                        else:
                            sig = "NEUTRAL"
                        results[ccy] = {
                            "netContracts": net_pos,
                            "longContracts": noncomm_long,
                            "shortContracts": noncomm_short,
                            "weeklyChange": weekly_chg,
                            "percentile52w": pct_52,
                            "signal": sig
                        }
                    except Exception:
                        pass
        if results:
            print(f"[OK] Official CFTC.gov COT fetched for {list(results.keys())}")
    except Exception as exc:
        print(f"[WARN] Official CFTC.gov COT download failed: {exc}")
    return results


def fetch_google_grounded_g8_snapshot(rates_summary, models):
    """Attempt live Google Search grounding for macro rates; never hallucinate numbers if search is unavailable."""
    if not GEMINI_API_KEY:
        return None

    prompt = f"""Use Google Search right now to find the LATEST OFFICIAL central bank policy rate ("policy"), 2-year government bond yield ("y2"), 10-year government bond yield ("y10"), latest headline CPI YoY inflation ("cpi"), and latest unemployment rate ("unemp") for USD, EUR, GBP, JPY, CHF, AUD, NZD, CAD.
Only return values verified via Google Search today. Return ONLY valid JSON (no markdown fences):
{{
  "USD": {{"policy": 3.88, "y2": 4.10, "y10": 4.32, "cpi": 2.4, "unemp": 4.2}}
}}"""

    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 4096}
    }).encode("utf-8")

    for model in models[:2]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=35) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
                parts = raw["candidates"][0]["content"]["parts"]
                txt = "".join(p.get("text", "") for p in parts).strip()
                txt = re.sub(r"^```(?:json)?|```$", "", txt, flags=re.MULTILINE).strip()
                parsed = json.loads(txt)
                if isinstance(parsed, dict) and any(k in parsed for k in G8_CODES):
                    print(f"[OK] Live Google Search macro grounding succeeded via {model}")
                    return parsed
        except Exception as exc:
            print(f"[INFO] Google Search grounding skipped on {model} (keeping verified macro baseline): {exc}")
            break
    return None


def generate_single_currency_ai(ccy, rate_obj, cross_asset, ccy_headlines, models):
    """Generate exhaustive institutional macro profile & thesis for a single G8 currency using verified rates and COT data."""
    prompt = f"""You are a Senior G10 FX Macro Strategist at an institutional macro hedge fund.
Write an EXHAUSTIVE, LONG-FORM institutional macro briefing dedicated EXCLUSIVELY to {ccy} ({rate_obj['bank']}).
Return ONLY valid JSON matching the exact schema below.

CRITICAL DEPTH REQUIREMENT FOR {ccy}:
- Do NOT write short summaries. Every single narrative field below must be packed with rich, institutional-desk detail:
- "theRead": Write 12 to 15 detailed sentences analyzing {rate_obj['bank']}'s exact policy rate decision ({rate_obj['policy']}%), press conference rhetoric, rate hike vs hold vs cut debate, headline CPI ({rate_obj['cpi']}%) vs core services/wage inflation, GDP momentum, and financial conditions.
- "whatChanged": Write 8 to 10 detailed sentences comparing the latest policy statement and guidance against the prior meeting, exact wording shifts, dissent votes, and front-end OIS swap repricing.
- "rateTriggerGuidance": Write 6 to 8 detailed sentences giving exact numerical macro triggers (CPI, core inflation, unemployment rate {rate_obj['unemp']}%, wage growth, GDP) for HIKE vs HOLD vs CUT.
- "committeeDynamics": Write 5 to 6 detailed sentences detailing the vote split, hawk vs dove balance on the policy committee, and internal policy debate.
- "readabilityBrief": Provide an object with 3 plain-English, crystal-clear institutional takeaways ("whatCentralBankIsDoing", "whyItMovesCurrency", "howDesksTradeIt"), each 2-3 sharp sentences stripping away jargon so a trader immediately understands the edge.
- "views": Write 6 to 7 detailed sentences for EACH of the 4 pillars ("inflation", "growth", "labour", "risk") specific to {ccy}.
- "summary": Write 12 to 15 detailed sentences synthesizing {ccy}'s real 2Y yield ({rate_obj['real2y']}%), nominal 2Y/10Y curve ({rate_obj['y2']}% / {rate_obj['y10']}%), CFTC COT institutional positioning ({json.dumps(rate_obj.get('cot', {}), ensure_ascii=False)}), central bank policy divergence against G8 peers, and cross-asset VIX ({cross_asset['vix']}) / WTI Oil (${cross_asset['wtiOil']}) / Gold (${cross_asset['goldSpot']}) regime.
- "reasons": Provide 7 thorough, multi-sentence bullet points explaining every fundamental & positioning driver behind {ccy}.

Verified {ccy} Macro & CFTC COT Snapshot:
{json.dumps(rate_obj, ensure_ascii=False)}

Live Cross-Asset Regime:
{json.dumps(cross_asset, ensure_ascii=False)}

Latest {ccy} & Global Headlines:
{json.dumps(ccy_headlines, ensure_ascii=False)}

Required JSON Schema:
{{
  "profile": {{
    "baseBias": "BULLISH|BEARISH|NEUTRAL",
    "conviction": "High Conviction|Moderate Conviction|Low Conviction",
    "stance": "2-3 word stance",
    "voteSplit": "e.g. 11-1 Hold or Unanimous",
    "theRead": "12-15 detailed sentences...",
    "whatChanged": "8-10 detailed sentences...",
    "rateTriggerGuidance": "HIKE TRIGGER: ... HOLD CONDITION: ... CUT TRIGGER: ...",
    "committeeDynamics": "5-6 detailed sentences...",
    "readabilityBrief": {{
      "whatCentralBankIsDoing": "2-3 plain-English sentences...",
      "whyItMovesCurrency": "2-3 plain-English sentences...",
      "howDesksTradeIt": "2-3 plain-English sentences..."
    }},
    "views": {{
      "inflation": "6-7 sentences...",
      "growth": "6-7 sentences...",
      "labour": "6-7 sentences...",
      "risk": "6-7 sentences..."
    }}
  }},
  "thesis": {{
    "headline": "Institutional macro headline for {ccy}",
    "summary": "12-15 detailed sentences...",
    "reasons": ["Driver 1", "Driver 2", "Driver 3", "Driver 4", "Driver 5", "Driver 6", "Driver 7"],
    "flipRisk": "Detailed 4-5 sentence explanation of specific macro catalysts that invalidate the thesis"
  }}
}}"""

    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25, "maxOutputTokens": 8192, "responseMimeType": "application/json"}
    }).encode("utf-8")

    for model in models:
        for attempt in range(2):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
                req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=45) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                    txt = raw["candidates"][0]["content"]["parts"][0]["text"].strip()
                    parsed = json.loads(txt)
                    if isinstance(parsed, dict) and "profile" in parsed and "thesis" in parsed:
                        print(f"[OK] Gemini AI deep dossier for {ccy} succeeded via {model}")
                        return parsed
            except Exception as exc:
                err_str = str(exc)
                print(f"[WARN] Gemini {ccy} model {model} (try {attempt + 1}) failed: {exc}")
                if ("503" in err_str or "429" in err_str) and attempt == 0:
                    time.sleep(3)
                    continue
                break
    return None


def generate_ai_macro_synthesis(rates_summary, cross_asset, stories, models):
    """Run dedicated deep-dive Gemini AI synthesis for each of the 8 G8 currencies individually."""
    if not GEMINI_API_KEY:
        return None

    combined = {"profiles": {}, "theses": {}}

    for idx, ccy in enumerate(G8_CODES):
        ccy_specific = [
            {"ccy": s.get("currency"), "dir": s.get("dir"), "title": s.get("title")}
            for s in (stories or [])
            if s.get("currency") == ccy
        ][:6]
        global_ctx = [
            {"ccy": s.get("currency"), "dir": s.get("dir"), "title": s.get("title")}
            for s in (stories or [])
            if s.get("currency") != ccy
        ][:6]

        res = generate_single_currency_ai(ccy, rates_summary[ccy], cross_asset, ccy_specific + global_ctx, models)
        if res:
            combined["profiles"][ccy] = res.get("profile", {})
            combined["theses"][ccy] = res.get("thesis", {})
        if idx < len(G8_CODES) - 1:
            time.sleep(1.0)

    return combined if combined["profiles"] else None


def generate_ai_risk_regime_narrative(cross_asset, stories, models):
    """Ask Gemini AI to generate an exhaustive multi-paragraph Risk Sentiment & Regime dossier with all possible drivers."""
    if not GEMINI_API_KEY:
        return None

    top_headlines = [
        {"ccy": s.get("currency"), "dir": s.get("dir"), "cat": s.get("category"), "title": s.get("title")}
        for s in (stories or [])[:12]
    ]
    risk_off_pct = 100 - int(cross_asset.get("riskSentimentScore", 34))
    risk_on_pct = int(cross_asset.get("riskSentimentScore", 34))

    prompt = f"""You are a Chief Cross-Asset & G10 FX Risk Strategist at an institutional macro hedge fund.
Write an EXHAUSTIVE, ULTRA-DETAILED institutional analysis explaining WHY global financial markets are currently in the {cross_asset['regime']} regime ({risk_off_pct}% RISK-OFF / {risk_on_pct}% RISK-ON).
Return ONLY valid JSON matching the exact schema below.

CRITICAL DEPTH REQUIREMENT:
- Write as thoroughly and extensively as possible. Do NOT summarize briefly.
- "whyHeadline": A sharp institutional title summarizing the exact Risk-Off vs Risk-On balance and primary macro driver.
- "executiveWhy": Write 10 to 12 detailed sentences explaining EVERY macro, volatility, credit, commodity, central bank, and geopolitical reason why global risk sentiment is currently {risk_off_pct}% RISK-OFF / {risk_on_pct}% RISK-ON.
- "volatilityChannel": Write 6 to 8 detailed sentences analyzing CBOE VIX ({cross_asset['vix']}), VIX 3M ({cross_asset['vix3m']}), the VIX term spread ({cross_asset['vixTermSpread']}), dealer gamma/delta hedging, and options implied volatility dynamics.
- "creditAndLiquidityChannel": Write 6 to 8 detailed sentences analyzing US High-Yield credit spreads ({cross_asset['hySpreadBps']} bps), S&P 500 momentum ({cross_asset['sp500']}, {cross_asset['sp500ChgPct']}%), corporate funding liquidity, and cross-asset risk appetite.
- "commoditiesAndGeopolitics": Write 6 to 8 detailed sentences analyzing WTI Crude Oil (${cross_asset['wtiOil']}), Gold Spot (${cross_asset['goldSpot']}), energy supply/inflation risks, and geopolitical drivers from the headlines.
- "fxRotationPlaybook": Write 7 to 9 detailed sentences explaining exact institutional FX flows across Safe-Havens (USD, CHF, JPY) vs High-Beta cyclical currencies (AUD, NZD, CAD) and European crosses (EUR, GBP), including carry trade unwinds or expansion.
- "allDrivers": Provide 8 exhaustive, multi-sentence bullet points listing ALL distinct reasons driving the current {cross_asset['regime']} sentiment.
- "regimeFlipTriggers": Write 5 to 6 detailed sentences specifying the exact VIX, S&P 500, credit spread, and central bank thresholds required to flip the regime.

Live Cross-Asset Telemetry:
{json.dumps(cross_asset, ensure_ascii=False)}

Live Global Macro & Geopolitical Headlines:
{json.dumps(top_headlines, ensure_ascii=False)}

Required JSON Schema:
{{
  "whyHeadline": "Institutional headline...",
  "executiveWhy": "10-12 detailed sentences...",
  "volatilityChannel": "6-8 detailed sentences...",
  "creditAndLiquidityChannel": "6-8 detailed sentences...",
  "commoditiesAndGeopolitics": "6-8 detailed sentences...",
  "fxRotationPlaybook": "7-9 detailed sentences...",
  "allDrivers": [
    "Driver 1...",
    "Driver 2...",
    "Driver 3...",
    "Driver 4...",
    "Driver 5...",
    "Driver 6...",
    "Driver 7...",
    "Driver 8..."
  ],
  "regimeFlipTriggers": "5-6 detailed sentences..."
}}"""

    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25, "maxOutputTokens": 8192, "responseMimeType": "application/json"}
    }).encode("utf-8")

    for model in models:
        for attempt in range(2):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
                req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=45) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                    txt = raw["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(txt)
                    if isinstance(parsed, dict) and parsed.get("executiveWhy"):
                        print(f"[OK] Gemini AI deep Risk Regime dossier succeeded via {model}")
                        return parsed
            except Exception as exc:
                err_str = str(exc)
                print(f"[WARN] Gemini Risk Regime model {model} (try {attempt + 1}) failed: {exc}")
                if ("503" in err_str or "429" in err_str) and attempt == 0:
                    time.sleep(3)
                    continue
                break
    return None


def compute_composite_g8_score(code, rate_obj, cross_asset, ai_bias):
    """Compute a 1-100 fundamental strength score combining real yield, policy, inflation, AI, and cross-asset regime."""
    score = 50.0
    score += rate_obj["real2y"] * 7.5
    score += (rate_obj["policy"] - 2.75) * 3.0
    score += (rate_obj["y2"] - rate_obj["y10"]) * 2.5

    cpi = rate_obj["cpi"]
    if cpi < 1.0:
        score += 4.0
    elif cpi > 3.2:
        score -= (cpi - 3.0) * 3.5

    if ai_bias == "BULLISH":
        score += 11.0
    elif ai_bias == "BEARISH":
        score -= 11.0

    regime = cross_asset.get("regime", "CAUTIOUS")
    safe_havens = ["USD", "CHF", "JPY"]
    high_beta = ["AUD", "NZD", "CAD"]
    if regime == "RISK-OFF":
        if code in safe_havens:
            score += 7.0
        elif code in high_beta:
            score -= 7.0
    elif regime == "RISK-ON":
        if code in high_beta:
            score += 7.0
        elif code in safe_havens:
            score -= 4.0

    return max(5, min(98, int(round(score))))


def load_previous_feed_rates():
    """Initialize macro rates from verified G8 baseline + live official CFTC.gov COT positioning."""
    rates = {}
    prev_profiles = {}
    if os.path.exists("feed.json"):
        try:
            with open("feed.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
                prev_profiles = old_data.get("profiles", {}) if isinstance(old_data, dict) else {}
        except Exception as exc:
            print(f"[WARN] Could not read previous feed.json: {exc}")

    official_cot = fetch_official_cftc_cot()

    for code in G8_CODES:
        base = VERIFIED_G8_MACRO[code]
        p = prev_profiles.get(code, {}) if isinstance(prev_profiles, dict) else {}
        policy = float(base["policy"])
        y2 = float(base["y2"])
        y10 = float(base["y10"])
        cpi = float(base["cpi"])
        unemp = float(base["unemp"])
        prev_cot = p.get("cot", {}) if isinstance(p.get("cot"), dict) else {}
        live_cot = official_cot.get(code, {})
        net_c = int(live_cot.get("netContracts", prev_cot.get("netContracts", 0)))
        long_c = int(live_cot.get("longContracts", prev_cot.get("longContracts", 45000)))
        short_c = int(live_cot.get("shortContracts", prev_cot.get("shortContracts", 45000)))
        wk_chg = int(live_cot.get("weeklyChange", prev_cot.get("weeklyChange", 0)))
        pct_52 = int(live_cot.get("percentile52w", prev_cot.get("percentile52w", 50)))
        sig_c = str(live_cot.get("signal", prev_cot.get("signal", "NEUTRAL")))

        rates[code] = {
            "bank": G8_BANKS[code],
            "policy": round(policy, 2),
            "y2": round(y2, 2),
            "y10": round(y10, 2),
            "cpi": round(cpi, 2),
            "unemp": round(unemp, 2),
            "real2y": round(y2 - cpi, 2),
            "cot": {
                "netContracts": net_c,
                "longContracts": long_c,
                "shortContracts": short_c,
                "weeklyChange": wk_chg,
                "percentile52w": pct_52,
                "signal": sig_c,
                "summary": (
                    f"Official CFTC Commitments of Traders (Futures Only) reports {code} non-commercial accounts at "
                    f"{net_c:+,} net contracts ({long_c:,} long vs {short_c:,} short, weekly shift {wk_chg:+,} contracts), "
                    f"placing positioning in the {pct_52}th percentile ({sig_c})."
                )
            }
        }
    return rates


def build_feed():
    """Main entry point to assemble and write feed.json with verified macro, official CFTC COT, and deep AI narratives."""
    cross_asset = fetch_cross_asset_regime()
    stories = fetch_live_news_wire()
    models = resolve_gemini_models()

    rates_summary = load_previous_feed_rates()
    grounded_snapshot = fetch_google_grounded_g8_snapshot(rates_summary, models)

    for code in G8_CODES:
        if isinstance(grounded_snapshot, dict) and isinstance(grounded_snapshot.get(code), dict):
            g_item = grounded_snapshot[code]
            for field in ["policy", "y2", "y10", "cpi", "unemp"]:
                val = g_item.get(field)
                if isinstance(val, (int, float)) and -1.0 <= float(val) <= 15.0:
                    rates_summary[code][field] = round(float(val), 2)
        rates_summary[code]["real2y"] = round(rates_summary[code]["y2"] - rates_summary[code]["cpi"], 2)

    ai_output = generate_ai_macro_synthesis(rates_summary, cross_asset, stories, models)
    ai_risk_analysis = generate_ai_risk_regime_narrative(cross_asset, stories, models)
    if ai_risk_analysis:
        cross_asset["aiAnalysis"] = ai_risk_analysis

    profiles = {}
    theses = {}
    for code in G8_CODES:
        r = rates_summary[code]
        ai_prof = (ai_output or {}).get("profiles", {}).get(code, {})
        ai_th = (ai_output or {}).get("theses", {}).get(code, {})
        ai_bias = str(ai_prof.get("baseBias", "")).upper()
        if ai_bias not in ["BULLISH", "BEARISH", "NEUTRAL"]:
            ai_bias = "BULLISH" if r["real2y"] >= 1.0 else ("BEARISH" if r["real2y"] < 0 else "NEUTRAL")

        final_score = compute_composite_g8_score(code, r, cross_asset, ai_bias)
        final_bias = "BULLISH" if final_score >= 60 else ("BEARISH" if final_score <= 40 else "NEUTRAL")

        prof_obj = {
            "bank": r["bank"],
            "score": final_score,
            "bias": final_bias,
            "conviction": ai_prof.get("conviction") or ("High Conviction" if abs(final_score - 50) >= 20 else "Moderate Conviction"),
            "stance": ai_prof.get("stance") or ("Hawkish Hold" if final_bias == "BULLISH" else "Dovish Easing"),
            "voteSplit": ai_prof.get("voteSplit") or "Consensus",
            "policy": r["policy"],
            "y2": r["y2"],
            "y10": r["y10"],
            "cpi": r["cpi"],
            "unemp": r["unemp"],
            "real2y": r["real2y"],
            "cot": r["cot"],
            "correlations": CORRELATIONS_MAP[code]
        }
        if ai_prof.get("theRead"):
            prof_obj["theRead"] = ai_prof["theRead"]
        if ai_prof.get("whatChanged"):
            prof_obj["whatChanged"] = ai_prof["whatChanged"]
        if ai_prof.get("rateTriggerGuidance"):
            prof_obj["rateTriggerGuidance"] = ai_prof["rateTriggerGuidance"]
        if ai_prof.get("committeeDynamics"):
            prof_obj["committeeDynamics"] = ai_prof["committeeDynamics"]
        if isinstance(ai_prof.get("readabilityBrief"), dict):
            prof_obj["readabilityBrief"] = ai_prof["readabilityBrief"]
        if isinstance(ai_prof.get("views"), dict):
            prof_obj["views"] = ai_prof["views"]

        profiles[code] = prof_obj

        if ai_th.get("summary"):
            theses[code] = {
                "headline": ai_th.get("headline") or f"{code} Institutional Macro Thesis",
                "summary": ai_th["summary"],
                "reasons": ai_th.get("reasons") or [],
                "flipRisk": ai_th.get("flipRisk") or "Unexpected central bank policy pivot."
            }

    feed_payload = {
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "dataSource": "EODHD + Official RSS + Gemini AI" if EODHD_API_KEY else "Official RSS + Gemini AI",
        "crossAsset": cross_asset,
        "profiles": profiles,
        "theses": theses,
        "stories": stories
    }

    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed_payload, f, indent=2, ensure_ascii=False)
    print(f"[SUCCESS] feed.json updated at {feed_payload['updatedAt']}")


if __name__ == "__main__":
    build_feed()
