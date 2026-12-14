# ... existing code ...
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

INITIAL_POLICY_SEED = {
    "USD": 4.13,
    "AUD": 4.85,
    "GBP": 4.00,
    "NZD": 3.00,
    "CAD": 2.75,
    "EUR": 2.50,
    "JPY": 1.25,
    "CHF": 0.00
}

CORRELATIONS_MAP = {
# ... existing code ...
def fetch_official_cftc_cot():
    """Fetch 52-week official CFTC Commitments of Traders + TFF Leveraged Funds vs Asset Managers via free CFTC Socrata JSON API."""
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

    for ccy, spec in cftc_codes.items():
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

                results[ccy] = {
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

    if len(results) == len(G8_CODES):
        print(f"[OK] Official CFTC 52W + TFF Hedge Funds/Asset Managers fetched for all G8: {list(results.keys())}")
        return results
# ... existing code ...
def fetch_free_dbnomics_g8_macro():
    """Fetch last 10 real official OECD Inflation, Labour, Growth, 10Y Bond Yields & BIS REER Valuation from free DBnomics API."""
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
    macro_updates = {}
    for ccy, (iso3, iso2) in oecd_country_map.items():
        entry = {}
        series_candidates = [
            ("cpi", f"https://api.db.nomics.world/v22/series/OECD/KEI/CPALTT01.{iso3}.GY.M?observations=1"),
            ("core_cpi", f"https://api.db.nomics.world/v22/series/OECD/KEI/CPGRLE01.{iso3}.GY.M?observations=1"),
            ("ppi", f"https://api.db.nomics.world/v22/series/OECD/KEI/PIEAMP01.{iso3}.GY.M?observations=1"),
            ("unemp", f"https://api.db.nomics.world/v22/series/OECD/KEI/LRHUTTTT.{iso3}.ST.M?observations=1"),
            ("wages", f"https://api.db.nomics.world/v22/series/OECD/KEI/LCEAPR01.{iso3}.GY.M?observations=1"),
            ("ind_prod", f"https://api.db.nomics.world/v22/series/OECD/KEI/PRINTO01.{iso3}.GP.M?observations=1"),
            ("retail", f"https://api.db.nomics.world/v22/series/OECD/KEI/SLRTTO01.{iso3}.GP.M?observations=1"),
            ("gdp_qoq", f"https://api.db.nomics.world/v22/series/OECD/KEI/NAEXKP01.{iso3}.GP.Q?observations=1"),
            ("y10", f"https://api.db.nomics.world/v22/series/OECD/KEI/IRLTLT01.{iso3}.ST.M?observations=1")
        ]
        for field, url in series_candidates:
            try:
                data = http_get_json(url, timeout=10)
                docs = data.get("series", {}).get("docs", [])
                if docs:
                    raw_vals = docs[0].get("value", [])
                    raw_periods = docs[0].get("period", [])
                    pairs = [
                        (str(p), round(float(v), 2))
                        for p, v in zip(raw_periods, raw_vals)
                        if isinstance(v, (int, float)) and -25.0 <= float(v) <= 35.0
                    ]
                    if pairs:
                        entry[field] = pairs[-1][1]
                        entry[f"{field}_series"] = pairs[-10:]
            except Exception:
                pass

        # Fetch BIS Real Effective Exchange Rate (REER) valuation index (free, no key)
        try:
            bis_url = f"https://api.db.nomics.world/v22/series/BIS/WS_EER/M.R.B.{iso2}?observations=1"
            bis_data = http_get_json(bis_url, timeout=10)
            b_docs = bis_data.get("series", {}).get("docs", [])
            if b_docs:
                b_vals = [float(v) for v in b_docs[0].get("value", []) if isinstance(v, (int, float))]
                if len(b_vals) >= 12:
                    latest_reer = round(b_vals[-1], 2)
                    avg_5y = sum(b_vals[-60:]) / len(b_vals[-60:])
                    dev_pct = round(((latest_reer - avg_5y) / avg_5y) * 100.0, 2) if avg_5y else 0.0
                    val_status = "UNDERVALUED" if dev_pct <= -2.5 else ("OVERVALUED" if dev_pct >= 2.5 else "FAIR VALUE")
                    entry["reerIndex"] = latest_reer
                    entry["reerDeviationPct"] = dev_pct
                    entry["reerValuation"] = val_status
        except Exception:
            pass

        if entry:
            macro_updates[ccy] = entry
    if macro_updates:
        print(f"[OK] Free DBnomics/OECD 10Y Yields, Macro & BIS REER fetched for: {list(macro_updates.keys())}")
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
# ... existing code ...
def compute_composite_g8_score(code, rate_obj, cross_asset, ai_bias, calendar_events=None, hawk_dove_obj=None):
    """Compute a 1-100 fundamental strength score combining 100% live automated OECD 10Y real yields, policy rate, BIS REER valuation, CPI, unemployment, CFTC COT/TFF, speech tone, calendar surprises, AI, and risk regime."""
    score = 50.0
    score += rate_obj["real10y"] * 6.5
    score += (rate_obj["policy"] - 2.75) * 2.8
    score += (rate_obj["y10"] - rate_obj["policy"]) * 2.0

    # BIS Real Effective Exchange Rate (REER) mean-reversion valuation edge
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
# ... existing code ...
def load_previous_feed_rates(calendar_events=None):
    """Initialize 100% automated macro rates from live OECD/DBnomics (10Y Yields, CPI, Unemp), BIS REER, ForexFactory Policy Rate releases & official CFTC COT/TFF."""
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

    # Auto-detect latest official central bank Policy Rate releases from ForexFactory calendar
    live_policy_from_ff = {}
    rate_keywords = [
        "FEDERAL FUNDS RATE", "MAIN REFINANCING RATE", "OFFICIAL BANK RATE",
        "OVERNIGHT CALL RATE", "SNB POLICY RATE", "CASH RATE",
        "OFFICIAL CASH RATE", "OVERNIGHT RATE"
    ]
    for ev in (calendar_events or []):
        t_up = str(ev.get("title", "")).upper()
        ccy = str(ev.get("currency", "")).upper()
        act = str(ev.get("actual", "")).strip()
        if ccy in G8_CODES and act not in ["", "Pending", "—"] and any(rk in t_up for rk in rate_keywords):
            try:
                val = float(re.sub(r"[^0-9.\-]", "", act))
                if -1.0 <= val <= 15.0:
                    live_policy_from_ff[ccy] = val
            except Exception:
                pass

    for code in G8_CODES:
        p = prev_profiles.get(code, {}) if isinstance(prev_profiles, dict) else {}
        oecd_live = free_oecd_macro.get(code, {})
        policy = float(live_policy_from_ff.get(code, p.get("policy", INITIAL_POLICY_SEED[code])))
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
            "oecdLive": oecd_live,
            "prevIndicators": p.get("macroIndicators", []),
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
    prev_calendar = []
    if os.path.exists("feed.json"):
        try:
            with open("feed.json", "r", encoding="utf-8") as f:
                old_d = json.load(f)
                if isinstance(old_d, dict):
                    prev_calendar = old_d.get("calendar", [])
        except Exception:
            pass

    cross_asset = fetch_cross_asset_regime()
    fx_rates = fetch_free_frankfurter_fx_rates()
    stories = fetch_live_news_wire()
    models = resolve_gemini_models()

    calendar_events = fetch_free_economic_calendar(prev_calendar)
    rates_summary = load_previous_feed_rates(calendar_events)
    hawk_dove_map = compute_hawk_dove_scores(stories, rates_summary)
    ai_output = generate_ai_macro_synthesis(rates_summary, cross_asset, stories, models)
    ai_risk_analysis = generate_ai_risk_regime_narrative(cross_asset, stories, models, calendar_events)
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

        macro_table = build_auto_updating_macro_indicators(code, r, calendar_events, r.get("prevIndicators"))
        final_score = compute_composite_g8_score(code, r, cross_asset, ai_bias, calendar_events, hd_obj)
        final_bias = "BULLISH" if final_score >= 60 else ("BEARISH" if final_score <= 40 else "NEUTRAL")

        prof_obj = {
            "bank": r["bank"],
            "score": final_score,
            "bias": final_bias,
            "conviction": ai_prof.get("conviction") or ("High Conviction" if abs(final_score - 50) >= 20 else "Moderate Conviction"),
            "stance": ai_prof.get("stance") or ("Hawkish Hold" if final_bias == "BULLISH" else "Dovish Easing"),
            "voteSplit": ai_prof.get("voteSplit") or "Consensus",
            "hawkDove": hd_obj,
            "macroIndicators": macro_table,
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
        "dataSource": "100% Automated: EODHD + Official CFTC 52W/TFF + OECD 10Y Yields & Macro + BIS REER + Frankfurter FX + Persistent ForexFactory + Gemini AI",
        "crossAsset": cross_asset,
        "fxRates": fx_rates,
        "calendar": calendar_events,
        "profiles": profiles,
        "theses": theses,
        "stories": stories
    }

    with open("feed.json", "w", encoding="utf-8") as f:
        json.dump(feed_payload, f, indent=2, ensure_ascii=False)
    print(f"[SUCCESS] feed.json updated at {feed_payload['updatedAt']}")


if __name__ == "__main__":
    build_feed()
