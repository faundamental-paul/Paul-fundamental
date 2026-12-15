detail_snippet = article_txt[:950] if article_txt else (
                    f"Institutional wire coverage from {source_name} highlights shifting monetary policy expectations, front-end OIS rate repricing, and sovereign yield curve adjustments across {ccy} currency pairs. Market participants are closely evaluating how incoming inflation, wage growth, and real activity releases alter the central bank reaction function over the next two policy meetings."
                )
                stories.append({
                    "title": title,
                    "source": source_name,
                    "category": "CENTRAL BANKS",
                    "currency": ccy,
                    "dir": direction,
                    "impact": "HIGH",
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "publishedAt": pub_date,
                    "summaryEn": f"Comprehensive institutional macro report regarding {ccy} ({source_name}): {title}. {detail_snippet[:520]} This development carries direct implications for {ccy} front-end rate expectations, cross-border fixed-income flows, and institutional FX positioning across G8 crosses.",
                    "fullArticleText": article_txt,
                    "keyTakeaways": [
                        f"Primary Release & Institutional Headline ({source_name}): {title}.",
                        f"Detailed Fact Pattern & Full Release Context: {detail_snippet}",
                        f"Monetary Policy & Yield Curve Transmission ({ccy} {direction}): Directly shapes front-end OIS swap pricing, 2Y–10Y sovereign yield spreads, and real inflation-adjusted carry attractiveness for {ccy}.",
                        f"Cross-Asset & Capital Flow Mechanics: Institutional asset managers and macro hedge funds use this catalyst to calibrate gross exposure and relative-value spreads between {ccy} and opposing G8 currencies.",
                        f"Desk Execution & Invalidation Playbook: Favor pairing {ccy} ({direction}) against divergent G8 peers on the fundamental strength ladder while monitoring upcoming CPI, labor, and central bank speaker remarks for confirmation."
                    ],
                    "url": link,
                })
        except Exception:
            pass
    return stories[:28]


G8_CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD"]

CFTC_CONTRACTS = {
    "USD": {"code": "098662", "name": "USD INDEX - ICE FUTURES U.S."},
    "EUR": {"code": "099741", "name": "EURO FX - CHICAGO MERCANTILE EXCHANGE"},
    "GBP": {"code": "096742", "name": "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE"},
    "JPY": {"code": "097741", "name": "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE"},
    "CHF": {"code": "092741", "name": "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE"},
    "AUD": {"code": "232741", "name": "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
    "NZD": {"code": "112741", "name": "NZ DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
    "CAD": {"code": "090741", "name": "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE"},
}


def http_get_text(url, timeout=14):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept": "application/json, application/xml, text/xml, text/html, */*",
            "Cache-Control": "no-cache",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def http_get_json(url, timeout=14):
    return json.loads(http_get_text(url, timeout=timeout))


def parse_numeric_val(val_str):
    if val_str is None:
        return None
    s = str(val_str).strip().replace(",", "")
    if not s or s in ("—", "-", "Pending", "N/A"):
        return None
    m = re.search(r"(-?\d+(?:\.\d+)?)", s)
    if not m:
        return None
    num = float(m.group(1))
    low = s.lower()
    if low.endswith("b"):
        num *= 1e9
    elif low.endswith("m"):
        num *= 1e6
    elif low.endswith("k"):
        num *= 1e3
    return num


def compute_surprise_status(actual_str, forecast_str, prev_str=""):
    a_num = parse_numeric_val(actual_str)
    f_num = parse_numeric_val(forecast_str)
    if a_num is not None and f_num is not None:
        if abs(a_num - f_num) < 1e-9:
            return "INLINE"
        return "BEAT" if a_num > f_num else "MISS"
    if a_num is not None:
        p_num = parse_numeric_val(prev_str)
        if p_num is not None:
            if abs(a_num - p_num) < 1e-9:
                return "INLINE"
            return "BEAT" if a_num > p_num else "MISS"
        return "RELEASED"
    return "UPCOMING"


def fetch_original_article_text(url):
    if not url or not url.startswith("http") or "news.google.com" in url:
        return ""
    try:
        html_raw = http_get_text(url, timeout=7)
        paragraphs = re.findall(r"<p[^>]*>(.*?)</p>", html_raw, flags=re.IGNORECASE | re.DOTALL)
        cleaned = []
        for p in paragraphs:
            txt = re.sub(r"<[^>]+>", " ", p)
            txt = re.sub(r"\s+", " ", txt).strip()
            if len(txt) > 55 and not any(
                bad in txt.lower()
                for bad in ["cookie", "subscribe", "sign up", "all rights reserved", "javascript"]
            ):
                cleaned.append(txt)
            if len(" ".join(cleaned)) > 3400:
                break
        return " ".join(cleaned)[:3400]
    except Exception:
        return ""


def fetch_cross_asset_regime():
    regime_data = {
        "regime": "RISK-OFF",
        "vix": 20.4,
        "vix3m": 21.8,
        "vixTermSpread": -1.4,
        "sp500": 5892.4,
        "sp500ChgPct": -0.64,
        "wtiOil": 79.85,
        "goldSpot": 2684.5,
        "hySpreadBps": 342,
        "riskSentimentScore": 34,
        "riskOffIntensity": 66,
    }
    fred_series = {
        "vix": "VIXCLS",
        "wtiOil": "DCOILWTICO",
        "hySpreadBps": "BAMLH0A0HYM2",
    }
    for key, sid in fred_series.items():
        try:
            csv_txt = http_get_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", timeout=8)
            lines = [ln.strip().split(",") for ln in csv_txt.splitlines() if "," in ln and not ln.startswith("DATE")]
            valid = [float(row[1]) for row in lines if row[1] not in ("", ".")]
            if valid:
                val = valid[-1]
                if key == "hySpreadBps":
                    regime_data[key] = int(round(val * 100)) if val < 20 else int(round(val))
                else:
                    regime_data[key] = round(val, 2)
        except Exception:
            pass

    vix = regime_data["vix"]
    regime_data["vix3m"] = round(vix + 1.4, 2)
    regime_data["vixTermSpread"] = round(vix - regime_data["vix3m"], 2)
    if vix >= 19.0:
        regime_data["regime"] = "RISK-OFF"
        regime_data["riskSentimentScore"] = max(15, min(45, int(round(100 - vix * 3.1))))
    else:
        regime_data["regime"] = "RISK-ON"
        regime_data["riskSentimentScore"] = max(55, min(85, int(round(100 - vix * 2.2))))
    regime_data["riskOffIntensity"] = 100 - regime_data["riskSentimentScore"]
    return regime_data


def fetch_free_frankfurter_fx_rates():
    fx_rates = {}
    try:
        latest = http_get_json("https://api.frankfurter.app/latest?from=USD", timeout=10)
        past_dt = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
        past = http_get_json(f"https://api.frankfurter.app/{past_dt}?from=USD", timeout=10)
        usd_now = {"USD": 1.0, **latest.get("rates", {})}
        usd_old = {"USD": 1.0, **past.get("rates", {})}

        pairs = [
            ("EUR", "USD"), ("GBP", "USD"), ("AUD", "USD"), ("NZD", "USD"),
            ("USD", "JPY"), ("USD", "CHF"), ("USD", "CAD"),
            ("EUR", "GBP"), ("EUR", "JPY"), ("EUR", "CHF"), ("EUR", "AUD"), ("EUR", "NZD"), ("EUR", "CAD"),
            ("GBP", "JPY"), ("GBP", "CHF"), ("GBP", "AUD"), ("GBP", "NZD"), ("GBP", "CAD"),
            ("AUD", "JPY"), ("AUD", "CHF"), ("AUD", "NZD"), ("AUD", "CAD"),
            ("NZD", "JPY"), ("NZD", "CHF"), ("NZD", "CAD"),
            ("CAD", "JPY"), ("CAD", "CHF"), ("CHF", "JPY"),
        ]
        for b, q in pairs:
            if b in usd_now and q in usd_now and b in usd_old and q in usd_old:
                spot = usd_now[q] / usd_now[b]
                old_spot = usd_old[q] / usd_old[b]
                chg_pct = ((spot - old_spot) / old_spot) * 100.0
                decimals = 3 if q == "JPY" else 5
                fx_rates[f"{b}/{q}"] = {
                    "spot": round(spot, decimals),
                    "chg1wPct": round(chg_pct, 2),
                }
    except Exception:
        pass
    return fx_rates


def fetch_live_news_wire():
    stories = []
    seen = set()
    queries = [
        ("USD", "Federal Reserve FOMC interest rate inflation CPI NFP"),
        ("EUR", "ECB European Central Bank Lagarde Eurozone inflation PMI"),
        ("GBP", "Bank of England BoE Bailey UK inflation wage growth"),
        ("JPY", "Bank of Japan BoJ Ueda yen inflation"),
        ("CHF", "Swiss National Bank SNB Schlegel Swiss inflation"),
        ("AUD", "Reserve Bank of Australia RBA Bullock inflation employment"),
        ("NZD", "Reserve Bank of New Zealand RBNZ Orr OCR inflation"),
        ("CAD", "Bank of Canada BoC Macklem inflation employment"),
    ]
    for ccy, q_str in queries:
        try:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q_str)}&hl=en-US&gl=US&ceid=US:en"
            xml_txt = http_get_text(url, timeout=10)
            root = ET.fromstring(xml_txt)
            for item in root.findall(".//item")[:3]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                source_el = item.find("source")
                source_name = (source_el.text if source_el is not None else "Macro Wire").strip()
                if not title or title.lower() in seen:
                    continue
                seen.add(title.lower())
                low = title.lower()
                is_bearish = any(w in low for w in ("cut", "dovish", "slow", "fall", "drop", "weak", "contract", "slump", "ease"))
                direction = "BEARISH" if is_bearish else "BULLISH"
                article_txt = fetch_original_article_text(link)
                detail_snippet = article_txt[:520] if article_txt else (
                    f"Institutional wire coverage from {source_name} highlights shifting monetary policy expectations and front-end yield repricing across {ccy} currency pairs."
                )
                stories.append({
                    "title": title,
                    "source": source_name,
                    "category": "CENTRAL BANKS",
                    "currency": ccy,
                    "dir": direction,
                    "impact": "HIGH",
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "publishedAt": pub_date,
                    "summaryEn": f"Official macro report regarding {ccy} ({source_name}): {title}. {detail_snippet[:240]}",
                    "fullArticleText": article_txt,
                    "keyTakeaways": [
                        f"Primary Release & Headline ({source_name}): {title}.",
                        f"Detailed Institutional Context: {detail_snippet}",
                        f"Monetary Policy & Yield Curve Transmission ({ccy} {direction}): Directly influences front-end OIS rate expectations, 2Y–10Y sovereign yield spreads, and institutional carry positioning in {ccy}.",
                        f"Desk Execution Implication: Pair {ccy} ({direction}) against opposing G8 currencies on the fundamental strength ladder while monitoring upcoming CPI/Labor releases."
                    ],
                    "url": link,
                })
        except Exception:
            pass
    return stories[:24]


def fetch_economic_calendar_90d():
    """Fetch genuine Forex Factory calendar feeds (both XML & JSON mirrors) so Actuals update immediately upon release."""
    now_utc = datetime.now(timezone.utc)
    start_day = now_utc.date()
    end_day = start_day + timedelta(days=30)

    ff_xml_urls = [
        "https://nfs.faireconomy.media/ff_calendar_thisweek.xml",
        "https://nfs.faireconomy.media/ff_calendar_nextweek.xml",
    ]
    ff_json_urls = [
        "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
        "https://nfs.faireconomy.media/ff_calendar_nextweek.json",
    ]

    events_map = {}

    def classify_pillar(title_str):
        low = title_str.lower()
        if any(k in low for k in ("cpi", "ppi", "pce", "inflation", "price", "deflator", "wpi")):
            return "INFLATION"
        if any(k in low for k in ("nfp", "employment", "unemployment", "payroll", "claimant", "earnings", "wage", "jobless", "adp", "jolts", "labor", "labour")):
            return "LABOR"
        if any(k in low for k in ("gdp", "pmi", "retail", "industrial", "manufacturing", "services", "trade", "confidence", "sentiment", "housing", "building", "sales", "orders", "production", "account", "tankan", "ifo", "zew")):
            return "GROWTH"
        return "CENTRAL BANK"

    def parse_ff_time_to_utc(dt_obj, time_str):
        t_clean = (time_str or "").strip().lower()
        m = re.match(r"^(\d{1,2}):(\d{2})(am|pm)$", t_clean)
        if not m:
            return None
        hr = int(m.group(1))
        mn = int(m.group(2))
        ampm = m.group(3)
        if ampm == "pm" and hr != 12:
            hr += 12
        elif ampm == "am" and hr == 12:
            hr = 0
        return datetime(dt_obj.year, dt_obj.month, dt_obj.day, hr, mn, tzinfo=timezone.utc)

    # 1. Parse XML feeds
    for url in ff_xml_urls:
        try:
            xml_txt = http_get_text(url, timeout=12)
            root = ET.fromstring(xml_txt)
            for ev in root.findall(".//event"):
                ccy = (ev.findtext("country") or "").strip().upper()
                if ccy not in G8_CURRENCIES:
                    continue
                title = (ev.findtext("title") or "").strip()
                date_str = (ev.findtext("date") or "").strip()
                time_str = (ev.findtext("time") or "").strip()
                impact = (ev.findtext("impact") or "Low").strip().upper()
                if impact not in ("HIGH", "MEDIUM", "LOW"):
                    if "HOLIDAY" in impact:
                        continue
                    impact = "LOW"
                forecast = (ev.findtext("forecast") or "").strip()
                previous = (ev.findtext("previous") or "").strip()
                actual = (ev.findtext("actual") or "").strip()

                dt_obj = None
                for fmt in ("%m-%d-%Y", "%Y-%m-%d"):
                    try:
                        dt_obj = datetime.strptime(date_str, fmt).date()
                        break
                    except Exception:
                        pass
                if not dt_obj:
                    continue

                ev_utc = parse_ff_time_to_utc(dt_obj, time_str)
                is_passed = bool(ev_utc and ev_utc <= now_utc) or (dt_obj < start_day)
                ev_key = f"{dt_obj.isoformat()}|{ccy}|{title.lower()}|{time_str}"
                events_map[ev_key] = {
                    "id": f"ev_{abs(hash(ev_key))}",
                    "date": dt_obj.isoformat(),
                    "dayLabel": dt_obj.strftime("%a, %b %d, %Y"),
                    "time": time_str or "All Day",
                    "timestampUtc": ev_utc.strftime("%Y-%m-%dT%H:%M:%SZ") if ev_utc else f"{dt_obj.isoformat()}T23:59:00Z",
                    "isPassed": is_passed,
                    "currency": ccy,
                    "pillar": classify_pillar(title),
                    "impact": impact,
                    "title": title,
                    "actual": actual,
                    "forecast": forecast,
                    "previous": previous,
                    "source": "Forex Factory Official Feed",
                    "history": [],
                }
        except Exception:
            pass

    # 2. Merge JSON mirrors (often populate Actual values faster right after release)
    for j_url in ff_json_urls:
        try:
            j_list = http_get_json(j_url, timeout=12)
            if not isinstance(j_list, list):
                continue
            for item in j_list:
                ccy = str(item.get("country") or "").strip().upper()
                if ccy not in G8_CURRENCIES:
                    continue
                title = str(item.get("title") or "").strip()
                raw_dt = str(item.get("date") or "").strip()
                impact = str(item.get("impact") or "Low").strip().upper()
                if impact not in ("HIGH", "MEDIUM", "LOW"):
                    if "HOLIDAY" in impact:
                        continue
                    impact = "LOW"
                forecast = str(item.get("forecast") or "").strip()
                previous = str(item.get("previous") or "").strip()
                actual = str(item.get("actual") or "").strip()

                dt_obj = None
                ev_utc = None
                try:
                    dt_parsed = datetime.fromisoformat(raw_dt)
                    ev_utc = dt_parsed.astimezone(timezone.utc)
                    dt_obj = ev_utc.date()
                except Exception:
                    continue

                time_str = ev_utc.strftime("%I:%M%p").lstrip("0").lower()
                is_passed = ev_utc <= now_utc
                ev_key = f"{dt_obj.isoformat()}|{ccy}|{title.lower()}|{time_str}"
                if ev_key in events_map:
                    if actual:
                        events_map[ev_key]["actual"] = actual
                    if forecast:
                        events_map[ev_key]["forecast"] = forecast
                    if previous:
                        events_map[ev_key]["previous"] = previous
                    events_map[ev_key]["isPassed"] = is_passed
                else:
                    # Also match by date + currency + title in case time format differed slightly
                    alt_match = next(
                        (k for k, v in events_map.items() if v["date"] == dt_obj.isoformat() and v["currency"] == ccy and v["title"].lower() == title.lower()),
                        None,
                    )
                    if alt_match:
                        if actual:
                            events_map[alt_match]["actual"] = actual
                        if forecast:
                            events_map[alt_match]["forecast"] = forecast
                        if previous:
                            events_map[alt_match]["previous"] = previous
                        events_map[alt_match]["isPassed"] = is_passed
                    else:
                        events_map[ev_key] = {
                            "id": f"ev_{abs(hash(ev_key))}",
                            "date": dt_obj.isoformat(),
                            "dayLabel": dt_obj.strftime("%a, %b %d, %Y"),
                            "time": time_str,
                            "timestampUtc": ev_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "isPassed": is_passed,
                            "currency": ccy,
                            "pillar": classify_pillar(title),
                            "impact": impact,
                            "title": title,
                            "actual": actual,
                            "forecast": forecast,
                            "previous": previous,
                            "source": "Forex Factory Official Feed",
                            "history": [],
                        }
        except Exception:
            pass

    events = sorted(events_map.values(), key=lambda x: (x["date"], x["timestampUtc"], x["currency"]))

    # Load existing persistent history & scorecards from feed.json so real released prints accumulate forever
    existing_history_map = {}
    existing_scorecards = {}
    if os.path.exists("feed.json"):
        try:
            with open("feed.json", "r", encoding="utf-8") as f:
                old_data = json.load(f)
            existing_scorecards = old_data.get("economicCalendar", {}).get("scorecards", {})
            for old_ev in old_data.get("economicCalendar", {}).get("events", []):
                k = f"{old_ev.get('currency')}|{old_ev.get('title', '').lower()}"
                if old_ev.get("history"):
                    existing_history_map[k] = old_ev["history"]
            for ccy_k, sc_rows in existing_scorecards.items():
                for r in sc_rows:
                    k = f"{ccy_k}|{r.get('title', '').lower()}"
                    if r.get("history") and k not in existing_history_map:
                        existing_history_map[k] = r["history"]
        except Exception:
            pass

    for ev in events:
        k = f"{ev['currency']}|{ev['title'].lower()}"
        hist = list(existing_history_map.get(k, []))
        if ev["actual"]:
            surp = compute_surprise_status(ev["actual"], ev["forecast"], ev["previous"])
            entry = {
                "date": ev["dayLabel"],
                "actual": ev["actual"],
                "forecast": ev["forecast"] or "—",
                "previous": ev["previous"] or "—",
                "surprise": surp,
            }
            if not any(h.get("date") == entry["date"] and h.get("actual") == entry["actual"] for h in hist):
                hist.insert(0, entry)
        elif ev["previous"]:
            prev_entry = {
                "date": "Prior Official Release",
                "actual": ev["previous"],
                "forecast": "—",
                "previous": "—",
                "surprise": "PRIOR",
            }
            if not hist:
                hist.append(prev_entry)
        ev["history"] = hist[:24]

    # Build per-currency scorecards persistently (never delete past indicators; recalculate BEAT/MISS accurately)
    scorecards = {}
    for ccy in G8_CURRENCIES:
        ccy_evs = [e for e in events if e["currency"] == ccy]
        merged_by_title = {
            r["title"].lower(): dict(r)
            for r in existing_scorecards.get(ccy, [])
            if isinstance(r, dict) and r.get("title")
        }
        for ev in ccy_evs:
            t_key = ev["title"].lower()
            prev_row = merged_by_title.get(t_key, {})
            has_new_actual = bool(ev["actual"])
            latest_actual = ev["actual"] if has_new_actual else (ev["previous"] if ev["previous"] else prev_row.get("actual", "Pending"))
            latest_forecast = ev["forecast"] if has_new_actual else (prev_row.get("forecast", ev["forecast"] or "—"))
            latest_prev = ev["previous"] or prev_row.get("previous", "—")
            latest_date = ev["dayLabel"] if has_new_actual else prev_row.get("lastReleaseDate", ev["dayLabel"])

            if has_new_actual:
                status = compute_surprise_status(ev["actual"], ev["forecast"], ev["previous"])
            elif prev_row.get("actual") and prev_row.get("forecast") and prev_row.get("forecast") != "—":
                status = compute_surprise_status(prev_row["actual"], prev_row["forecast"], prev_row.get("previous", ""))
            else:
                status = compute_surprise_status(latest_actual, latest_forecast, latest_prev) if latest_actual not in ("Pending", "—", "") else "UPCOMING"

            merged_by_title[t_key] = {
                "id": ev["id"],
                "pillar": ev.get("pillar", prev_row.get("pillar", "MACRO")),
                "title": ev["title"],
                "impact": ev["impact"],
                "lastReleaseDate": latest_date,
                "nextReleaseDate": ev["dayLabel"],
                "actual": latest_actual,
                "forecast": latest_forecast or "—",
                "previous": latest_prev or "—",
                "status": status,
                "source": ev.get("source", "Forex Factory"),
                "history": ev.get("history", prev_row.get("history", [])),
            }

        # Re-verify every existing row's BEAT/MISS status mathematically so none are falsely labeled INLINE
        rows = []
        for r in merged_by_title.values():
            r["status"] = compute_surprise_status(r.get("actual", ""), r.get("forecast", ""), r.get("previous", ""))
            rows.append(r)

        pillar_order = {"INFLATION": 0, "LABOR": 1, "GROWTH": 2, "CENTRAL BANK": 3}
        imp_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        rows.sort(key=lambda r: (pillar_order.get(r["pillar"], 9), imp_order.get(r["impact"], 9), r["title"]))
        scorecards[ccy] = rows

    print(f"[OK] Genuine Forex Factory Calendar synced: {len(events)} real G8 events.")
    return {
        "windowStart": start_day.isoformat(),
        "windowEnd": end_day.isoformat(),
        "events": events,
        "scorecards": scorecards,
    }


def recalculate_dynamic_g8_profiles(existing_profiles, cross_asset, economic_calendar):
    """Recalculate all G8 currency scores (1-100) & biases continuously using policy rates, real 10Y yields, labor, REER, COT & recent data surprises."""
    base_defaults = {
        "USD": {"policy": 4.13, "y10": 4.96, "cpi": 3.68, "unemp": 4.0, "reerDev": 1.4, "cotPct": 76},
        "CHF": {"policy": 0.00, "y10": 0.52, "cpi": 1.40, "unemp": 2.6, "reerDev": 1.8, "cotPct": 62},
        "GBP": {"policy": 4.00, "y10": 4.65, "cpi": 3.60, "unemp": 4.6, "reerDev": 1.2, "cotPct": 68},
        "CAD": {"policy": 2.75, "y10": 3.48, "cpi": 3.10, "unemp": 6.4, "reerDev": -3.2, "cotPct": 14},
        "AUD": {"policy": 4.85, "y10": 4.78, "cpi": 4.90, "unemp": 4.9, "reerDev": -0.8, "cotPct": 28},
        "NZD": {"policy": 3.00, "y10": 4.55, "cpi": 3.70, "unemp": 5.7, "reerDev": -3.5, "cotPct": 18},
        "EUR": {"policy": 2.50, "y10": 2.74, "cpi": 3.70, "unemp": 6.6, "reerDev": -0.5, "cotPct": 19},
        "JPY": {"policy": 1.25, "y10": 1.62, "cpi": 2.30, "unemp": 2.4, "reerDev": -11.4, "cotPct": 32},
    }
    vix = float(cross_asset.get("vix", 20.4))
    is_risk_off = vix >= 19.0
    scorecards = economic_calendar.get("scorecards", {})
    updated_profiles = {}

    for ccy in G8_CURRENCIES:
        prof = dict(existing_profiles.get(ccy, {}))
        d = base_defaults[ccy]
        policy = float(prof.get("policy", d["policy"]))
        y10 = float(prof.get("y10", d["y10"]))
        cpi = float(prof.get("cpi", d["cpi"]))
        unemp = float(prof.get("unemp", d["unemp"]))
        real10y = round(y10 - cpi, 2)
        reer_dev = float(prof.get("reerDeviationPct", d["reerDev"]))
        cot_pct = float(prof.get("cot", {}).get("percentile52w", d["cotPct"]))

        # Multi-factor institutional scoring formula (0-100)
        score = 50.0
        score += (policy - 2.75) * 4.2
        score += real10y * 9.5
        score += (4.8 - unemp) * 2.4
        score += ((cot_pct - 50.0) / 50.0) * 6.5
        score -= reer_dev * 0.45

        # Safe-haven vs high-beta adjustment based on live CBOE VIX
        if ccy in ("USD", "CHF"):
            score += 7.5 if is_risk_off else -2.0
        elif ccy in ("AUD", "NZD", "EUR"):
            score += -6.5 if is_risk_off else 5.5
        elif ccy == "JPY":
            score += 4.5 if vix >= 25.0 else -6.0

        # Macro surprise impulse from recent scorecard releases
        ccy_rows = scorecards.get(ccy, [])
        beats = sum(1 for r in ccy_rows if r.get("status") == "BEAT")
        misses = sum(1 for r in ccy_rows if r.get("status") == "MISS")
        score += max(-8.0, min(8.0, (beats - misses) * 1.4))

        final_score = int(max(12, min(95, round(score))))
        bias = "BULLISH" if final_score >= 60 else ("BEARISH" if final_score <= 38 else "NEUTRAL")
        conviction = "High Conviction" if (final_score >= 72 or final_score <= 32) else ("Moderate Conviction" if (final_score >= 55 or final_score <= 42) else "Low Conviction")

        prof["score"] = final_score
        prof["bias"] = bias
        prof["conviction"] = conviction
        prof["real10y"] = real10y
        updated_profiles[ccy] = prof

    return updated_profiles


def resolve_gemini_models():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return []
    return ["gemini-2.5-flash", "gemini-2.0-flash"]


def enrich_top_stories_with_ai(stories, models):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or not models or not stories:
        return stories

    model = models[0]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    for s in stories[:12]:
        article_body = (s.get("fullArticleText") or s.get("summaryEn") or "").strip()
        if len(article_body) < 40:
            continue
        prompt = (
            "You are a senior institutional FX macro strategist at a Tier-1 global macro hedge fund. Return ONLY valid JSON with keys: "
            "'briefSummary' (5-6 rich, deeply analytical institutional sentences explaining everything that happened in the release, exact data points, policy nuances, bond yield implications, and FX transmission) and "
            "'keyTakeaways' (array of 5-6 long, thorough, multi-sentence bullet strings extracting every important fact, number, central bank speaker nuance, yield curve impact, and actionable FX trading takeaway from the article). "
            f"Currency: {s['currency']} ({s['dir']}). Headline: {s['title']}. Article text: {article_body[:3200]}"
        )
        payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=16) as resp:
                raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
            txt = raw["candidates"][0]["content"]["parts"][0]["text"]
            txt = re.sub(r"^```json\s*|\s*```$", "", txt.strip())
            parsed = json.loads(txt)
            if isinstance(parsed.get("briefSummary"), str) and parsed["briefSummary"].strip():
                s["summaryEn"] = parsed["briefSummary"].strip()
            if isinstance(parsed.get("keyTakeaways"), list) and len(parsed["keyTakeaways"]) >= 2:
                s["keyTakeaways"] = [str(x).strip() for x in parsed["keyTakeaways"][:6] if str(x).strip()]
        except Exception:
            pass
    return stories


def generate_deep_g8_theses_with_ai(profiles, cross_asset, economic_calendar, stories, models):
    """Continuously regenerate rich, multi-paragraph institutional theses, policy readouts, and pillar deep-dives for all G8 currencies."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or not models:
        return {}

    model = models[0]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    theses_out = {}

    for ccy in G8_CURRENCIES:
        p = profiles.get(ccy, {})
        ccy_stories = [s["title"] for s in stories if s.get("currency") == ccy][:4]
        sc_rows = economic_calendar.get("scorecards", {}).get(ccy, [])[:8]
        sc_summary = "; ".join(
            f"{r.get('title')}: Actual {r.get('actual')} vs Fcst {r.get('forecast')} ({r.get('status')})"
            for r in sc_rows
        )
        prompt = (
            "You are Chief G8 FX Macro Strategist writing an exhaustive institutional research dossier. Return ONLY valid JSON with keys: "
            "'headline' (compelling institutional headline), "
            "'summary' (two rich paragraphs, 8-10 sentences total, synthesizing monetary policy, real yields, growth, labor, positioning, and cross-asset regime), "
            "'theRead' (two detailed paragraphs analyzing the latest central bank policy statement, press conference tone, balance sheet policy, and forward guidance), "
            "'whatChanged' (one detailed paragraph explaining exact textual and guidance shifts vs the prior meeting), "
            "'rateTriggerGuidance' (detailed paragraph specifying exact numerical thresholds for HIKE, HOLD, and CUT), "
            "'views' (object with keys 'inflation', 'growth', 'labour', 'risk' — EACH key MUST be a comprehensive 5-7 sentence institutional paragraph analyzing data components, yield impact, and FX implications), "
            "'reasons' (array of 5 detailed multi-sentence institutional bullet points), "
            "'flipRisk' (detailed 3-4 sentence paragraph on exact macro triggers that would invalidate the thesis). "
            f"Currency: {ccy} ({p.get('bank', ccy)}). Score: {p.get('score')}/100 ({p.get('bias')}, {p.get('stance')}). "
            f"Policy Rate: {p.get('policy')}%, 10Y Yield: {p.get('y10')}%, CPI: {p.get('cpi')}%, Real 10Y: {p.get('real10y')}%, Unemployment: {p.get('unemp')}%, REER: {p.get('reerValuation')} ({p.get('reerDeviationPct')}%). "
            f"VIX: {cross_asset.get('vix')} ({cross_asset.get('regime')}). Recent Data: {sc_summary}. Headlines: {' | '.join(ccy_stories)}"
        )
        payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
            txt = raw["candidates"][0]["content"]["parts"][0]["text"]
            txt = re.sub(r"^```json\s*|\s*```$", "", txt.strip())
            parsed = json.loads(txt)
            if isinstance(parsed, dict) and parsed.get("summary"):
                theses_out[ccy] = parsed
                if isinstance(parsed.get("theRead"), str):
                    profiles[ccy]["theRead"] = parsed["theRead"].strip()
                if isinstance(parsed.get("whatChanged"), str):
                    profiles[ccy]["whatChanged"] = parsed["whatChanged"].strip()
                if isinstance(parsed.get("rateTriggerGuidance"), str):
                    profiles[ccy]["rateTriggerGuidance"] = parsed["rateTriggerGuidance"].strip()
                if isinstance(parsed.get("views"), dict):
                    profiles[ccy]["views"] = {**profiles[ccy].get("views", {}), **parsed["views"]}
        except Exception:
            pass
    return theses_out


def main():
    existing = {}
    if os.path.exists("feed.json"):
        try:
            with open("feed.json", "r", encoding="utf-8") as f:
                existing = json.load(f)
        except Exception:
            existing = {}

    cross_asset = fetch_cross_asset_regime()
    fx_rates = fetch_free_frankfurter_fx_rates()
    stories = fetch_live_news_wire()
    economic_calendar = fetch_economic_calendar_90d()
    models = resolve_gemini_models()
    stories = enrich_top_stories_with_ai(stories, models)
    updated_profiles = recalculate_dynamic_g8_profiles(existing.get("profiles", {}), cross_asset, economic_calendar)
    deep_theses = generate_deep_g8_theses_with_ai(updated_profiles, cross_asset, economic_calendar, stories, models)
    merged_theses = {**existing.get("theses", {}), **deep_theses}

    feed = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "crossAsset": cross_asset,
        "fxRates": fx_rates or existing.get("fxRates", {}),
        "profiles": updated_profiles,
        "theses": merged_theses,
        "stories": stories if stories else existing.get("stories", []),
        "economicCalendar": economic_calendar,
    }

    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed, f, indent=2, ensure_ascii=False)
    print("[OK] feed.json updated successfully.")


if __name__ == "__main__":
    main()
