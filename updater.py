# ... existing code ...
def _call_gemini_json(prompt, api_key, timeout=60, temp=0.25):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3-flash-preview:generateContent?key={api_key}"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temp, "responseMimeType": "application/json"},
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
    parts = raw.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    txt = "".join(pt.get("text", "") for pt in parts).strip()
    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt)
    start_i = txt.find("{")
    end_i = txt.rfind("}")
    if start_i != -1 and end_i != -1 and end_i > start_i:
        return json.loads(txt[start_i:end_i + 1])
    return None


def query_single_currency_gemini(ccy, prof, cross_asset, economic_calendar, stories, api_key):
    """Generates ultra-detailed, multi-paragraph institutional macro analysis & all bullish/bearish reasons using your existing Gemini credit."""
    today_str = datetime.now(timezone.utc).strftime("%B %d, %Y")
    bank_names = {
        "USD": "Federal Reserve (FOMC) led by Chair Kevin Warsh",
        "EUR": "European Central Bank (ECB) led by President Christine Lagarde",
        "GBP": "Bank of England (BoE) led by Governor Andrew Bailey",
        "JPY": "Bank of Japan (BoJ) led by Governor Kazuo Ueda",
        "CHF": "Swiss National Bank (SNB) led by President Martin Schlegel",
        "AUD": "Reserve Bank of Australia (RBA) led by Governor Michele Bullock",
        "NZD": "Reserve Bank of New Zealand (RBNZ)",
        "CAD": "Bank of Canada (BoC) led by Governor Tiff Macklem",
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
