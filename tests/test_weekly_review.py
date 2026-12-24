import tempfile
import unittest
from pathlib import Path

import weekly_review


class TestWeeklyReview(unittest.TestCase):
    def test_append_and_generate_weekly_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            orig_log_dir = weekly_review.LOG_DIR
            orig_rep_dir = weekly_review.REPORT_DIR
            orig_diag = weekly_review.DIAGNOSTICS_FILE
            orig_rep = weekly_review.WEEKLY_REPORT_FILE
            try:
                weekly_review.LOG_DIR = tmp_path / "logs"
                weekly_review.REPORT_DIR = tmp_path / "reports"
                weekly_review.DIAGNOSTICS_FILE = weekly_review.LOG_DIR / "bot_diagnostics.jsonl"
                weekly_review.WEEKLY_REPORT_FILE = weekly_review.REPORT_DIR / "weekly_improvement_report.md"

                weekly_review.append_run_diagnostics({
                    "dry_run": False,
                    "duration_sec": 120.5,
                    "cards_evaluated": 40,
                    "applied_count": 12,
                    "avg_applied_score": 84.5,
                    "applied_companies": ["Razorpay", "Postman"],
                    "skip_reasons": {"Salary too low": 8, "External company site": 15},
                    "keyword_yield": {
                        "FastAPI Developer": {"evaluated": 20, "applied": 8},
                        "MLOps Engineer": {"evaluated": 12, "applied": 0},
                    },
                })

                report = weekly_review.generate_weekly_review(days=7)
                self.assertTrue(weekly_review.WEEKLY_REPORT_FILE.exists())
                self.assertIn("Total Live Applications:** 12", report)
                self.assertIn("Unique Companies Reached:** 2", report)
                self.assertIn("MLOps Engineer", report)
                self.assertIn("Zero-yield keywords", report)
            finally:
                weekly_review.LOG_DIR = orig_log_dir
                weekly_review.REPORT_DIR = orig_rep_dir
                weekly_review.DIAGNOSTICS_FILE = orig_diag
                weekly_review.WEEKLY_REPORT_FILE = orig_rep


if __name__ == "__main__":
    unittest.main()
