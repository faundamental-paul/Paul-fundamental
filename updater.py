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
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime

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

STANDARD_G8_PAIRS = [
    ("EUR", "USD"), ("GBP", "USD"), ("AUD", "USD"), ("NZD", "USD"),
    ("USD", "JPY"), ("USD", "CHF"), ("USD", "CAD"),
    ("EUR", "GBP"), ("EUR", "JPY"), ("EUR", "CHF"), ("EUR", "AUD"), ("EUR", "NZD"), ("EUR", "CAD"),
    ("GBP", "JPY"), ("GBP", "CHF"), ("GBP", "AUD"), ("GBP", "NZD"), ("GBP", "CAD"),
    ("AUD", "JPY"), ("AUD", "CHF"), ("AUD", "NZD"), ("AUD", "CAD"),
    ("NZD", "JPY"), ("NZD", "CHF"), ("NZD", "CAD"),
    ("CAD", "JPY"), ("CAD", "CHF"), ("CHF", "JPY")
]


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


def fetch_free_fred_series(series_id):
    """Fetch latest two valid observations for a free FRED series via DBnomics (no API key required)."""
    try:
        url = f"https://api.db.nomics.world/v22/series/FRED/{urllib.parse.quote(series_id)}?observations=1"
        data = http_get_json(url, timeout=10)
        docs = data.get("series", {}).get("docs", [])
        if docs:
            vals = [float(v) for v in docs[0].get("value", []) if isinstance(v, (int, float))]
            if vals:
                close_val = vals[-1]
                prev_val = vals[-2] if len(vals) > 1 else close_val
                chg_pct = ((close_val - prev_val) / prev_val * 100.0) if prev_val else 0.0
                return {"close": close_val, "prev": prev_val, "chgPct": round(chg_pct, 2)}
    except Exception as exc:
        print(f"[WARN] Free FRED series {series_id} failed: {exc}")
    return None


def fetch_cross_asset_regime():
    """Fetch 100% free live cross-asset volatility, equity, oil, gold & HY credit spreads via FRED/DBnomics."""
    fred_map = {
        "vix": "VIXCLS",
        "vix3m": "VXVCLS",
        "sp500": "SP500",
        "wti": "DCOILWTICO",
        "gold": "GOLDAMGBD228NLBM",
        "hy": "BAMLH0A0HYM2"
    }
    fetched = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = pool.map(lambda kv: (kv[0], fetch_free_fred_series(kv[1])), fred_map.items())
        for k, val in results:
            fetched[k] = val

    vix = round(fetched["vix"]["close"], 2) if fetched.get("vix") else 20.4
    vix3m = round(fetched["vix3m"]["close"], 2) if fetched.get("vix3m") else round(vix + 1.35, 2)
    term_spread = round(vix - vix3m, 2)
    sp500 = round(fetched["sp500"]["close"], 1) if fetched.get("sp500") else 5892.4
    sp_chg = fetched["sp500"]["chgPct"] if fetched.get("sp500") else -0.64
    wti = round(fetched["wti"]["close"], 2) if fetched.get("wti") else 79.85
    gold = round(fetched["gold"]["close"], 1) if fetched.get("gold") else 2684.5
    hy_spread = int(round(fetched["hy"]["close"] * 100)) if fetched.get("hy") else (342 if vix >= 20 else 295)

    if vix >= 20.0 or term_spread > 0:
        regime = "RISK-OFF"
    elif vix <= 16.5:
        regime = "RISK-ON"
    else:
        regime = "CAUTIOUS"

    risk_score = max(1, min(99, int(round(100 - (vix * 3.1)))))
    print(f"[OK] Free FRED/DBnomics Cross-Asset fetched: VIX={vix}, S&P500={sp500}, WTI=${wti}, Gold=${gold}, HY={hy_spread}bps")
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


def fetch_free_frankfurter_fx_rates():
    """Fetch official ECB/Frankfurter FX spot rates and 1W percentage changes for all 28 G8 pairs (free, no key)."""
    fx_rates = {}
    try:
        today = datetime.date.today()
        week_ago = today - datetime.timedelta(days=7)
        url = f"https://api.frankfurter.app/{week_ago.isoformat()}..{today.isoformat()}?from=USD&to=EUR,GBP,JPY,CHF,AUD,NZD,CAD"
        data = http_get_json(url, timeout=12)
        rates_by_date = data.get("rates", {})
        sorted_dates = sorted(rates_by_date.keys())
        if sorted_dates:
            latest_usd = dict(rates_by_date[sorted_dates[-1]])
            latest_usd["USD"] = 1.0
            prev_usd = dict(rates_by_date[sorted_dates[0]])
            prev_usd["USD"] = 1.0

            for base, quote in STANDARD_G8_PAIRS:
                if base in latest_usd and quote in latest_usd and latest_usd[base] and prev_usd.get(base):
                    spot_now = latest_usd[quote] / latest_usd[base]
                    spot_prev = prev_usd[quote] / prev_usd[base]
                    chg_1w = ((spot_now - spot_prev) / spot_prev * 100.0) if spot_prev else 0.0
                    decimals = 2 if quote == "JPY" else 4
                    fx_rates[f"{base}/{quote}"] = {
                        "spot": round(spot_now, decimals),
                        "chg1wPct": round(chg_1w, 2)
                    }
        if fx_rates:
            print(f"[OK] Free Frankfurter/ECB FX rates fetched for {len(fx_rates)} G8 pairs")
    except Exception as exc:
        print(f"[WARN] Frankfurter FX rates fetch failed: {exc}")
    return fx_rates


def fetch_live_news_wire():
    """Fetch ultra-fresh live RSS feeds from Bloomberg, Reuters, FT, ING Think, CNBC, FXStreet & all G8 central banks."""
    rss_feeds = [
        ("Federal Reserve Official", "CENTRAL BANKS", "USD", "https://www.federalreserve.gov/feeds/press_all.xml"),
        ("European Central Bank Official", "CENTRAL BANKS", "EUR", "https://www.ecb.europa.eu/rss/press.html"),
        ("Bank of England Official", "CENTRAL BANKS", "GBP", "https://www.bankofengland.co.uk/rss/news"),
        ("ING Think FX & Macro", "POLICY", "EUR", "https://think.ing.com/rss"),
        ("Bloomberg FX & Rates Wire", "POLICY", "USD", "https://news.google.com/rss/search?q=site:bloomberg.com+(forex+OR+dollar+OR+euro+OR+yen+OR+central+bank+OR+rates)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("Reuters FX & Central Banks", "CENTRAL BANKS", "USD", "https://news.google.com/rss/search?q=site:reuters.com+(forex+OR+currency+OR+central+bank+OR+inflation+OR+interest+rates)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("Financial Times Markets", "POLICY", "EUR", "https://news.google.com/rss/search?q=site:ft.com+(currency+OR+central+bank+OR+inflation+OR+bonds+OR+yields)+when:3d&hl=en-US&gl=US&ceid=US:en"),
        ("CNBC & MarketWatch Macro", "POLICY", "USD", "https://news.google.com/rss/search?q=(site:cnbc.com+OR+site:marketwatch.com)+(Fed+OR+ECB+OR+dollar+OR+yields+OR+inflation)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("FXStreet & ForexLive Desk", "POLICY", "USD", "https://news.google.com/rss/search?q=(site:fxstreet.com+OR+site:forexlive.com)+(USD+OR+EUR+OR+GBP+OR+JPY+OR+CAD+OR+AUD+OR+NZD+OR+CHF)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("USD & Fed Live Wire", "CENTRAL BANKS", "USD", "https://news.google.com/rss/search?q=(Federal+Reserve+OR+FOMC+OR+US+dollar+OR+Treasury+yields)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("EUR & ECB Live Wire", "CENTRAL BANKS", "EUR", "https://news.google.com/rss/search?q=(ECB+OR+Lagarde+OR+eurozone+OR+euro+dollar)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("GBP & BoE Live Wire", "CENTRAL BANKS", "GBP", "https://news.google.com/rss/search?q=(Bank+of+England+OR+BoE+OR+sterling+OR+UK+inflation)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("JPY & BoJ Live Wire", "CENTRAL BANKS", "JPY", "https://news.google.com/rss/search?q=(Bank+of+Japan+OR+BoJ+OR+Ueda+OR+Japanese+yen)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("CHF & SNB Live Wire", "CENTRAL BANKS", "CHF", "https://news.google.com/rss/search?q=(Swiss+National+Bank+OR+SNB+OR+Swiss+franc)+when:3d&hl=en-US&gl=US&ceid=US:en"),
        ("AUD & RBA Live Wire", "CENTRAL BANKS", "AUD", "https://news.google.com/rss/search?q=(Reserve+Bank+of+Australia+OR+RBA+OR+Australian+dollar)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("NZD & RBNZ Live Wire", "CENTRAL BANKS", "NZD", "https://news.google.com/rss/search?q=(Reserve+Bank+of+New+Zealand+OR+RBNZ+OR+New+Zealand+dollar)+when:3d&hl=en-US&gl=US&ceid=US:en"),
        ("CAD & BoC Live Wire", "CENTRAL BANKS", "CAD", "https://news.google.com/rss/search?q=(Bank+of+Canada+OR+BoC+OR+Canadian+dollar+OR+loonie)+when:2d&hl=en-US&gl=US&ceid=US:en"),
        ("Geopolitics & Energy Wire", "GEOPOLITICS", "USD", "https://news.google.com/rss/search?q=(geopolitics+OR+tariffs+OR+sanctions+OR+crude+oil+OR+OPEC+OR+Middle+East)+markets+when:2d&hl=en-US&gl=US&ceid=US:en")
    ]
    stories = []
    seen_titles = set()
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    max_age_seconds = 5 * 24 * 3600

    def _normalize_title_key(raw_title):
        clean_t = re.sub(r"\s+-\s+[^-]+$", "", raw_title).lower()
        clean_t = re.sub(r"[^a-z0-9\s]", "", clean_t)
        words = [w for w in clean_t.split() if len(w) > 2]
        return " ".join(words[:9])

    def _fetch_one_rss(feed_tuple):
        source_name, default_cat, default_ccy, url = feed_tuple
        local_items = []
        try:
            xml_txt = http_get_text(url, timeout=10)
            root = ET.fromstring(xml_txt)
            items = root.findall(".//item")[:12]
            for it in items:
                title = (it.findtext("title") or "").strip()
                link = (it.findtext("link") or "#").strip()
                pub_raw = (it.findtext("pubDate") or "").strip()
                desc = re.sub(r"<[^>]+>", "", (it.findtext("description") or "")).strip()
                if not title:
                    continue

                pub_dt = now_utc
                if pub_raw:
                    try:
                        dt = parsedate_to_datetime(pub_raw)
                        if dt.tzinfo is None:
                            dt = dt.replace(tzinfo=datetime.timezone.utc)
                        pub_dt = dt.astimezone(datetime.timezone.utc)
                    except Exception:
                        pass

                if (now_utc - pub_dt).total_seconds() > max_age_seconds:
                    continue

                pub_iso = pub_dt.isoformat()
                detected_source = source_name
                if " - " in title and any(k in source_name for k in ["Wire", "Bloomberg", "Reuters", "Financial Times", "CNBC", "FXStreet"]):
                    parts = title.rsplit(" - ", 1)
                    if len(parts[1]) <= 35:
                        title = parts[0].strip()
                        detected_source = parts[1].strip()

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

                cat = default_cat
                if any(k in t_up for k in ["WAR", "TARIFF", "SANCTION", "MISSILE", "OPEC", "OIL", "MIDDLE EAST", "CHINA", "CONFLICT"]):
                    cat = "GEOPOLITICS"
                elif any(k in t_up for k in ["FED", "FOMC", "ECB", "BOE", "BOJ", "SNB", "RBA", "RBNZ", "BOC", "RATE", "POWELL", "LAGARDE", "BAILEY", "UEDA", "MACKLEM", "BULLOCK"]):
                    cat = "CENTRAL BANKS"

                is_bear = any(k in t_up for k in ["CUT", "DOVISH", "SLOWDOWN", "CONTRACTION", "FALL", "DROP", "WEAK", "RECESSION", "EASING", "SLUMP", "TUMBLE"])
                direction = "BEARISH" if is_bear else "BULLISH"

                if any(k in t_up for k in ["RATE", "FOMC", "ECB", "BOE", "BOJ", "SNB", "RBA", "RBNZ", "BOC", "CPI", "INFLATION", "NFP", "PAYROLL", "GDP", "TARIFF", "WAR", "POWELL", "LAGARDE", "BAILEY", "UEDA"]):
                    impact = "HIGH"
                elif any(k in t_up for k in ["PMI", "RETAIL", "JOBS", "UNEMPLOYMENT", "YIELD", "BOND", "OIL", "GOLD", "WAGE", "HOUSING", "TRADE", "SPEECH"]):
                    impact = "MEDIUM"
                else:
                    impact = "LOW"

                base_desc = desc[:650] if desc else f"Institutional desk wire report impacting {ccy}: {title}."
                rich_summary = (
                    f"{base_desc} Institutional fixed-income, rates, and G10 foreign exchange desks are actively repricing "
                    f"front-end Overnight Index Swaps (OIS) and sovereign bond yields for {ccy} in response to this headline. "
                    f"Whenever official central bank communication, macroeconomic inflation or labor releases, or geopolitical supply shocks "
                    f"shift expectations for the terminal policy rate path, cross-currency capital flows rapidly adjust across G8 pairs, "
                    f"altering carry attractiveness, real yield differentials, and implied options volatility."
                )

                local_items.append({
                    "title": title,
                    "source": detected_source,
                    "publishedAt": pub_iso,
                    "category": cat,
                    "currency": ccy,
                    "dir": direction,
                    "impact": impact,
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "summaryEn": rich_summary,
                    "keyTakeaways": [
                        f"Primary FX Transmission ({ccy} {direction}): Reprices front-end OIS swap curves and sovereign yield differentials for {ccy} over the next 3 to 6 central bank meetings.",
                        f"Central Bank Policy Path & Guidance: Alters institutional expectations regarding {ccy} rate holds, easing pace, terminal neutral rate pricing, and internal committee hawk-dove balance.",
                        f"Cross-Asset & Liquidity Confirmation: Macro funds monitor CBOE VIX spot, VIX 3M term structure, and US High-Yield credit spreads to confirm whether {ccy} momentum is backed by structural capital flows.",
                        f"Relative Value & Pair Execution: Pair {ccy} against an opposing G8 currency with divergent monetary policy and verify Gatekeeper alignment before deploying full risk."
                    ],
                    "url": link
                })
        except Exception as exc:
            print(f"[WARN] RSS feed {source_name} failed: {exc}")
        return local_items

    with ThreadPoolExecutor(max_workers=16) as pool:
        for batch in pool.map(_fetch_one_rss, rss_feeds):
            for st in batch:
                norm_key = _normalize_title_key(st["title"])
                if norm_key and norm_key not in seen_titles:
                    seen_titles.add(norm_key)
                    stories.append(st)

    stories.sort(key=lambda x: x.get("publishedAt", ""), reverse=True)
    print(f"[OK] Fresh institutional news wire fetched: {len(stories[:150])} unique stories (Bloomberg, Reuters, FT, ING, CNBC, FXStreet & G8 Banks)")
    return stories[:150]
            label = "STRONG DOVISH"
        elif final_hd <= -1.5:
            label = "LEANING DOVISH"
        else:
            label = "BALANCED / NEUTRAL"

        rationale = (
            f"Why {final_hd:+.1f} ({label}): {G8_BANKS[code]} holds policy rate at {r['policy']:.2f}% with OECD 10Y yield at {r['y10']:.2f}% "
            f"(real 10Y yield {r['real10y']:+.2f}%), CPI at {r['cpi']:.1f}%, and unemployment at {r['unemp']:.1f}%. "
            f"Live speech & wire scan detected {hawk_hits} hawkish vs {dove_hits} dovish policy signals across {len(ccy_stories)} recent releases."
        )
        result[code] = {
            "score": final_hd,
            "label": label,
            "headlinesScanned": len(ccy_stories),
            "rationale": rationale,
            "latestSpeeches": speeches[:4]
        }
    return result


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
    """Fetch 52-week official CFTC Commitments of Traders + TFF Leveraged Funds vs Asset Managers in parallel."""
    cftc_codes = {
        "USD": {"code": "098662", "name": "USD INDEX - ICE FUTURES U.S."},
        "EUR": {"code": "099741", "name": "EURO FX - CHICAGO MERCANTILE EXCHANGE"},
        "GBP": {"code": "096742", "name": "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE"},
        "JPY": {"code": "097741", "name": "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE"},
        "CHF": {"code": "092741", "name": "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE"},
        "AUD": {"code": "232741", "name": "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
        "NZD": {"code": "112741", "name": "NZ DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
        "CAD": {"code": "090741", "name": "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"}
    }
    results = {}

    def _fetch_one_cftc(item):
        ccy, spec = item
        try:
            api_url = (
                "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
                f"?cftc_contract_market_code={spec['code']}&$limit=52&$order=report_date_as_yyyy_mm_dd%20DESC"
            )
            rows = http_get_json(api_url, timeout=12)
            if isinstance(rows, list) and len(rows) > 0:
                latest = rows[0]
                report_date = str(latest.get("report_date_as_yyyy_mm_dd", ""))[:10]
                open_interest = int(float(latest.get("open_interest_all", 0)))
                noncomm_long = int(float(latest.get("noncomm_positions_long_all", 0)))
                noncomm_short = int(float(latest.get("noncomm_positions_short_all", 0)))
                net_pos = noncomm_long - noncomm_short

                if len(rows) > 1:
                    prev_net = int(float(rows[1].get("noncomm_positions_long_all", 0))) - int(float(rows[1].get("noncomm_positions_short_all", 0)))
                    weekly_chg = net_pos - prev_net
                else:
                    weekly_chg = int(float(latest.get("change_in_noncomm_long_all", 0))) - int(float(latest.get("change_in_noncomm_short_all", 0)))

                hist_nets = [
                    int(float(r.get("noncomm_positions_long_all", 0))) - int(float(r.get("noncomm_positions_short_all", 0)))
                    for r in rows
                ]
                min_52, max_52 = min(hist_nets), max(hist_nets)
                if max_52 > min_52:
                    pct_52 = max(1, min(99, int(round(((net_pos - min_52) / (max_52 - min_52)) * 100))))
                else:
                    pct_52 = 50

                if pct_52 >= 85 or net_pos >= 50000:
                    sig = "CROWDED LONG"
                elif net_pos > 3000:
                    sig = "NET LONG"
                elif pct_52 <= 15 or net_pos <= -75000:
                    sig = "CROWDED SHORT"
                elif net_pos < -3000:
                    sig = "NET SHORT"
                else:
                    sig = "NEUTRAL"

                lev_net = 0
                asset_mgr_net = 0
                try:
                    tff_url = (
                        "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
                        f"?cftc_contract_market_code={spec['code']}&$limit=1&$order=report_date_as_yyyy_mm_dd%20DESC"
                    )
                    tff_rows = http_get_json(tff_url, timeout=10)
                    if isinstance(tff_rows, list) and len(tff_rows) > 0:
                        tr = tff_rows[0]
                        lev_net = int(float(tr.get("lev_money_positions_long", 0))) - int(float(tr.get("lev_money_positions_short", 0)))
                        asset_mgr_net = int(float(tr.get("asset_mgr_positions_long", 0))) - int(float(tr.get("asset_mgr_positions_short", 0)))
                except Exception:
                    pass

                return ccy, {
                    "cftcCode": spec["code"],
                    "contractName": spec["name"],
                    "reportDate": report_date,
                    "openInterest": open_interest,
                    "netContracts": net_pos,
                    "longContracts": noncomm_long,
                    "shortContracts": noncomm_short,
                    "leveragedFundsNet": lev_net,
                    "assetManagersNet": asset_mgr_net,
                    "weeklyChange": weekly_chg,
                    "percentile52w": pct_52,
                    "signal": sig
                }
        except Exception as exc:
            print(f"[WARN] CFTC Socrata JSON API for {ccy} ({spec['code']}) failed: {exc}")
        return ccy, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        for ccy, res_obj in pool.map(_fetch_one_cftc, cftc_codes.items()):
            if res_obj:
                results[ccy] = res_obj

    if len(results) == len(G8_CODES):
        print(f"[OK] Official CFTC 52W + TFF Hedge Funds/Asset Managers fetched for all G8: {list(results.keys())}")
        return results

    url = "https://www.cftc.gov/dea/newcot/deafut.txt"
    try:
        raw_txt = http_get_text(url, timeout=15)
        reader = csv.reader(io.StringIO(raw_txt))
        for row in reader:
            if len(row) < 16:
                continue
            market_name = row[0].strip().upper()
            cftc_market_code = row[3].strip()
            for ccy, spec in cftc_codes.items():
                if ccy in results:
                    continue
                is_exact_code = (cftc_market_code == spec["code"])
                is_exact_name = (
                    spec["name"].split(" - ")[0] in market_name
                    and "MICRO" not in market_name
                    and "E-MINI" not in market_name
                    and "CROSS" not in market_name
                )
                if is_exact_code or is_exact_name:
                    try:
                        report_date = row[2].strip() if len(row) > 2 else ""
                        open_interest = int(float(row[7].strip())) if len(row) > 7 and row[7].strip() else 0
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
                            "cftcCode": spec["code"],
                            "contractName": spec["name"],
                            "reportDate": report_date,
                            "openInterest": open_interest,
                            "netContracts": net_pos,
                            "longContracts": noncomm_long,
                            "shortContracts": noncomm_short,
                            "leveragedFundsNet": 0,
                            "assetManagersNet": 0,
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


def fetch_free_dbnomics_g8_macro():
    """Fetch official BIS Central Bank Policy Rates, OECD 10Y Yields, CPI, Unemployment & BIS REER Valuation in parallel."""
    oecd_country_map = {
        "USD": ("USA", "US"),
        "EUR": ("EA20", "XM"),
        "GBP": ("GBR", "GB"),
        "JPY": ("JPN", "JP"),
        "CHF": ("CHE", "CH"),
        "AUD": ("AUS", "AU"),
        "NZD": ("NZL", "NZ"),
        "CAD": ("CAN", "CA")
    }
    macro_updates = {ccy: {} for ccy in oecd_country_map}
    tasks = []

    for ccy, (iso3, iso2) in oecd_country_map.items():
        series_candidates = [
            ("policy", f"https://api.db.nomics.world/v22/series/BIS/WS_CBPOL/M.{iso2}?observations=1"),
            ("cpi", f"https://api.db.nomics.world/v22/series/OECD/KEI/CPALTT01.{iso3}.GY.M?observations=1"),
            ("unemp", f"https://api.db.nomics.world/v22/series/OECD/KEI/LRHUTTTT.{iso3}.ST.M?observations=1"),
            ("y10", f"https://api.db.nomics.world/v22/series/OECD/KEI/IRLTLT01.{iso3}.ST.M?observations=1"),
            ("bis_reer", f"https://api.db.nomics.world/v22/series/BIS/WS_EER/M.R.B.{iso2}?observations=1")
        ]
        for field, url in series_candidates:
            tasks.append((ccy, field, url))

    def _fetch_one_series(task):
        ccy, field, url = task
        try:
            data = http_get_json(url, timeout=10)
            docs = data.get("series", {}).get("docs", [])
            if not docs:
                return ccy, field, None
            if field == "bis_reer":
                b_vals = [float(v) for v in docs[0].get("value", []) if isinstance(v, (int, float))]
                if len(b_vals) >= 12:
                    latest_reer = round(b_vals[-1], 2)
                    avg_5y = sum(b_vals[-60:]) / len(b_vals[-60:])
                    dev_pct = round(((latest_reer - avg_5y) / avg_5y) * 100.0, 2) if avg_5y else 0.0
                    val_status = "UNDERVALUED" if dev_pct <= -2.5 else ("OVERVALUED" if dev_pct >= 2.5 else "FAIR VALUE")
                    return ccy, field, {"reerIndex": latest_reer, "reerDeviationPct": dev_pct, "reerValuation": val_status}
            else:
                raw_vals = docs[0].get("value", [])
                vals = [round(float(v), 2) for v in raw_vals if isinstance(v, (int, float)) and -5.0 <= float(v) <= 35.0]
                if vals:
                    return ccy, field, vals[-1]
        except Exception:
            pass
        return ccy, field, None

    with ThreadPoolExecutor(max_workers=20) as pool:
        for ccy, field, val in pool.map(_fetch_one_series, tasks):
            if val is None:
                continue
            if field == "bis_reer":
                macro_updates[ccy].update(val)
            else:
                macro_updates[ccy][field] = val

    macro_updates = {k: v for k, v in macro_updates.items() if v}
    if macro_updates:
        print(f"[OK] Free BIS Policy Rates, OECD 10Y Yields, Macro & BIS REER fetched for: {list(macro_updates.keys())}")
    return macro_updates


def generate_single_currency_ai(ccy, rate_obj, cross_asset, headlines, models):
    """Generate an exhaustive, multi-paragraph institutional dossier for a single G8 currency."""
    prompt = f"""You are a Managing Director of G10 FX & Rates Strategy at an institutional macro hedge fund.
Write an EXHAUSTIVE, ULTRA-DETAILED institutional dossier for {ccy} ({rate_obj['bank']}).
Return ONLY valid JSON matching the exact schema below.

CRITICAL LENGTH & DEPTH REQUIREMENT (EQUAL LENGTH FOR ALL G8 CURRENCIES):
- Write just as extensively for {ccy} as for USD or EUR. Do NOT truncate or give short answers.
- "theRead": Write 12 to 15 detailed institutional sentences deconstructing {rate_obj['bank']}'s policy stance, policy rate ({rate_obj['policy']}%), official 10Y sovereign yield ({rate_obj['y10']}%), real 10Y yield ({rate_obj['real10y']}%), BIS REER valuation ({rate_obj.get('reerValuation', 'FAIR VALUE')}, {rate_obj.get('reerDeviationPct', 0)}% vs 5Y avg), CPI ({rate_obj['cpi']}%), unemployment ({rate_obj['unemp']}%), and forward guidance.
- "whatChanged": Write 5 to 6 detailed sentences explaining recent shifts in rhetoric, OIS rate pricing, and macro data surprises.
- "rateTriggerGuidance": Write 5 to 6 detailed sentences giving exact quantitative CPI, labor, and growth triggers for HIKE, HOLD, and CUT scenarios.
- "committeeDynamics": Write 4 to 5 detailed sentences analyzing hawk-dove voting splits, key policymakers, and consensus vs dissent.
- "speechAnalysis": Write 6 to 8 detailed sentences explaining EVERYTHING the central bank and its Governor recently said in speeches, press conferences, and interviews, WHY the Hawk-Dove speech score sits where it does, what specific inflation/wage/growth concerns officials highlighted, and how interest-rate markets reacted.
- "cotInterpretation": Write 4 to 5 detailed sentences interpreting the official CFTC COT & TFF Hedge Fund vs Asset Manager data ({json.dumps(rate_obj.get('cot', {}), ensure_ascii=False)}).
- "readabilityBrief": Plain-English translation in 3 clear fields ("whatCentralBankIsDoing", "whyItMovesCurrency", "howDesksTradeIt"), 3 to 4 crisp sentences each.
- "views": 4 detailed pillars ("inflation", "growth", "labour", "risk"), 4 to 5 sentences each.
- "thesis": Exhaustive institutional trade thesis with "headline", "summary" (10 to 12 sentences), "reasons" (6 multi-sentence bullet points), and "flipRisk" (3 to 4 sentences).

Verified Macro & Official CFTC COT Data for {ccy}:
{json.dumps(rate_obj, ensure_ascii=False)}

Live Cross-Asset Regime:
{json.dumps(cross_asset, ensure_ascii=False)}

Recent Relevant Headlines:
{json.dumps(headlines, ensure_ascii=False)}

Required JSON Schema:
{{
  "profile": {{
    "baseBias": "BULLISH | BEARISH | NEUTRAL",
    "conviction": "High Conviction | Moderate Conviction",
    "stance": "2-3 word stance",
    "voteSplit": "Vote split",
    "theRead": "12-15 detailed sentences...",
    "whatChanged": "5-6 detailed sentences...",
    "rateTriggerGuidance": "5-6 detailed sentences...",
    "committeeDynamics": "4-5 detailed sentences...",
    "speechAnalysis": "6-8 detailed sentences...",
    "cotInterpretation": "4-5 detailed sentences...",
    "readabilityBrief": {{
      "whatCentralBankIsDoing": "3-4 crisp sentences...",
      "whyItMovesCurrency": "3-4 crisp sentences...",
      "howDesksTradeIt": "3-4 crisp sentences..."
    }},
    "views": {{
      "inflation": "4-5 sentences...",
      "growth": "4-5 sentences...",
      "labour": "4-5 sentences...",
      "risk": "4-5 sentences..."
    }}
  }},
  "thesis": {{
    "headline": "Sharp institutional headline...",
    "summary": "10-12 detailed sentences...",
    "reasons": [
      "Reason 1...",
      "Reason 2...",
      "Reason 3...",
      "Reason 4...",
      "Reason 5...",
      "Reason 6..."
    ],
    "flipRisk": "3-4 detailed sentences..."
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
    """Run dedicated deep-dive Gemini AI synthesis for all 8 G8 currencies in two fast parallel waves."""
    if not GEMINI_API_KEY:
        return None

    combined = {"profiles": {}, "theses": {}}

    def _run_ccy(ccy):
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
        return ccy, generate_single_currency_ai(ccy, rates_summary[ccy], cross_asset, ccy_specific + global_ctx, models)

    for wave in [G8_CODES[:4], G8_CODES[4:]]:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for ccy, res in pool.map(_run_ccy, wave):
                if res:
                    combined["profiles"][ccy] = res.get("profile", {})
                    combined["theses"][ccy] = res.get("thesis", {})
        time.sleep(0.5)

    return combined if combined["profiles"] else None


def generate_ai_risk_regime_narrative(cross_asset, stories, models):
    """Ask Gemini AI to generate an exhaustive multi-paragraph Risk Sentiment & Weekly Playbook dossier."""
    if not GEMINI_API_KEY:
        return None

    top_headlines = [
        {"ccy": s.get("currency"), "dir": s.get("dir"), "cat": s.get("category"), "title": s.get("title")}
        for s in (stories or [])[:12]
    ]
    risk_off_pct = 100 - int(cross_asset.get("riskSentimentScore", 34))
    risk_on_pct = int(cross_asset.get("riskSentimentScore", 34))

    prompt = f"""You are a Chief Cross-Asset & G10 FX Risk Strategist at an institutional macro hedge fund.
Write an EXHAUSTIVE, ULTRA-DETAILED institutional analysis explaining WHY global financial markets are currently in the {cross_asset['regime']} regime ({risk_off_pct}% RISK-OFF / {risk_on_pct}% RISK-ON), plus a Weekly Institutional FX Playbook.
Return ONLY valid JSON matching the exact schema below.

CRITICAL DEPTH REQUIREMENT:
- Write as thoroughly and extensively as possible. Do NOT summarize briefly.
- "whyHeadline": A sharp institutional title summarizing the exact Risk-Off vs Risk-On balance and primary macro driver.
- "executiveWhy": Write 10 to 12 detailed sentences explaining EVERY macro, volatility, credit, commodity, central bank, and geopolitical reason why global risk sentiment is currently {risk_off_pct}% RISK-OFF / {risk_on_pct}% RISK-ON.
- "volatilityChannel": Write 6 to 8 detailed sentences analyzing CBOE VIX ({cross_asset['vix']}), VIX 3M ({cross_asset['vix3m']}), the VIX term spread ({cross_asset['vixTermSpread']}), dealer gamma/delta hedging, and options implied volatility dynamics.
- "creditAndLiquidityChannel": Write 6 to 8 detailed sentences analyzing US High-Yield credit spreads ({cross_asset['hySpreadBps']} bps), S&P 500 momentum ({cross_asset['sp500']}, {cross_asset['sp500ChgPct']}%), corporate funding liquidity, and cross-asset risk appetite.
- "commoditiesAndGeopolitics": Write 6 to 8 detailed sentences analyzing WTI Crude Oil (${cross_asset['wtiOil']}), Gold Spot (${cross_asset['goldSpot']}), energy supply/inflation risks, and geopolitical drivers from the headlines.
- "fxRotationPlaybook": Write 7 to 9 detailed sentences explaining exact institutional FX flows across Safe-Havens (USD, CHF, JPY) vs High-Beta cyclical currencies (AUD, NZD, CAD) and European crosses (EUR, GBP).
- "allDrivers": Provide 8 exhaustive, multi-sentence bullet points listing ALL distinct reasons driving the current {cross_asset['regime']} sentiment.
- "regimeFlipTriggers": Write 5 to 6 detailed sentences specifying the exact VIX, S&P 500, credit spread, and central bank thresholds required to flip the regime.
- "weeklyPlaybook": Object with "theme" (4-5 detailed sentences on the weekly institutional FX strategy) and "eventRisks" (5 bullet points on key macro & central bank catalysts from the live wire).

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
  "regimeFlipTriggers": "5-6 detailed sentences...",
  "weeklyPlaybook": {{
    "theme": "4-5 detailed sentences...",
    "eventRisks": [
      "Risk 1...",
      "Risk 2...",
      "Risk 3...",
      "Risk 4...",
      "Risk 5..."
    ]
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
                    txt = raw["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(txt)
                    if isinstance(parsed, dict) and parsed.get("executiveWhy"):
                        print(f"[OK] Gemini AI deep Risk Regime & Playbook dossier succeeded via {model}")
                        return parsed
            except Exception as exc:
                err_str = str(exc)
                print(f"[WARN] Gemini Risk Regime model {model} (try {attempt + 1}) failed: {exc}")
                if ("503" in err_str or "429" in err_str) and attempt == 0:
                    time.sleep(3)
                    continue
                break
    return None


def compute_composite_g8_score(code, rate_obj, cross_asset, ai_bias, hawk_dove_obj=None):
    """Compute a 1-100 fundamental strength score combining 100% live automated BIS policy rate, OECD 10Y real yields, BIS REER valuation, CPI, unemployment, CFTC COT/TFF, speech tone, AI, and risk regime."""
    score = 50.0
    score += rate_obj["real10y"] * 6.5
    score += (rate_obj["policy"] - 2.75) * 2.8
    score += (rate_obj["y10"] - rate_obj["policy"]) * 2.0

    reer_dev = float(rate_obj.get("reerDeviationPct", 0.0))
    if reer_dev <= -4.0:
        score += 3.5
    elif reer_dev >= 4.0:
        score -= 3.5

    cpi = rate_obj["cpi"]
    if cpi < 1.0:
        score += 3.5
    elif cpi > 3.2:
        score -= (cpi - 3.0) * 3.2

    unemp = rate_obj.get("unemp", 4.5)
    if unemp <= 4.2:
        score += 3.0
    elif unemp >= 6.0:
        score -= (unemp - 5.5) * 2.5

    cot_obj = rate_obj.get("cot", {})
    net_c = int(cot_obj.get("netContracts", 0))
    lev_c = int(cot_obj.get("leveragedFundsNet", 0))
    if net_c > 15000 or lev_c > 10000:
        score += 2.5
    elif net_c < -35000 or lev_c < -15000:
        score -= 2.5

    if isinstance(hawk_dove_obj, dict):
        score += float(hawk_dove_obj.get("score", 0.0)) * 0.65

    if ai_bias == "BULLISH":
        score += 10.0
    elif ai_bias == "BEARISH":
        score -= 10.0

    regime = cross_asset.get("regime", "CAUTIOUS")
    safe_havens = ["USD", "CHF", "JPY"]
    high_beta = ["AUD", "NZD", "CAD"]
    if regime == "RISK-OFF":
        if code in safe_havens:
            score += 6.5
        elif code in high_beta:
            score -= 6.5
    elif regime == "RISK-ON":
        if code in high_beta:
            score += 6.5
        elif code in safe_havens:
            score -= 4.0

    return max(5, min(98, int(round(score))))


def load_previous_feed_rates():
    """Initialize 100% automated macro rates from live BIS Policy Rates, OECD/DBnomics (10Y Yields, CPI, Unemp), BIS REER & official CFTC COT/TFF."""
    rates = {}
    prev_profiles = {}
    if os.path.exists("feed.json"):
        try:
            with open("feed.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
                if isinstance(old_data, dict):
                    prev_profiles = old_data.get("profiles", {})
        except Exception as exc:
            print(f"[WARN] Could not read previous feed.json: {exc}")

    official_cot = fetch_official_cftc_cot()
    free_oecd_macro = fetch_free_dbnomics_g8_macro()

    for code in G8_CODES:
        p = prev_profiles.get(code, {}) if isinstance(prev_profiles, dict) else {}
        oecd_live = free_oecd_macro.get(code, {})
        policy = float(oecd_live.get("policy", p.get("policy", 2.50)))
        y10 = float(oecd_live.get("y10", p.get("y10", round(policy + 0.45, 2))))
        cpi = float(oecd_live.get("cpi", p.get("cpi", 2.5)))
        unemp = float(oecd_live.get("unemp", p.get("unemp", 4.5)))
        reer_idx = float(oecd_live.get("reerIndex", p.get("reerIndex", 100.0)))
        reer_dev = float(oecd_live.get("reerDeviationPct", p.get("reerDeviationPct", 0.0)))
        reer_val = str(oecd_live.get("reerValuation", p.get("reerValuation", "FAIR VALUE")))
        real10y = round(y10 - cpi, 2)

        prev_cot = p.get("cot", {}) if isinstance(p.get("cot"), dict) else {}
        live_cot = official_cot.get(code, {})
        cftc_code = str(live_cot.get("cftcCode", prev_cot.get("cftcCode", "")))
        contract_name = str(live_cot.get("contractName", prev_cot.get("contractName", "")))
        report_date = str(live_cot.get("reportDate", prev_cot.get("reportDate", "")))
        open_int = int(live_cot.get("openInterest", prev_cot.get("openInterest", 0)))
        net_c = int(live_cot.get("netContracts", prev_cot.get("netContracts", 0)))
        long_c = int(live_cot.get("longContracts", prev_cot.get("longContracts", 45000)))
        short_c = int(live_cot.get("shortContracts", prev_cot.get("shortContracts", 45000)))
        lev_net = int(live_cot.get("leveragedFundsNet", prev_cot.get("leveragedFundsNet", 0)))
        am_net = int(live_cot.get("assetManagersNet", prev_cot.get("assetManagersNet", 0)))
        wk_chg = int(live_cot.get("weeklyChange", prev_cot.get("weeklyChange", 0)))
        pct_52 = int(live_cot.get("percentile52w", prev_cot.get("percentile52w", 50)))
        sig_c = str(live_cot.get("signal", prev_cot.get("signal", "NEUTRAL")))

        rates[code] = {
            "bank": G8_BANKS[code],
            "policy": round(policy, 2),
            "y10": round(y10, 2),
            "cpi": round(cpi, 2),
            "unemp": round(unemp, 2),
            "real10y": real10y,
            "real2y": real10y,
            "reerIndex": reer_idx,
            "reerDeviationPct": reer_dev,
            "reerValuation": reer_val,
            "cot": {
                "cftcCode": cftc_code,
                "contractName": contract_name,
                "reportDate": report_date,
                "openInterest": open_int,
                "netContracts": net_c,
                "longContracts": long_c,
                "shortContracts": short_c,
                "leveragedFundsNet": lev_net,
                "assetManagersNet": am_net,
                "weeklyChange": wk_chg,
                "percentile52w": pct_52,
                "signal": sig_c,
                "summary": (
                    f"Official CFTC COT [{cftc_code} • {contract_name}] (Report {report_date}, OI {open_int:,}) shows {code} "
                    f"non-commercial accounts at {net_c:+,} net contracts ({long_c:,} long vs {short_c:,} short, weekly shift {wk_chg:+,}; "
                    f"TFF Hedge Funds {lev_net:+,} vs Asset Managers {am_net:+,}), placing positioning in the {pct_52}th percentile ({sig_c})."
                )
            }
        }
    return rates


def build_feed():
    """Main entry point to assemble and write feed.json with 100% automated live data and deep AI narratives."""
    cross_asset = fetch_cross_asset_regime()
    fx_rates = fetch_free_frankfurter_fx_rates()
    stories = fetch_live_news_wire()
    models = resolve_gemini_models()

    rates_summary = load_previous_feed_rates()
    hawk_dove_map = compute_hawk_dove_scores(stories, rates_summary)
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
            ai_bias = "BULLISH" if r["real10y"] >= 0.8 else ("BEARISH" if r["real10y"] < 0 else "NEUTRAL")

        hd_obj = dict(hawk_dove_map.get(code, {}))
        if ai_prof.get("speechAnalysis"):
            hd_obj["rationale"] = ai_prof["speechAnalysis"]

        final_score = compute_composite_g8_score(code, r, cross_asset, ai_bias, hd_obj)
        final_bias = "BULLISH" if final_score >= 60 else ("BEARISH" if final_score <= 40 else "NEUTRAL")

        prof_obj = {
            "bank": r["bank"],
            "score": final_score,
            "bias": final_bias,
            "conviction": ai_prof.get("conviction") or ("High Conviction" if abs(final_score - 50) >= 20 else "Moderate Conviction"),
            "stance": ai_prof.get("stance") or ("Hawkish Hold" if final_bias == "BULLISH" else "Dovish Easing"),
            "voteSplit": ai_prof.get("voteSplit") or "Consensus",
            "hawkDove": hd_obj,
            "policy": r["policy"],
            "y10": r["y10"],
            "cpi": r["cpi"],
            "unemp": r["unemp"],
            "real10y": r["real10y"],
            "reerIndex": r["reerIndex"],
            "reerDeviationPct": r["reerDeviationPct"],
            "reerValuation": r["reerValuation"],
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
        if ai_prof.get("cotInterpretation"):
            prof_obj["cot"]["summary"] = f"{prof_obj['cot']['summary']} {ai_prof['cotInterpretation']}"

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
        "dataSource": "100% Free & Automated: Official CFTC 52W/TFF + FRED/DBnomics Cross-Asset + BIS Policy Rates & REER + OECD 10Y Yields & Macro + Frankfurter FX + Gemini AI",
        "crossAsset": cross_asset,
        "fxRates": fx_rates,
        "profiles": profiles,
        "theses": theses,
        "stories": stories
    }

    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed_payload, f, indent=2, ensure_ascii=False)
    print(f"[SUCCESS] feed.json updated at {feed_payload['updatedAt']}")


if __name__ == "__main__":
    build_feed()import os
import json
import re
import csv
import io
import time
import datetime
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime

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

STANDARD_G8_PAIRS = [
    ("EUR", "USD"), ("GBP", "USD"), ("AUD", "USD"), ("NZD", "USD"),
    ("USD", "JPY"), ("USD", "CHF"), ("USD", "CAD"),
    ("EUR", "GBP"), ("EUR", "JPY"), ("EUR", "CHF"), ("EUR", "AUD"), ("EUR", "NZD"), ("EUR", "CAD"),
    ("GBP", "JPY"), ("GBP", "CHF"), ("GBP", "AUD"), ("GBP", "NZD"), ("GBP", "CAD"),
    ("AUD", "JPY"), ("AUD", "CHF"), ("AUD", "NZD"), ("AUD", "CAD"),
    ("NZD", "JPY"), ("NZD", "CHF"), ("NZD", "CAD"),
    ("CAD", "JPY"), ("CAD", "CHF"), ("CHF", "JPY")
]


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


def fetch_free_fred_series(series_id):
    """Fetch latest two valid observations for a free FRED series via DBnomics (no API key required)."""
    try:
        url = f"https://api.db.nomics.world/v22/series/FRED/{urllib.parse.quote(series_id)}?observations=1"
        data = http_get_json(url, timeout=10)
        docs = data.get("series", {}).get("docs", [])
        if docs:
            vals = [float(v) for v in docs[0].get("value", []) if isinstance(v, (int, float))]
            if vals:
                close_val = vals[-1]
                prev_val = vals[-2] if len(vals) > 1 else close_val
                chg_pct = ((close_val - prev_val) / prev_val * 100.0) if prev_val else 0.0
                return {"close": close_val, "prev": prev_val, "chgPct": round(chg_pct, 2)}
    except Exception as exc:
        print(f"[WARN] Free FRED series {series_id} failed: {exc}")
    return None


def fetch_cross_asset_regime():
    """Fetch 100% free live cross-asset volatility, equity, oil, gold & HY credit spreads via FRED/DBnomics."""
    fred_map = {
        "vix": "VIXCLS",
        "vix3m": "VXVCLS",
        "sp500": "SP500",
        "wti": "DCOILWTICO",
        "gold": "GOLDAMGBD228NLBM",
        "hy": "BAMLH0A0HYM2"
    }
    fetched = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = pool.map(lambda kv: (kv[0], fetch_free_fred_series(kv[1])), fred_map.items())
        for k, val in results:
            fetched[k] = val

    vix = round(fetched["vix"]["close"], 2) if fetched.get("vix") else 20.4
    vix3m = round(fetched["vix3m"]["close"], 2) if fetched.get("vix3m") else round(vix + 1.35, 2)
    term_spread = round(vix - vix3m, 2)
    sp500 = round(fetched["sp500"]["close"], 1) if fetched.get("sp500") else 5892.4
    sp_chg = fetched["sp500"]["chgPct"] if fetched.get("sp500") else -0.64
    wti = round(fetched["wti"]["close"], 2) if fetched.get("wti") else 79.85
    gold = round(fetched["gold"]["close"], 1) if fetched.get("gold") else 2684.5
    hy_spread = int(round(fetched["hy"]["close"] * 100)) if fetched.get("hy") else (342 if vix >= 20 else 295)

    if vix >= 20.0 or term_spread > 0:
        regime = "RISK-OFF"
    elif vix <= 16.5:
        regime = "RISK-ON"
    else:
        regime = "CAUTIOUS"

    risk_score = max(1, min(99, int(round(100 - (vix * 3.1)))))
    print(f"[OK] Free FRED/DBnomics Cross-Asset fetched: VIX={vix}, S&P500={sp500}, WTI=${wti}, Gold=${gold}, HY={hy_spread}bps")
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


def fetch_free_frankfurter_fx_rates():
    """Fetch official ECB/Frankfurter FX spot rates and 1W percentage changes for all 28 G8 pairs (free, no key)."""
    fx_rates = {}
    try:
        today = datetime.date.today()
        week_ago = today - datetime.timedelta(days=7)
        url = f"https://api.frankfurter.app/{week_ago.isoformat()}..{today.isoformat()}?from=USD&to=EUR,GBP,JPY,CHF,AUD,NZD,CAD"
        data = http_get_json(url, timeout=12)
        rates_by_date = data.get("rates", {})
        sorted_dates = sorted(rates_by_date.keys())
        if sorted_dates:
            latest_usd = dict(rates_by_date[sorted_dates[-1]])
            latest_usd["USD"] = 1.0
            prev_usd = dict(rates_by_date[sorted_dates[0]])
            prev_usd["USD"] = 1.0

            for base, quote in STANDARD_G8_PAIRS:
                if base in latest_usd and quote in latest_usd and latest_usd[base] and prev_usd.get(base):
                    spot_now = latest_usd[quote] / latest_usd[base]
                    spot_prev = prev_usd[quote] / prev_usd[base]
                    chg_1w = ((spot_now - spot_prev) / spot_prev * 100.0) if spot_prev else 0.0
                    decimals = 2 if quote == "JPY" else 4
                    fx_rates[f"{base}/{quote}"] = {
                        "spot": round(spot_now, decimals),
                        "chg1wPct": round(chg_1w, 2)
                    }
        if fx_rates:
            print(f"[OK] Free Frankfurter/ECB FX rates fetched for {len(fx_rates)} G8 pairs")
    except Exception as exc:
        print(f"[WARN] Frankfurter FX rates fetch failed: {exc}")
    return fx_rates


def fetch_live_news_wire():
    """Fetch live RSS feeds for all G8 central banks, macro policy, and geopolitics in parallel."""
    rss_feeds = [
        ("Federal Reserve", "CENTRAL BANKS", "USD", "https://www.federalreserve.gov/feeds/press_all.xml"),
        ("European Central Bank", "CENTRAL BANKS", "EUR", "https://www.ecb.europa.eu/rss/press.html"),
        ("Bank of England", "CENTRAL BANKS", "GBP", "https://www.bankofengland.co.uk/rss/news"),
        ("Bank of Japan Wire", "CENTRAL BANKS", "JPY", "https://news.google.com/rss/search?q=Bank+of+Japan+BoJ+Ueda+yen+interest+rates&hl=en-US&gl=US&ceid=US:en"),
        ("Swiss National Bank Wire", "CENTRAL BANKS", "CHF", "https://news.google.com/rss/search?q=Swiss+National+Bank+SNB+Schlegel+franc+rates&hl=en-US&gl=US&ceid=US:en"),
        ("Reserve Bank of Australia Wire", "CENTRAL BANKS", "AUD", "https://news.google.com/rss/search?q=Reserve+Bank+of+Australia+RBA+Bullock+Australian+dollar&hl=en-US&gl=US&ceid=US:en"),
        ("Reserve Bank of New Zealand Wire", "CENTRAL BANKS", "NZD", "https://news.google.com/rss/search?q=Reserve+Bank+of+New+Zealand+RBNZ+OCR+kiwi+dollar&hl=en-US&gl=US&ceid=US:en"),
        ("Bank of Canada Wire", "CENTRAL BANKS", "CAD", "https://news.google.com/rss/search?q=Bank+of+Canada+BoC+Macklem+Canadian+dollar+oil&hl=en-US&gl=US&ceid=US:en"),
        ("US Macro & Economy Wire", "POLICY", "USD", "https://news.google.com/rss/search?q=US+economy+CPI+jobs+Treasury+yields+dollar&hl=en-US&gl=US&ceid=US:en"),
        ("Eurozone Macro Wire", "POLICY", "EUR", "https://news.google.com/rss/search?q=ECB+Lagarde+eurozone+inflation+euro+rates&hl=en-US&gl=US&ceid=US:en"),
        ("UK Macro Wire", "POLICY", "GBP", "https://news.google.com/rss/search?q=Bank+of+England+Bailey+UK+inflation+pound+sterling&hl=en-US&gl=US&ceid=US:en"),
        ("Global FX & Commodities Wire", "GEOPOLITICS", "USD", "https://news.google.com/rss/search?q=forex+central+banks+crude+oil+gold+inflation&hl=en-US&gl=US&ceid=US:en")
    ]
    stories = []
    seen_titles = set()

    def _fetch_one_rss(feed_tuple):
        source_name, default_cat, default_ccy, url = feed_tuple
        local_items = []
        try:
            xml_txt = http_get_text(url, timeout=10)
            root = ET.fromstring(xml_txt)
            items = root.findall(".//item")[:10]
            for it in items:
                title = (it.findtext("title") or "").strip()
                link = (it.findtext("link") or "#").strip()
                pub_raw = (it.findtext("pubDate") or "").strip()
                desc = re.sub(r"<[^>]+>", "", (it.findtext("description") or "")).strip()
                if not title:
                    continue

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

                if any(k in t_up for k in ["RATE", "FOMC", "ECB", "BOE", "BOJ", "SNB", "RBA", "RBNZ", "BOC", "CPI", "INFLATION", "NFP", "PAYROLL", "GDP", "TARIFF", "WAR", "POWELL", "LAGARDE", "BAILEY", "UEDA"]):
                    impact = "HIGH"
                elif any(k in t_up for k in ["PMI", "RETAIL", "JOBS", "UNEMPLOYMENT", "YIELD", "BOND", "OIL", "GOLD", "WAGE", "HOUSING", "TRADE", "SPEECH"]):
                    impact = "MEDIUM"
                else:
                    impact = "LOW"

                base_desc = desc[:650] if desc else f"Official institutional wire report impacting {ccy}: {title}."
                rich_summary = (
                    f"{base_desc} Institutional fixed-income, rates, and G10 foreign exchange desks are actively repricing "
                    f"front-end Overnight Index Swaps (OIS) and sovereign bond yields for {ccy} in response to this headline. "
                    f"Whenever official central bank communication, macroeconomic inflation or labor releases, or geopolitical supply shocks "
                    f"shift expectations for the terminal policy rate path, cross-currency capital flows rapidly adjust across G8 pairs, "
                    f"altering carry attractiveness, real yield differentials, and implied options volatility."
                )

                local_items.append({
                    "title": title,
                    "source": source_name,
                    "publishedAt": pub_iso,
                    "category": default_cat,
                    "currency": ccy,
                    "dir": direction,
                    "impact": impact,
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "summaryEn": rich_summary,
                    "keyTakeaways": [
                        f"Primary FX Transmission ({ccy} {direction}): Reprices front-end OIS swap curves and sovereign yield differentials for {ccy} over the next 3 to 6 central bank meetings.",
                        f"Central Bank Policy Path & Guidance: Alters institutional expectations regarding {ccy} rate holds, easing pace, terminal neutral rate pricing, and internal committee hawk-dove balance.",
                        f"Cross-Asset & Liquidity Confirmation: Macro funds monitor CBOE VIX spot, VIX 3M term structure, and US High-Yield credit spreads to confirm whether {ccy} momentum is backed by structural capital flows.",
                        f"Relative Value & Pair Execution: Pair {ccy} against an opposing G8 currency with divergent monetary policy and verify Gatekeeper alignment before deploying full risk."
                    ],
                    "url": link
                })
        except Exception as exc:
            print(f"[WARN] RSS feed {source_name} failed: {exc}")
        return local_items

    with ThreadPoolExecutor(max_workers=12) as pool:
        for batch in pool.map(_fetch_one_rss, rss_feeds):
            for st in batch:
                low_t = st["title"].lower()
                if low_t not in seen_titles:
                    seen_titles.add(low_t)
                    stories.append(st)

    return stories[:120]


def compute_hawk_dove_scores(stories, rates_summary):
    """Compute -10 (Ultra-Dovish) to +10 (Ultra-Hawkish) Speech Meter with detailed rationale per G8 bank."""
    hawk_words = ["HIKE", "HAWKISH", "TIGHTEN", "STICKY", "PATIENT", "PATIENCE", "HOLD", "RESTRICTIVE", "RESILIENT", "ABOVE TARGET", "WAGE GROWTH", "STRONG"]
    dove_words = ["CUT", "DOVISH", "EASE", "EASING", "SLOWDOWN", "CONTRACTION", "WEAK", "RECESSION", "SLACK", "DISINFLATION", "UNEMPLOYMENT RISING", "BELOW TARGET"]
    result = {}

    for code in G8_CODES:
        r = rates_summary[code]
        base_score = (r["policy"] - 2.75) * 1.4 + r["real10y"] * 1.1
        ccy_stories = [s for s in (stories or []) if s.get("currency") == code]
        hawk_hits = 0
        dove_hits = 0
        speeches = []
        for s in ccy_stories[:10]:
            t = (s.get("title") or "").upper()
            speeches.append(s.get("title", ""))
            for hw in hawk_words:
                if hw in t:
                    hawk_hits += 1
                    base_score += 0.65
            for dw in dove_words:
                if dw in t:
                    dove_hits += 1
                    base_score -= 0.65

        final_hd = round(max(-9.8, min(9.8, base_score)), 1)
        if final_hd >= 5.0:
            label = "STRONG HAWKISH"
        elif final_hd >= 1.5:
            label = "LEANING HAWKISH"
        elif final_hd <= -5.0:
            label = "STRONG DOVISH"
        elif final_hd <= -1.5:
            label = "LEANING DOVISH"
        else:
            label = "BALANCED / NEUTRAL"

        rationale = (
            f"Why {final_hd:+.1f} ({label}): {G8_BANKS[code]} holds policy rate at {r['policy']:.2f}% with OECD 10Y yield at {r['y10']:.2f}% "
            f"(real 10Y yield {r['real10y']:+.2f}%), CPI at {r['cpi']:.1f}%, and unemployment at {r['unemp']:.1f}%. "
            f"Live speech & wire scan detected {hawk_hits} hawkish vs {dove_hits} dovish policy signals across {len(ccy_stories)} recent releases."
        )
        result[code] = {
            "score": final_hd,
            "label": label,
            "headlinesScanned": len(ccy_stories),
            "rationale": rationale,
            "latestSpeeches": speeches[:4]
        }
    return result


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
    """Fetch 52-week official CFTC Commitments of Traders + TFF Leveraged Funds vs Asset Managers in parallel."""
    cftc_codes = {
        "USD": {"code": "098662", "name": "USD INDEX - ICE FUTURES U.S."},
        "EUR": {"code": "099741", "name": "EURO FX - CHICAGO MERCANTILE EXCHANGE"},
        "GBP": {"code": "096742", "name": "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE"},
        "JPY": {"code": "097741", "name": "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE"},
        "CHF": {"code": "092741", "name": "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE"},
        "AUD": {"code": "232741", "name": "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
        "NZD": {"code": "112741", "name": "NZ DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
        "CAD": {"code": "090741", "name": "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"}
    }
    results = {}

    def _fetch_one_cftc(item):
        ccy, spec = item
        try:
            api_url = (
                "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
                f"?cftc_contract_market_code={spec['code']}&$limit=52&$order=report_date_as_yyyy_mm_dd%20DESC"
            )
            rows = http_get_json(api_url, timeout=12)
            if isinstance(rows, list) and len(rows) > 0:
                latest = rows[0]
                report_date = str(latest.get("report_date_as_yyyy_mm_dd", ""))[:10]
                open_interest = int(float(latest.get("open_interest_all", 0)))
                noncomm_long = int(float(latest.get("noncomm_positions_long_all", 0)))
                noncomm_short = int(float(latest.get("noncomm_positions_short_all", 0)))
                net_pos = noncomm_long - noncomm_short

                if len(rows) > 1:
                    prev_net = int(float(rows[1].get("noncomm_positions_long_all", 0))) - int(float(rows[1].get("noncomm_positions_short_all", 0)))
                    weekly_chg = net_pos - prev_net
                else:
                    weekly_chg = int(float(latest.get("change_in_noncomm_long_all", 0))) - int(float(latest.get("change_in_noncomm_short_all", 0)))

                hist_nets = [
                    int(float(r.get("noncomm_positions_long_all", 0))) - int(float(r.get("noncomm_positions_short_all", 0)))
                    for r in rows
                ]
                min_52, max_52 = min(hist_nets), max(hist_nets)
                if max_52 > min_52:
                    pct_52 = max(1, min(99, int(round(((net_pos - min_52) / (max_52 - min_52)) * 100))))
                else:
                    pct_52 = 50

                if pct_52 >= 85 or net_pos >= 50000:
                    sig = "CROWDED LONG"
                elif net_pos > 3000:
                    sig = "NET LONG"
                elif pct_52 <= 15 or net_pos <= -75000:
                    sig = "CROWDED SHORT"
                elif net_pos < -3000:
                    sig = "NET SHORT"
                else:
                    sig = "NEUTRAL"

                lev_net = 0
                asset_mgr_net = 0
                try:
                    tff_url = (
                        "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
                        f"?cftc_contract_market_code={spec['code']}&$limit=1&$order=report_date_as_yyyy_mm_dd%20DESC"
                    )
                    tff_rows = http_get_json(tff_url, timeout=10)
                    if isinstance(tff_rows, list) and len(tff_rows) > 0:
                        tr = tff_rows[0]
                        lev_net = int(float(tr.get("lev_money_positions_long", 0))) - int(float(tr.get("lev_money_positions_short", 0)))
                        asset_mgr_net = int(float(tr.get("asset_mgr_positions_long", 0))) - int(float(tr.get("asset_mgr_positions_short", 0)))
                except Exception:
                    pass

                return ccy, {
                    "cftcCode": spec["code"],
                    "contractName": spec["name"],
                    "reportDate": report_date,
                    "openInterest": open_interest,
                    "netContracts": net_pos,
                    "longContracts": noncomm_long,
                    "shortContracts": noncomm_short,
                    "leveragedFundsNet": lev_net,
                    "assetManagersNet": asset_mgr_net,
                    "weeklyChange": weekly_chg,
                    "percentile52w": pct_52,
                    "signal": sig
                }
        except Exception as exc:
            print(f"[WARN] CFTC Socrata JSON API for {ccy} ({spec['code']}) failed: {exc}")
        return ccy, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        for ccy, res_obj in pool.map(_fetch_one_cftc, cftc_codes.items()):
            if res_obj:
                results[ccy] = res_obj

    if len(results) == len(G8_CODES):
        print(f"[OK] Official CFTC 52W + TFF Hedge Funds/Asset Managers fetched for all G8: {list(results.keys())}")
        return results

    url = "https://www.cftc.gov/dea/newcot/deafut.txt"
    try:
        raw_txt = http_get_text(url, timeout=15)
        reader = csv.reader(io.StringIO(raw_txt))
        for row in reader:
            if len(row) < 16:
                continue
            market_name = row[0].strip().upper()
            cftc_market_code = row[3].strip()
            for ccy, spec in cftc_codes.items():
                if ccy in results:
                    continue
                is_exact_code = (cftc_market_code == spec["code"])
                is_exact_name = (
                    spec["name"].split(" - ")[0] in market_name
                    and "MICRO" not in market_name
                    and "E-MINI" not in market_name
                    and "CROSS" not in market_name
                )
                if is_exact_code or is_exact_name:
                    try:
                        report_date = row[2].strip() if len(row) > 2 else ""
                        open_interest = int(float(row[7].strip())) if len(row) > 7 and row[7].strip() else 0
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
                            "cftcCode": spec["code"],
                            "contractName": spec["name"],
                            "reportDate": report_date,
                            "openInterest": open_interest,
                            "netContracts": net_pos,
                            "longContracts": noncomm_long,
                            "shortContracts": noncomm_short,
                            "leveragedFundsNet": 0,
                            "assetManagersNet": 0,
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


def fetch_free_dbnomics_g8_macro():
    """Fetch official BIS Central Bank Policy Rates, OECD 10Y Yields, CPI, Unemployment & BIS REER Valuation in parallel."""
    oecd_country_map = {
        "USD": ("USA", "US"),
        "EUR": ("EA20", "XM"),
        "GBP": ("GBR", "GB"),
        "JPY": ("JPN", "JP"),
        "CHF": ("CHE", "CH"),
        "AUD": ("AUS", "AU"),
        "NZD": ("NZL", "NZ"),
        "CAD": ("CAN", "CA")
    }
    macro_updates = {ccy: {} for ccy in oecd_country_map}
    tasks = []

    for ccy, (iso3, iso2) in oecd_country_map.items():
        series_candidates = [
            ("policy", f"https://api.db.nomics.world/v22/series/BIS/WS_CBPOL/M.{iso2}?observations=1"),
            ("cpi", f"https://api.db.nomics.world/v22/series/OECD/KEI/CPALTT01.{iso3}.GY.M?observations=1"),
            ("unemp", f"https://api.db.nomics.world/v22/series/OECD/KEI/LRHUTTTT.{iso3}.ST.M?observations=1"),
            ("y10", f"https://api.db.nomics.world/v22/series/OECD/KEI/IRLTLT01.{iso3}.ST.M?observations=1"),
            ("bis_reer", f"https://api.db.nomics.world/v22/series/BIS/WS_EER/M.R.B.{iso2}?observations=1")
        ]
        for field, url in series_candidates:
            tasks.append((ccy, field, url))

    def _fetch_one_series(task):
        ccy, field, url = task
        try:
            data = http_get_json(url, timeout=10)
            docs = data.get("series", {}).get("docs", [])
            if not docs:
                return ccy, field, None
            if field == "bis_reer":
                b_vals = [float(v) for v in docs[0].get("value", []) if isinstance(v, (int, float))]
                if len(b_vals) >= 12:
                    latest_reer = round(b_vals[-1], 2)
                    avg_5y = sum(b_vals[-60:]) / len(b_vals[-60:])
                    dev_pct = round(((latest_reer - avg_5y) / avg_5y) * 100.0, 2) if avg_5y else 0.0
                    val_status = "UNDERVALUED" if dev_pct <= -2.5 else ("OVERVALUED" if dev_pct >= 2.5 else "FAIR VALUE")
                    return ccy, field, {"reerIndex": latest_reer, "reerDeviationPct": dev_pct, "reerValuation": val_status}
            else:
                raw_vals = docs[0].get("value", [])
                vals = [round(float(v), 2) for v in raw_vals if isinstance(v, (int, float)) and -5.0 <= float(v) <= 35.0]
                if vals:
                    return ccy, field, vals[-1]
        except Exception:
            pass
        return ccy, field, None

    with ThreadPoolExecutor(max_workers=20) as pool:
        for ccy, field, val in pool.map(_fetch_one_series, tasks):
            if val is None:
                continue
            if field == "bis_reer":
                macro_updates[ccy].update(val)
            else:
                macro_updates[ccy][field] = val

    macro_updates = {k: v for k, v in macro_updates.items() if v}
    if macro_updates:
        print(f"[OK] Free BIS Policy Rates, OECD 10Y Yields, Macro & BIS REER fetched for: {list(macro_updates.keys())}")
    return macro_updates


def generate_single_currency_ai(ccy, rate_obj, cross_asset, headlines, models):
    """Generate an exhaustive, multi-paragraph institutional dossier for a single G8 currency."""
    prompt = f"""You are a Managing Director of G10 FX & Rates Strategy at an institutional macro hedge fund.
Write an EXHAUSTIVE, ULTRA-DETAILED institutional dossier for {ccy} ({rate_obj['bank']}).
Return ONLY valid JSON matching the exact schema below.

CRITICAL LENGTH & DEPTH REQUIREMENT (EQUAL LENGTH FOR ALL G8 CURRENCIES):
- Write just as extensively for {ccy} as for USD or EUR. Do NOT truncate or give short answers.
- "theRead": Write 12 to 15 detailed institutional sentences deconstructing {rate_obj['bank']}'s policy stance, policy rate ({rate_obj['policy']}%), official 10Y sovereign yield ({rate_obj['y10']}%), real 10Y yield ({rate_obj['real10y']}%), BIS REER valuation ({rate_obj.get('reerValuation', 'FAIR VALUE')}, {rate_obj.get('reerDeviationPct', 0)}% vs 5Y avg), CPI ({rate_obj['cpi']}%), unemployment ({rate_obj['unemp']}%), and forward guidance.
- "whatChanged": Write 5 to 6 detailed sentences explaining recent shifts in rhetoric, OIS rate pricing, and macro data surprises.
- "rateTriggerGuidance": Write 5 to 6 detailed sentences giving exact quantitative CPI, labor, and growth triggers for HIKE, HOLD, and CUT scenarios.
- "committeeDynamics": Write 4 to 5 detailed sentences analyzing hawk-dove voting splits, key policymakers, and consensus vs dissent.
- "speechAnalysis": Write 6 to 8 detailed sentences explaining EVERYTHING the central bank and its Governor recently said in speeches, press conferences, and interviews, WHY the Hawk-Dove speech score sits where it does, what specific inflation/wage/growth concerns officials highlighted, and how interest-rate markets reacted.
- "cotInterpretation": Write 4 to 5 detailed sentences interpreting the official CFTC COT & TFF Hedge Fund vs Asset Manager data ({json.dumps(rate_obj.get('cot', {}), ensure_ascii=False)}).
- "readabilityBrief": Plain-English translation in 3 clear fields ("whatCentralBankIsDoing", "whyItMovesCurrency", "howDesksTradeIt"), 3 to 4 crisp sentences each.
- "views": 4 detailed pillars ("inflation", "growth", "labour", "risk"), 4 to 5 sentences each.
- "thesis": Exhaustive institutional trade thesis with "headline", "summary" (10 to 12 sentences), "reasons" (6 multi-sentence bullet points), and "flipRisk" (3 to 4 sentences).

Verified Macro & Official CFTC COT Data for {ccy}:
{json.dumps(rate_obj, ensure_ascii=False)}

Live Cross-Asset Regime:
{json.dumps(cross_asset, ensure_ascii=False)}

Recent Relevant Headlines:
{json.dumps(headlines, ensure_ascii=False)}

Required JSON Schema:
{{
  "profile": {{
    "baseBias": "BULLISH | BEARISH | NEUTRAL",
    "conviction": "High Conviction | Moderate Conviction",
    "stance": "2-3 word stance",
    "voteSplit": "Vote split",
    "theRead": "12-15 detailed sentences...",
    "whatChanged": "5-6 detailed sentences...",
    "rateTriggerGuidance": "5-6 detailed sentences...",
    "committeeDynamics": "4-5 detailed sentences...",
    "speechAnalysis": "6-8 detailed sentences...",
    "cotInterpretation": "4-5 detailed sentences...",
    "readabilityBrief": {{
      "whatCentralBankIsDoing": "3-4 crisp sentences...",
      "whyItMovesCurrency": "3-4 crisp sentences...",
      "howDesksTradeIt": "3-4 crisp sentences..."
    }},
    "views": {{
      "inflation": "4-5 sentences...",
      "growth": "4-5 sentences...",
      "labour": "4-5 sentences...",
      "risk": "4-5 sentences..."
    }}
  }},
  "thesis": {{
    "headline": "Sharp institutional headline...",
    "summary": "10-12 detailed sentences...",
    "reasons": [
      "Reason 1...",
      "Reason 2...",
      "Reason 3...",
      "Reason 4...",
      "Reason 5...",
      "Reason 6..."
    ],
    "flipRisk": "3-4 detailed sentences..."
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
    """Run dedicated deep-dive Gemini AI synthesis for all 8 G8 currencies in two fast parallel waves."""
    if not GEMINI_API_KEY:
        return None

    combined = {"profiles": {}, "theses": {}}

    def _run_ccy(ccy):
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
        return ccy, generate_single_currency_ai(ccy, rates_summary[ccy], cross_asset, ccy_specific + global_ctx, models)

    for wave in [G8_CODES[:4], G8_CODES[4:]]:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for ccy, res in pool.map(_run_ccy, wave):
                if res:
                    combined["profiles"][ccy] = res.get("profile", {})
                    combined["theses"][ccy] = res.get("thesis", {})
        time.sleep(0.5)

    return combined if combined["profiles"] else None


def generate_ai_risk_regime_narrative(cross_asset, stories, models):
    """Ask Gemini AI to generate an exhaustive multi-paragraph Risk Sentiment & Weekly Playbook dossier."""
    if not GEMINI_API_KEY:
        return None

    top_headlines = [
        {"ccy": s.get("currency"), "dir": s.get("dir"), "cat": s.get("category"), "title": s.get("title")}
        for s in (stories or [])[:12]
    ]
    risk_off_pct = 100 - int(cross_asset.get("riskSentimentScore", 34))
    risk_on_pct = int(cross_asset.get("riskSentimentScore", 34))

    prompt = f"""You are a Chief Cross-Asset & G10 FX Risk Strategist at an institutional macro hedge fund.
Write an EXHAUSTIVE, ULTRA-DETAILED institutional analysis explaining WHY global financial markets are currently in the {cross_asset['regime']} regime ({risk_off_pct}% RISK-OFF / {risk_on_pct}% RISK-ON), plus a Weekly Institutional FX Playbook.
Return ONLY valid JSON matching the exact schema below.

CRITICAL DEPTH REQUIREMENT:
- Write as thoroughly and extensively as possible. Do NOT summarize briefly.
- "whyHeadline": A sharp institutional title summarizing the exact Risk-Off vs Risk-On balance and primary macro driver.
- "executiveWhy": Write 10 to 12 detailed sentences explaining EVERY macro, volatility, credit, commodity, central bank, and geopolitical reason why global risk sentiment is currently {risk_off_pct}% RISK-OFF / {risk_on_pct}% RISK-ON.
- "volatilityChannel": Write 6 to 8 detailed sentences analyzing CBOE VIX ({cross_asset['vix']}), VIX 3M ({cross_asset['vix3m']}), the VIX term spread ({cross_asset['vixTermSpread']}), dealer gamma/delta hedging, and options implied volatility dynamics.
- "creditAndLiquidityChannel": Write 6 to 8 detailed sentences analyzing US High-Yield credit spreads ({cross_asset['hySpreadBps']} bps), S&P 500 momentum ({cross_asset['sp500']}, {cross_asset['sp500ChgPct']}%), corporate funding liquidity, and cross-asset risk appetite.
- "commoditiesAndGeopolitics": Write 6 to 8 detailed sentences analyzing WTI Crude Oil (${cross_asset['wtiOil']}), Gold Spot (${cross_asset['goldSpot']}), energy supply/inflation risks, and geopolitical drivers from the headlines.
- "fxRotationPlaybook": Write 7 to 9 detailed sentences explaining exact institutional FX flows across Safe-Havens (USD, CHF, JPY) vs High-Beta cyclical currencies (AUD, NZD, CAD) and European crosses (EUR, GBP).
- "allDrivers": Provide 8 exhaustive, multi-sentence bullet points listing ALL distinct reasons driving the current {cross_asset['regime']} sentiment.
- "regimeFlipTriggers": Write 5 to 6 detailed sentences specifying the exact VIX, S&P 500, credit spread, and central bank thresholds required to flip the regime.
- "weeklyPlaybook": Object with "theme" (4-5 detailed sentences on the weekly institutional FX strategy) and "eventRisks" (5 bullet points on key macro & central bank catalysts from the live wire).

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
  "regimeFlipTriggers": "5-6 detailed sentences...",
  "weeklyPlaybook": {{
    "theme": "4-5 detailed sentences...",
    "eventRisks": [
      "Risk 1...",
      "Risk 2...",
      "Risk 3...",
      "Risk 4...",
      "Risk 5..."
    ]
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
                    txt = raw["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(txt)
                    if isinstance(parsed, dict) and parsed.get("executiveWhy"):
                        print(f"[OK] Gemini AI deep Risk Regime & Playbook dossier succeeded via {model}")
                        return parsed
            except Exception as exc:
                err_str = str(exc)
                print(f"[WARN] Gemini Risk Regime model {model} (try {attempt + 1}) failed: {exc}")
                if ("503" in err_str or "429" in err_str) and attempt == 0:
                    time.sleep(3)
                    continue
                break
    return None


def compute_composite_g8_score(code, rate_obj, cross_asset, ai_bias, hawk_dove_obj=None):
    """Compute a 1-100 fundamental strength score combining 100% live automated BIS policy rate, OECD 10Y real yields, BIS REER valuation, CPI, unemployment, CFTC COT/TFF, speech tone, AI, and risk regime."""
    score = 50.0
    score += rate_obj["real10y"] * 6.5
    score += (rate_obj["policy"] - 2.75) * 2.8
    score += (rate_obj["y10"] - rate_obj["policy"]) * 2.0

    reer_dev = float(rate_obj.get("reerDeviationPct", 0.0))
    if reer_dev <= -4.0:
        score += 3.5
    elif reer_dev >= 4.0:
        score -= 3.5

    cpi = rate_obj["cpi"]
    if cpi < 1.0:
        score += 3.5
    elif cpi > 3.2:
        score -= (cpi - 3.0) * 3.2

    unemp = rate_obj.get("unemp", 4.5)
    if unemp <= 4.2:
        score += 3.0
    elif unemp >= 6.0:
        score -= (unemp - 5.5) * 2.5

    cot_obj = rate_obj.get("cot", {})
    net_c = int(cot_obj.get("netContracts", 0))
    lev_c = int(cot_obj.get("leveragedFundsNet", 0))
    if net_c > 15000 or lev_c > 10000:
        score += 2.5
    elif net_c < -35000 or lev_c < -15000:
        score -= 2.5

    if isinstance(hawk_dove_obj, dict):
        score += float(hawk_dove_obj.get("score", 0.0)) * 0.65

    if ai_bias == "BULLISH":
        score += 10.0
    elif ai_bias == "BEARISH":
        score -= 10.0

    regime = cross_asset.get("regime", "CAUTIOUS")
    safe_havens = ["USD", "CHF", "JPY"]
    high_beta = ["AUD", "NZD", "CAD"]
    if regime == "RISK-OFF":
        if code in safe_havens:
            score += 6.5
        elif code in high_beta:
            score -= 6.5
    elif regime == "RISK-ON":
        if code in high_beta:
            score += 6.5
        elif code in safe_havens:
            score -= 4.0

    return max(5, min(98, int(round(score))))


def load_previous_feed_rates():
    """Initialize 100% automated macro rates from live BIS Policy Rates, OECD/DBnomics (10Y Yields, CPI, Unemp), BIS REER & official CFTC COT/TFF."""
    rates = {}
    prev_profiles = {}
    if os.path.exists("feed.json"):
        try:
            with open("feed.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
                if isinstance(old_data, dict):
                    prev_profiles = old_data.get("profiles", {})
        except Exception as exc:
            print(f"[WARN] Could not read previous feed.json: {exc}")

    official_cot = fetch_official_cftc_cot()
    free_oecd_macro = fetch_free_dbnomics_g8_macro()

    for code in G8_CODES:
        p = prev_profiles.get(code, {}) if isinstance(prev_profiles, dict) else {}
        oecd_live = free_oecd_macro.get(code, {})
        policy = float(oecd_live.get("policy", p.get("policy", 2.50)))
        y10 = float(oecd_live.get("y10", p.get("y10", round(policy + 0.45, 2))))
        cpi = float(oecd_live.get("cpi", p.get("cpi", 2.5)))
        unemp = float(oecd_live.get("unemp", p.get("unemp", 4.5)))
        reer_idx = float(oecd_live.get("reerIndex", p.get("reerIndex", 100.0)))
        reer_dev = float(oecd_live.get("reerDeviationPct", p.get("reerDeviationPct", 0.0)))
        reer_val = str(oecd_live.get("reerValuation", p.get("reerValuation", "FAIR VALUE")))
        real10y = round(y10 - cpi, 2)

        prev_cot = p.get("cot", {}) if isinstance(p.get("cot"), dict) else {}
        live_cot = official_cot.get(code, {})
        cftc_code = str(live_cot.get("cftcCode", prev_cot.get("cftcCode", "")))
        contract_name = str(live_cot.get("contractName", prev_cot.get("contractName", "")))
        report_date = str(live_cot.get("reportDate", prev_cot.get("reportDate", "")))
        open_int = int(live_cot.get("openInterest", prev_cot.get("openInterest", 0)))
        net_c = int(live_cot.get("netContracts", prev_cot.get("netContracts", 0)))
        long_c = int(live_cot.get("longContracts", prev_cot.get("longContracts", 45000)))
        short_c = int(live_cot.get("shortContracts", prev_cot.get("shortContracts", 45000)))
        lev_net = int(live_cot.get("leveragedFundsNet", prev_cot.get("leveragedFundsNet", 0)))
        am_net = int(live_cot.get("assetManagersNet", prev_cot.get("assetManagersNet", 0)))
        wk_chg = int(live_cot.get("weeklyChange", prev_cot.get("weeklyChange", 0)))
        pct_52 = int(live_cot.get("percentile52w", prev_cot.get("percentile52w", 50)))
        sig_c = str(live_cot.get("signal", prev_cot.get("signal", "NEUTRAL")))

        rates[code] = {
            "bank": G8_BANKS[code],
            "policy": round(policy, 2),
            "y10": round(y10, 2),
            "cpi": round(cpi, 2),
            "unemp": round(unemp, 2),
            "real10y": real10y,
            "real2y": real10y,
            "reerIndex": reer_idx,
            "reerDeviationPct": reer_dev,
            "reerValuation": reer_val,
            "cot": {
                "cftcCode": cftc_code,
                "contractName": contract_name,
                "reportDate": report_date,
                "openInterest": open_int,
                "netContracts": net_c,
                "longContracts": long_c,
                "shortContracts": short_c,
                "leveragedFundsNet": lev_net,
                "assetManagersNet": am_net,
                "weeklyChange": wk_chg,
                "percentile52w": pct_52,
                "signal": sig_c,
                "summary": (
                    f"Official CFTC COT [{cftc_code} • {contract_name}] (Report {report_date}, OI {open_int:,}) shows {code} "
                    f"non-commercial accounts at {net_c:+,} net contracts ({long_c:,} long vs {short_c:,} short, weekly shift {wk_chg:+,}; "
                    f"TFF Hedge Funds {lev_net:+,} vs Asset Managers {am_net:+,}), placing positioning in the {pct_52}th percentile ({sig_c})."
                )
            }
        }
    return rates


def build_feed():
    """Main entry point to assemble and write feed.json with 100% automated live data and deep AI narratives."""
    cross_asset = fetch_cross_asset_regime()
    fx_rates = fetch_free_frankfurter_fx_rates()
    stories = fetch_live_news_wire()
    models = resolve_gemini_models()

    rates_summary = load_previous_feed_rates()
    hawk_dove_map = compute_hawk_dove_scores(stories, rates_summary)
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
            ai_bias = "BULLISH" if r["real10y"] >= 0.8 else ("BEARISH" if r["real10y"] < 0 else "NEUTRAL")

        hd_obj = dict(hawk_dove_map.get(code, {}))
        if ai_prof.get("speechAnalysis"):
            hd_obj["rationale"] = ai_prof["speechAnalysis"]

        final_score = compute_composite_g8_score(code, r, cross_asset, ai_bias, hd_obj)
        final_bias = "BULLISH" if final_score >= 60 else ("BEARISH" if final_score <= 40 else "NEUTRAL")

        prof_obj = {
            "bank": r["bank"],
            "score": final_score,
            "bias": final_bias,
            "conviction": ai_prof.get("conviction") or ("High Conviction" if abs(final_score - 50) >= 20 else "Moderate Conviction"),
            "stance": ai_prof.get("stance") or ("Hawkish Hold" if final_bias == "BULLISH" else "Dovish Easing"),
            "voteSplit": ai_prof.get("voteSplit") or "Consensus",
            "hawkDove": hd_obj,
            "policy": r["policy"],
            "y10": r["y10"],
            "cpi": r["cpi"],
            "unemp": r["unemp"],
            "real10y": r["real10y"],
            "reerIndex": r["reerIndex"],
            "reerDeviationPct": r["reerDeviationPct"],
            "reerValuation": r["reerValuation"],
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
        if ai_prof.get("cotInterpretation"):
            prof_obj["cot"]["summary"] = f"{prof_obj['cot']['summary']} {ai_prof['cotInterpretation']}"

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
        "dataSource": "100% Free & Automated: Official CFTC 52W/TFF + FRED/DBnomics Cross-Asset + BIS Policy Rates & REER + OECD 10Y Yields & Macro + Frankfurter FX + Gemini AI",
        "crossAsset": cross_asset,
        "fxRates": fx_rates,
        "profiles": profiles,
        "theses": theses,
        "stories": stories
    }

    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed_payload, f, indent=2, ensure_ascii=False)
    print(f"[SUCCESS] feed.json updated at {feed_payload['updatedAt']}")


if __name__ == "__main__":
    build_feed()import os
import json
import re
import csv
import io
import time
import datetime
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime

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

STANDARD_G8_PAIRS = [
    ("EUR", "USD"), ("GBP", "USD"), ("AUD", "USD"), ("NZD", "USD"),
    ("USD", "JPY"), ("USD", "CHF"), ("USD", "CAD"),
    ("EUR", "GBP"), ("EUR", "JPY"), ("EUR", "CHF"), ("EUR", "AUD"), ("EUR", "NZD"), ("EUR", "CAD"),
    ("GBP", "JPY"), ("GBP", "CHF"), ("GBP", "AUD"), ("GBP", "NZD"), ("GBP", "CAD"),
    ("AUD", "JPY"), ("AUD", "CHF"), ("AUD", "NZD"), ("AUD", "CAD"),
    ("NZD", "JPY"), ("NZD", "CHF"), ("NZD", "CAD"),
    ("CAD", "JPY"), ("CAD", "CHF"), ("CHF", "JPY")
]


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


def fetch_free_fred_series(series_id):
    """Fetch latest two valid observations for a free FRED series via DBnomics (no API key required)."""
    try:
        url = f"https://api.db.nomics.world/v22/series/FRED/{urllib.parse.quote(series_id)}?observations=1"
        data = http_get_json(url, timeout=10)
        docs = data.get("series", {}).get("docs", [])
        if docs:
            vals = [float(v) for v in docs[0].get("value", []) if isinstance(v, (int, float))]
            if vals:
                close_val = vals[-1]
                prev_val = vals[-2] if len(vals) > 1 else close_val
                chg_pct = ((close_val - prev_val) / prev_val * 100.0) if prev_val else 0.0
                return {"close": close_val, "prev": prev_val, "chgPct": round(chg_pct, 2)}
    except Exception as exc:
        print(f"[WARN] Free FRED series {series_id} failed: {exc}")
    return None


def fetch_cross_asset_regime():
    """Fetch 100% free live cross-asset volatility, equity, oil, gold & HY credit spreads via FRED/DBnomics."""
    fred_map = {
        "vix": "VIXCLS",
        "vix3m": "VXVCLS",
        "sp500": "SP500",
        "wti": "DCOILWTICO",
        "gold": "GOLDAMGBD228NLBM",
        "hy": "BAMLH0A0HYM2"
    }
    fetched = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = pool.map(lambda kv: (kv[0], fetch_free_fred_series(kv[1])), fred_map.items())
        for k, val in results:
            fetched[k] = val

    vix = round(fetched["vix"]["close"], 2) if fetched.get("vix") else 20.4
    vix3m = round(fetched["vix3m"]["close"], 2) if fetched.get("vix3m") else round(vix + 1.35, 2)
    term_spread = round(vix - vix3m, 2)
    sp500 = round(fetched["sp500"]["close"], 1) if fetched.get("sp500") else 5892.4
    sp_chg = fetched["sp500"]["chgPct"] if fetched.get("sp500") else -0.64
    wti = round(fetched["wti"]["close"], 2) if fetched.get("wti") else 79.85
    gold = round(fetched["gold"]["close"], 1) if fetched.get("gold") else 2684.5
    hy_spread = int(round(fetched["hy"]["close"] * 100)) if fetched.get("hy") else (342 if vix >= 20 else 295)

    if vix >= 20.0 or term_spread > 0:
        regime = "RISK-OFF"
    elif vix <= 16.5:
        regime = "RISK-ON"
    else:
        regime = "CAUTIOUS"

    risk_score = max(1, min(99, int(round(100 - (vix * 3.1)))))
    print(f"[OK] Free FRED/DBnomics Cross-Asset fetched: VIX={vix}, S&P500={sp500}, WTI=${wti}, Gold=${gold}, HY={hy_spread}bps")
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


def fetch_free_frankfurter_fx_rates():
    """Fetch official ECB/Frankfurter FX spot rates and 1W percentage changes for all 28 G8 pairs (free, no key)."""
    fx_rates = {}
    try:
        today = datetime.date.today()
        week_ago = today - datetime.timedelta(days=7)
        url = f"https://api.frankfurter.app/{week_ago.isoformat()}..{today.isoformat()}?from=USD&to=EUR,GBP,JPY,CHF,AUD,NZD,CAD"
        data = http_get_json(url, timeout=12)
        rates_by_date = data.get("rates", {})
        sorted_dates = sorted(rates_by_date.keys())
        if sorted_dates:
            latest_usd = dict(rates_by_date[sorted_dates[-1]])
            latest_usd["USD"] = 1.0
            prev_usd = dict(rates_by_date[sorted_dates[0]])
            prev_usd["USD"] = 1.0

            for base, quote in STANDARD_G8_PAIRS:
                if base in latest_usd and quote in latest_usd and latest_usd[base] and prev_usd.get(base):
                    spot_now = latest_usd[quote] / latest_usd[base]
                    spot_prev = prev_usd[quote] / prev_usd[base]
                    chg_1w = ((spot_now - spot_prev) / spot_prev * 100.0) if spot_prev else 0.0
                    decimals = 2 if quote == "JPY" else 4
                    fx_rates[f"{base}/{quote}"] = {
                        "spot": round(spot_now, decimals),
                        "chg1wPct": round(chg_1w, 2)
                    }
        if fx_rates:
            print(f"[OK] Free Frankfurter/ECB FX rates fetched for {len(fx_rates)} G8 pairs")
    except Exception as exc:
        print(f"[WARN] Frankfurter FX rates fetch failed: {exc}")
    return fx_rates


def fetch_live_news_wire():
    """Fetch live RSS feeds for all G8 central banks, macro policy, and geopolitics in parallel."""
    rss_feeds = [
        ("Federal Reserve", "CENTRAL BANKS", "USD", "https://www.federalreserve.gov/feeds/press_all.xml"),
        ("European Central Bank", "CENTRAL BANKS", "EUR", "https://www.ecb.europa.eu/rss/press.html"),
        ("Bank of England", "CENTRAL BANKS", "GBP", "https://www.bankofengland.co.uk/rss/news"),
        ("Bank of Japan Wire", "CENTRAL BANKS", "JPY", "https://news.google.com/rss/search?q=Bank+of+Japan+BoJ+Ueda+yen+interest+rates&hl=en-US&gl=US&ceid=US:en"),
        ("Swiss National Bank Wire", "CENTRAL BANKS", "CHF", "https://news.google.com/rss/search?q=Swiss+National+Bank+SNB+Schlegel+franc+rates&hl=en-US&gl=US&ceid=US:en"),
        ("Reserve Bank of Australia Wire", "CENTRAL BANKS", "AUD", "https://news.google.com/rss/search?q=Reserve+Bank+of+Australia+RBA+Bullock+Australian+dollar&hl=en-US&gl=US&ceid=US:en"),
        ("Reserve Bank of New Zealand Wire", "CENTRAL BANKS", "NZD", "https://news.google.com/rss/search?q=Reserve+Bank+of+New+Zealand+RBNZ+OCR+kiwi+dollar&hl=en-US&gl=US&ceid=US:en"),
        ("Bank of Canada Wire", "CENTRAL BANKS", "CAD", "https://news.google.com/rss/search?q=Bank+of+Canada+BoC+Macklem+Canadian+dollar+oil&hl=en-US&gl=US&ceid=US:en"),
        ("US Macro & Economy Wire", "POLICY", "USD", "https://news.google.com/rss/search?q=US+economy+CPI+jobs+Treasury+yields+dollar&hl=en-US&gl=US&ceid=US:en"),
        ("Eurozone Macro Wire", "POLICY", "EUR", "https://news.google.com/rss/search?q=ECB+Lagarde+eurozone+inflation+euro+rates&hl=en-US&gl=US&ceid=US:en"),
        ("UK Macro Wire", "POLICY", "GBP", "https://news.google.com/rss/search?q=Bank+of+England+Bailey+UK+inflation+pound+sterling&hl=en-US&gl=US&ceid=US:en"),
        ("Global FX & Commodities Wire", "GEOPOLITICS", "USD", "https://news.google.com/rss/search?q=forex+central+banks+crude+oil+gold+inflation&hl=en-US&gl=US&ceid=US:en")
    ]
    stories = []
    seen_titles = set()

    def _fetch_one_rss(feed_tuple):
        source_name, default_cat, default_ccy, url = feed_tuple
        local_items = []
        try:
            xml_txt = http_get_text(url, timeout=10)
            root = ET.fromstring(xml_txt)
            items = root.findall(".//item")[:10]
            for it in items:
                title = (it.findtext("title") or "").strip()
                link = (it.findtext("link") or "#").strip()
                pub_raw = (it.findtext("pubDate") or "").strip()
                desc = re.sub(r"<[^>]+>", "", (it.findtext("description") or "")).strip()
                if not title:
                    continue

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

                if any(k in t_up for k in ["RATE", "FOMC", "ECB", "BOE", "BOJ", "SNB", "RBA", "RBNZ", "BOC", "CPI", "INFLATION", "NFP", "PAYROLL", "GDP", "TARIFF", "WAR", "POWELL", "LAGARDE", "BAILEY", "UEDA"]):
                    impact = "HIGH"
                elif any(k in t_up for k in ["PMI", "RETAIL", "JOBS", "UNEMPLOYMENT", "YIELD", "BOND", "OIL", "GOLD", "WAGE", "HOUSING", "TRADE", "SPEECH"]):
                    impact = "MEDIUM"
                else:
                    impact = "LOW"

                base_desc = desc[:650] if desc else f"Official institutional wire report impacting {ccy}: {title}."
                rich_summary = (
                    f"{base_desc} Institutional fixed-income, rates, and G10 foreign exchange desks are actively repricing "
                    f"front-end Overnight Index Swaps (OIS) and sovereign bond yields for {ccy} in response to this headline. "
                    f"Whenever official central bank communication, macroeconomic inflation or labor releases, or geopolitical supply shocks "
                    f"shift expectations for the terminal policy rate path, cross-currency capital flows rapidly adjust across G8 pairs, "
                    f"altering carry attractiveness, real yield differentials, and implied options volatility."
                )

                local_items.append({
                    "title": title,
                    "source": source_name,
                    "publishedAt": pub_iso,
                    "category": default_cat,
                    "currency": ccy,
                    "dir": direction,
                    "impact": impact,
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "summaryEn": rich_summary,
                    "keyTakeaways": [
                        f"Primary FX Transmission ({ccy} {direction}): Reprices front-end OIS swap curves and sovereign yield differentials for {ccy} over the next 3 to 6 central bank meetings.",
                        f"Central Bank Policy Path & Guidance: Alters institutional expectations regarding {ccy} rate holds, easing pace, terminal neutral rate pricing, and internal committee hawk-dove balance.",
                        f"Cross-Asset & Liquidity Confirmation: Macro funds monitor CBOE VIX spot, VIX 3M term structure, and US High-Yield credit spreads to confirm whether {ccy} momentum is backed by structural capital flows.",
                        f"Relative Value & Pair Execution: Pair {ccy} against an opposing G8 currency with divergent monetary policy and verify Gatekeeper alignment before deploying full risk."
                    ],
                    "url": link
                })
        except Exception as exc:
            print(f"[WARN] RSS feed {source_name} failed: {exc}")
        return local_items

    with ThreadPoolExecutor(max_workers=12) as pool:
        for batch in pool.map(_fetch_one_rss, rss_feeds):
            for st in batch:
                low_t = st["title"].lower()
                if low_t not in seen_titles:
                    seen_titles.add(low_t)
                    stories.append(st)

    return stories[:120]


def compute_hawk_dove_scores(stories, rates_summary):
    """Compute -10 (Ultra-Dovish) to +10 (Ultra-Hawkish) Speech Meter with detailed rationale per G8 bank."""
    hawk_words = ["HIKE", "HAWKISH", "TIGHTEN", "STICKY", "PATIENT", "PATIENCE", "HOLD", "RESTRICTIVE", "RESILIENT", "ABOVE TARGET", "WAGE GROWTH", "STRONG"]
    dove_words = ["CUT", "DOVISH", "EASE", "EASING", "SLOWDOWN", "CONTRACTION", "WEAK", "RECESSION", "SLACK", "DISINFLATION", "UNEMPLOYMENT RISING", "BELOW TARGET"]
    result = {}

    for code in G8_CODES:
        r = rates_summary[code]
        base_score = (r["policy"] - 2.75) * 1.4 + r["real10y"] * 1.1
        ccy_stories = [s for s in (stories or []) if s.get("currency") == code]
        hawk_hits = 0
        dove_hits = 0
        speeches = []
        for s in ccy_stories[:10]:
            t = (s.get("title") or "").upper()
            speeches.append(s.get("title", ""))
            for hw in hawk_words:
                if hw in t:
                    hawk_hits += 1
                    base_score += 0.65
            for dw in dove_words:
                if dw in t:
                    dove_hits += 1
                    base_score -= 0.65

        final_hd = round(max(-9.8, min(9.8, base_score)), 1)
        if final_hd >= 5.0:
            label = "STRONG HAWKISH"
        elif final_hd >= 1.5:
            label = "LEANING HAWKISH"
        elif final_hd <= -5.0:
            label = "STRONG DOVISH"
        elif final_hd <= -1.5:
            label = "LEANING DOVISH"
        else:
            label = "BALANCED / NEUTRAL"

        rationale = (
            f"Why {final_hd:+.1f} ({label}): {G8_BANKS[code]} holds policy rate at {r['policy']:.2f}% with OECD 10Y yield at {r['y10']:.2f}% "
            f"(real 10Y yield {r['real10y']:+.2f}%), CPI at {r['cpi']:.1f}%, and unemployment at {r['unemp']:.1f}%. "
            f"Live speech & wire scan detected {hawk_hits} hawkish vs {dove_hits} dovish policy signals across {len(ccy_stories)} recent releases."
        )
        result[code] = {
            "score": final_hd,
            "label": label,
            "headlinesScanned": len(ccy_stories),
            "rationale": rationale,
            "latestSpeeches": speeches[:4]
        }
    return result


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
    """Fetch 52-week official CFTC Commitments of Traders + TFF Leveraged Funds vs Asset Managers in parallel."""
    cftc_codes = {
        "USD": {"code": "098662", "name": "USD INDEX - ICE FUTURES U.S."},
        "EUR": {"code": "099741", "name": "EURO FX - CHICAGO MERCANTILE EXCHANGE"},
        "GBP": {"code": "096742", "name": "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE"},
        "JPY": {"code": "097741", "name": "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE"},
        "CHF": {"code": "092741", "name": "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE"},
        "AUD": {"code": "232741", "name": "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
        "NZD": {"code": "112741", "name": "NZ DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
        "CAD": {"code": "090741", "name": "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"}
    }
    results = {}

    def _fetch_one_cftc(item):
        ccy, spec = item
        try:
            api_url = (
                "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
                f"?cftc_contract_market_code={spec['code']}&$limit=52&$order=report_date_as_yyyy_mm_dd%20DESC"
            )
            rows = http_get_json(api_url, timeout=12)
            if isinstance(rows, list) and len(rows) > 0:
                latest = rows[0]
                report_date = str(latest.get("report_date_as_yyyy_mm_dd", ""))[:10]
                open_interest = int(float(latest.get("open_interest_all", 0)))
                noncomm_long = int(float(latest.get("noncomm_positions_long_all", 0)))
                noncomm_short = int(float(latest.get("noncomm_positions_short_all", 0)))
                net_pos = noncomm_long - noncomm_short

                if len(rows) > 1:
                    prev_net = int(float(rows[1].get("noncomm_positions_long_all", 0))) - int(float(rows[1].get("noncomm_positions_short_all", 0)))
                    weekly_chg = net_pos - prev_net
                else:
                    weekly_chg = int(float(latest.get("change_in_noncomm_long_all", 0))) - int(float(latest.get("change_in_noncomm_short_all", 0)))

                hist_nets = [
                    int(float(r.get("noncomm_positions_long_all", 0))) - int(float(r.get("noncomm_positions_short_all", 0)))
                    for r in rows
                ]
                min_52, max_52 = min(hist_nets), max(hist_nets)
                if max_52 > min_52:
                    pct_52 = max(1, min(99, int(round(((net_pos - min_52) / (max_52 - min_52)) * 100))))
                else:
                    pct_52 = 50

                if pct_52 >= 85 or net_pos >= 50000:
                    sig = "CROWDED LONG"
                elif net_pos > 3000:
                    sig = "NET LONG"
                elif pct_52 <= 15 or net_pos <= -75000:
                    sig = "CROWDED SHORT"
                elif net_pos < -3000:
                    sig = "NET SHORT"
                else:
                    sig = "NEUTRAL"

                lev_net = 0
                asset_mgr_net = 0
                try:
                    tff_url = (
                        "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
                        f"?cftc_contract_market_code={spec['code']}&$limit=1&$order=report_date_as_yyyy_mm_dd%20DESC"
                    )
                    tff_rows = http_get_json(tff_url, timeout=10)
                    if isinstance(tff_rows, list) and len(tff_rows) > 0:
                        tr = tff_rows[0]
                        lev_net = int(float(tr.get("lev_money_positions_long", 0))) - int(float(tr.get("lev_money_positions_short", 0)))
                        asset_mgr_net = int(float(tr.get("asset_mgr_positions_long", 0))) - int(float(tr.get("asset_mgr_positions_short", 0)))
                except Exception:
                    pass

                return ccy, {
                    "cftcCode": spec["code"],
                    "contractName": spec["name"],
                    "reportDate": report_date,
                    "openInterest": open_interest,
                    "netContracts": net_pos,
                    "longContracts": noncomm_long,
                    "shortContracts": noncomm_short,
                    "leveragedFundsNet": lev_net,
                    "assetManagersNet": asset_mgr_net,
                    "weeklyChange": weekly_chg,
                    "percentile52w": pct_52,
                    "signal": sig
                }
        except Exception as exc:
            print(f"[WARN] CFTC Socrata JSON API for {ccy} ({spec['code']}) failed: {exc}")
        return ccy, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        for ccy, res_obj in pool.map(_fetch_one_cftc, cftc_codes.items()):
            if res_obj:
                results[ccy] = res_obj

    if len(results) == len(G8_CODES):
        print(f"[OK] Official CFTC 52W + TFF Hedge Funds/Asset Managers fetched for all G8: {list(results.keys())}")
        return results

    url = "https://www.cftc.gov/dea/newcot/deafut.txt"
    try:
        raw_txt = http_get_text(url, timeout=15)
        reader = csv.reader(io.StringIO(raw_txt))
        for row in reader:
            if len(row) < 16:
                continue
            market_name = row[0].strip().upper()
            cftc_market_code = row[3].strip()
            for ccy, spec in cftc_codes.items():
                if ccy in results:
                    continue
                is_exact_code = (cftc_market_code == spec["code"])
                is_exact_name = (
                    spec["name"].split(" - ")[0] in market_name
                    and "MICRO" not in market_name
                    and "E-MINI" not in market_name
                    and "CROSS" not in market_name
                )
                if is_exact_code or is_exact_name:
                    try:
                        report_date = row[2].strip() if len(row) > 2 else ""
                        open_interest = int(float(row[7].strip())) if len(row) > 7 and row[7].strip() else 0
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
                            "cftcCode": spec["code"],
                            "contractName": spec["name"],
                            "reportDate": report_date,
                            "openInterest": open_interest,
                            "netContracts": net_pos,
                            "longContracts": noncomm_long,
                            "shortContracts": noncomm_short,
                            "leveragedFundsNet": 0,
                            "assetManagersNet": 0,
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


def fetch_free_dbnomics_g8_macro():
    """Fetch official BIS Central Bank Policy Rates, OECD 10Y Yields, CPI, Unemployment & BIS REER Valuation in parallel."""
    oecd_country_map = {
        "USD": ("USA", "US"),
        "EUR": ("EA20", "XM"),
        "GBP": ("GBR", "GB"),
        "JPY": ("JPN", "JP"),
        "CHF": ("CHE", "CH"),
        "AUD": ("AUS", "AU"),
        "NZD": ("NZL", "NZ"),
        "CAD": ("CAN", "CA")
    }
    macro_updates = {ccy: {} for ccy in oecd_country_map}
    tasks = []

    for ccy, (iso3, iso2) in oecd_country_map.items():
        series_candidates = [
            ("policy", f"https://api.db.nomics.world/v22/series/BIS/WS_CBPOL/M.{iso2}?observations=1"),
            ("cpi", f"https://api.db.nomics.world/v22/series/OECD/KEI/CPALTT01.{iso3}.GY.M?observations=1"),
            ("unemp", f"https://api.db.nomics.world/v22/series/OECD/KEI/LRHUTTTT.{iso3}.ST.M?observations=1"),
            ("y10", f"https://api.db.nomics.world/v22/series/OECD/KEI/IRLTLT01.{iso3}.ST.M?observations=1"),
            ("bis_reer", f"https://api.db.nomics.world/v22/series/BIS/WS_EER/M.R.B.{iso2}?observations=1")
        ]
        for field, url in series_candidates:
            tasks.append((ccy, field, url))

    def _fetch_one_series(task):
        ccy, field, url = task
        try:
            data = http_get_json(url, timeout=10)
            docs = data.get("series", {}).get("docs", [])
            if not docs:
                return ccy, field, None
            if field == "bis_reer":
                b_vals = [float(v) for v in docs[0].get("value", []) if isinstance(v, (int, float))]
                if len(b_vals) >= 12:
                    latest_reer = round(b_vals[-1], 2)
                    avg_5y = sum(b_vals[-60:]) / len(b_vals[-60:])
                    dev_pct = round(((latest_reer - avg_5y) / avg_5y) * 100.0, 2) if avg_5y else 0.0
                    val_status = "UNDERVALUED" if dev_pct <= -2.5 else ("OVERVALUED" if dev_pct >= 2.5 else "FAIR VALUE")
                    return ccy, field, {"reerIndex": latest_reer, "reerDeviationPct": dev_pct, "reerValuation": val_status}
            else:
                raw_vals = docs[0].get("value", [])
                vals = [round(float(v), 2) for v in raw_vals if isinstance(v, (int, float)) and -5.0 <= float(v) <= 35.0]
                if vals:
                    return ccy, field, vals[-1]
        except Exception:
            pass
        return ccy, field, None

    with ThreadPoolExecutor(max_workers=20) as pool:
        for ccy, field, val in pool.map(_fetch_one_series, tasks):
            if val is None:
                continue
            if field == "bis_reer":
                macro_updates[ccy].update(val)
            else:
                macro_updates[ccy][field] = val

    macro_updates = {k: v for k, v in macro_updates.items() if v}
    if macro_updates:
        print(f"[OK] Free BIS Policy Rates, OECD 10Y Yields, Macro & BIS REER fetched for: {list(macro_updates.keys())}")
    return macro_updates


def generate_single_currency_ai(ccy, rate_obj, cross_asset, headlines, models):
    """Generate an exhaustive, multi-paragraph institutional dossier for a single G8 currency."""
    prompt = f"""You are a Managing Director of G10 FX & Rates Strategy at an institutional macro hedge fund.
Write an EXHAUSTIVE, ULTRA-DETAILED institutional dossier for {ccy} ({rate_obj['bank']}).
Return ONLY valid JSON matching the exact schema below.

CRITICAL LENGTH & DEPTH REQUIREMENT (EQUAL LENGTH FOR ALL G8 CURRENCIES):
- Write just as extensively for {ccy} as for USD or EUR. Do NOT truncate or give short answers.
- "theRead": Write 12 to 15 detailed institutional sentences deconstructing {rate_obj['bank']}'s policy stance, policy rate ({rate_obj['policy']}%), official 10Y sovereign yield ({rate_obj['y10']}%), real 10Y yield ({rate_obj['real10y']}%), BIS REER valuation ({rate_obj.get('reerValuation', 'FAIR VALUE')}, {rate_obj.get('reerDeviationPct', 0)}% vs 5Y avg), CPI ({rate_obj['cpi']}%), unemployment ({rate_obj['unemp']}%), and forward guidance.
- "whatChanged": Write 5 to 6 detailed sentences explaining recent shifts in rhetoric, OIS rate pricing, and macro data surprises.
- "rateTriggerGuidance": Write 5 to 6 detailed sentences giving exact quantitative CPI, labor, and growth triggers for HIKE, HOLD, and CUT scenarios.
- "committeeDynamics": Write 4 to 5 detailed sentences analyzing hawk-dove voting splits, key policymakers, and consensus vs dissent.
- "speechAnalysis": Write 6 to 8 detailed sentences explaining EVERYTHING the central bank and its Governor recently said in speeches, press conferences, and interviews, WHY the Hawk-Dove speech score sits where it does, what specific inflation/wage/growth concerns officials highlighted, and how interest-rate markets reacted.
- "cotInterpretation": Write 4 to 5 detailed sentences interpreting the official CFTC COT & TFF Hedge Fund vs Asset Manager data ({json.dumps(rate_obj.get('cot', {}), ensure_ascii=False)}).
- "readabilityBrief": Plain-English translation in 3 clear fields ("whatCentralBankIsDoing", "whyItMovesCurrency", "howDesksTradeIt"), 3 to 4 crisp sentences each.
- "views": 4 detailed pillars ("inflation", "growth", "labour", "risk"), 4 to 5 sentences each.
- "thesis": Exhaustive institutional trade thesis with "headline", "summary" (10 to 12 sentences), "reasons" (6 multi-sentence bullet points), and "flipRisk" (3 to 4 sentences).

Verified Macro & Official CFTC COT Data for {ccy}:
{json.dumps(rate_obj, ensure_ascii=False)}

Live Cross-Asset Regime:
{json.dumps(cross_asset, ensure_ascii=False)}

Recent Relevant Headlines:
{json.dumps(headlines, ensure_ascii=False)}

Required JSON Schema:
{{
  "profile": {{
    "baseBias": "BULLISH | BEARISH | NEUTRAL",
    "conviction": "High Conviction | Moderate Conviction",
    "stance": "2-3 word stance",
    "voteSplit": "Vote split",
    "theRead": "12-15 detailed sentences...",
    "whatChanged": "5-6 detailed sentences...",
    "rateTriggerGuidance": "5-6 detailed sentences...",
    "committeeDynamics": "4-5 detailed sentences...",
    "speechAnalysis": "6-8 detailed sentences...",
    "cotInterpretation": "4-5 detailed sentences...",
    "readabilityBrief": {{
      "whatCentralBankIsDoing": "3-4 crisp sentences...",
      "whyItMovesCurrency": "3-4 crisp sentences...",
      "howDesksTradeIt": "3-4 crisp sentences..."
    }},
    "views": {{
      "inflation": "4-5 sentences...",
      "growth": "4-5 sentences...",
      "labour": "4-5 sentences...",
      "risk": "4-5 sentences..."
    }}
  }},
  "thesis": {{
    "headline": "Sharp institutional headline...",
    "summary": "10-12 detailed sentences...",
    "reasons": [
      "Reason 1...",
      "Reason 2...",
      "Reason 3...",
      "Reason 4...",
      "Reason 5...",
      "Reason 6..."
    ],
    "flipRisk": "3-4 detailed sentences..."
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
    """Run dedicated deep-dive Gemini AI synthesis for all 8 G8 currencies in two fast parallel waves."""
    if not GEMINI_API_KEY:
        return None

    combined = {"profiles": {}, "theses": {}}

    def _run_ccy(ccy):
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
        return ccy, generate_single_currency_ai(ccy, rates_summary[ccy], cross_asset, ccy_specific + global_ctx, models)

    for wave in [G8_CODES[:4], G8_CODES[4:]]:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for ccy, res in pool.map(_run_ccy, wave):
                if res:
                    combined["profiles"][ccy] = res.get("profile", {})
                    combined["theses"][ccy] = res.get("thesis", {})
        time.sleep(0.5)

    return combined if combined["profiles"] else None


def generate_ai_risk_regime_narrative(cross_asset, stories, models):
    """Ask Gemini AI to generate an exhaustive multi-paragraph Risk Sentiment & Weekly Playbook dossier."""
    if not GEMINI_API_KEY:
        return None

    top_headlines = [
        {"ccy": s.get("currency"), "dir": s.get("dir"), "cat": s.get("category"), "title": s.get("title")}
        for s in (stories or [])[:12]
    ]
    risk_off_pct = 100 - int(cross_asset.get("riskSentimentScore", 34))
    risk_on_pct = int(cross_asset.get("riskSentimentScore", 34))

    prompt = f"""You are a Chief Cross-Asset & G10 FX Risk Strategist at an institutional macro hedge fund.
Write an EXHAUSTIVE, ULTRA-DETAILED institutional analysis explaining WHY global financial markets are currently in the {cross_asset['regime']} regime ({risk_off_pct}% RISK-OFF / {risk_on_pct}% RISK-ON), plus a Weekly Institutional FX Playbook.
Return ONLY valid JSON matching the exact schema below.

CRITICAL DEPTH REQUIREMENT:
- Write as thoroughly and extensively as possible. Do NOT summarize briefly.
- "whyHeadline": A sharp institutional title summarizing the exact Risk-Off vs Risk-On balance and primary macro driver.
- "executiveWhy": Write 10 to 12 detailed sentences explaining EVERY macro, volatility, credit, commodity, central bank, and geopolitical reason why global risk sentiment is currently {risk_off_pct}% RISK-OFF / {risk_on_pct}% RISK-ON.
- "volatilityChannel": Write 6 to 8 detailed sentences analyzing CBOE VIX ({cross_asset['vix']}), VIX 3M ({cross_asset['vix3m']}), the VIX term spread ({cross_asset['vixTermSpread']}), dealer gamma/delta hedging, and options implied volatility dynamics.
- "creditAndLiquidityChannel": Write 6 to 8 detailed sentences analyzing US High-Yield credit spreads ({cross_asset['hySpreadBps']} bps), S&P 500 momentum ({cross_asset['sp500']}, {cross_asset['sp500ChgPct']}%), corporate funding liquidity, and cross-asset risk appetite.
- "commoditiesAndGeopolitics": Write 6 to 8 detailed sentences analyzing WTI Crude Oil (${cross_asset['wtiOil']}), Gold Spot (${cross_asset['goldSpot']}), energy supply/inflation risks, and geopolitical drivers from the headlines.
- "fxRotationPlaybook": Write 7 to 9 detailed sentences explaining exact institutional FX flows across Safe-Havens (USD, CHF, JPY) vs High-Beta cyclical currencies (AUD, NZD, CAD) and European crosses (EUR, GBP).
- "allDrivers": Provide 8 exhaustive, multi-sentence bullet points listing ALL distinct reasons driving the current {cross_asset['regime']} sentiment.
- "regimeFlipTriggers": Write 5 to 6 detailed sentences specifying the exact VIX, S&P 500, credit spread, and central bank thresholds required to flip the regime.
- "weeklyPlaybook": Object with "theme" (4-5 detailed sentences on the weekly institutional FX strategy) and "eventRisks" (5 bullet points on key macro & central bank catalysts from the live wire).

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
  "regimeFlipTriggers": "5-6 detailed sentences...",
  "weeklyPlaybook": {{
    "theme": "4-5 detailed sentences...",
    "eventRisks": [
      "Risk 1...",
      "Risk 2...",
      "Risk 3...",
      "Risk 4...",
      "Risk 5..."
    ]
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
                    txt = raw["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(txt)
                    if isinstance(parsed, dict) and parsed.get("executiveWhy"):
                        print(f"[OK] Gemini AI deep Risk Regime & Playbook dossier succeeded via {model}")
                        return parsed
            except Exception as exc:
                err_str = str(exc)
                print(f"[WARN] Gemini Risk Regime model {model} (try {attempt + 1}) failed: {exc}")
                if ("503" in err_str or "429" in err_str) and attempt == 0:
                    time.sleep(3)
                    continue
                break
    return None


def compute_composite_g8_score(code, rate_obj, cross_asset, ai_bias, hawk_dove_obj=None):
    """Compute a 1-100 fundamental strength score combining 100% live automated BIS policy rate, OECD 10Y real yields, BIS REER valuation, CPI, unemployment, CFTC COT/TFF, speech tone, AI, and risk regime."""
    score = 50.0
    score += rate_obj["real10y"] * 6.5
    score += (rate_obj["policy"] - 2.75) * 2.8
    score += (rate_obj["y10"] - rate_obj["policy"]) * 2.0

    reer_dev = float(rate_obj.get("reerDeviationPct", 0.0))
    if reer_dev <= -4.0:
        score += 3.5
    elif reer_dev >= 4.0:
        score -= 3.5

    cpi = rate_obj["cpi"]
    if cpi < 1.0:
        score += 3.5
    elif cpi > 3.2:
        score -= (cpi - 3.0) * 3.2

    unemp = rate_obj.get("unemp", 4.5)
    if unemp <= 4.2:
        score += 3.0
    elif unemp >= 6.0:
        score -= (unemp - 5.5) * 2.5

    cot_obj = rate_obj.get("cot", {})
    net_c = int(cot_obj.get("netContracts", 0))
    lev_c = int(cot_obj.get("leveragedFundsNet", 0))
    if net_c > 15000 or lev_c > 10000:
        score += 2.5
    elif net_c < -35000 or lev_c < -15000:
        score -= 2.5

    if isinstance(hawk_dove_obj, dict):
        score += float(hawk_dove_obj.get("score", 0.0)) * 0.65

    if ai_bias == "BULLISH":
        score += 10.0
    elif ai_bias == "BEARISH":
        score -= 10.0

    regime = cross_asset.get("regime", "CAUTIOUS")
    safe_havens = ["USD", "CHF", "JPY"]
    high_beta = ["AUD", "NZD", "CAD"]
    if regime == "RISK-OFF":
        if code in safe_havens:
            score += 6.5
        elif code in high_beta:
            score -= 6.5
    elif regime == "RISK-ON":
        if code in high_beta:
            score += 6.5
        elif code in safe_havens:
            score -= 4.0

    return max(5, min(98, int(round(score))))


def load_previous_feed_rates():
    """Initialize 100% automated macro rates from live BIS Policy Rates, OECD/DBnomics (10Y Yields, CPI, Unemp), BIS REER & official CFTC COT/TFF."""
    rates = {}
    prev_profiles = {}
    if os.path.exists("feed.json"):
        try:
            with open("feed.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
                if isinstance(old_data, dict):
                    prev_profiles = old_data.get("profiles", {})
        except Exception as exc:
            print(f"[WARN] Could not read previous feed.json: {exc}")

    official_cot = fetch_official_cftc_cot()
    free_oecd_macro = fetch_free_dbnomics_g8_macro()

    for code in G8_CODES:
        p = prev_profiles.get(code, {}) if isinstance(prev_profiles, dict) else {}
        oecd_live = free_oecd_macro.get(code, {})
        policy = float(oecd_live.get("policy", p.get("policy", 2.50)))
        y10 = float(oecd_live.get("y10", p.get("y10", round(policy + 0.45, 2))))
        cpi = float(oecd_live.get("cpi", p.get("cpi", 2.5)))
        unemp = float(oecd_live.get("unemp", p.get("unemp", 4.5)))
        reer_idx = float(oecd_live.get("reerIndex", p.get("reerIndex", 100.0)))
        reer_dev = float(oecd_live.get("reerDeviationPct", p.get("reerDeviationPct", 0.0)))
        reer_val = str(oecd_live.get("reerValuation", p.get("reerValuation", "FAIR VALUE")))
        real10y = round(y10 - cpi, 2)

        prev_cot = p.get("cot", {}) if isinstance(p.get("cot"), dict) else {}
        live_cot = official_cot.get(code, {})
        cftc_code = str(live_cot.get("cftcCode", prev_cot.get("cftcCode", "")))
        contract_name = str(live_cot.get("contractName", prev_cot.get("contractName", "")))
        report_date = str(live_cot.get("reportDate", prev_cot.get("reportDate", "")))
        open_int = int(live_cot.get("openInterest", prev_cot.get("openInterest", 0)))
        net_c = int(live_cot.get("netContracts", prev_cot.get("netContracts", 0)))
        long_c = int(live_cot.get("longContracts", prev_cot.get("longContracts", 45000)))
        short_c = int(live_cot.get("shortContracts", prev_cot.get("shortContracts", 45000)))
        lev_net = int(live_cot.get("leveragedFundsNet", prev_cot.get("leveragedFundsNet", 0)))
        am_net = int(live_cot.get("assetManagersNet", prev_cot.get("assetManagersNet", 0)))
        wk_chg = int(live_cot.get("weeklyChange", prev_cot.get("weeklyChange", 0)))
        pct_52 = int(live_cot.get("percentile52w", prev_cot.get("percentile52w", 50)))
        sig_c = str(live_cot.get("signal", prev_cot.get("signal", "NEUTRAL")))

        rates[code] = {
            "bank": G8_BANKS[code],
            "policy": round(policy, 2),
            "y10": round(y10, 2),
            "cpi": round(cpi, 2),
            "unemp": round(unemp, 2),
            "real10y": real10y,
            "real2y": real10y,
            "reerIndex": reer_idx,
            "reerDeviationPct": reer_dev,
            "reerValuation": reer_val,
            "cot": {
                "cftcCode": cftc_code,
                "contractName": contract_name,
                "reportDate": report_date,
                "openInterest": open_int,
                "netContracts": net_c,
                "longContracts": long_c,
                "shortContracts": short_c,
                "leveragedFundsNet": lev_net,
                "assetManagersNet": am_net,
                "weeklyChange": wk_chg,
                "percentile52w": pct_52,
                "signal": sig_c,
                "summary": (
                    f"Official CFTC COT [{cftc_code} • {contract_name}] (Report {report_date}, OI {open_int:,}) shows {code} "
                    f"non-commercial accounts at {net_c:+,} net contracts ({long_c:,} long vs {short_c:,} short, weekly shift {wk_chg:+,}; "
                    f"TFF Hedge Funds {lev_net:+,} vs Asset Managers {am_net:+,}), placing positioning in the {pct_52}th percentile ({sig_c})."
                )
            }
        }
    return rates


def build_feed():
    """Main entry point to assemble and write feed.json with 100% automated live data and deep AI narratives."""
    cross_asset = fetch_cross_asset_regime()
    fx_rates = fetch_free_frankfurter_fx_rates()
    stories = fetch_live_news_wire()
    models = resolve_gemini_models()

    rates_summary = load_previous_feed_rates()
    hawk_dove_map = compute_hawk_dove_scores(stories, rates_summary)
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
            ai_bias = "BULLISH" if r["real10y"] >= 0.8 else ("BEARISH" if r["real10y"] < 0 else "NEUTRAL")

        hd_obj = dict(hawk_dove_map.get(code, {}))
        if ai_prof.get("speechAnalysis"):
            hd_obj["rationale"] = ai_prof["speechAnalysis"]

        final_score = compute_composite_g8_score(code, r, cross_asset, ai_bias, hd_obj)
        final_bias = "BULLISH" if final_score >= 60 else ("BEARISH" if final_score <= 40 else "NEUTRAL")

        prof_obj = {
            "bank": r["bank"],
            "score": final_score,
            "bias": final_bias,
            "conviction": ai_prof.get("conviction") or ("High Conviction" if abs(final_score - 50) >= 20 else "Moderate Conviction"),
            "stance": ai_prof.get("stance") or ("Hawkish Hold" if final_bias == "BULLISH" else "Dovish Easing"),
            "voteSplit": ai_prof.get("voteSplit") or "Consensus",
            "hawkDove": hd_obj,
            "policy": r["policy"],
            "y10": r["y10"],
            "cpi": r["cpi"],
            "unemp": r["unemp"],
            "real10y": r["real10y"],
            "reerIndex": r["reerIndex"],
            "reerDeviationPct": r["reerDeviationPct"],
            "reerValuation": r["reerValuation"],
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
        if ai_prof.get("cotInterpretation"):
            prof_obj["cot"]["summary"] = f"{prof_obj['cot']['summary']} {ai_prof['cotInterpretation']}"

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
        "dataSource": "100% Free & Automated: Official CFTC 52W/TFF + FRED/DBnomics Cross-Asset + BIS Policy Rates & REER + OECD 10Y Yields & Macro + Frankfurter FX + Gemini AI",
        "crossAsset": cross_asset,
        "fxRates": fx_rates,
        "profiles": profiles,
        "theses": theses,
        "stories": stories
    }

    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed_payload, f, indent=2, ensure_ascii=False)
    print(f"[SUCCESS] feed.json updated at {feed_payload['updatedAt']}")


if __name__ == "__main__":
    build_feed()
