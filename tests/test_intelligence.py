import unittest
import intelligence


class TestIntelligence(unittest.TestCase):
    def setUp(self):
        self.config = {
            "user_profile": {
                "total_experience_years": 2,
                "notice_period_days": 30,
                "current_ctc_lpa": "6",
                "expected_ctc_lpa": "12",
                "current_location": "Bengaluru",
                "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "DevOps", "Linux"],
            },
            "negative_keywords": ["Java", "Spring", "C++", ".NET", "C#", "PHP", "Angular"],
            "min_match_score": 45,
        }

    def test_title_filters_junk_and_parens_java(self):
        ok, reason, _ = intelligence.evaluate_title(
            "AI Native Backend Engineer (Core Java) | 3 Months Contract",
            self.config["negative_keywords"],
        )
        self.assertFalse(ok)
        self.assertIn("Java", reason)

        ok_hr, _, _ = intelligence.evaluate_title("Human Resource Recruiter")
        self.assertFalse(ok_hr)

        ok_fe, _, _ = intelligence.evaluate_title("Front End Developer")
        self.assertFalse(ok_fe)

        ok_py, _, bonus = intelligence.evaluate_title(
            "Backend Developer - Python / FastAPI",
            self.config["negative_keywords"],
        )
        self.assertTrue(ok_py)
        self.assertGreaterEqual(bonus, 12)

    def test_experience_mismatch_gate(self):
        meta = {
            "min_exp": 5,
            "max_exp": 9,
            "days_ago": 1,
            "applicants": 20,
            "jd_text": "Python FastAPI Docker AWS PostgreSQL",
        }
        res = intelligence.score_job("Backend Python Developer", meta, self.config, title_bonus=12)
        self.assertFalse(res["should_apply"])
        self.assertIn("Experience mismatch", res["reason"])

    def test_fresh_low_competition_scores_high(self):
        meta = {
            "min_exp": 2,
            "max_exp": 4,
            "days_ago": 1,
            "applicants": 35,
            "jd_text": "Looking for Python FastAPI PostgreSQL Docker CI/CD Linux engineer",
        }
        res = intelligence.score_job("Python Backend Developer", meta, self.config, title_bonus=12)
        self.assertTrue(res["should_apply"])
        self.assertGreaterEqual(res["score"], 85)

    def test_hidden_java_jd_rejected(self):
        meta = {
            "min_exp": 2,
            "max_exp": 4,
            "days_ago": 2,
            "applicants": 40,
            "jd_text": "Must know Java, Spring Boot, Hibernate, Angular and Oracle DB.",
        }
        res = intelligence.score_job("Software Engineer", meta, self.config, title_bonus=0)
        self.assertFalse(res["should_apply"])
        self.assertIn("JD stack mismatch", res["reason"])

    def test_chatbot_question_mapping(self):
        prof = self.config["user_profile"]
        self.assertEqual(intelligence.answer_for_question("What is your expected CTC in LPA?", "", prof), "12")
        self.assertEqual(intelligence.answer_for_question("Current CTC?", "", prof), "6")
        self.assertEqual(intelligence.answer_for_question("What is your notice period in days?", "", prof), "30")
        self.assertEqual(intelligence.answer_for_question("How many years of experience in Python?", "", prof), "2")
        self.assertEqual(intelligence.answer_for_question("Are you comfortable relocating to Bengaluru?", "", prof), "Yes")


if __name__ == "__main__":
    unittest.main()
