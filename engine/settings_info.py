"""Summary of active planning rules and configurable parameters."""


def settings_items(cfg: dict) -> list[dict]:
    bw, cap, qty = cfg["buying_window"], cfg["capacity"], cfg["quantities"]
    tie_break = (
        "Earliest RDD, then highest NSV, then order-backed"
        if cfg.get("priority", {}).get("tie_break", "rdd_then_revenue") == "rdd_then_revenue"
        else "Order-backed, then NSV, then RDD"
    )
    rows = [
        ("Buying schedule",
         "MID/EOM semi-monthly; latest PO weekday on/before the 15th and last PO weekday of the month",
         "Configurable"),
        ("Weeks between windows",
         "Read-only draft of the next window; no capacity reserved" if bw.get("weekly_drafts", True) else "Disabled",
         "Active"),
        ("Capacity source", "Rolling ledger built from committed assignments", "Active"),
        ("Capacity routing", f"Projected load including new lot; route to backup at {cap['backup_threshold_pct']}%", "Configurable"),
        ("Factory capacity ceiling", f"{cap['hard_limit_pct']}% hard limit (including manual approvals and last-chance)", "Active"),
        ("No certified factory has room", "Keep visible for planner review; no assumed overtime", "Active"),
        ("Last-chance priority", "Prioritized first, without waiving certification, confirmation, or the 100% ceiling", "Active"),
        ("Backup routing", "Factory chain with article certification checked at every step", "Active"),
        ("Lead time at alternate factory", "Arithmetic midpoint of factory range; supplied/estimated source recorded", "Active"),
        ("Capacity allocation over time", "Business-day-proportional weights in [start, completion); calendar-day duration", "Active"),
        ("Analysis period", "All 100 weekly MRP runs", "Active"),
        ("Customer accounts", "Separate named customer accounts (wholesale and DTC)", "Active"),
        ("RDD grouping", f"Earliest-to-latest original RDD within {cfg['grouping']['window_days']} days (no chaining)", "Configurable"),
        ("MOQ / MPQ thresholds",
         f"MOQ {qty['moq_per_market']:,} per market; MPQ {qty['mpq']['apparel']:,} apparel / {qty['mpq']['footwear']:,} footwear per article, factory, window, and 15-day RDD span",
         "Configurable"),
        ("Lot below MOQ/MPQ", "Waits for the next window if it can still start on time, otherwise flagged for review", "Active"),
        ("MOQ recovery after a hold", "Same article, market, and 15-day RDD span; never draws from the held customer", "Active"),
        ("Priority tie-break", tie_break, "Configurable"),
        ("Suggested RDD", "PO execution date + manufacturing + transit lead times", "Active"),
        ("Hold / Delay / No-Go", "Hold and Delay apply to one window; No-Go cancels until reverted", "Active"),
        ("Pull-forward window limit", f"Known demand only, up to {bw.get('max_pull_forward_windows', 4)} buying windows ahead", "Configurable"),
        ("Demand and load forecast",
         f"{cfg.get('forecast', {}).get('model', 'stage_seasonal')}; {cfg.get('forecast', {}).get('horizon_weeks', 17)}-week intake horizon and four-window load view (advisory only)",
         "Configurable"),
        ("Optimizer and benchmark",
         "Read-only chronological replay; priority fixed before cost vs. planned service trade-off",
         "Active"),
        ("Delay simulation and closure drill",
         "Interactive lead-time variation simulation and historical factory-closure replay",
         "Active"),
    ]
    return [{"topic": t, "setting": s, "status": st} for t, s, st in rows]


def thresholds(cfg: dict) -> dict:
    return {
        "moq_per_market": cfg["quantities"]["moq_per_market"],
        "mpq_apparel": cfg["quantities"]["mpq"]["apparel"],
        "mpq_footwear": cfg["quantities"]["mpq"]["footwear"],
        "backup_threshold_pct": cfg["capacity"]["backup_threshold_pct"],
        "hard_limit_pct": cfg["capacity"]["hard_limit_pct"],
        "piggyback_tolerance_pct": cfg["piggyback"]["tolerance_pct"],
        "grouping_window_days": cfg["grouping"]["window_days"],
    }
