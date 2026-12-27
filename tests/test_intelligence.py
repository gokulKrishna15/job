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


    def test_excluded_company_guard(self):
        self.assertTrue(intelligence.is_excluded_company("Lumbelite", ["Lumbelite"])[0])
        self.assertTrue(intelligence.is_excluded_company("Lumbelite Technologies Pvt Ltd", ["Lumbelite"])[0])
        self.assertTrue(intelligence.is_excluded_company("Unknown", ["Lumbelite"], job_url="https://www.naukri.com/job-listings-devops-lumbelite-123")[0])
        self.assertTrue(intelligence.is_excluded_company("Unknown", ["Lumbelite"], header_text="DevOps Engineer\nLumbelite\n2-4 Yrs")[0])
        self.assertFalse(intelligence.is_excluded_company("Blackbuck", ["Lumbelite"])[0])

    def test_irrelevant_domains_and_zero_skill_jd_rejected(self):
        self.assertFalse(intelligence.evaluate_title("Urgent Hiring For Avionics Software Developer (DO178)")[0])
        self.assertFalse(intelligence.evaluate_title("Software Engineer RF Algorithms")[0])
        self.assertFalse(intelligence.evaluate_title("IQVIA- Fullstack (Mern Developer)")[0])
        self.assertFalse(intelligence.evaluate_title("Product Design & Embedded Systems Engineer")[0])

        meta = {
            "min_exp": 2,
            "max_exp": 4,
            "days_ago": 0,
            "applicants": 5,
            "jd_text": "Looking for C++ DO178 aerospace testing engineer.",
        }
        res = intelligence.score_job("Software Engineer", meta, self.config, title_bonus=0)
        self.assertFalse(res["should_apply"])
        self.assertIn("Insufficient Python/DevOps skill match", res["reason"])

    def test_12_lpa_salary_fresher_and_staffing_gates(self):
        # 1. Low salary rejected
        self.assertEqual(intelligence.parse_salary_lpa("3.5 - 6 Lacs P.A."), (3.5, 6.0))
        self.assertEqual(intelligence.parse_salary_lpa("25,000 - 40,000/month"), (3.0, 4.8))
        low_sal_meta = {
            "min_exp": 2, "max_exp": 4, "days_ago": 1, "applicants": 10,
            "max_salary_lpa": 6.0, "jd_text": "Python FastAPI Docker PostgreSQL",
        }
        res_low = intelligence.score_job("Python Backend Developer", low_sal_meta, self.config, title_bonus=12, company="Acme Tech")
        self.assertFalse(res_low["should_apply"])
        self.assertIn("Salary too low", res_low["reason"])

        # 2. Fresher 0-1 yr rejected
        fresher_meta = {
            "min_exp": 0, "max_exp": 1, "days_ago": 1, "applicants": 10,
            "max_salary_lpa": None, "jd_text": "Python FastAPI Docker PostgreSQL",
        }
        res_fresh = intelligence.score_job("Python Developer", fresher_meta, self.config, title_bonus=12, company="Acme Tech")
        self.assertFalse(res_fresh["should_apply"])
        self.assertIn("Fresher/entry role", res_fresh["reason"])

        # 3. Staffing agency without disclosed >=10 LPA rejected
        agency_meta = {
            "min_exp": 2, "max_exp": 4, "days_ago": 1, "applicants": 10,
            "max_salary_lpa": None, "jd_text": "Python FastAPI Docker PostgreSQL",
        }
        res_agency = intelligence.score_job("Python Developer", agency_meta, self.config, title_bonus=12, company="Tenacious Hr Solution")
        self.assertFalse(res_agency["should_apply"])
        self.assertIn("staffing/HR agency", res_agency["reason"])

        # 4. Reliable company with 12-18 LPA passes with high score
        good_meta = {
            "min_exp": 2, "max_exp": 4, "days_ago": 1, "applicants": 25,
            "max_salary_lpa": 18.0, "jd_text": "Python FastAPI Docker Kubernetes AWS PostgreSQL",
        }
        res_good = intelligence.score_job("Backend Engineer Python", good_meta, self.config, title_bonus=12, company="Razorpay")
        self.assertTrue(res_good["should_apply"])
        self.assertGreaterEqual(res_good["score"], 90)


    def test_require_all_green_widget_gate(self):
        cfg = dict(self.config, require_all_green=True, ignore_green_criteria=[])
        partial_meta = {
            "min_exp": 2, "max_exp": 4, "days_ago": 0, "applicants": 10,
            "jd_text": "Python FastAPI Docker AWS PostgreSQL",
            "green_checks": ["Early Applicant", "Keyskills", "Location", "Work Experience", "Industry"],
            "red_checks": ["Department"],
        }
        res_partial = intelligence.score_job("Python Developer", partial_meta, cfg, title_bonus=12, company="Razorpay")
        self.assertFalse(res_partial["should_apply"])
        self.assertIn("Not all green", res_partial["reason"])

        all_green_meta = dict(partial_meta, green_checks=partial_meta["green_checks"] + ["Department"], red_checks=[])
        res_all = intelligence.score_job("Python Developer", all_green_meta, cfg, title_bonus=12, company="Razorpay")
        self.assertTrue(res_all["should_apply"])
        self.assertGreaterEqual(res_all["score"], 95)


if __name__ == "__main__":
    unittest.main()
