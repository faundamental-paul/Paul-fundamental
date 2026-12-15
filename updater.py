# ... existing code ...
def http_get_text(url, timeout=12):
    """Fetch raw text/XML data from a URL using urllib with a custom User-Agent."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AetherG8-Terminal/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fetch_original_article_text(url):
    """Fetch and clean main paragraph text from the original news article URL when accessible."""
    if not url or not url.startswith("http") or "news.google.com" in url:
        return ""
    try:
        html_raw = http_get_text(url, timeout=6)
        paragraphs = re.findall(r"<p[^>]*>(.*?)</p>", html_raw, flags=re.IGNORECASE | re.DOTALL)
        cleaned = []
        for p in paragraphs:
            txt = re.sub(r"<[^>]+>", " ", p)
            txt = re.sub(r"\s+", " ", txt).strip()
            if len(txt) > 55 and not any(bad in txt.lower() for bad in ["cookie", "subscribe", "sign up", "all rights reserved", "javascript"]):
                cleaned.append(txt)
            if len(" ".join(cleaned)) > 2600:
                break
        return " ".join(cleaned)[:2600]
    except Exception:
        return ""
# ... existing code ...
def build_news_specific_takeaways(title, detected_source, desc, ccy, direction, cat, article_text=""):
    """Build a short release summary and distinct, detailed key takeaways from the full original article."""
    full_source_text = re.sub(r"\s+", " ", f"{desc or ''} {article_text or ''}").strip()
    if full_source_text.lower().startswith(title.lower()[:40]):
        full_source_text = full_source_text[len(title):].lstrip(" -—:.")

    all_sentences = []
    seen_s = set()
    for s in re.split(r'(?<=[.!?])\s+', full_source_text):
        st = s.strip()
        key = st.lower()[:65]
        if len(st) > 28 and st.lower() != title.lower() and key not in seen_s:
            seen_s.add(key)
            all_sentences.append(st)

    short_summary = all_sentences[0] if all_sentences else f"{detected_source} reported: {title}."
    if len(short_summary) > 220:
        short_summary = short_summary[:217].rsplit(" ", 1)[0] + "..."

    remaining = all_sentences[1:] if len(all_sentences) > 1 else []
    takeaways = []
    for sent in remaining[:4]:
        takeaways.append(sent)

    if len(takeaways) < 2:
        takeaways.append(f"Primary Release ({detected_source}): {title}.")
        takeaways.append(f"Market & Rate Channel ({ccy} {direction}): {cat.title()} catalyst impacting {ccy} yield expectations and FX positioning.")

    return short_summary, takeaways[:5]
# ... existing code ...
                base_desc = desc[:800] if desc else f"{detected_source} report: {title}."
                article_body = fetch_original_article_text(link) if impact == "HIGH" else ""
                short_sum, takeaways = build_news_specific_takeaways(title, detected_source, base_desc, ccy, direction, cat, article_body)

                local_items.append({
                    "title": title,
                    "source": detected_source,
                    "publishedAt": pub_iso,
                    "category": cat,
                    "currency": ccy,
                    "dir": direction,
                    "impact": impact,
                    "currencyImpacts": [{"code": ccy, "dir": direction}],
                    "summaryEn": short_sum,
                    "fullArticleText": (article_body or base_desc)[:1800],
                    "keyTakeaways": takeaways,
                    "url": link
                })
        except Exception as exc:
# ... existing code ...
                    norm_key = _normalize_title_key(old_st.get("title", ""))
                    if norm_key and norm_key not in seen_titles:
                        seen_titles.add(norm_key)
                        short_sum, kts = build_news_specific_takeaways(
                            old_st.get("title", ""),
                            old_st.get("source", "News Wire"),
                            old_st.get("summaryEn", ""),
                            old_st.get("currency", "USD"),
                            old_st.get("dir", "BULLISH"),
                            old_st.get("category", "MACRO"),
                            old_st.get("fullArticleText", "")
                        )
                        old_st["summaryEn"] = short_sum
                        old_st["keyTakeaways"] = kts
                        stories.append(old_st)
        except Exception:
            pass

    stories.sort(key=lambda x: x.get("publishedAt", ""), reverse=True)
    print(f"[OK] Fresh institutional news wire fetched: {len(stories[:250])} HIGH/MEDIUM stories retained up to 5 days")
    return stories[:250]


def enrich_top_stories_with_ai(stories, models):
    """Use Gemini AI to produce a concise release summary + distinct key takeaways from the full original article."""
    if not GEMINI_API_KEY or not stories:
        return stories
    batch = stories[:18]
    payload_items = [
        {
            "idx": i,
            "title": s.get("title", ""),
            "source": s.get("source", ""),
            "ccy": s.get("currency", ""),
            "dir": s.get("dir", ""),
            "articleText": (s.get("fullArticleText") or s.get("summaryEn") or "")[:1400]
        }
        for i, s in enumerate(batch)
    ]
    prompt = f"""You are an institutional FX news desk editor.
For each news item below, extract TWO completely distinct outputs based strictly on the original article text:
1. "shortSummary": A concise 1-to-2 sentence summary of WHAT happened in this release (short and punchy, max 35 words).
2. "keyTakeaways": A list of 3 to 5 distinct, specific bullet points capturing ALL the most important facts, numbers, quotes, and FX implications from the full original article. Do NOT repeat the exact wording of shortSummary.

News items:
{json.dumps(payload_items, ensure_ascii=False)}

Return ONLY valid JSON:
{{"items": [{{"idx": 0, "shortSummary": "...", "keyTakeaways": ["...", "...", "..."]}}]}}"""

    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096, "responseMimeType": "application/json"}
    }).encode("utf-8")

    for model in models:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=35) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(raw["candidates"][0]["content"]["parts"][0]["text"])
                for item in parsed.get("items", []):
                    idx = item.get("idx")
                    if isinstance(idx, int) and 0 <= idx < len(batch):
                        if item.get("shortSummary"):
                            stories[idx]["summaryEn"] = str(item["shortSummary"]).strip()
                        if isinstance(item.get("keyTakeaways"), list) and len(item["keyTakeaways"]) >= 2:
                            stories[idx]["keyTakeaways"] = [str(k).strip() for k in item["keyTakeaways"] if str(k).strip()]
                print(f"[OK] Gemini AI extracted concise release summaries & full-article takeaways via {model}")
                break
        except Exception as exc:
            print(f"[WARN] Gemini story takeaways enrichment failed on {model}: {exc}")
    return stories
# ... existing code ...
    cross_asset = fetch_cross_asset_regime()
    fx_rates = fetch_free_frankfurter_fx_rates()
    stories = fetch_live_news_wire()
    models = resolve_gemini_models()
    stories = enrich_top_stories_with_ai(stories, models)

    rates_summary = load_previous_feed_rates()
# ... existing code ...
