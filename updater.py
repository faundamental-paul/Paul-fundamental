<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AETHER G8 — Institutional FX Macro Terminal</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          fontFamily: {
            sans: ['Inter', 'sans-serif'],
            mono: ['JetBrains Mono', 'monospace']
          }
        }
      }
    };
  </script>
  <style>
    body {
      background-color: #090d14;
      color: #e2e8f0;
      font-family: 'Inter', sans-serif;
      transition: background-color 0.2s, color 0.2s;
    }
    .mono {
      font-family: 'JetBrains Mono', monospace;
    }
    ::-webkit-scrollbar {
      width: 6px;
      height: 6px;
    }
    ::-webkit-scrollbar-track {
      background: #0b0f17;
    }
    ::-webkit-scrollbar-thumb {
      background: #1e293b;
      border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover {
      background: #334155;
    }
    /* LIGHT MODE CALD (CREAM / HÂRTIE) */
    html.light body {
      background-color: #f4f1ea !important;
      color: #1e293b !important;
    }
    html.light header {
      background-color: #fbf9f5f2 !important;
      border-color: #ddd6c7 !important;
    }
    html.light .bg-\[\#0e1420\],
    html.light .bg-\[\#0f1624\],
    html.light .bg-\[\#0c121e\] {
      background-color: #fbf9f5 !important;
    }
    html.light .bg-\[\#0a0f19\],
    html.light .bg-\[\#080c14\],
    html.light .bg-\[\#111827\] {
      background-color: #efeae0 !important;
    }
    html.light .border-slate-800,
    html.light .border-slate-800\/90,
    html.light .border-slate-800\/70,
    html.light .border-slate-700 {
      border-color: #ddd6c7 !important;
    }
    html.light .text-white,
    html.light .text-slate-100,
    html.light .text-slate-200 {
      color: #1e293b !important;
    }
    html.light .text-slate-300 {
      color: #334155 !important;
    }
    html.light .text-slate-400,
    html.light .text-slate-500 {
      color: #64748b !important;
    }
    html.light .bg-blue-950\/40 {
      background-color: #dbeafe !important;
    }
    html.light .bg-emerald-950\/75 {
      background-color: #dcfce7 !important;
    }
    html.light .bg-rose-950\/75 {
      background-color: #ffe4e6 !important;
    }
    @media print {
      header, #btn-export-pdf, #btn-reset-desk, .desk-pil-btn, .desk-imp-btn, #desk-imp-all {
        display: none !important;
      }
      body {
        background: #ffffff !important;
        color: #0f172a !important;
      }
      .max-h-\[420px\] {
        max-height: none !important;
        overflow: visible !important;
      }
    }
  </style>
</head>
<body class="min-h-screen bg-[#090d14] text-slate-200 selection:bg-blue-500/30">
  <!-- TOP INSTITUTIONAL BAR -->
  <header class="sticky top-0 z-30 border-b border-slate-800/90 bg-[#0b101b]/95 backdrop-blur">
    <div class="max-w-[1600px] mx-auto px-3 sm:px-5 py-2.5 flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex items-center gap-3">
        <div class="flex items-center gap-2">
          <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span>
          <span class="font-bold tracking-wider text-sm sm:text-base text-white mono">AETHER <span class="text-blue-400">G8</span></span>
        </div>
        <span class="hidden md:inline-block text-[11px] px-2 py-0.5 rounded bg-slate-800/90 text-slate-400 border border-slate-700/70 mono" id="feed-status-badge">LIVE MACRO DESK</span>
      </div>

      <!-- G8 CURRENCY SELECTOR -->
      <div class="flex flex-wrap items-center gap-1" id="ccy-bar"></div>

      <div class="flex items-center gap-2 text-[11px] mono">
        <button id="btn-theme-toggle" class="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 font-semibold transition">
          ☀️ Light
        </button>
        <button id="btn-export-pdf" class="px-2.5 py-1 rounded bg-emerald-600/90 hover:bg-emerald-500 text-white font-semibold border border-emerald-400/50 transition">
          Export PDF
        </button>
      </div>
    </div>

    <!-- SUB-NAVIGATION TABS -->
    <div class="max-w-[1600px] mx-auto px-3 sm:px-5 border-t border-slate-800/70 flex items-center justify-between overflow-x-auto">
      <nav class="flex items-center gap-1 py-1.5 text-xs mono" id="main-tabs">
        <button data-tab="desk" class="tab-btn px-3 py-1.5 rounded font-semibold bg-blue-600 text-white">DESK</button>
        <button data-tab="statement" class="tab-btn px-3 py-1.5 rounded font-semibold text-slate-400 hover:text-white hover:bg-slate-800/70">POLICY STATEMENT</button>
        <button data-tab="allg8" class="tab-btn px-3 py-1.5 rounded font-semibold text-slate-400 hover:text-white hover:bg-slate-800/70">ALL G8</button>
        <button data-tab="risk" class="tab-btn px-3 py-1.5 rounded font-semibold text-slate-400 hover:text-white hover:bg-slate-800/70">RISK REGIME</button>
        <button data-tab="trade" class="tab-btn px-3 py-1.5 rounded font-semibold text-slate-400 hover:text-white hover:bg-slate-800/70">WHAT WE TRADE</button>
        <button data-tab="calendar" class="tab-btn px-3 py-1.5 rounded font-semibold text-slate-400 hover:text-white hover:bg-slate-800/70">ECONOMIC CALENDAR</button>
      </nav>
      <div class="hidden lg:flex items-center gap-2 text-[11px] text-slate-400 mono">
        <span id="last-updated-label">Synced: Live Feed</span>
      </div>
    </div>
  </header>

  <!-- MAIN WORKSPACE -->
  <main class="max-w-[1600px] mx-auto px-3 sm:px-5 py-4 space-y-4">
    <!-- G8 LADDER STRIP -->
    <section id="g8-ladder-section" class="bg-[#0e1420] border border-slate-800/90 rounded-lg p-3">
      <div class="flex items-center justify-between mb-2">
        <div class="flex items-center gap-2">
          <span class="text-[11px] font-bold tracking-wider text-slate-300 mono">G8 FUNDAMENTAL STRENGTH LADDER (1–100)</span>
          <span class="text-[10px] text-slate-500 mono">6-Pillar Auto-Scored (CB Policy, Real Yields, CPI, Labor/Releases, CFTC COT, BIS REER & VIX) • Click 2nd currency on DESK for Pair Mode</span>
        </div>
        <span class="text-[10px] text-blue-400 mono" id="active-selection-label">Active: USD</span>
      </div>
      <div class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2" id="g8-ladder-grid"></div>
    </section>

    <!-- DYNAMIC VIEWS -->
    <section id="view-desk" class="space-y-4"></section>
    <section id="view-pair" class="hidden space-y-4"></section>
    <section id="view-statement" class="hidden space-y-4"></section>
    <section id="view-calendar" class="hidden space-y-4"></section>
    <section id="view-allg8" class="hidden space-y-4"></section>
    <section id="view-risk" class="hidden space-y-4"></section>
    <section id="view-trade" class="hidden space-y-4"></section>

    <!-- BOTTOM FUNDAMENTAL DOSSIER (ONLY ON DESK SINGLE CCY) -->
    <section id="bottom-analysis-wire" class="grid grid-cols-1 lg:grid-cols-12 gap-4 pt-1"></section>
  </main>

  <!-- STORY DETAIL MODAL (PUBLISHER CARD + KEY TAKEAWAYS) -->
  <div id="story-modal" class="fixed inset-0 z-50 hidden bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-[#0f1624] border border-slate-700 rounded-2xl max-w-3xl w-full max-h-[90vh] overflow-y-auto p-5 sm:p-6 shadow-2xl space-y-4">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <span class="text-[11px] font-bold text-blue-400 mono">INSTITUTIONAL WIRE BRIEF & KEY TAKEAWAYS</span>
        <button id="close-story-modal" class="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs mono">ESC / ✕</button>
      </div>
      <div class="space-y-4 text-xs sm:text-sm text-slate-300 leading-relaxed" id="story-modal-body"></div>
    </div>
  </div>

  <!-- CALENDAR EVENT HISTORY MODAL -->
  <div id="calendar-modal" class="fixed inset-0 z-50 hidden bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-[#0f1624] border border-slate-700 rounded-xl max-w-3xl w-full max-h-[88vh] overflow-y-auto p-5 shadow-2xl space-y-4">
      <div class="flex items-start justify-between gap-3 border-b border-slate-800 pb-3">
        <div>
          <div class="flex items-center gap-2 text-[11px] mono mb-1" id="cal-modal-meta"></div>
          <h3 class="text-base sm:text-lg font-bold text-white leading-snug" id="cal-modal-title"></h3>
        </div>
        <button id="close-cal-modal" class="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs mono">ESC / ✕</button>
      </div>
      <div class="space-y-3" id="cal-modal-body"></div>
    </div>
  </div>

  <!-- PAIR CASE MODAL -->
  <div id="pair-modal" class="fixed inset-0 z-50 hidden bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-[#0f1624] border border-slate-700 rounded-xl max-w-3xl w-full max-h-[88vh] overflow-y-auto p-5 shadow-2xl space-y-4">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <h3 class="text-base sm:text-lg font-bold text-white mono" id="pair-modal-title"></h3>
        <button id="close-pair-modal" class="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs mono">✕</button>
      </div>
      <div id="pair-modal-body" class="space-y-3 text-xs sm:text-sm text-slate-300 leading-relaxed"></div>
    </div>
  </div>

  <script>
    const G8 = ['USD', 'EUR', 'GBP', 'JPY', 'CHF', 'AUD', 'NZD', 'CAD'];
    const STANDARD_G8_PAIRS = [
      ['EUR', 'USD'], ['GBP', 'USD'], ['AUD', 'USD'], ['NZD', 'USD'],
      ['USD', 'JPY'], ['USD', 'CHF'], ['USD', 'CAD'],
      ['EUR', 'GBP'], ['EUR', 'JPY'], ['EUR', 'CHF'], ['EUR', 'AUD'], ['EUR', 'NZD'], ['EUR', 'CAD'],
      ['GBP', 'JPY'], ['GBP', 'CHF'], ['GBP', 'AUD'], ['GBP', 'NZD'], ['GBP', 'CAD'],
      ['AUD', 'JPY'], ['AUD', 'CHF'], ['AUD', 'NZD'], ['AUD', 'CAD'],
      ['NZD', 'JPY'], ['NZD', 'CHF'], ['NZD', 'CAD'],
      ['CAD', 'JPY'], ['CAD', 'CHF'], ['CHF', 'JPY']
    ];

    function normalizeFxPair(c1, c2) {
      const found = STANDARD_G8_PAIRS.find(([b, q]) => (b === c1 && q === c2) || (b === c2 && q === c1));
      return found ? { base: found[0], quote: found[1] } : { base: c1, quote: c2 };
    }

    function parseNumericVal(valStr) {
      if (valStr === null || valStr === undefined) return null;
      const s = String(valStr).trim().replace(/,/g, '');
      if (!s || ['—', '-', 'Pending', 'N/A', 'Scheduled', 'Awaiting Print'].includes(s)) return null;
      const m = s.match(/(-?\d+(?:\.\d+)?)/);
      if (!m) return null;
      let num = parseFloat(m[1]);
      const low = s.toLowerCase();
      if (low.endsWith('b')) num *= 1e9;
      else if (low.endsWith('m')) num *= 1e6;
      else if (low.endsWith('k')) num *= 1e3;
      return num;
    }

    function computeRowStatus(actualStr, forecastStr, prevStr = '') {
      const a = parseNumericVal(actualStr);
      const f = parseNumericVal(forecastStr);
      if (a !== null && f !== null) {
        if (a > f) return 'BEAT';
        if (a < f) return 'MISS';
        return 'INLINE';
      }
      const p = parseNumericVal(prevStr);
      if (a !== null && p !== null) {
        if (a > p) return 'BEAT';
        if (a < p) return 'MISS';
        return 'INLINE';
      }
      return 'UPCOMING';
    }

    function isRecentRelease(dateStr) {
      if (!dateStr) return false;
      const s = String(dateStr).trim();
      let dt = new Date(s);
      if (Number.isNaN(dt.getTime())) {
        dt = new Date(`${s} ${new Date().getFullYear()}`);
      }
      if (Number.isNaN(dt.getTime())) return false;
      const diffDays = (Date.now() - dt.getTime()) / (1000 * 60 * 60 * 24);
      return diffDays >= -1 && diffDays <= 7;
    }

    const DEFAULT_PROFILES = {
      USD: {
        bank: 'Federal Reserve (FOMC)',
        score: 84,
        bias: 'BULLISH',
        conviction: 'High Conviction',
        stance: 'Hawkish Hold',
        voteSplit: '11-1 Hold',
        hawkDove: {
          score: 6.4,
          label: 'STRONG HAWKISH',
          headlinesScanned: 8,
          rationale: 'Why +6.4 (STRONG HAWKISH): Under Chair Kevin Warsh, the Federal Reserve holds its policy target range at 4.00%–4.25% (effective 4.13%) while maintaining an inflation-adjusted real 10Y Treasury yield of +1.28% and shrinking the Fed balance sheet (QT). Sticky core services inflation combined with a resilient 4.0% unemployment rate prevents FOMC governors from committing to premature rate reductions.',
          latestSpeeches: [
            'Fed Chair Kevin Warsh Emphasizes Price Stability Mandate, Balance Sheet Discipline & Data-Dependent Rate Path',
            'FOMC Minutes Highlight Resilient US GDP Expansion, Tight Labor Market & Upside Core Services Inflation Risks',
            'Regional Fed Presidents Warn Neutral Rate (R-Star) Remains Structurally Higher Across the US Economy'
          ]
        },
        nextMeeting: 'Jan 29',
        policy: 4.13,
        y10: 4.96,
        cpi: 3.68,
        unemp: 4.0,
        real10y: 1.28,
        reerValuation: 'FAIR VALUE',
        reerDeviationPct: 1.4,
        cot: {
          cftcCode: '098662',
          contractName: 'USD INDEX - ICE FUTURES U.S.',
          netContracts: 19450,
          longContracts: 64800,
          shortContracts: 45350,
          leveragedFundsNet: 12400,
          assetManagersNet: 16800,
          weeklyChange: 3820,
          percentile52w: 76,
          signal: 'NET LONG',
          summary: 'CFTC Legacy & Traders in Financial Futures (TFF) positioning confirms broad institutional accumulation of the US Dollar.'
        },
        correlations: { wti: 0.34, gold: -0.62, sp500: -0.41, vix: 0.58 },
        theRead: 'At its latest policy meeting, the FOMC voted 11-1 to maintain the federal funds target range at 4.00%–4.25% (effective rate 4.13%) while continuing steady balance sheet runoff (QT).',
        whatChanged: 'Removed language suggesting downside employment risks had increased, replacing it with balanced phrasing confirming labor market stability.',
        rateTriggerGuidance: 'HIKE TRIGGER (+25 bps): Core PCE > 3.1% YoY alongside NFP > +250K. HOLD CONDITION: Core inflation 2.4%–2.9% YoY. CUT TRIGGER (-25 bps): Unemployment > 4.6% OR Core CPI < 2.3% YoY.',
        committeeDynamics: '11-1 vote in favor of holding rates steady.',
        views: {
          inflation: 'Headline US CPI at 3.68% YoY and sticky supercore services inflation remain well above the 2.0% mandate.',
          growth: 'US real GDP expansion continues to outperform all other G8 economies.',
          labour: 'A 4.0% unemployment rate confirms a balanced and resilient US labor market.',
          risk: 'With CBOE VIX holding above 20.0, USD retains its safe-haven liquidity advantage.'
        },
        thesisHeadline: 'US Growth Exceptionalism, Positive Real 10Y Carry (+1.28%) & Safe-Haven Liquidity Anchor USD',
        thesisSummary: 'The US Dollar commands the #1 rank on the G8 Fundamental Strength Ladder (84/100), underpinned by superior domestic GDP growth, positive inflation-adjusted 10Y Treasury yields (+1.28%), and a Hawkish Hold FOMC posture.',
        mostImportantDrivers: [
          '10Y Real & Nominal Treasury Yield Advantage (+4.96% nominal / +1.28% real 10Y yield).',
          'FOMC Hawkish Hold Policy Divergence vs active ECB/RBNZ easing.',
          'Sticky Core Services CPI preventing premature rate cuts.',
          'US Labor Market Resilience (4.0% unemployment rate).'
        ],
        reasons: [
          'Highest positive inflation-adjusted real 10Y yield (+1.28%) among major G8 reserve currencies.',
          'FOMC Hawkish Hold posture maintains wide 10Y yield spreads over EUR, JPY, and CHF.',
          'Positive beta to CBOE VIX (+0.58) ensures USD acts as the primary global liquidity hedge.'
        ],
        bearishReasons: [
          'High valuation & yield sensitivity to softer US payrolls.',
          'Fiscal deficit & elevated Treasury issuance.'
        ],
        convictionNote: {
          level: 'High',
          persistencePct: 78,
          horizon: 'Through the Jan 29 FOMC Rate Decision.',
          sizingNote: 'Full standard institutional risk sizing favored on long USD against easing peers (EUR, NZD, JPY).',
          refuteTrigger: 'US 10Y yields dropping below 4.45% or unemployment spiking above 4.6%.'
        },
        flipRisk: 'Nonfarm Payrolls dropping below +75K for two consecutive months or Core PCE plunging below 2.2% YoY.'
      },
      CHF: {
        bank: 'Swiss National Bank (SNB)',
        score: 76,
        bias: 'BULLISH',
        conviction: 'High Conviction',
        stance: 'Defensive Floor',
        voteSplit: 'Unanimous Hold',
        hawkDove: {
          score: -1.4,
          label: 'BALANCED / NEUTRAL',
          headlinesScanned: 5,
          rationale: 'SNB policy rate stands at 0.00% with an extraordinarily high hurdle against returning to negative rates.',
          latestSpeeches: ['SNB Signals Very High Threshold Before Negative Interest Rates']
        },
        nextMeeting: 'Mar 20',
        policy: 0.00,
        y10: 0.52,
        cpi: 1.40,
        unemp: 2.6,
        real10y: -0.88,
        reerValuation: 'FAIR VALUE',
        reerDeviationPct: 1.8,
        cot: {
          cftcCode: '092741',
          contractName: 'SWISS FRANC - CME',
          netContracts: -14200,
          longContracts: 21400,
          shortContracts: 35600,
          leveragedFundsNet: -8400,
          assetManagersNet: -4200,
          weeklyChange: 4650,
          percentile52w: 62,
          signal: 'SHORT COVERING',
          summary: 'Active institutional short-covering in the Swiss Franc.'
        },
        correlations: { wti: -0.28, gold: 0.71, sp500: -0.54, vix: 0.66 },
        theRead: 'The SNB held its policy rate steady at 0.00% and signaled a firm zero lower bound floor.',
        whatChanged: 'Signaled the easing cycle has reached its terminal floor at 0.00%.',
        rateTriggerGuidance: 'HIKE: CPI > 1.8%. HOLD: CPI 0.5%–1.5%. CUT: EUR/CHF < 0.9150 with deflation.',
        committeeDynamics: 'Governing Board unanimous at 0.00%.',
        views: {
          inflation: 'Swiss CPI at 1.40% YoY stays anchored inside 0%–2%.',
          growth: 'Massive ~8.0% of GDP current account surplus creates commercial CHF demand.',
          labour: 'Tight 2.6% unemployment rate.',
          risk: 'Premier European safe-haven (+0.66 VIX beta).'
        },
        thesisHeadline: 'SNB 0.00% Policy Floor, ~8% GDP Current Account Surplus & Safe-Haven Flows Propel CHF',
        thesisSummary: 'The Swiss Franc ranks #2 on the G8 Fundamental Strength Ladder (76/100) as the premier European safe-haven currency.',
        mostImportantDrivers: ['SNB 0.00% Zero Lower Bound Floor.', 'Massive ~8.0% Current Account Surplus.', 'Strong Safe-Haven VIX Beta (+0.66).'],
        reasons: ['Compressing EUR–CHF policy spread as ECB cuts.', 'Strong safe-haven repatriation flows.'],
        bearishReasons: ['Zero nominal carry makes CHF costly during calm Risk-On rallies.'],
        convictionNote: { level: 'High', persistencePct: 74, horizon: 'Through Mar 20 SNB meeting.', sizingNote: 'Standard sizing favored on EUR/CHF shorts.', refuteTrigger: 'EUR/CHF closing above 0.9580.' },
        flipRisk: 'Surprise SNB return to negative interest rates.'
      },
      GBP: {
        bank: 'Bank of England (BoE)',
        score: 64,
        bias: 'BULLISH',
        conviction: 'Moderate Conviction',
        stance: 'Gradual Cut',
        voteSplit: '7-2 Hold',
        hawkDove: { score: 4.8, label: 'LEANING HAWKISH', headlinesScanned: 7, rationale: 'Bank Rate remains restrictive at 4.00% due to sticky UK services inflation.', latestSpeeches: ['BoE Warns Sticky Services Inflation Requires Gradual Approach'] },
        nextMeeting: 'Feb 06',
        policy: 4.00,
        y10: 4.65,
        cpi: 3.60,
        unemp: 4.6,
        real10y: 1.05,
        reerValuation: 'FAIR VALUE',
        reerDeviationPct: 1.2,
        cot: { cftcCode: '096742', contractName: 'BRITISH POUND - CME', netContracts: 31200, longContracts: 78500, shortContracts: 47300, leveragedFundsNet: 18400, assetManagersNet: 14200, weeklyChange: 2150, percentile52w: 68, signal: 'NET LONG', summary: 'Institutional net longs accumulating on UK Gilt carry.' },
        correlations: { wti: 0.12, gold: -0.18, sp500: 0.36, vix: -0.31 },
        theRead: 'BoE voted 7-2 to maintain Bank Rate at 4.00%.',
        whatChanged: 'Heavier emphasis on domestic wage persistence.',
        rateTriggerGuidance: 'HIKE: Services CPI > 5.2%. HOLD: Services CPI > 4.2%. CUT: Services CPI < 3.8%.',
        committeeDynamics: '7-2 vote split.',
        views: { inflation: 'Sticky UK services CPI near 4.6% YoY.', growth: 'Resilient domestic services activity.', labour: 'Private-sector pay growth near 4.8% YoY.', risk: 'High-carry European currency.' },
        thesisHeadline: 'Sticky UK Services Inflation & +191 bps 10Y Gilt Spread Over Bunds Support GBP',
        thesisSummary: 'Sterling commands a restrictive 4.00% Bank Rate and +1.05% real 10Y Gilt yield.',
        mostImportantDrivers: ['Restrictive 4.00% Bank Rate.', '+191 bps Gilt-Bund Spread.'],
        reasons: ['Second highest real yield in G8.', 'Sticky UK services inflation.'],
        bearishReasons: ['UK twin deficits.'],
        convictionNote: { level: 'Moderate', persistencePct: 64, horizon: 'Through Feb 06 BoE MPC.', sizingNote: 'Slightly smaller sizing against safe-havens.', refuteTrigger: 'UK Services CPI < 3.6%.' },
        flipRisk: 'Sharp slowdown in UK wage growth below 3.8%.'
      },
      CAD: {
        bank: 'Bank of Canada (BoC)',
        score: 54,
        bias: 'NEUTRAL',
        conviction: 'Moderate Conviction',
        stance: 'Neutral Hold',
        voteSplit: 'Unanimous Hold',
        hawkDove: { score: 1.8, label: 'LEANING HAWKISH', headlinesScanned: 5, rationale: 'BoC shifted to a data-dependent neutral hold at 2.75%.', latestSpeeches: ['BoC Signals Gradual Data-Dependent Cadence'] },
        nextMeeting: 'Jan 29',
        policy: 2.75,
        y10: 3.48,
        cpi: 3.10,
        unemp: 6.4,
        real10y: 0.38,
        reerValuation: 'UNDERVALUED',
        reerDeviationPct: -3.2,
        cot: { cftcCode: '090741', contractName: 'CANADIAN DOLLAR - CME', netContracts: -98400, longContracts: 34200, shortContracts: 132600, leveragedFundsNet: -54200, assetManagersNet: -41800, weeklyChange: 6400, percentile52w: 14, signal: 'CROWDED SHORT', summary: 'Crowded speculative shorts create short-squeeze potential.' },
        correlations: { wti: 0.68, gold: 0.14, sp500: 0.42, vix: -0.35 },
        theRead: 'BoC held its overnight rate at 2.75%.',
        whatChanged: 'Dropped guidance for continuous 50 bps cuts.',
        rateTriggerGuidance: 'HOLD: CPI 2.3%–3.1%. CUT: Unemployment > 6.9%.',
        committeeDynamics: 'Governing Council unified.',
        views: { inflation: 'Headline CPI at 3.10% YoY.', growth: 'Housing & consumption recovering.', labour: 'Unemployment at 6.4%.', risk: '+0.68 correlation with WTI crude oil.' },
        thesisHeadline: 'Crude Oil Terms-of-Trade (+0.68 Beta), Undervalued BIS REER & BoC Hold Cushion CAD',
        thesisSummary: 'Firm WTI oil and crowded shorts give CAD tactical strength against EUR and JPY.',
        mostImportantDrivers: ['WTI Crude Oil (+0.68 beta).', 'Crowded CFTC shorts.'],
        reasons: ['Energy export revenues.', 'BIS REER -3.2% undervalued.'],
        bearishReasons: ['Elevated 6.4% unemployment.'],
        convictionNote: { level: 'Low', persistencePct: 53, horizon: 'Through Jan 29 BoC.', sizingNote: 'Conservative sizing focused on crosses.', refuteTrigger: 'WTI oil < $68/bbl.' },
        flipRisk: 'WTI oil collapsing below $68/bbl.'
      },
      AUD: {
        bank: 'Reserve Bank of Australia (RBA)',
        score: 48,
        bias: 'NEUTRAL',
        conviction: 'Low Conviction',
        stance: 'Cautious Hold',
        voteSplit: 'Unanimous Hold',
        hawkDove: { score: 3.6, label: 'LEANING HAWKISH', headlinesScanned: 5, rationale: 'Highest nominal cash rate in G8 at 4.85%.', latestSpeeches: ['RBA Says Trimmed-Mean CPI Must Cool'] },
        nextMeeting: 'Feb 18',
        policy: 4.85,
        y10: 4.78,
        cpi: 4.90,
        unemp: 4.9,
        real10y: -0.12,
        reerValuation: 'FAIR VALUE',
        reerDeviationPct: -0.8,
        cot: { cftcCode: '232741', contractName: 'AUSTRALIAN DOLLAR - CME', netContracts: -36800, longContracts: 48900, shortContracts: 85700, leveragedFundsNet: -21400, assetManagersNet: -14900, weeklyChange: -3100, percentile52w: 28, signal: 'NET SHORT', summary: 'Risk-Off VIX volatility weighs on AUD positioning.' },
        correlations: { wti: 0.29, gold: 0.48, sp500: 0.64, vix: -0.61 },
        theRead: 'RBA held the cash rate at 4.85%.',
        whatChanged: 'Maintained vigilance on services inflation.',
        rateTriggerGuidance: 'CUT: Trimmed-mean CPI < 2.9%.',
        committeeDynamics: 'Board consensus favors patience.',
        views: { inflation: 'Headline CPI at 4.90% YoY.', growth: 'Supported by public infrastructure and Asian demand.', labour: 'Unemployment at 4.9%.', risk: 'High negative beta (-0.61) to VIX.' },
        thesisHeadline: 'Restrictive 4.85% RBA Cash Rate Clashes With Risk-Off VIX Headwinds',
        thesisSummary: 'AUD outperforms NZD but faces VIX headwinds against USD and CHF.',
        mostImportantDrivers: ['4.85% RBA Cash Rate.', 'Negative VIX Beta (-0.61).'],
        reasons: ['+185 bps spread over RBNZ.'],
        bearishReasons: ['Risk-Off selling pressure.'],
        convictionNote: { level: 'Low', persistencePct: 52, horizon: 'Through Feb 18 RBA.', sizingNote: 'Favor AUD/NZD over AUD/USD.', refuteTrigger: 'VIX spiking above 25.' },
        flipRisk: 'CBOE VIX spiking above 25.'
      },
      NZD: {
        bank: 'Reserve Bank of New Zealand (RBNZ)',
        score: 34,
        bias: 'BEARISH',
        conviction: 'High Conviction',
        stance: 'Dovish Easing',
        voteSplit: 'Unanimous Cut',
        hawkDove: { score: -4.1, label: 'LEANING DOVISH', headlinesScanned: 5, rationale: 'RBNZ aggressively cut OCR to 3.00%.', latestSpeeches: ['RBNZ Projects Lower OCR Track'] },
        nextMeeting: 'Feb 19',
        policy: 3.00,
        y10: 4.55,
        cpi: 3.70,
        unemp: 5.7,
        real10y: 0.85,
        reerValuation: 'UNDERVALUED',
        reerDeviationPct: -3.5,
        cot: { cftcCode: '112741', contractName: 'NZ DOLLAR - CME', netContracts: -44200, longContracts: 19800, shortContracts: 64000, leveragedFundsNet: -26500, assetManagersNet: -16200, weeklyChange: -5200, percentile52w: 18, signal: 'NET SHORT', summary: 'Funds expanded net NZD shorts.' },
        correlations: { wti: 0.21, gold: 0.35, sp500: 0.68, vix: -0.65 },
        theRead: 'RBNZ lowered the Official Cash Rate to 3.00%.',
        whatChanged: 'Guided toward accommodative settings.',
        rateTriggerGuidance: 'CUT: Unemployment > 6.0%.',
        committeeDynamics: 'MPC unified.',
        views: { inflation: 'Cooled enough for rapid easing.', growth: 'Cyclical contraction.', labour: 'Unemployment rose to 5.7%.', risk: 'Severe negative VIX beta (-0.65).' },
        thesisHeadline: 'Front-Loaded RBNZ Easing & Rising Unemployment (5.7%) Weigh Heavily on NZD',
        thesisSummary: 'Aggressive RBNZ cuts leave NZD structurally vulnerable against USD, CHF, GBP, and AUD.',
        mostImportantDrivers: ['RBNZ Easing to 3.00%.', '5.7% Unemployment Rate.'],
        reasons: ['Weak domestic spare capacity.'],
        bearishReasons: ['-185 bps OCR discount vs RBA.'],
        convictionNote: { level: 'High', persistencePct: 75, horizon: 'Through Feb 19 RBNZ.', sizingNote: 'Bearish bias favored.', refuteTrigger: 'NZD/USD closing above 0.6150.' },
        flipRisk: 'Global Risk-On surge with VIX < 15.'
      },
      EUR: {
        bank: 'European Central Bank (ECB)',
        score: 30,
        bias: 'BEARISH',
        conviction: 'High Conviction',
        stance: 'Dovish Easing',
        voteSplit: 'Unanimous Cut',
        hawkDove: { score: -5.6, label: 'STRONG DOVISH', headlinesScanned: 8, rationale: 'ECB cut deposit rate to 2.50% amid German industrial contraction.', latestSpeeches: ['ECB Lagarde Signals Downward Rate Path'] },
        nextMeeting: 'Jan 30',
        policy: 2.50,
        y10: 2.74,
        cpi: 3.70,
        unemp: 6.6,
        real10y: -0.96,
        reerValuation: 'FAIR VALUE',
        reerDeviationPct: -0.5,
        cot: { cftcCode: '099741', contractName: 'EURO FX - CME', netContracts: -68500, longContracts: 152400, shortContracts: 220900, leveragedFundsNet: -48200, assetManagersNet: -19500, weeklyChange: -8900, percentile52w: 19, signal: 'NET SHORT', summary: 'Asset managers and hedge funds expanded net EUR shorts.' },
        correlations: { wti: -0.46, gold: 0.22, sp500: 0.39, vix: -0.48 },
        theRead: 'ECB lowered deposit rate to 2.50% and dropped restrictive pledge.',
        whatChanged: 'Downgraded Eurozone GDP projections.',
        rateTriggerGuidance: 'CUT: Composite PMI < 49.5.',
        committeeDynamics: 'Doves dominate.',
        views: { inflation: 'Negative real 10Y Bund yield (-0.96%).', growth: 'German industrial recession.', labour: '6.6% unemployment (highest in G8).', risk: 'Premier institutional funding short.' },
        thesisHeadline: 'German Industrial Stagnation, -222 bps 10Y Spread & Dovish ECB Drive EUR Weakness',
        thesisSummary: 'With -222 bps 10Y spread vs US Treasuries, EUR remains a core short against USD, CHF, and GBP.',
        mostImportantDrivers: ['-222 bps Bund-Treasury Spread.', 'German industrial contraction.'],
        reasons: ['Dovish ECB easing trajectory.'],
        bearishReasons: ['Short-covering risk on German stimulus.'],
        convictionNote: { level: 'High', persistencePct: 77, horizon: 'Through Jan 30 ECB.', sizingNote: 'Core short bias.', refuteTrigger: 'EUR/USD closing above 1.0780.' },
        flipRisk: 'Major German fiscal stimulus.'
      },
      JPY: {
        bank: 'Bank of Japan (BoJ)',
        score: 26,
        bias: 'BEARISH',
        conviction: 'High Conviction',
        stance: 'Ultra-Gradual',
        voteSplit: '8-1 Hold',
        hawkDove: { score: -3.2, label: 'LEANING DOVISH', headlinesScanned: 6, rationale: 'BoJ holds overnight call rate at 1.25% with negative real 10Y yields (-0.68%).', latestSpeeches: ['BoJ Ueda Stresses Patience Amid Trade Uncertainty'] },
        nextMeeting: 'Jan 24',
        policy: 1.25,
        y10: 1.62,
        cpi: 2.30,
        unemp: 2.4,
        real10y: -0.68,
        reerValuation: 'UNDERVALUED',
        reerDeviationPct: -11.4,
        cot: { cftcCode: '097741', contractName: 'JAPANESE YEN - CME', netContracts: -49600, longContracts: 61200, shortContracts: 110800, leveragedFundsNet: -34800, assetManagersNet: -12400, weeklyChange: -4300, percentile52w: 32, signal: 'NET SHORT', summary: 'Non-commercial accounts expanded net short JPY exposure.' },
        correlations: { wti: -0.58, gold: 0.31, sp500: -0.44, vix: 0.49 },
        theRead: 'BoJ voted 8-1 to maintain the overnight call rate at 1.25%.',
        whatChanged: 'Stressed patience while monitoring spring Shunto wage negotiations.',
        rateTriggerGuidance: 'HIKE: Shunto wages > 5.0%. HOLD: Trade uncertainty. CUT: Severe global recession.',
        committeeDynamics: '8-1 vote in favor of holding at 1.25%.',
        views: { inflation: 'Negative real 10Y JGB yield (-0.68%).', growth: 'Modest and uneven GDP growth.', labour: 'Tight 2.4% unemployment rate.', risk: 'Primary carry funding currency while VIX < 25.' },
        thesisHeadline: 'Negative Real Yields (-0.68%), -334 bps US Spread & Ultra-Gradual BoJ Keep JPY Soft',
        thesisSummary: 'With a -334 bps 10Y spread vs US Treasuries, JPY remains a primary funding short while VIX stays below 25.0.',
        mostImportantDrivers: ['-334 bps JGB-Treasury Spread.', 'Ultra-gradual BoJ policy normalization.'],
        reasons: ['Lowest policy rate (1.25%) in G8.'],
        bearishReasons: ['Extreme -11.4% BIS REER undervaluation and MoF intervention risk.'],
        convictionNote: { level: 'Moderate', persistencePct: 68, horizon: 'Through Jan 24 BoJ.', sizingNote: 'Use disciplined stops above 158.00.', refuteTrigger: 'USD/JPY below 149.50 or VIX > 25.' },
        flipRisk: 'VIX spiking above 25 or direct MoF/BoJ FX intervention.'
      }
    };

    function buildStrictNewsTakeaways(story, primaryCcy) {
      const fullRaw = (story.fullArticleText || story.summaryEn || '').replace(/\s+/g, ' ').trim();
      const bullets = [];
      if (Array.isArray(story.keyTakeaways) && story.keyTakeaways.length) {
        story.keyTakeaways.forEach(item => {
          const clean = String(item || '').trim();
          if (clean && !clean.startsWith('Headline Development (') && !clean.startsWith('Policy & Yield Channel (') && !clean.startsWith('FX Positioning (') && !bullets.includes(clean)) {
            bullets.push(clean);
          }
        });
      }
      if (!bullets.length && fullRaw) {
        bullets.push(fullRaw.slice(0, 900));
      }
      return bullets.slice(0, 6);
    }

    const FALLBACK_STORIES = [
      {
        title: 'Federal Reserve Officials Signal Patience on Rate Cuts as Core Services Inflation Remains Sticky',
        source: 'Federal Reserve Press',
        category: 'CENTRAL BANKS',
        currency: 'USD',
        dir: 'BULLISH',
        impact: 'HIGH',
        currencyImpacts: [{ code: 'USD', dir: 'BULLISH' }, { code: 'EUR', dir: 'BEARISH' }],
        summaryEn: 'Federal Reserve policymakers emphasized that resilient US economic growth, low 4.0% unemployment, and sticky core services inflation warrant holding rates steady.',
        keyTakeaways: ['FOMC holds target range at 4.00%–4.25%.', 'Widens 10Y Treasury spread over German Bunds.'],
        url: 'https://www.federalreserve.gov/'
      }
    ];

    const state = {
      activeTab: 'desk',
      selected: ['USD'],
      deskPillarFilter: 'ALL',
      deskImpacts: ['HIGH', 'MEDIUM'],
      allG8SelectedCcys: [],
      allG8Cat: 'ALL',
      allG8Impacts: ['HIGH', 'MEDIUM'],
      liveData: null
    };

    function getProfile(code) {
      const base = DEFAULT_PROFILES[code] || DEFAULT_PROFILES.USD;
      const liveProf = state.liveData?.profiles?.[code];
      const merged = !liveProf ? { ...base } : {
        ...base,
        ...(liveProf || {}),
        hawkDove: { ...(base.hawkDove || {}), ...(liveProf?.hawkDove || {}) },
        convictionNote: liveProf?.convictionNote || base.convictionNote,
        mostImportantDrivers: liveProf?.mostImportantDrivers || base.mostImportantDrivers,
        readabilityBrief: liveProf?.readabilityBrief || base.readabilityBrief,
        theRead: liveProf?.theRead || base.theRead,
        whatChanged: liveProf?.whatChanged || base.whatChanged,
        rateTriggerGuidance: liveProf?.rateTriggerGuidance || base.rateTriggerGuidance,
        committeeDynamics: liveProf?.committeeDynamics || base.committeeDynamics,
        views: { ...(base.views || {}), ...(liveProf?.views || {}) }
      };
      if (merged.real10y === undefined) {
        merged.real10y = Number((Number(merged.y10 || 0) - Number(merged.cpi || 0)).toFixed(2));
      }
      if (!merged.reerValuation) {
        merged.reerValuation = 'FAIR VALUE';
        merged.reerDeviationPct = 0.0;
      }
      return merged;
    }

    function getCrossAsset() {
      const liveCa = state.liveData?.crossAsset;
      const defaults = {
        regime: 'RISK-OFF',
        vix: 20.4,
        vix3m: 21.8,
        vixTermSpread: 1.4,
        sp500: 5892.4,
        sp500ChgPct: -0.64,
        wtiOil: 79.85,
        goldSpot: 2684.5,
        hySpreadBps: 342,
        riskSentimentScore: 34,
        riskOffIntensity: 66
      };
      return liveCa ? { ...defaults, ...liveCa } : defaults;
    }

    function biasBadge(dir) {
      const d = (dir || '').toUpperCase();
      if (d === 'BULLISH') return 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40';
      if (d === 'BEARISH') return 'bg-rose-500/15 text-rose-400 border-rose-500/40';
      return 'bg-amber-500/15 text-amber-300 border-amber-500/40';
    }

    function formatDynamicTimeAgo(isoOrFallback, indexOffset = 0) {
      if (isoOrFallback) {
        const ts = Date.parse(isoOrFallback);
        if (!Number.isNaN(ts)) {
          const diffSec = Math.max(60, Math.floor((Date.now() - ts) / 1000));
          const diffMin = Math.floor(diffSec / 60);
          const diffHr = Math.floor(diffMin / 60);
          const diffDay = Math.floor(diffHr / 24);
          if (diffMin < 60) return `${diffMin}m ago`;
          if (diffHr < 24) return `${diffHr}h ago`;
          if (diffDay < 7) return `${diffDay}d ago`;
          return `${Math.floor(diffDay / 7)}w ago`;
        }
      }
      const mins = 14 + indexOffset * 28;
      if (mins < 60) return `${mins}m ago`;
      const hrs = Math.floor(mins / 60);
      return hrs < 24 ? `${hrs}h ago` : `${Math.floor(hrs / 24)}d ago`;
    }

    function getStories() {
      const raw = Array.isArray(state.liveData?.stories) && state.liveData.stories.length
        ? state.liveData.stories
        : FALLBACK_STORIES;
      return raw.map((s, idx) => {
        const primaryCcy = (s.currency || s.currencyImpacts?.[0]?.code || 'USD').toUpperCase();
        const dir = (s.dir || s.currencyImpacts?.[0]?.dir || 'BULLISH').toUpperCase();
        const impacts = Array.isArray(s.currencyImpacts) && s.currencyImpacts.length
          ? s.currencyImpacts
          : [{ code: primaryCcy, dir }];
        return {
          ...s,
          currency: primaryCcy,
          dir,
          impact: (s.impact || 'HIGH').toUpperCase(),
          currencyImpacts: impacts,
          timeAgo: formatDynamicTimeAgo(s.publishedAt, idx),
          keyTakeaways: buildStrictNewsTakeaways(s, primaryCcy)
        };
      });
    }

    function openStoryModal(story) {
      if (!story) return;
      const bodyEl = document.getElementById('story-modal-body');
      const impactsHtml = (story.currencyImpacts || []).map(imp => {
        const isUp = (imp.dir || '').toUpperCase() === 'BULLISH';
        return `<span class="px-2 py-0.5 rounded border text-[11px] font-bold mono ${biasBadge(imp.dir)}">${isUp ? '↗' : '↘'} ${imp.code}</span>`;
      }).join('');
      const srcUpper = (story.source || 'MACRO WIRE').toUpperCase();

      bodyEl.innerHTML = `
        <div class="space-y-3">
          <div class="flex flex-wrap items-center gap-2 text-[11px] text-slate-400 mono">
            <span class="font-bold text-slate-200">${srcUpper}</span>
            <span>|</span>
            <span>🕒 ${story.timeAgo || 'Latest'}</span>
            <span class="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 text-[10px]">${story.category || 'CENTRAL BANKS'}</span>
          </div>
          <div class="flex flex-wrap items-center gap-1.5">${impactsHtml}</div>
          <h3 class="text-base sm:text-xl font-bold text-white leading-snug">${story.title}</h3>
          <p class="text-xs sm:text-sm text-slate-200 leading-relaxed">${story.summaryEn || ''}</p>
        </div>
        <div class="bg-[#0a0f19] border border-slate-800 rounded-xl p-4 space-y-2.5">
          <div class="text-[11px] font-bold tracking-wider text-slate-300 mono uppercase">KEY TAKEAWAYS (${(story.keyTakeaways || []).length} POINTS FROM REPORT)</div>
          <ul class="space-y-2.5 text-xs sm:text-sm text-slate-200">
            ${(story.keyTakeaways || []).map(k => `<li class="flex items-start gap-2.5"><span class="text-blue-400 font-bold mt-0.5">⊙</span><span class="leading-relaxed">${k}</span></li>`).join('')}
          </ul>
        </div>
        ${story.url ? `<div class="pt-1 flex justify-end"><a href="${story.url}" target="_blank" rel="noopener noreferrer" class="px-3.5 py-1.5 rounded bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold mono">Open Full Source Report ↗</a></div>` : ''}
      `;
      document.getElementById('story-modal').classList.remove('hidden');
    }

    // GATEKEEPER 24 DE PUNCTE + SCOR % DIRECT DIN SCORURILE MONEDELOR
    function evaluateInstitutionalGatekeeper(baseCode, quoteCode) {
      const b = getProfile(baseCode);
      const q = getProfile(quoteCode);
      const ca = getCrossAsset();
      const diff = b.score - q.score;
      const isBuy = diff >= 0;
      const strong = isBuy ? b : q;
      const weak = isBuy ? q : b;
      const strongCode = isBuy ? baseCode : quoteCode;
      const weakCode = isBuy ? quoteCode : baseCode;
      const absDiff = Math.abs(diff);

      const totalScoreSum = Math.max(1, Number(b.score || 0) + Number(q.score || 0));
      const convictionPct = Math.round((Math.max(Number(b.score || 0), Number(q.score || 0)) / totalScoreSum) * 100);

      const policySpreadBps = Math.round((strong.policy - weak.policy) * 100);
      const nomSpreadBps = Math.round((strong.y10 - weak.y10) * 100);
      const realSpreadBps = Math.round((strong.real10y - weak.real10y) * 100);
      const laborSpread = Number((weak.unemp - strong.unemp).toFixed(1));
      const cotStrong = strong.cot || { percentile52w: 50, netContracts: 0, weeklyChange: 0, leveragedFundsNet: 0, assetManagersNet: 0 };
      const cotWeak = weak.cot || { percentile52w: 50, netContracts: 0, weeklyChange: 0, leveragedFundsNet: 0, assetManagersNet: 0 };
      const hdStrong = Number((strong.hawkDove || {}).score || 0);
      const hdWeak = Number((weak.hawkDove || {}).score || 0);
      const sbStrong = strong.scoreBreakdown || { centralBankPolicy: strong.score, yieldsAndCarry: strong.score, inflationDynamics: strong.score, laborAndMacroReleases: strong.score, cftcInstitutionalFlows: strong.score, reerAndRiskRegime: strong.score, beatsCount: 0, missesCount: 0 };
      const sbWeak = weak.scoreBreakdown || { centralBankPolicy: weak.score, yieldsAndCarry: weak.score, inflationDynamics: weak.score, laborAndMacroReleases: weak.score, cftcInstitutionalFlows: weak.score, reerAndRiskRegime: weak.score, beatsCount: 0, missesCount: 0 };
      const allStories = getStories();
      const strongNewsNet = allStories.filter(s => s.currency === strongCode).reduce((acc, s) => acc + (s.dir === 'BULLISH' ? 1 : -1), 0);
      const weakNewsNet = allStories.filter(s => s.currency === weakCode).reduce((acc, s) => acc + (s.dir === 'BULLISH' ? 1 : -1), 0);
      const strongVixBeta = Number((strong.correlations || {}).vix || 0);
      const weakVixBeta = Number((weak.correlations || {}).vix || 0);
      const strongOilBeta = Number((strong.correlations || {}).wti || 0);
      const weakOilBeta = Number((weak.correlations || {}).wti || 0);
      const strongGoldBeta = Number((strong.correlations || {}).gold || 0);
      const weakGoldBeta = Number((weak.correlations || {}).gold || 0);
      const strongSpBeta = Number((strong.correlations || {}).sp500 || 0);
      const weakSpBeta = Number((weak.correlations || {}).sp500 || 0);
      const isRiskOff = ca.regime === 'RISK-OFF';
      const strongNetBeats = Number(sbStrong.beatsCount || 0) - Number(sbStrong.missesCount || 0);
      const weakNetBeats = Number(sbWeak.beatsCount || 0) - Number(sbWeak.missesCount || 0);

      const checks = [
        { label: '1. Fundamental Strength Score Divergence (>= 18 pts)', pass: absDiff >= 18, detail: `${absDiff} pts (${strongCode} ${strong.score} vs ${weakCode} ${weak.score})` },
        { label: '2. Central Bank Monetary Policy Stance Divergence', pass: strong.bias !== weak.bias, detail: `${strongCode} ${strong.stance} (${strong.bias}) vs ${weakCode} ${weak.stance}` },
        { label: '3. Central Bank Policy Rate Carry Differential', pass: policySpreadBps >= 0, detail: `${policySpreadBps >= 0 ? '+' : ''}${policySpreadBps} bps (${strong.policy.toFixed(2)}% vs ${weak.policy.toFixed(2)}%)` },
        { label: '4. 10Y Nominal Sovereign Yield Spread (OECD)', pass: nomSpreadBps > 0, detail: `${nomSpreadBps >= 0 ? '+' : ''}${nomSpreadBps} bps (${strong.y10.toFixed(2)}% vs ${weak.y10.toFixed(2)}%)` },
        { label: '5. Inflation-Adjusted Real 10Y Yield Edge', pass: realSpreadBps > 0, detail: `${realSpreadBps >= 0 ? '+' : ''}${realSpreadBps} bps (${strong.real10y.toFixed(2)}% vs ${weak.real10y.toFixed(2)}%)` },
        { label: '6. Headline CPI & Price Stickiness Advantage', pass: strong.cpi >= weak.cpi, detail: `${strongCode} CPI ${strong.cpi.toFixed(2)}% vs ${weakCode} ${weak.cpi.toFixed(2)}%` },
        { label: '7. Labor Market Tightness Differential (Unemployment)', pass: laborSpread >= 0, detail: `${strongCode} ${strong.unemp.toFixed(1)}% vs ${weakCode} ${weak.unemp.toFixed(1)}%` },
        { label: '8. Macro Releases Surprise Balance (Beats − Misses)', pass: strongNetBeats >= weakNetBeats, detail: `${strongCode} ${strongNetBeats >= 0 ? '+' : ''}${strongNetBeats} vs ${weakCode} ${weakNetBeats >= 0 ? '+' : ''}${weakNetBeats}` },
        { label: '9. Central Bank Speech Hawk-Dove Divergence', pass: hdStrong > hdWeak, detail: `${strongCode} ${hdStrong >= 0 ? '+' : ''}${hdStrong.toFixed(1)} vs ${weakCode} ${hdWeak >= 0 ? '+' : ''}${hdWeak.toFixed(1)}` },
        { label: '10. Live Institutional News Wire Flow Alignment', pass: strongNewsNet >= weakNewsNet, detail: `${strongCode} net ${strongNewsNet >= 0 ? '+' : ''}${strongNewsNet} vs ${weakCode} ${weakNewsNet >= 0 ? '+' : ''}${weakNewsNet}` },
        { label: '11. CB Policy Pillar Score Edge', pass: Number(sbStrong.centralBankPolicy || 0) >= Number(sbWeak.centralBankPolicy || 0), detail: `${strongCode} ${sbStrong.centralBankPolicy} vs ${weakCode} ${sbWeak.centralBankPolicy}` },
        { label: '12. Yields & Carry Pillar Score Edge', pass: Number(sbStrong.yieldsAndCarry || 0) >= Number(sbWeak.yieldsAndCarry || 0), detail: `${strongCode} ${sbStrong.yieldsAndCarry} vs ${weakCode} ${sbWeak.yieldsAndCarry}` },
        { label: '13. Inflation Dynamics Pillar Score Edge', pass: Number(sbStrong.inflationDynamics || 0) >= Number(sbWeak.inflationDynamics || 0), detail: `${strongCode} ${sbStrong.inflationDynamics} vs ${weakCode} ${sbWeak.inflationDynamics}` },
        { label: '14. Labor & Releases Pillar Score Edge', pass: Number(sbStrong.laborAndMacroReleases || 0) >= Number(sbWeak.laborAndMacroReleases || 0), detail: `${strongCode} ${sbStrong.laborAndMacroReleases} vs ${weakCode} ${sbWeak.laborAndMacroReleases}` },
        { label: '15. BIS REER Valuation Alignment', pass: strong.reerValuation !== 'OVERVALUED', detail: `${strongCode} REER: ${strong.reerValuation} (${strong.reerDeviationPct}%)` },
        { label: '16. CFTC Long Leg Crowding Room (< 88th pct)', pass: Number(cotStrong.percentile52w || 50) < 88, detail: `${strongCode} COT ${cotStrong.percentile52w}th pct` },
        { label: '17. CFTC Short Leg Positioning Confirmation', pass: Number(cotWeak.percentile52w || 50) <= 65, detail: `${weakCode} COT ${cotWeak.percentile52w}th pct` },
        { label: '18. CFTC Weekly Institutional Flow Momentum', pass: Number(cotStrong.weeklyChange || 0) >= Number(cotWeak.weeklyChange || 0), detail: `${strongCode} ${Number(cotStrong.weeklyChange || 0).toLocaleString()} vs ${weakCode} ${Number(cotWeak.weeklyChange || 0).toLocaleString()}` },
        { label: '19. TFF Hedge Funds Positioning Edge', pass: Number(cotStrong.leveragedFundsNet || 0) >= Number(cotWeak.leveragedFundsNet || 0), detail: `${strongCode} ${Number(cotStrong.leveragedFundsNet || 0).toLocaleString()} vs ${weakCode} ${Number(cotWeak.leveragedFundsNet || 0).toLocaleString()}` },
        { label: '20. TFF Asset Managers Positioning Edge', pass: Number(cotStrong.assetManagersNet || 0) >= Number(cotWeak.assetManagersNet || 0), detail: `${strongCode} ${Number(cotStrong.assetManagersNet || 0).toLocaleString()} vs ${weakCode} ${Number(cotWeak.assetManagersNet || 0).toLocaleString()}` },
        { label: '21. VIX Risk Regime & Safe-Haven Beta Alignment', pass: isRiskOff ? strongVixBeta >= weakVixBeta : strongVixBeta <= weakVixBeta, detail: `${ca.regime} (VIX ${ca.vix.toFixed(2)})` },
        { label: '22. Geopolitical & Energy Terms-of-Trade (WTI Oil)', pass: ca.wtiOil >= 75 ? strongOilBeta >= weakOilBeta : true, detail: `WTI $${ca.wtiOil.toFixed(2)} • Beta ${strongOilBeta.toFixed(2)} vs ${weakOilBeta.toFixed(2)}` },
        { label: '23. Safe-Haven Gold & Equity (S&P 500) Alignment', pass: isRiskOff ? strongGoldBeta >= weakGoldBeta : strongSpBeta >= weakSpBeta, detail: `Gold $${ca.goldSpot.toFixed(0)}` },
        { label: '24. US High-Yield Credit Spread Stability (< 420 bps)', pass: Number(ca.hySpreadBps || 342) < 420, detail: `HY Spread: ${ca.hySpreadBps} bps` }
      ];

      const passed = checks.filter(c => c.pass).length;
      const total = checks.length;
      let verdict = `SELECTIVE (${convictionPct}%)`;
      let verdictBadge = 'bg-amber-500/20 text-amber-300 border-amber-500/40';
      if (convictionPct >= 68) {
        verdict = `A+ INSTITUTIONAL (${convictionPct}%)`;
        verdictBadge = 'bg-emerald-500/20 text-emerald-400 border-emerald-500/40';
      } else if (convictionPct >= 58) {
        verdict = `STANDARD CONVICTION (${convictionPct}%)`;
        verdictBadge = 'bg-blue-500/20 text-blue-300 border-blue-500/40';
      } else if (absDiff < 10) {
        verdict = `LOW EDGE / CHOP (${convictionPct}%)`;
        verdictBadge = 'bg-rose-500/20 text-rose-400 border-rose-500/40';
      }
      return { passed, total, convictionPct, verdict, verdictBadge, checks, policySpreadBps, nomSpreadBps, realSpreadBps };
    }

    function openPairCaseModal(baseCode, quoteCode) {
      const b = getProfile(baseCode);
      const q = getProfile(quoteCode);
      const diff = b.score - q.score;
      const isBuy = diff >= 0;
      const strongCode = isBuy ? baseCode : quoteCode;
      const weakCode = isBuy ? quoteCode : baseCode;
      const strong = isBuy ? b : q;
      const weak = isBuy ? q : b;
      const gate = evaluateInstitutionalGatekeeper(baseCode, quoteCode);
      const fxInfo = state.liveData?.fxRates?.[`${baseCode}/${quoteCode}`];

      document.getElementById('pair-modal-title').textContent =
        `${baseCode}/${quoteCode} — ${isBuy ? `BUY ${baseCode}/${quoteCode}` : `SELL ${baseCode}/${quoteCode}`} (${gate.convictionPct}% ${isBuy ? 'BUY' : 'SELL'})`;
      document.getElementById('pair-modal-body').innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2 bg-[#0a0f19] border border-slate-800 rounded-lg p-3 mono text-xs">
          <span>Spot: <strong class="text-white">${fxInfo ? fxInfo.spot : 'Live ECB'}</strong></span>
          <span>Score Spread: <strong class="text-emerald-400">+${Math.abs(diff)} pts (${strongCode} ${strong.score} vs ${weakCode} ${weak.score})</strong></span>
          <span class="px-2 py-0.5 rounded border font-bold ${gate.verdictBadge}">${gate.convictionPct}% ${isBuy ? 'BUY' : 'SELL'} • ${gate.passed}/${gate.total}</span>
        </div>

        <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-3.5 space-y-2">
          <div class="text-[10px] font-bold text-blue-400 mono">INSTITUTIONAL GATEKEEPER 24-POINT CHECKLIST (${gate.passed}/${gate.total} PASSED • SCORE CONVICTION: ${gate.convictionPct}%)</div>
          <div class="space-y-1.5 text-xs">
            ${gate.checks.map(c => `
              <div class="flex items-center justify-between gap-2 border-b border-slate-800/60 pb-1">
                <span class="text-slate-300">${c.pass ? '✅' : '⚠️'} ${c.label}</span>
                <span class="mono text-[11px] ${c.pass ? 'text-emerald-400' : 'text-amber-300'}">${c.detail}</span>
              </div>
            `).join('')}
          </div>
        </div>
      `;
      document.getElementById('pair-modal').classList.remove('hidden');
    }

    function renderHeaderAndLadder() {
      const ca = getCrossAsset();
      const regimePill = document.getElementById('btn-regime-pill');
      if (regimePill) {
        regimePill.textContent = `${ca.regime} • VIX ${ca.vix.toFixed(1)}`;
        regimePill.className = ca.regime === 'RISK-OFF'
          ? 'px-2.5 py-1 rounded border border-rose-500/40 bg-rose-500/10 text-rose-300 font-semibold hover:bg-rose-500/20 transition'
          : 'px-2.5 py-1 rounded border border-emerald-500/40 bg-emerald-500/10 text-emerald-300 font-semibold hover:bg-emerald-500/20 transition';
      }

      const ccyBar = document.getElementById('ccy-bar');
      if (ccyBar) {
        ccyBar.innerHTML = G8.map(code => {
          const isSelected = state.selected.includes(code);
          return `<button data-top-ccy="${code}" class="top-ccy-btn px-2.5 py-1 rounded text-xs font-bold mono border transition ${
            isSelected
              ? 'bg-blue-600 text-white border-blue-400 shadow'
              : 'bg-[#0e1420] text-slate-300 border-slate-800 hover:border-slate-600'
          }">${code}</button>`;
        }).join('');

        document.querySelectorAll('.top-ccy-btn').forEach(btn => {
          btn.addEventListener('click', () => {
            const c = btn.dataset.topCcy;
            if (state.activeTab === 'desk') {
              if (state.selected.length === 1 && state.selected[0] !== c) {
                state.selected = [state.selected[0], c];
              } else {
                state.selected = [c];
              }
            } else {
              state.selected = [c];
            }
            render();
          });
        });
      }

      const ranked = G8.map(c => ({ code: c, ...getProfile(c) })).sort((a, b) => b.score - a.score);
      const activeLbl = document.getElementById('active-selection-label');
      if (activeLbl) {
        activeLbl.textContent = state.selected.length === 2
          ? `Pair Mode: ${state.selected[0]} vs ${state.selected[1]}`
          : `Active: ${state.selected[0]}`;
      }

      const ladderGrid = document.getElementById('g8-ladder-grid');
      if (ladderGrid) {
        ladderGrid.innerHTML = ranked.map((item, idx) => {
          const isSel = state.selected.includes(item.code);
          return `
            <button data-ladder-ccy="${item.code}" class="ladder-ccy-btn text-left p-2.5 rounded-lg border transition mono ${
              isSel
                ? 'bg-blue-950/50 border-blue-500 shadow'
                : 'bg-[#0a0f19] border-slate-800/90 hover:border-slate-600'
            }">
              <div class="flex items-center justify-between text-xs mb-1">
                <span class="font-bold text-white">#${idx + 1} ${item.code}</span>
                <span class="font-bold ${item.score >= 60 ? 'text-emerald-400' : item.score <= 38 ? 'text-rose-400' : 'text-amber-300'}">${item.score}/100</span>
              </div>
              <div class="flex items-center justify-between text-[10px]">
                <span class="px-1.5 py-0.5 rounded border font-bold ${biasBadge(item.bias)}">${item.bias}</span>
                <span class="text-slate-400">${item.policy.toFixed(2)}%</span>
              </div>
            </button>
          `;
        }).join('');

        document.querySelectorAll('.ladder-ccy-btn').forEach(btn => {
          btn.addEventListener('click', () => {
            const c = btn.dataset.ladderCcy;
            if (state.activeTab === 'desk') {
              if (state.selected.length === 1 && state.selected[0] !== c) {
                state.selected = [state.selected[0], c];
              } else {
                state.selected = [c];
              }
            } else {
              state.selected = [c];
            }
            render();
          });
        });
      }
    }

    function getCurrencyScorecard(code) {
      const liveRows = state.liveData?.economicCalendar?.scorecards?.[code];
      if (Array.isArray(liveRows) && liveRows.length) {
        return liveRows.map(r => ({
          ...r,
          status: computeRowStatus(r.actual, r.forecast, r.previous)
        }));
      }
      return [];
    }

    function toggleImpactSelection(arr, imp) {
      if (arr.includes(imp)) {
        return arr.length > 1 ? arr.filter(x => x !== imp) : arr;
      }
      return [...arr, imp];
    }

    function openCalendarEventModal(ev) {
      if (!ev) return;
      const prof = getProfile(ev.currency);
      const impBadge = ev.impact === 'HIGH'
        ? 'bg-rose-500/20 text-rose-400 border-rose-500/40'
        : ev.impact === 'MEDIUM'
          ? 'bg-amber-500/20 text-amber-300 border-amber-500/40'
          : 'bg-slate-700/40 text-slate-300 border-slate-600';
      const hist = Array.isArray(ev.history) ? ev.history : [];
      const rowStatus = computeRowStatus(ev.actual, ev.forecast, ev.previous);

      document.getElementById('cal-modal-meta').innerHTML = `
        <span class="px-2 py-0.5 rounded bg-blue-500/20 text-blue-300 border border-blue-500/40 font-bold">${ev.currency}</span>
        ${ev.pillar ? `<span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700 font-bold">${ev.pillar}</span>` : ''}
        <span class="px-2 py-0.5 rounded border font-bold ${impBadge}">${ev.impact} IMPACT</span>
        <span class="text-slate-400">${ev.dayLabel || ev.lastReleaseDate || ''} • ${ev.source || 'Official Release'}</span>
      `;
      document.getElementById('cal-modal-title').textContent = ev.title;
      document.getElementById('cal-modal-body').innerHTML = `
        <div class="grid grid-cols-3 gap-2.5 mono text-xs">
          <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-3">
            <div class="text-[10px] text-slate-400">LATEST ACTUAL</div>
            <div class="text-sm font-bold ${rowStatus === 'BEAT' ? 'text-emerald-400' : rowStatus === 'MISS' ? 'text-rose-400' : ev.actual ? 'text-white' : 'text-slate-400'}">${ev.actual || ev.previous || '—'}</div>
          </div>
          <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-3">
            <div class="text-[10px] text-slate-400">FORECAST (CONSENSUS)</div>
            <div class="text-sm font-bold text-white">${ev.forecast || '—'}</div>
          </div>
          <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-3">
            <div class="text-[10px] text-slate-400">PREVIOUS</div>
            <div class="text-sm font-bold text-slate-300">${ev.previous || '—'}</div>
          </div>
        </div>

        <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-3.5 text-xs space-y-1.5">
          <div class="text-[10px] font-bold text-blue-400 mono">INSTITUTIONAL MARKET IMPACT & ${ev.currency} DESK CONTEXT</div>
          <p class="text-slate-200 leading-relaxed">
            This <strong class="text-white">${ev.impact}-impact</strong> ${ev.pillar || 'macro'} release directly shapes <strong class="text-blue-300">${prof.bank}</strong> rate expectations (${prof.policy.toFixed(2)}% policy rate, ${prof.stance}).
          </p>
        </div>

        <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-3.5 space-y-2">
          <div class="text-[10px] font-bold text-emerald-400 mono">ROLLING 10-PRINT HISTORICAL RELEASE LOG</div>
          ${hist.length ? `
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs mono">
                <thead class="text-slate-400 border-b border-slate-800">
                  <tr>
                    <th class="py-1.5 px-2">#</th>
                    <th class="py-1.5 px-2">RELEASE DATE</th>
                    <th class="py-1.5 px-2">ACTUAL</th>
                    <th class="py-1.5 px-2">FORECAST</th>
                    <th class="py-1.5 px-2">PREVIOUS</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-800/70">
                  ${hist.slice(0, 10).map((h, hIdx) => `
                    <tr>
                      <td class="py-1.5 px-2 text-slate-500">${hIdx === 0 ? 'LATEST' : `#${hIdx + 1}`}</td>
                      <td class="py-1.5 px-2 text-slate-300">${h.date}</td>
                      <td class="py-1.5 px-2 font-bold text-white">${h.actual}</td>
                      <td class="py-1.5 px-2 text-slate-400">${h.forecast || '—'}</td>
                      <td class="py-1.5 px-2 text-slate-400">${h.previous || '—'}</td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
            </div>
          ` : `<p class="text-xs text-slate-400">Rolling 10-print history populates automatically as official releases are published.</p>`}
        </div>
      `;
      document.getElementById('calendar-modal').classList.remove('hidden');
    }

    function renderCalendarView() {
      document.getElementById('view-calendar').innerHTML = `
        <div class="bg-[#0e1420] border border-slate-800/90 rounded-lg p-4 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
            <div>
              <div class="text-[11px] text-blue-400 font-bold mono">OFFICIAL LIVE ECONOMIC CALENDAR (FREE TRADINGVIEW WIDGET)</div>
              <h2 class="text-base sm:text-lg font-bold text-white mono">TODAY & UPCOMING G8 MACRO RELEASES</h2>
            </div>
            <span class="px-2.5 py-1 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/40 text-[10px] font-bold mono">100% FREE • LIVE</span>
          </div>
          <div class="w-full rounded-xl overflow-hidden border border-slate-800 bg-[#0a0f19]" style="height: 680px;">
            <iframe
              src="https://www.tradingview-widget.com/embed-widget/events/?locale=en#%7B%22colorTheme%22%3A%22dark%22%2C%22isTransparent%22%3Atrue%2C%22width%22%3A%22100%25%22%2C%22height%22%3A%22100%25%22%2C%22importanceFilter%22%3A%22-1%2C0%2C1%22%2C%22countryFilter%22%3A%22us%2Ceu%2Cde%2Cgb%2Cjp%2Cch%2Cau%2Cnz%2Cca%22%7D"
              style="width: 100%; height: 100%; border: 0;"
              title="Live G8 Economic Calendar"
              loading="lazy">
            </iframe>
          </div>
        </div>
      `;
    }

    function renderDeskView() {
      const code = state.selected[0] || 'USD';
      const p = getProfile(code);
      const scorecardRows = getCurrencyScorecard(code);
      const filteredScorecard = scorecardRows.filter(r => {
        const pilOk = state.deskPillarFilter === 'ALL'
          || (r.pillar || '').toUpperCase() === state.deskPillarFilter;
        const impOk = state.deskImpacts.includes((r.impact || 'HIGH').toUpperCase());
        return pilOk && impOk;
      });
      const pillarSections = [
        { key: 'INFLATION', title: 'INFLATION' },
        { key: 'GROWTH', title: 'GROWTH' },
        { key: 'LABOR', title: 'LABOR' }
      ];

      const hd = p.hawkDove || { score: 0.0, label: 'BALANCED / NEUTRAL', rationale: '', latestSpeeches: [] };
      const hdScore = Number(hd.score || 0);
      const hdPct = Math.max(4, Math.min(96, Math.round(((hdScore + 10) / 20) * 100)));
      const hdBadge = hdScore >= 1.5
        ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40'
        : hdScore <= -1.5
          ? 'bg-rose-500/15 text-rose-400 border-rose-500/40'
          : 'bg-amber-500/15 text-amber-300 border-amber-500/40';

      const sb = p.scoreBreakdown || { beatsCount: 0, missesCount: 0 };
      const cot = p.cot || { netContracts: 0, longContracts: 45000, shortContracts: 45000, leveragedFundsNet: 0, assetManagersNet: 0, weeklyChange: 0, percentile52w: 50, signal: 'NEUTRAL', summary: '' };
      const totalGross = Math.max(1, Number(cot.longContracts || 0) + Number(cot.shortContracts || 0));
      const longPct = Math.round((Number(cot.longContracts || 0) / totalGross) * 100);
      const shortPct = 100 - longPct;
      const cotBadge = cot.signal?.includes('LONG')
        ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40'
        : cot.signal?.includes('SHORT')
          ? 'bg-rose-500/15 text-rose-400 border-rose-500/40'
          : 'bg-amber-500/15 text-amber-300 border-amber-500/40';

      const bullishList = Array.isArray(p.reasons) ? p.reasons : [];
      const bearishList = Array.isArray(p.bearishReasons) ? p.bearishReasons : [p.flipRisk];

      document.getElementById('view-desk').innerHTML = `
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div class="lg:col-span-12 bg-[#0e1420] border border-slate-800/90 rounded-lg p-4 space-y-3">
            <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2">
              <div class="flex items-center gap-2">
                <span class="text-xs font-bold text-blue-400 mono">SPEECH HAWK-DOVE METER (${code})</span>
                <span class="px-2 py-0.5 rounded border text-[10px] font-bold mono ${biasBadge(p.bias)}">${p.bias} • ${p.stance}</span>
              </div>
              <span class="text-[10px] text-slate-400 mono">${p.bank} • MAIN Releases: ${sb.beatsCount} Beats / ${sb.missesCount} Misses</span>
            </div>
            <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-3.5 space-y-2.5">
              <div class="flex flex-wrap items-center justify-between gap-2 mono">
                <span class="text-xs font-bold text-slate-200">SPEECH METER SCORE: <strong class="${hdScore >= 0 ? 'text-emerald-400' : 'text-rose-400'}">${hdScore >= 0 ? '+' : ''}${hdScore.toFixed(1)}</strong> / 10</span>
                <span class="px-2 py-0.5 rounded border text-[10px] font-bold ${hdBadge}">${hd.label}</span>
              </div>
              <div class="w-full h-2.5 rounded-full bg-slate-900 overflow-hidden relative border border-slate-700">
                <div style="width: ${hdPct}%" class="h-full ${hdScore >= 0 ? 'bg-emerald-500' : 'bg-rose-500'}"></div>
              </div>
              <p class="text-xs sm:text-sm text-slate-200 leading-relaxed pt-2 border-t border-slate-800/80">${hd.rationale || ''}</p>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-slate-800/80 text-xs">
                <div class="bg-[#0e1420] border border-emerald-500/25 rounded p-2.5 space-y-1">
                  <div class="text-[10px] font-bold text-emerald-400 mono">BULLISH DRIVERS</div>
                  <p class="text-slate-300 leading-relaxed">${bullishList.slice(0, 2).join(' ')}</p>
                </div>
                <div class="bg-[#0e1420] border border-rose-500/25 rounded p-2.5 space-y-1">
                  <div class="text-[10px] font-bold text-rose-400 mono">BEARISH COUNTER-WEIGHTS</div>
                  <p class="text-slate-300 leading-relaxed">${bearishList.slice(0, 2).join(' ')}</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- STRUCTURED MAIN ECONOMIC RELEASES -->
        <div class="w-full bg-[#0e1420] border border-blue-500/35 rounded-lg p-4 space-y-3.5">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2.5">
            <div>
              <div class="text-[11px] text-blue-400 font-bold mono">${code} MAIN ECONOMIC RELEASES (${scorecardRows.length} INDICATORS • ALBASTRU NEW = ULTIMELE 7 ZILE)</div>
              <h3 class="text-sm sm:text-base font-bold text-white mono">CLICK ANY RELEASE TO VIEW ROLLING 10-PRINT HISTORY</h3>
            </div>
            <div class="flex flex-wrap items-center gap-1 text-[11px] mono">
              ${['ALL', 'INFLATION', 'GROWTH', 'LABOR'].map(pil => `
                <button data-desk-pil="${pil}" class="desk-pil-btn px-2.5 py-1 rounded border ${state.deskPillarFilter === pil ? 'bg-blue-600 text-white border-blue-400 font-bold' : 'bg-[#0a0f19] text-slate-300 border-slate-800'}">${pil === 'ALL' ? '★ ALL MAIN' : pil}</button>
              `).join('')}
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] mono">
            <div class="flex flex-wrap items-center gap-1.5">
              <span class="text-slate-400 mr-1">Impact:</span>
              ${['HIGH', 'MEDIUM'].map(imp => {
                const active = state.deskImpacts.includes(imp);
                const btnCls = active
                  ? (imp === 'HIGH' ? 'bg-rose-600 text-white border-rose-400' : 'bg-amber-500 text-slate-950 border-amber-300 font-bold')
                  : 'bg-[#0a0f19] text-slate-500 border-slate-800';
                return `<button data-desk-imp="${imp}" class="desk-imp-btn px-2.5 py-0.5 rounded border ${btnCls}">${active ? '✓ ' : ''}${imp}</button>`;
              }).join('')}
              <button id="desk-imp-all" class="px-2.5 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">Both</button>
            </div>
            <span class="text-slate-400">Auto-rolling 10-print history on every release</span>
          </div>

          <div class="grid grid-cols-1 lg:grid-cols-3 gap-3">
            ${pillarSections.map(sec => {
              const rows = filteredScorecard.filter(r => (r.pillar || '').toUpperCase() === sec.key);
              if (!rows.length) return '';
              return `
                <div class="bg-[#0a0f19] border border-slate-800 rounded-xl p-2.5 flex flex-col">
                  <div class="flex items-center justify-between border-b border-slate-800 pb-1.5 mb-2">
                    <span class="text-[11px] font-bold tracking-wider uppercase text-slate-300 mono">${sec.title}</span>
                    <span class="text-[10px] text-slate-500 mono">${rows.length} rel.</span>
                  </div>
                  <div class="space-y-1 max-h-[420px] overflow-y-auto pr-1">
                    ${rows.map(r => {
                      const st = computeRowStatus(r.actual, r.forecast, r.previous);
                      const isBeat = st === 'BEAT';
                      const isMiss = st === 'MISS';
                      const isNew = isRecentRelease(r.lastReleaseDate);
                      const rightBoxCls = isBeat
                        ? 'bg-emerald-950/75 text-emerald-400 border-l border-emerald-500/30'
                        : isMiss
                          ? 'bg-rose-950/75 text-rose-400 border-l border-rose-500/30'
                          : 'bg-[#111827] text-slate-200 border-l border-slate-800';
                      const arrowSymbol = isBeat ? '▲' : isMiss ? '▼' : '—';
                      const rowCls = isNew
                        ? 'bg-blue-950/40 border-blue-400/70 ring-1 ring-blue-500/40'
                        : 'bg-[#0e1420] border-slate-800/90 hover:border-blue-500/60';
                      return `
                        <div data-sc-title="${encodeURIComponent(r.title)}" class="desk-sc-row cursor-pointer flex items-stretch justify-between border rounded-lg overflow-hidden transition ${rowCls}">
                          <div class="px-2.5 py-1.5 flex-1 min-w-0 flex flex-col justify-center">
                            <div class="flex items-center gap-1.5">
                              <span class="text-[11px] font-bold text-white uppercase tracking-wide truncate" title="${r.title}">${r.title}</span>
                              ${isNew ? `<span class="px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 border border-blue-400/50 text-[8px] font-extrabold mono shrink-0">NEW</span>` : ''}
                            </div>
                            <div class="flex flex-wrap items-center gap-1.5 text-[9.5px] text-slate-400 mono">
                              <span class="${r.impact === 'HIGH' ? 'text-rose-400 font-bold' : 'text-amber-300 font-bold'}">${r.impact}</span>
                              <span>• F:<strong class="text-slate-200">${r.forecast}</strong></span>
                              <span>• P:${r.previous}</span>
                              <span class="${isNew ? 'text-blue-400 font-bold' : ''}">• ${r.lastReleaseDate}</span>
                            </div>
                          </div>
                          <div class="px-2.5 py-1.5 min-w-[82px] flex flex-col items-end justify-center mono ${rightBoxCls}">
                            <div class="text-xs font-bold whitespace-nowrap">${r.actual}${arrowSymbol}</div>
                            <div class="text-[8.5px] opacity-80">Chart ↗</div>
                          </div>
                        </div>
                      `;
                    }).join('')}
                  </div>
                </div>
              `;
            }).join('')}
          </div>
        </div>

        <!-- CFTC COT CARD -->
        <div class="w-full bg-[#0e1420] border border-slate-800/90 rounded-lg p-4 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2">
            <span class="text-xs font-bold text-blue-400 mono">CFTC COMMITMENTS OF TRADERS (COT) & TFF FLOWS (${code})</span>
            <span class="px-2.5 py-0.5 rounded border text-[10px] font-bold mono ${cotBadge}">${cot.signal || 'NEUTRAL'} • ${cot.percentile52w}TH PCT</span>
          </div>
          <div class="grid grid-cols-2 sm:grid-cols-6 gap-2.5 mono">
            <div class="bg-[#0a0f19] border border-slate-800 rounded p-3">
              <div class="text-[10px] text-slate-400">NET NON-COMMERCIAL</div>
              <div class="text-sm font-bold ${Number(cot.netContracts) >= 0 ? 'text-emerald-400' : 'text-rose-400'}">${Number(cot.netContracts) >= 0 ? '+' : ''}${Number(cot.netContracts).toLocaleString()}</div>
            </div>
            <div class="bg-[#0a0f19] border border-slate-800 rounded p-3">
              <div class="text-[10px] text-slate-400">HEDGE FUNDS</div>
              <div class="text-sm font-bold ${Number(cot.leveragedFundsNet || 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}">${Number(cot.leveragedFundsNet || 0) >= 0 ? '+' : ''}${Number(cot.leveragedFundsNet || 0).toLocaleString()}</div>
            </div>
            <div class="bg-[#0a0f19] border border-slate-800 rounded p-3">
              <div class="text-[10px] text-slate-400">ASSET MGRS</div>
              <div class="text-sm font-bold ${Number(cot.assetManagersNet || 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}">${Number(cot.assetManagersNet || 0) >= 0 ? '+' : ''}${Number(cot.assetManagersNet || 0).toLocaleString()}</div>
            </div>
            <div class="bg-[#0a0f19] border border-slate-800 rounded p-3">
              <div class="text-[10px] text-slate-400">WEEKLY CHANGE</div>
              <div class="text-sm font-bold ${Number(cot.weeklyChange) >= 0 ? 'text-emerald-400' : 'text-rose-400'}">${Number(cot.weeklyChange) >= 0 ? '+' : ''}${Number(cot.weeklyChange).toLocaleString()}</div>
            </div>
            <div class="bg-[#0a0f19] border border-slate-800 rounded p-3">
              <div class="text-[10px] text-slate-400">LONGS / SHORTS</div>
              <div class="text-xs font-bold text-slate-200">${longPct}% L / ${shortPct}% S</div>
            </div>
            <div class="bg-[#0a0f19] border border-slate-800 rounded p-3">
              <div class="text-[10px] text-slate-400">52W CROWDING</div>
              <div class="text-sm font-bold text-amber-300">${cot.percentile52w}%</div>
            </div>
          </div>
        </div>
      `;

      document.querySelectorAll('.desk-pil-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          state.deskPillarFilter = btn.dataset.deskPil;
          renderDeskView();
        });
      });
      document.querySelectorAll('.desk-imp-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          state.deskImpacts = toggleImpactSelection(state.deskImpacts, btn.dataset.deskImp);
          renderDeskView();
        });
      });
      document.getElementById('desk-imp-all')?.addEventListener('click', () => {
        state.deskImpacts = ['HIGH', 'MEDIUM'];
        renderDeskView();
      });
      document.querySelectorAll('.desk-sc-row').forEach(row => {
        row.addEventListener('click', () => {
          const title = decodeURIComponent(row.dataset.scTitle || '');
          const found = scorecardRows.find(x => x.title === title);
          if (found) {
            openCalendarEventModal({
              currency: code,
              pillar: found.pillar,
              impact: found.impact,
              title: found.title,
              dayLabel: found.lastReleaseDate,
              actual: found.actual,
              forecast: found.forecast,
              previous: found.previous,
              source: found.source,
              history: found.history
            });
          }
        });
      });
    }

    function renderPairView() {
      const { base, quote } = normalizeFxPair(state.selected[0], state.selected[1]);
      const b = getProfile(base);
      const q = getProfile(quote);
      const fxInfo = state.liveData?.fxRates?.[`${base}/${quote}`];
      const diff = b.score - q.score;
      const isBuy = diff >= 0;
      const strongCode = isBuy ? base : quote;
      const weakCode = isBuy ? quote : base;
      const strong = isBuy ? b : q;
      const weak = isBuy ? q : b;
      const gate = evaluateInstitutionalGatekeeper(base, quote);

      document.getElementById('view-pair').innerHTML = `
        <div class="bg-[#0e1420] border border-blue-500/40 rounded-2xl p-5 sm:p-6 shadow-2xl space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="flex flex-wrap items-center gap-3">
              <h2 class="text-2xl sm:text-3xl font-extrabold text-white mono">${base}/${quote}</h2>
              <span class="px-3 py-1 rounded-lg border text-xs font-bold mono ${isBuy ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40' : 'bg-rose-500/15 text-rose-400 border-rose-500/40'}">${gate.convictionPct}% ${isBuy ? 'BUY' : 'SELL'}</span>
              <span class="px-2.5 py-1 rounded border text-[10px] font-bold mono ${gate.verdictBadge}">${gate.passed}/${gate.total} CHECKS</span>
            </div>
            <div class="flex flex-wrap items-center gap-3 text-xs mono">
              <span class="text-slate-400">Spot: <strong class="text-white">${fxInfo ? fxInfo.spot : 'Live ECB'}</strong></span>
              <button id="btn-clear-pair" class="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700">Exit Pair Mode</button>
            </div>
          </div>
          <p class="text-sm text-slate-200 leading-relaxed">
            <strong class="text-emerald-400">${strongCode} (${strong.score}/100)</strong> vs <strong class="text-rose-400">${weakCode} (${weak.score}/100)</strong> — raport scor: <strong>${gate.convictionPct}% ${isBuy ? 'BUY' : 'SELL'}</strong>.
          </p>
          <button data-case-b="${base}" data-case-q="${quote}" class="open-pair-case-btn px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold mono shrink-0">Open Full 24-Point Gatekeeper Checklist ↗</button>
        </div>
      `;

      document.getElementById('btn-clear-pair')?.addEventListener('click', () => {
        state.selected = [base];
        render();
      });
      document.querySelectorAll('.open-pair-case-btn').forEach(btn => {
        btn.addEventListener('click', () => openPairCaseModal(btn.dataset.caseB, btn.dataset.caseQ));
      });
    }

    function renderStatementView() {
      const code = state.selected[0] || 'USD';
      const p = getProfile(code);
      document.getElementById('view-statement').innerHTML = `
        <div class="bg-[#0e1420] border border-slate-800/90 rounded-lg p-5 space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
            <h2 class="text-base sm:text-lg font-bold text-white mono">${p.bank} — ${p.stance} (${p.policy.toFixed(2)}% • ${p.voteSplit})</h2>
            <span class="px-2.5 py-1 rounded border text-xs font-bold mono ${biasBadge(p.bias)}">${p.bias} • NEXT: ${p.nextMeeting}</span>
          </div>
          <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-4 space-y-1.5">
            <div class="text-[10px] font-bold text-blue-400 mono">THE READ</div>
            <p class="text-xs sm:text-sm text-slate-200 leading-relaxed whitespace-pre-line">${p.theRead || ''}</p>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs sm:text-sm">
            <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-4 space-y-1.5">
              <div class="text-[10px] font-bold text-amber-300 mono">WHAT CHANGED</div>
              <p class="text-slate-200 leading-relaxed">${p.whatChanged || ''}</p>
            </div>
            <div class="bg-[#0a0f19] border border-slate-800 rounded-lg p-4 space-y-1.5">
              <div class="text-[10px] font-bold text-emerald-400 mono">COMMITTEE DYNAMICS</div>
              <p class="text-slate-200 leading-relaxed">${p.committeeDynamics || ''}</p>
            </div>
          </div>
        </div>
      `;
    }

    function renderAllG8View() {
      const allStories = getStories();
      const cats = [
        'ALL', 'CENTRAL BANKS', 'INFLATION', 'LABOR', 'GROWTH',
        'GEOPOLITICS', 'BONDS / YIELDS', 'COMMODITIES', 'FISCAL / DEBT', 'TRADE / TARIFFS'
      ];

      const filtered = allStories.filter(s => {
        const ccyOk = state.allG8SelectedCcys.length === 0 || state.allG8SelectedCcys.includes(s.currency);
        const catOk = state.allG8Cat === 'ALL' || (s.category || 'CENTRAL BANKS').toUpperCase() === state.allG8Cat;
        const impOk = state.allG8Impacts.includes((s.impact || 'HIGH').toUpperCase());
        return ccyOk && catOk && impOk;
      });

      document.getElementById('view-allg8').innerHTML = `
        <div class="bg-[#0e1420] border border-slate-800/90 rounded-lg p-4 space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
            <div>
              <div class="text-[11px] font-bold text-blue-400 mono">ALL G8 LIVE INSTITUTIONAL HEADLINES &amp; REPORT TAKEAWAYS</div>
              <h2 class="text-base sm:text-lg font-bold text-white mono">CLICK ANY STORY FOR FULL SUMMARY &amp; KEY TAKEAWAYS (${filtered.length} ARTICLES)</h2>
            </div>
            <div class="flex flex-wrap items-center gap-1 text-[11px] mono">
              ${G8.map(c => {
                const act = state.allG8SelectedCcys.includes(c);
                return `<button data-ag-ccy="${c}" class="ag-ccy-btn px-2 py-0.5 rounded border ${act ? 'bg-blue-600 text-white border-blue-400 font-bold' : 'bg-[#0a0f19] text-slate-400 border-slate-800'}">${c}</button>`;
              }).join('')}
              ${state.allG8SelectedCcys.length ? `<button id="ag-clear-ccy" class="px-2 py-0.5 rounded bg-slate-800 text-slate-300">All G8</button>` : ''}
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] mono">
            <div class="flex flex-wrap items-center gap-1">
              <span class="text-slate-400 mr-1">Category:</span>
              ${cats.map(cat => `
                <button data-ag-cat="${cat}" class="ag-cat-btn px-2.5 py-0.5 rounded border ${state.allG8Cat === cat ? 'bg-emerald-600 text-white border-emerald-400 font-bold' : 'bg-[#0a0f19] text-slate-400 border-slate-800'}">${cat}</button>
              `).join('')}
            </div>
            <div class="flex flex-wrap items-center gap-1">
              <span class="text-slate-400 mr-1">Impact:</span>
              ${['HIGH', 'MEDIUM'].map(imp => {
                const active = state.allG8Impacts.includes(imp);
                const btnCls = active
                  ? (imp === 'HIGH' ? 'bg-rose-600 text-white border-rose-400' : 'bg-amber-500 text-slate-950 border-amber-300 font-bold')
                  : 'bg-[#0a0f19] text-slate-500 border-slate-800';
                return `<button data-ag-imp="${imp}" class="ag-imp-btn px-2.5 py-0.5 rounded border ${btnCls}">${active ? '✓ ' : ''}${imp}</button>`;
              }).join('')}
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
            ${filtered.length ? filtered.map((s, idx) => {
              const isUp = (s.dir || '').toUpperCase() === 'BULLISH';
              return `
                <article data-story-idx="${idx}" class="ag-story-card cursor-pointer bg-[#0a0f19] border border-slate-800 hover:border-blue-500/60 rounded-xl p-4 flex flex-col justify-between gap-3 transition">
                  <div class="space-y-2">
                    <div class="flex items-center justify-between gap-2 text-[10px] mono">
                      <span class="font-bold text-slate-300 uppercase truncate">${(s.source || 'MACRO WIRE').toUpperCase()} • ${s.timeAgo || 'Latest'}</span>
                      <span class="px-2 py-0.5 rounded border font-bold shrink-0 ${biasBadge(s.dir)}">${isUp ? '↗' : '↘'} ${s.currency}</span>
                    </div>
                    <h3 class="text-sm font-bold text-white leading-snug">${s.title}</h3>
                    <p class="text-xs text-slate-300 leading-relaxed">${s.summaryEn || ''}</p>
                  </div>
                  <div class="flex items-center justify-between pt-2 border-t border-slate-800/80 text-[10px] mono">
                    <span class="text-slate-400">${s.category || 'CENTRAL BANKS'}</span>
                    <span class="text-blue-400 font-bold">Read Report ↗</span>
                  </div>
                </article>
              `;
            }).join('') : `<div class="col-span-full py-8 text-center text-xs text-slate-400 mono">No stories match your current filters.</div>`}
          </div>
        </div>
      `;

      document.querySelectorAll('.ag-ccy-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          const c = btn.dataset.agCcy;
          state.allG8SelectedCcys = state.allG8SelectedCcys.includes(c)
            ? state.allG8SelectedCcys.filter(x => x !== c)
            : [...state.allG8SelectedCcys, c];
          renderAllG8View();
        });
      });
      document.getElementById('ag-clear-ccy')?.addEventListener('click', () => {
        state.allG8SelectedCcys = [];
        renderAllG8View();
      });
      document.querySelectorAll('.ag-cat-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          state.allG8Cat = btn.dataset.agCat;
          renderAllG8View();
        });
      });
      document.querySelectorAll('.ag-imp-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          state.allG8Impacts = toggleImpactSelection(state.allG8Impacts, btn.dataset.agImp);
          renderAllG8View();
        });
      });
      document.querySelectorAll('.ag-story-card').forEach(card => {
        card.addEventListener('click', () => openStoryModal(filtered[Number(card.dataset.storyIdx)]));
      });
    }

    function renderRiskView() {
      const ca = getCrossAsset();
      const isRiskOff = ca.regime === 'RISK-OFF';
      const riskOffPct = Math.max(5, Math.min(95, Number(ca.riskOffIntensity ?? (100 - Number(ca.riskSentimentScore || 50)))));
      const riskOnPct = 100 - riskOffPct;

      document.getElementById('view-risk').innerHTML = `
        <div class="bg-[#0e1420] border border-slate-800/90 rounded-lg p-5 space-y-5">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <h2 class="text-lg sm:text-xl font-bold text-white mono">LIVE REGIME: <span class="${isRiskOff ? 'text-rose-400' : 'text-emerald-400'}">${ca.regime}</span> (${riskOffPct}% OFF / ${riskOnPct}% ON)</h2>
            <span class="px-3 py-1 rounded border text-xs font-bold mono ${isRiskOff ? 'bg-rose-500/15 text-rose-400 border-rose-500/40' : 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40'}">
              VIX ${ca.vix.toFixed(2)} • HY ${ca.hySpreadBps} BPS
            </span>
          </div>
          <div class="w-full h-5 rounded-full bg-slate-900 overflow-hidden flex border border-slate-700">
            <div style="width: ${riskOffPct}%" class="bg-gradient-to-r from-rose-600 to-rose-400 h-full flex items-center justify-center text-[10px] font-extrabold text-white">${riskOffPct}% OFF</div>
            <div style="width: ${riskOnPct}%" class="bg-gradient-to-r from-emerald-500 to-emerald-400 h-full flex items-center justify-center text-[10px] font-extrabold text-slate-950">${riskOnPct}% ON</div>
          </div>
          <div class="bg-[#0a0f19] border border-blue-500/30 rounded-xl p-4 space-y-2 text-xs sm:text-sm text-slate-200 leading-relaxed">
            <p>
              <strong class="text-amber-300">Why partially RISK-OFF (${riskOffPct}%) vs RISK-ON (${riskOnPct}%):</strong>
              In calm markets with VIX below 19.0 and contained HY spreads, investors stay mostly Risk-On (${riskOnPct}%), funding higher-yielding currencies with low-yielders. However, residual Risk-Off caution (${riskOffPct}%) persists whenever inflation remains sticky, fiscal deficits push long-end yields higher, or geopolitical risks threaten energy prices — which is why safe-havens USD and CHF still retain selective demand on pullbacks.
            </p>
          </div>
        </div>
      `;
    }

    function renderTradeView() {
      const pairs = STANDARD_G8_PAIRS.map(([b, q]) => {
        const bp = getProfile(b);
        const qp = getProfile(q);
        const diff = bp.score - qp.score;
        const isBuy = diff >= 0;
        const gate = evaluateInstitutionalGatekeeper(b, q);
        const fxInfo = state.liveData?.fxRates?.[`${b}/${q}`];
        const sortKey = isBuy ? gate.convictionPct : -gate.convictionPct;
        return { base: b, quote: q, diff, absDiff: Math.abs(diff), isBuy, gate, fxInfo, bp, qp, sortKey };
      }).sort((a, z) => z.sortKey - a.sortKey);

      document.getElementById('view-trade').innerHTML = `
        <div class="bg-[#0e1420] border border-slate-800/90 rounded-lg p-4 space-y-3.5">
          <div class="border-b border-slate-800 pb-3">
            <div class="text-[11px] font-bold text-blue-400 mono">ALL 28 G8 CURRENCY PAIRS — TOP BUYS FIRST, STRONGEST SELLS AT BOTTOM</div>
            <h2 class="text-base sm:text-lg font-bold text-white mono">WHAT WE TRADE (CLICK ANY PAIR FOR COMPLETE ANALYSIS &amp; 24-POINT CHECKLIST)</h2>
            <p class="text-xs text-slate-300 mt-1 leading-relaxed">Every pair below is dynamically scored from <strong>feed.json</strong> using Central Bank policy divergence, 10Y nominal &amp; real sovereign yields, labor tightness, BIS REER valuation, CFTC COT positioning, and the live VIX risk regime.</p>
          </div>
          <div class="bg-[#0a0f19] border border-slate-800 rounded-xl overflow-x-auto">
            <table class="w-full text-left text-xs mono">
              <thead class="text-slate-400 border-b border-slate-800 bg-[#0c121e]">
                <tr>
                  <th class="py-2.5 px-3">PAIR</th>
                  <th class="py-2.5 px-2">DIRECTION</th>
                  <th class="py-2.5 px-2">SPOT</th>
                  <th class="py-2.5 px-2">SCORE SPREAD</th>
                  <th class="py-2.5 px-2">10Y SPREAD</th>
                  <th class="py-2.5 px-2">CONVICTION (%)</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-800/70">
                ${pairs.map(p => `
                  <tr data-tb="${p.base}" data-tq="${p.quote}" class="trade-pair-row cursor-pointer hover:bg-slate-800/60 transition">
                    <td class="py-2.5 px-3 font-bold text-white">${p.base}/${p.quote}</td>
                    <td class="py-2.5 px-2"><span class="px-2 py-0.5 rounded border text-[10px] font-bold ${p.isBuy ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40' : 'bg-rose-500/15 text-rose-400 border-rose-500/40'}">${p.isBuy ? 'BUY' : 'SELL'}</span></td>
                    <td class="py-2.5 px-2 text-slate-200">${p.fxInfo ? p.fxInfo.spot : 'Live ECB'}</td>
                    <td class="py-2.5 px-2 font-bold text-emerald-400">+${p.absDiff} pts (${p.bp.score} vs ${p.qp.score})</td>
                    <td class="py-2.5 px-2 text-slate-200">${p.gate.nomSpreadBps >= 0 ? '+' : ''}${p.gate.nomSpreadBps} bps</td>
                    <td class="py-2.5 px-2"><span class="px-2 py-0.5 rounded border text-[10px] font-bold ${p.isBuy ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40' : 'bg-rose-500/15 text-rose-400 border-rose-500/40'}">${p.gate.convictionPct}% ${p.isBuy ? 'BUY' : 'SELL'}</span></td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>
      `;

      document.querySelectorAll('.trade-pair-row').forEach(row => {
        row.addEventListener('click', () => openPairCaseModal(row.dataset.tb, row.dataset.tq));
      });
    }

    function renderBottomAnalysisAndWire() {
      const el = document.getElementById('bottom-analysis-wire');
      if (!el) return;
      if (state.activeTab !== 'desk' || state.selected.length !== 1) {
        el.innerHTML = '';
        return;
      }
      const code = state.selected[0] || 'USD';
      const p = getProfile(code);
      el.innerHTML = `
        <div class="lg:col-span-12 bg-[#0e1420] border border-slate-800/90 rounded-lg p-5 space-y-3">
          <h3 class="text-base sm:text-lg font-bold text-white">${p.thesisHeadline || `${code} Macro Thesis`}</h3>
          <p class="text-xs sm:text-sm text-slate-200 leading-relaxed whitespace-pre-line">${p.thesisSummary || ''}</p>
        </div>
      `;
    }

    function render() {
      renderHeaderAndLadder();

      const viewIds = ['desk', 'pair', 'statement', 'calendar', 'allg8', 'risk', 'trade'];
      viewIds.forEach(id => {
        const el = document.getElementById(`view-${id}`);
        if (el) el.classList.add('hidden');
      });

      document.querySelectorAll('.tab-btn').forEach(btn => {
        if (btn.dataset.tab === state.activeTab) {
          btn.className = 'tab-btn px-3 py-1.5 rounded font-semibold bg-blue-600 text-white';
        } else {
          btn.className = 'tab-btn px-3 py-1.5 rounded font-semibold text-slate-400 hover:text-white hover:bg-slate-800/70';
        }
      });

      if (state.activeTab === 'desk') {
        if (state.selected.length === 2) {
          document.getElementById('view-pair').classList.remove('hidden');
          renderPairView();
        } else {
          document.getElementById('view-desk').classList.remove('hidden');
          renderDeskView();
        }
      } else if (state.activeTab === 'statement') {
        document.getElementById('view-statement').classList.remove('hidden');
        renderStatementView();
      } else if (state.activeTab === 'calendar') {
        document.getElementById('view-calendar').classList.remove('hidden');
        renderCalendarView();
      } else if (state.activeTab === 'allg8') {
        document.getElementById('view-allg8').classList.remove('hidden');
        renderAllG8View();
      } else if (state.activeTab === 'risk') {
        document.getElementById('view-risk').classList.remove('hidden');
        renderRiskView();
      } else if (state.activeTab === 'trade') {
        document.getElementById('view-trade').classList.remove('hidden');
        renderTradeView();
      }

      renderBottomAnalysisAndWire();
    }

    async function loadLiveFeed() {
      try {
        const res = await fetch(`./feed.json?t=${Date.now()}`);
        if (res.ok) {
          state.liveData = await res.json();
          const lbl = document.getElementById('last-updated-label');
          if (lbl && state.liveData.updatedAt) {
            lbl.textContent = `Synced: ${new Date(state.liveData.updatedAt).toLocaleString()}`;
          }
        }
      } catch (err) {
        console.warn('Live feed fetch warning:', err);
      }
      render();
    }

    // Light / Dark theme toggle with localStorage persistence
    function applyTheme(mode) {
      const html = document.documentElement;
      const btn = document.getElementById('btn-theme-toggle');
      const isLight = mode === 'light';
      html.classList.toggle('light', isLight);
      html.classList.toggle('dark', !isLight);
      if (btn) btn.textContent = isLight ? '🌙 Dark' : '☀️ Light';
      try { localStorage.setItem('aether-theme', mode); } catch (e) {}
    }

    document.getElementById('btn-theme-toggle')?.addEventListener('click', () => {
      const isLight = document.documentElement.classList.contains('light');
      applyTheme(isLight ? 'dark' : 'light');
    });

    window.onload = function () {
      let saved = 'dark';
      try { saved = localStorage.getItem('aether-theme') || 'dark'; } catch (e) {}
      applyTheme(saved);
      loadLiveFeed();
    };
  </script>
</body>
</html>
