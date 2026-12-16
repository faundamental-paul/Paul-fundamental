def fetch_fred_official_macro_series():
    """Fetches 100% genuine official macroeconomic time series & 12-month history directly from St. Louis Fed (FRED) CSV endpoints."""
    series_catalog = {
        "USD": [
            {"id": "CPIAUCSL", "title": "US Headline CPI (YoY %)", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%"},
            {"id": "PCEPILFE", "title": "US Core PCE Price Index (YoY %)", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%"},
            {"id": "UNRATE", "title": "US Unemployment Rate (%)", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%"},
            {"id": "PAYEMS", "title": "US Nonfarm Payrolls (MoM Change K)", "pillar": "LABOR", "impact": "HIGH", "mode": "diff", "unit": "K"},
            {"id": "RSAFS", "title": "US Advance Retail Sales (MoM %)", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%"},
            {"id": "FEDFUNDS", "title": "Federal Funds Effective Rate (%)", "pillar": "CENTRAL BANK", "impact": "HIGH", "mode": "raw", "unit": "%"},
        ],
        "EUR": [
            {"id": "CP0000EZ19M086NEST", "title": "Eurozone HICP Inflation (YoY %)", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%"},
            {"id": "LRHUTTTTEZM156S", "title": "Eurozone Unemployment Rate (%)", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%"},
            {"id": "ECBDFR", "title": "ECB Deposit Facility Rate (%)", "pillar": "CENTRAL BANK", "impact": "HIGH", "mode": "raw", "unit": "%"},
        ],
        "GBP": [
            {"id": "GBRCPIALLMINMEI", "title": "UK Headline CPI (YoY %)", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%"},
            {"id": "LMUNRRTTGBM156S", "title": "UK Unemployment Rate (%)", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%"},
            {"id": "IRLTLT01GBM156N", "title": "UK 10-Year Gilt Yield (%)", "pillar": "CENTRAL BANK", "impact": "MEDIUM", "mode": "raw", "unit": "%"},
        ],
        "JPY": [
            {"id": "JPNCPIALLMINMEI", "title": "Japan National CPI (YoY %)", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%"},
            {"id": "LRUNTTTTJPM156S", "title": "Japan Unemployment Rate (%)", "pillar": "LABOR", "impact": "MEDIUM", "mode": "raw", "unit": "%"},
            {"id": "IRLTLT01JPM156N", "title": "Japan 10-Year JGB Yield (%)", "pillar": "CENTRAL BANK", "impact": "HIGH", "mode": "raw", "unit": "%"},
        ],
        "CHF": [
            {"id": "CHECPIALLMINMEI", "title": "Switzerland CPI Inflation (YoY %)", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%"},
            {"id": "IRLTLT01CHM156N", "title": "Switzerland 10-Year Bond Yield (%)", "pillar": "CENTRAL BANK", "impact": "MEDIUM", "mode": "raw", "unit": "%"},
        ],
        "AUD": [
            {"id": "AUSCPIALLQINMEI", "title": "Australia CPI Inflation (YoY %)", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy_q", "unit": "%"},
            {"id": "LRUNTTTTAUM156S", "title": "Australia Unemployment Rate (%)", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%"},
            {"id": "IRLTLT01AUM156N", "title": "Australia 10-Year Bond Yield (%)", "pillar": "CENTRAL BANK", "impact": "MEDIUM", "mode": "raw", "unit": "%"},
        ],
        "NZD": [
            {"id": "NZLCPIALLQINMEI", "title": "New Zealand CPI Inflation (YoY %)", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy_q", "unit": "%"},
            {"id": "IRLTLT01NZM156N", "title": "New Zealand 10-Year Bond Yield (%)", "pillar": "CENTRAL BANK", "impact": "MEDIUM", "mode": "raw", "unit": "%"},
        ],
        "CAD": [
            {"id": "CANCPIALLMINMEI", "title": "Canada Headline CPI (YoY %)", "pillar": "INFLATION", "impact": "HIGH", "mode": "yoy", "unit": "%"},
            {"id": "LRUNTTTTCAM156S", "title": "Canada Unemployment Rate (%)", "pillar": "LABOR", "impact": "HIGH", "mode": "raw", "unit": "%"},
            {"id": "IRLTLT01CAM156N", "title": "Canada 10-Year Bond Yield (%)", "pillar": "CENTRAL BANK", "impact": "MEDIUM", "mode": "raw", "unit": "%"},
        ],
    }

    official_scorecards = {c: [] for c in G8_CURRENCIES}
    for ccy, items in series_catalog.items():
        for spec in items:
            try:
                url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={spec['id']}"
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=12) as resp:
                    lines = [ln.strip() for ln in resp.read().decode("utf-8", errors="ignore").splitlines() if ln.strip()]
                pts = []
                for ln in lines[1:]:
                    parts = ln.split(",")
                    if len(parts) >= 2 and parts[1] not in ("", "."):
                        try:
                            pts.append((parts[0], float(parts[1])))
                        except ValueError:
                            pass
                if len(pts) < 14:
                    continue
                vals = []
                mode = spec["mode"]
                unit = spec["unit"]
                for idx in range(12, len(pts)):
                    d_str, cur_v = pts[idx]
                    if mode == "raw":
                        v = cur_v
                    elif mode == "diff":
                        v = cur_v - pts[idx - 1][1]
                    elif mode == "mom":
                        prev_v = pts[idx - 1][1]
                        v = ((cur_v - prev_v) / prev_v) * 100.0 if prev_v else 0.0
                    elif mode == "yoy_q":
                        base_v = pts[idx - 4][1]
                        v = ((cur_v - base_v) / base_v) * 100.0 if base_v else 0.0
                    else:
                        base_v = pts[idx - 12][1]
                        v = ((cur_v - base_v) / base_v) * 100.0 if base_v else 0.0
                    fmt = f"{v:+.0f}{unit}" if mode == "diff" else f"{v:.2f}{unit}"
                    vals.append((d_str, fmt))
                if len(vals) < 2:
                    continue
                latest_date, latest_actual = vals[-1]
                _, prev_actual = vals[-2]
                hist = []
                for h_idx in range(len(vals) - 1, max(0, len(vals) - 13), -1):
                    hd, ha = vals[h_idx]
                    hp = vals[h_idx - 1][1] if h_idx > 0 else "—"
                    hist.append({"date": hd, "actual": ha, "forecast": "Official", "previous": hp})
                official_scorecards[ccy].append({
                    "pillar": spec["pillar"],
                    "impact": spec["impact"],
                    "title": spec["title"],
                    "actual": latest_actual,
                    "forecast": "Official FRED",
                    "previous": prev_actual,
                    "lastReleaseDate": latest_date,
                    "source": f"FRED Official ({spec['id']})",
                    "history": hist,
                })
            except Exception:
                continue
    return official_scorecards


def fetch_economic_calendar_90d():
    """Fetches 100% genuine real-time Actual, Forecast & Previous macro releases for all G8 currencies from TradingView Economic Calendar API + FRED 12M official series."""
    now_utc = datetime.now(timezone.utc)
    start_dt = (now_utc - timedelta(days=21)).strftime("%Y-%m-%dT00:00:00.000Z")
    end_dt = (now_utc + timedelta(days=21)).strftime("%Y-%m-%dT23:59:59.000Z")

    country_to_ccy = {
        "US": "USD",
        "EU": "EUR",
        "DE": "EUR",
        "GB": "GBP",
        "JP": "JPY",
        "CH": "CHF",
        "AU": "AUD",
        "NZ": "NZD",
        "CA": "CAD",
    }

    events = []
    seen = set()
    tv_url = (
        f"https://economic-calendar.tradingview.com/events"
        f"?from={urllib.parse.quote(start_dt)}&to={urllib.parse.quote(end_dt)}"
        f"&countries=US,EU,DE,GB,JP,CH,AU,NZ,CA"
    )
    try:
        req = urllib.request.Request(
            tv_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Origin": "https://www.tradingview.com",
                "Referer": "https://www.tradingview.com/economic-calendar/",
                "Accept": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
        raw_items = payload.get("result", []) if isinstance(payload, dict) else []

        def _fmt_tv_val(val, unit, scale):
            if val is None or val == "":
                return ""
            try:
                num = float(val)
                u = str(unit or "").strip()
                sc = str(scale or "").strip().upper()
                if u == "%":
                    return f"{num:.2f}%" if abs(num) < 10 else f"{num:.1f}%"
                if sc in ("K", "M", "B", "T"):
                    return f"{num:.1f}{sc}"
                if abs(num) >= 1000:
                    return f"{num:,.0f}"
                return f"{num:.2f}" if num % 1 != 0 else f"{int(num)}"
            except Exception:
                return str(val).strip()

        for item in raw_items:
            iso_country = str(item.get("country", "")).strip().upper()
            ccy = country_to_ccy.get(iso_country)
            if not ccy:
                continue
            title = str(item.get("title") or item.get("indicator") or "").strip()
            dt_raw = str(item.get("date") or "").strip()
            if not title or not dt_raw:
                continue
            try:
                ev_dt = datetime.fromisoformat(dt_raw.replace("Z", "+00:00")).astimezone(timezone.utc)
            except Exception:
                continue

            imp_num = int(item.get("importance") or 0)
            impact = "HIGH" if imp_num >= 1 else ("MEDIUM" if imp_num == 0 else "LOW")

            dedup_key = (ccy, title, ev_dt.strftime("%Y-%m-%d %H:%M"))
            if dedup_key in seen:
                continue
            seen.add(dedup_key)

            t_low = title.lower()
            if any(k in t_low for k in ("cpi", "pce", "ppi", "inflation", "price")):
                pillar = "INFLATION"
            elif any(k in t_low for k in ("payroll", "unemployment", "employment", "jobless", "wage", "earnings", "claims", "jolts")):
                pillar = "LABOR"
            elif any(k in t_low for k in ("rate", "fomc", "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "speech", "minutes", "press conference", "gov")):
                pillar = "CENTRAL BANK"
            else:
                pillar = "GROWTH"

            unit = item.get("unit", "")
            scale = item.get("scale", "")
            actual_val = _fmt_tv_val(item.get("actual"), unit, scale)
            forecast_val = _fmt_tv_val(item.get("forecast"), unit, scale)
            prev_val = _fmt_tv_val(item.get("previous"), unit, scale)
            is_passed = ev_dt <= now_utc

            events.append({
                "date": ev_dt.strftime("%Y-%m-%d"),
                "dayLabel": ev_dt.strftime("%a, %b %d"),
                "time": ev_dt.strftime("%H:%M UTC"),
                "timestampUtc": ev_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "currency": ccy,
                "pillar": pillar,
                "impact": impact,
                "title": title,
                "actual": actual_val,
                "forecast": forecast_val,
                "previous": prev_val,
                "isPassed": is_passed,
                "source": "TradingView Official Calendar",
                "history": [],
            })
        print(f"[OK] Genuine TradingView Economic Calendar synced: {len(events)} real G8 events (with real-time Actuals).")
    except Exception as err:
        print(f"[WARN] TradingView calendar fetch issue: {err}")

    events.sort(key=lambda x: x["timestampUtc"])

    # Merge real-time released TradingView Actuals (newest first) + official 12M FRED macro series
    scorecards = fetch_fred_official_macro_series()
    for ev in reversed(events):
        if ev.get("actual"):
            scorecards[ev["currency"]].insert(0, {
                "pillar": ev["pillar"],
                "impact": ev["impact"],
                "title": ev["title"],
                "actual": ev["actual"],
                "forecast": ev["forecast"] or "—",
                "previous": ev["previous"] or "—",
                "lastReleaseDate": ev["dayLabel"],
                "source": "TradingView Live Release",
                "history": [{"date": ev["dayLabel"], "actual": ev["actual"], "forecast": ev["forecast"] or "—", "previous": ev["previous"] or "—"}],
            })

    return {
        "windowStart": now_utc.strftime("%Y-%m-%d"),
        "windowEnd": (now_utc + timedelta(days=21)).strftime("%Y-%m-%d"),
        "events": events,
        "scorecards": scorecards,
    }
    bank = bank_names.get(ccy, ccy)
    ccy_stories = [s["title"] for s in stories if s.get("currency") == ccy][:4]
    sc_rows = economic_calendar.get("scorecards", {}).get(ccy, [])[:8]
    sc_summary = "; ".join(f"{r.get('title')}: Actual {r.get('actual')} vs Forecast {r.get('forecast')} (Prev {r.get('previous')})" for r in sc_rows)

    prompt = (
        f"Today is {today_str}. You are a Senior Institutional FX Macro Strategist writing an exhaustive, deeply analytical institutional dossier for {ccy} ({bank}). "
        f"Live Macro Inputs: Fundamental Score={prof.get('score')}/100 ({prof.get('bias')}), Policy Rate={prof.get('policy')}%, 10Y Yield={prof.get('y10')}%, Real 10Y Yield={prof.get('real10y')}%, CPI={prof.get('cpi')}%, Unemployment={prof.get('unemp')}%, BIS REER={prof.get('reerValuation')} ({prof.get('reerDeviationPct')}%), Global Regime={cross_asset.get('regime')} (VIX={cross_asset.get('vix')}, WTI Oil=${cross_asset.get('wtiOil')}, US HY Spread={cross_asset.get('hySpreadBps')} bps). "
        f"Recent Releases: {sc_summary or 'Standard G8 release schedule'}. Live Headlines: {' | '.join(ccy_stories) or 'Central bank policy divergence'}. "
        "CRITICAL: Do NOT invent any fake OIS probability table. Focus 100% on deep, comprehensive, multi-paragraph fundamental reasoning explaining EVERY single reason why this currency is strong, weak, or neutral. "
        "Return ONLY valid JSON with these exact keys:\n"
        "- 'headline': sharp institutional headline (1 sentence)\n"
        "- 'summary': 3 rich, detailed paragraphs separated by \\n\\n (14-18 sentences total) explaining ALL reasons why {ccy} is {prof.get('bias')}: central bank reaction function, upcoming meetings, real yield spreads, inflation dynamics, labor market, geopolitics, energy/commodity terms of trade, CFTC positioning, and VIX risk regime.\n"
        "- 'theRead': 3 rich paragraphs separated by \\n\\n (14-18 sentences total) giving a complete deconstruction of the latest central bank policy statement, press conference tone, balance sheet guidance, and Governor/Chair remarks.\n"
        "- 'whatChanged': 5-6 sentences detailing exact wording shifts and forward guidance changes compared to the previous policy meeting.\n"
        "- 'rateTriggerGuidance': 5-6 sentences specifying exact quantitative triggers for a HIKE, HOLD, and CUT.\n"
        "- 'committeeDynamics': 4-5 sentences analyzing internal voting splits, hawks vs doves on the committee, and consensus trajectory.\n"
        "- 'hawkDoveUpdate': object with 'score' (number -10 to +10), 'label' (string), 'rationale' (4-5 sentences explaining the exact score), and 'latestSpeeches' (array of 4 detailed recent central bank communication takeaways).\n"
        "- 'readabilityBrief': object with 'whatCentralBankIsDoing', 'whyItMovesCurrency', 'howDesksTradeIt' — EACH 5-6 detailed sentences.\n"
        "- 'views': object with 'inflation', 'growth', 'labour', 'risk' — EACH 5-6 detailed sentences analyzing underlying sub-components, geopolitical linkages, yield transmission, and FX impact.\n"
        "- 'reasons': array of 8 comprehensive, multi-sentence bullet points enumerating EVERY single fundamental, monetary, yield, geopolitical, positioning, and cross-asset reason supporting the {ccy} thesis.\n"
        "- 'flipRisk': 5-6 sentences detailing exact macro, data, central bank, and geopolitical invalidation triggers that would reverse this thesis."
    )
    return _call_gemini_json(prompt, api_key, timeout=65, temp=0.25)


def generate_deep_g8_theses_with_ai(profiles, cross_asset, economic_calendar, stories, existing_theses, last_ai_search_at):
    """Uses your remaining Gemini credit efficiently (12h cache per currency, no expensive search tool) to generate long, exhaustive institutional macro dossiers."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[WARN] GEMINI_API_KEY missing; skipping AI narrative enrichment.")
        return existing_theses, last_ai_search_at

    now_utc = datetime.now(timezone.utc)
    theses_out = dict(existing_theses or {})

    for ccy in G8_CURRENCIES:
        prev_entry = theses_out.get(ccy)
        if isinstance(prev_entry, dict) and len(prev_entry.get("summary", "")) > 450 and len(prev_entry.get("reasons") or []) >= 6:
            cached_ts = prev_entry.get("_updatedAt", "")
            if cached_ts:
                try:
                    age_mins = (now_utc - datetime.fromisoformat(cached_ts.replace("Z", "+00:00"))).total_seconds() / 60.0
                    if age_mins < 710.0:
                        print(f"[AI CACHE] {ccy} deep dossier cached {int(age_mins)}m ago (refreshes every 12h so your $3.09 lasts ~3-4 months).")
                        continue
                except Exception:
                    pass

        try:
            parsed = query_single_currency_gemini(ccy, profiles.get(ccy, {}), cross_asset, economic_calendar, stories, api_key)
            if isinstance(parsed, dict) and parsed.get("summary"):
                parsed["_updatedAt"] = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
                theses_out[ccy] = parsed
                print(f"[AI OK] {ccy} deep multi-paragraph institutional dossier generated.")
            else:
                print(f"[AI WARN] {ccy} returned empty JSON.")
        except Exception as err:
            print(f"[AI WARN] {ccy} generation failed: {err}")
        time.sleep(1.5)

    for ccy, parsed in theses_out.items():
        if not isinstance(parsed, dict):
            continue
        if isinstance(parsed.get("headline"), str) and parsed["headline"].strip():
            profiles[ccy]["thesisHeadline"] = parsed["headline"].strip()
        if isinstance(parsed.get("summary"), str) and parsed["summary"].strip():
            profiles[ccy]["thesisSummary"] = parsed["summary"].strip()
        if isinstance(parsed.get("reasons"), list) and parsed["reasons"]:
            profiles[ccy]["reasons"] = parsed["reasons"]
        if isinstance(parsed.get("flipRisk"), str) and parsed["flipRisk"].strip():
            profiles[ccy]["flipRisk"] = parsed["flipRisk"].strip()
        if isinstance(parsed.get("theRead"), str) and parsed["theRead"].strip():
            profiles[ccy]["theRead"] = parsed["theRead"].strip()
        if isinstance(parsed.get("whatChanged"), str) and parsed["whatChanged"].strip():
            profiles[ccy]["whatChanged"] = parsed["whatChanged"].strip()
        if isinstance(parsed.get("rateTriggerGuidance"), str) and parsed["rateTriggerGuidance"].strip():
            profiles[ccy]["rateTriggerGuidance"] = parsed["rateTriggerGuidance"].strip()
        if isinstance(parsed.get("committeeDynamics"), str) and parsed["committeeDynamics"].strip():
            profiles[ccy]["committeeDynamics"] = parsed["committeeDynamics"].strip()
        if isinstance(parsed.get("hawkDoveUpdate"), dict):
            profiles[ccy]["hawkDove"] = {**profiles[ccy].get("hawkDove", {}), **parsed["hawkDoveUpdate"]}
        if isinstance(parsed.get("readabilityBrief"), dict):
            profiles[ccy]["readabilityBrief"] = parsed["readabilityBrief"]
        if isinstance(parsed.get("views"), dict):
            profiles[ccy]["views"] = {**profiles[ccy].get("views", {}), **parsed["views"]}

    return theses_out, now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")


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
    updated_profiles = recalculate_dynamic_g8_profiles(existing.get("profiles", {}), cross_asset, economic_calendar)
    merged_theses, new_ai_ts = generate_deep_g8_theses_with_ai(
        updated_profiles,
        cross_asset,
        economic_calendar,
        stories,
        existing.get("theses", {}),
        existing.get("lastAiSearchAt", ""),
    )

    feed = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lastAiSearchAt": new_ai_ts,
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
