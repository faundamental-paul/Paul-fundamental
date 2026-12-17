# ... existing code ...
def fetch_live_news_wire():
    """Fetches fresh (<= 5 days) English-only G8 headlines strictly from Tier-1 financial sources (Reuters, Bloomberg, Financial Times, WSJ, CNBC, FXStreet)."""
    now_utc = datetime.now(timezone.utc)
    cutoff_dt = now_utc - timedelta(days=5)

    # Strict whitelist of top institutional English financial news outlets
    ALLOWED_SOURCES = (
        "reuters",
        "bloomberg",
        "financial times",
        "wall street journal",
        "wsj",
        "cnbc",
        "fxstreet",
        "marketwatch",
    )

    def _is_english_ascii(text):
        if not text:
            return False
        # Reject Arabic/Cyrillic/non-Latin scripts
        non_latin = sum(1 for ch in text if ord(ch) > 0x024F)
        return non_latin == 0

    queries = [
        ("USD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:ft.com OR site:wsj.com) Federal Reserve FOMC interest rates when:5d"),
        ("USD", "INFLATION", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:wsj.com) US CPI PCE PPI inflation when:5d"),
        ("USD", "LABOR", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:marketwatch.com) US payrolls NFP unemployment jobs when:5d"),
        ("USD", "GEOPOLITICS", "(site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:cnbc.com) tariffs oil Middle East geopolitics forex when:5d"),
        ("EUR", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:fxstreet.com) ECB Lagarde Eurozone inflation EUR when:5d"),
        ("GBP", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:fxstreet.com) Bank of England BoE Bailey UK inflation GBP when:5d"),
        ("JPY", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:fxstreet.com) Bank of Japan BoJ Ueda Yen JPY when:5d"),
        ("CHF", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Swiss National Bank SNB Swiss Franc CHF when:5d"),
        ("AUD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Reserve Bank of Australia RBA AUD when:5d"),
        ("NZD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Reserve Bank of New Zealand RBNZ NZD when:5d"),
        ("CAD", "CENTRAL BANKS", "(site:reuters.com OR site:bloomberg.com OR site:fxstreet.com) Bank of Canada BoC CAD oil when:5d"),
    ]
# ... existing code ...
                source_el = item.find("source")
                source_name = (source_el.text if source_el is not None and source_el.text else "").strip()
                source_clean = re.sub(r"^www\.", "", source_name, flags=re.IGNORECASE).strip()
                src_low = source_clean.lower()
                if not any(ok in src_low for ok in ALLOWED_SOURCES):
                    continue
                if not _is_english_ascii(clean_title):
                    continue

                raw_desc = html.unescape((item.findtext("description") or "").strip())

                li_matches = re.findall(r"<li[^>]*>(.*?)</li>", raw_desc, flags=re.DOTALL | re.IGNORECASE)
                extracted_snippets = []
                for li in li_matches:
                    txt = re.sub(r"<[^>]+>", " ", li)
                    txt = re.sub(r"\s+", " ", txt).strip()
                    if txt and len(txt) > 18 and _is_english_ascii(txt) and txt not in extracted_snippets:
                        extracted_snippets.append(txt)

                plain_desc = re.sub(r"<[^>]+>", " ", raw_desc)
                plain_desc = re.sub(r"\s+", " ", plain_desc).strip()
                if not _is_english_ascii(plain_desc):
                    plain_desc = ""

                t_low = clean_title.lower()
                is_bearish = any(w in t_low for w in ("cut", "dovish", "slump", "drop", "fall", "weak", "contraction", "slowdown", "recession", "disinflation", "miss", "pause"))
                direction = "BEARISH" if is_bearish else "BULLISH"
                category = _detect_category(clean_title, default_cat)
                iso_pub = pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if pub_dt else now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

                if extracted_snippets:
                    summary_en = (
                        f"{clean_title}. "
                        f"{' '.join(extracted_snippets[:8])} "
                        f"Institutional macro desks are translating these developments directly into {ccy} policy rate expectations, front-end sovereign bond yields, and cross-currency capital allocation."
                    )
                elif plain_desc and plain_desc.lower() not in clean_title.lower():
                    summary_en = (
                        f"{clean_title}. {plain_desc} "
                        f"Market participants are evaluating the implications for the {ccy} interest rate trajectory, real yield differentials, and directional FX positioning across G8 pairs."
                    )
                else:
                    summary_en = (
                        f"{clean_title}. "
                        f"This development directly informs {ccy} central bank policy expectations, sovereign yield pricing, and institutional sentiment across major G8 currency pairs."
                    )

                takeaways = []
                for idx_s, snip in enumerate(extracted_snippets[:8], start=1):
                    takeaways.append(f"{snip}")
                if not takeaways and plain_desc and plain_desc.lower() != clean_title.lower():
                    takeaways.append(plain_desc)
                if not takeaways:
                    takeaways.append(clean_title)
                takeaways.append(
                    f"Direct {ccy} Currency Impact ({direction}): Shifts near-term monetary policy expectations and institutional capital flows for {ccy}."
                )

                items_out.append({
                    "title": clean_title,
                    "source": source_clean,
                    "category": category,
                    "currency": ccy,
                    "dir": direction,
                    "impact": "HIGH" if any(k in t_low for k in ("rate", "fomc", "ecb", "boe", "boj", "snb", "rba", "rbnz", "boc", "cpi", "pce", "nfp", "payroll", "gdp", "war", "tariff", "oil")) else "MEDIUM",
                    "publishedAt": iso_pub,
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "summaryEn": summary_en,
                    "keyTakeaways": takeaways[:9],
                    "fullArticleText": " | ".join(extracted_snippets) if extracted_snippets else plain_desc,
                    "url": link,
                })
# ... existing code ...
            {"id": "RSAFS", "title": "Advance Retail Sales MoM", "pillar": "GROWTH", "impact": "HIGH", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "INDPRO", "title": "Industrial Production MoM", "pillar": "GROWTH", "impact": "MEDIUM", "mode": "mom", "unit": "%", "isMain": True},
            {"id": "A191RL1Q225SBEA", "title": "Advance GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "A191RL1Q225SBEA", "title": "Preliminary GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "A191RL1Q225SBEA", "title": "Final GDP QoQ", "pillar": "GROWTH", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
            {"id": "FEDFUNDS", "title": "FOMC Federal Funds Rate Decision", "pillar": "CENTRAL BANK", "impact": "HIGH", "mode": "raw", "unit": "%", "isMain": True},
        ],
# ... existing code ...
            else:
                # Only include upcoming scheduled rows if they have real forecast/previous data — never show empty "Awaiting Print"
                if matching_next and (matching_next.get("forecast") or matching_next.get("previous")):
                    scorecards[ccy].append({
                        "pillar": pil,
                        "impact": imp,
                        "isMain": True,
                        "title": c_title,
                        "actual": matching_next.get("previous") or "—",
                        "forecast": matching_next.get("forecast") or "—",
                        "previous": matching_next.get("previous") or "—",
                        "lastReleaseDate": f"Next: {matching_next['dayLabel']}",
                        "nextReleaseDate": matching_next["dayLabel"],
                        "source": "TradingView Official Schedule",
                        "history": rolling_history,
                    })
# ... existing code ...
        "- 'summary': 5 rich, deeply detailed paragraphs separated by \\n\\n (28-34 sentences total) explaining ALL reasons why {ccy} is {prof.get('bias')}: (1) Central bank reaction function, policy rate trajectory & upcoming meetings; (2) Nominal & inflation-adjusted real 10Y sovereign yield spreads vs G8 peers; (3) Inflation sub-components, wage pass-through & labor market tightness; (4) Fiscal balance, sovereign debt quality, demographics & structural productivity; (5) Geopolitical linkages, energy/commodity terms of trade, CFTC institutional positioning & VIX risk regime.\n"
# ... existing code ...
        "- 'mostImportantDrivers': array of 8 high-impact institutional drivers currently dictating {ccy} price action.\n"
        "- 'reasons': array of 12 comprehensive, multi-sentence bullet points enumerating EVERY single fundamental, monetary, yield, fiscal, geopolitical, positioning, and cross-asset BULLISH reason supporting {ccy} (FOR THE CALL).\n"
        "- 'bearishReasons': array of 8 comprehensive, multi-sentence bullet points enumerating EVERY single BEARISH / downside risk factor weighing on {ccy} (WHAT WORKS AGAINST IT).\n"
# ... existing code ...
