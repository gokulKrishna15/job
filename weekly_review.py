import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).parent
LOG_DIR = BASE_DIR / "logs"
REPORT_DIR = BASE_DIR / "reports"
DIAGNOSTICS_FILE = LOG_DIR / "bot_diagnostics.jsonl"
WEEKLY_REPORT_FILE = REPORT_DIR / "weekly_improvement_report.md"


def append_run_diagnostics(metrics):
    """Append one structured JSON-line telemetry record for self-improvement analysis."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "date": datetime.now().strftime("%Y-%m-%d"),
        **metrics,
    }
    with open(DIAGNOSTICS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_diagnostics(days=7):
    """Load diagnostics records from the last `days` days."""
    if not DIAGNOSTICS_FILE.exists():
        return []
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    records = []
    with open(DIAGNOSTICS_FILE, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if rec.get("date", "") >= cutoff:
                    records.append(rec)
            except json.JSONDecodeError:
                continue
    return records


def generate_weekly_review(days=7):
    """Analyze the last `days` of run telemetry and write reports/weekly_improvement_report.md."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    records = load_diagnostics(days=days)

    if not records:
        msg = "# Weekly Bot Self-Improvement Report\n\nNo diagnostic runs recorded yet.\n"
        WEEKLY_REPORT_FILE.write_text(msg, encoding="utf-8")
        return msg

    total_runs = len(records)
    live_runs = [r for r in records if not r.get("dry_run")]
    total_applied = sum(r.get("applied_count", 0) for r in live_runs)
    total_cards = sum(r.get("cards_evaluated", 0) for r in records)
    scores = [r["avg_applied_score"] for r in live_runs if r.get("avg_applied_score")]
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0

    skip_totals = Counter()
    kw_stats = defaultdict(lambda: {"evaluated": 0, "applied": 0})
    unique_companies = set()

    for r in records:
        for reason, cnt in (r.get("skip_reasons") or {}).items():
            skip_totals[reason] += cnt
        for kw, st in (r.get("keyword_yield") or {}).items():
            kw_stats[kw]["evaluated"] += st.get("evaluated", 0)
            kw_stats[kw]["applied"] += st.get("applied", 0)
        for comp in (r.get("applied_companies") or []):
            unique_companies.add(comp)

    recommendations = []
    if live_runs and (total_applied / max(len(live_runs), 1)) < 15:
        recommendations.append(
            "- **Low daily apply volume (<15/run):** Consider lowering `min_match_score` by 5 points or adding `Pune`/`Noida` to `locations`."
        )
    if skip_totals.get("External company site", 0) > total_applied:
        recommendations.append(
            "- **High external ATS skips:** Many top matches redirect to company career sites; review `reports/latest_report.html` daily to apply manually to the top 5."
        )
    zero_yield_kws = [kw for kw, st in kw_stats.items() if st["evaluated"] >= 10 and st["applied"] == 0]
    if zero_yield_kws:
        recommendations.append(
            f"- **Zero-yield keywords:** `{', '.join(zero_yield_kws)}` produced 0 applies — consider replacing them in `config.json`."
        )
    if not recommendations:
        recommendations.append("- **Pipeline healthy:** Keyword yield, match scores, and filtering are balanced.")

    lines = [
        f"# Weekly Bot Self-Improvement Report (Last {days} Days)",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## Summary",
        f"- **Total Runs:** {total_runs} ({len(live_runs)} live)",
        f"- **Total Live Applications:** {total_applied}",
        f"- **Unique Companies Reached:** {len(unique_companies)}",
        f"- **Total Job Cards Evaluated:** {total_cards}",
        f"- **Average Match Score (Applied):** {avg_score}/100",
        "",
        "## Top Skip Reasons",
    ]
    if skip_totals:
        for reason, cnt in skip_totals.most_common(12):
            lines.append(f"- `{reason}`: {cnt}")
    else:
        lines.append("- None recorded")

    lines.extend(["", "## Keyword Yield"])
    if kw_stats:
        for kw, st in sorted(kw_stats.items(), key=lambda x: x[1]["applied"], reverse=True):
            lines.append(f"- **{kw}**: {st['applied']} applied / {st['evaluated']} evaluated")
    else:
        lines.append("- None recorded")

    lines.extend(["", "## Actionable Recommendations", *recommendations, ""])
    report_text = "\n".join(lines)
    WEEKLY_REPORT_FILE.write_text(report_text, encoding="utf-8")
    return report_text


if __name__ == "__main__":
    print(generate_weekly_review(days=7))
