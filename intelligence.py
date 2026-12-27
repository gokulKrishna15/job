import re





DEFAULT_TARGET_KEYWORDS = [

    "python", "backend", "back end", "devops", "sre", "site reliability",

    "fastapi", "django", "flask", "cloud", "platform", "mlops",

    "infrastructure", "software engineer", "software developer",

    "full stack", "fullstack", "api", "automation", "systems engineer", "sde", "genai", "ai engineer"

]



EXCLUDED_ROLE_PHRASES = [

    "human resource", "hr ", " hr", "recruiter", "talent acquisition",

    "business development", "sales executive", "inside sales", "telecaller",

    "bpo", "customer support", "technical support", "voice process",

    "content writer", "digital marketing", "seo ", "data entry",

    "manual testing", "qa engineer", "quality analyst", "scrum master",

    "project manager", "product manager", "front end", "frontend",

    "ui/ux", "ui ux", "graphic designer", "intern", "internship", "trainee", "fresher", "apprentice", "walk-in", "walkin", "helpdesk", "desktop support", "l1 support"

]



EXCLUDED_SENIORITY = [

    "principal", "staff", "director", "vice president", "vp ",

    "head of", "architect", "engineering manager"

]



EXTRA_EXCLUDED_STACKS = [

    "spring boot", "laravel", "ruby on rails", "swift", "kotlin",

    "sap", "abap", "mainframe", "cobol", "sharepoint", "wordpress",

    "drupal", "magento", "flutter", "react native", "salesforce", "pega",

    "embedded", "avionics", "do178", "rf ", "verilog", "vhdl",

    "matlab", "firmware", "mern", "mean stack", "node.js", "nodejs", "shopify"

]



CORE_SKILLS = [

    "python", "fastapi", "postgresql", "postgres", "docker", "kubernetes",

    "k8s", "ci/cd", "cicd", "linux", "devops", "mlops", "rest api",

    "nginx", "redis", "rabbitmq", "aws", "gcp", "azure", "terraform",

    "ansible", "git", "microservices", "django", "flask", "sqlalchemy",

    "jenkins", "github actions", "prometheus", "grafana", "bash", "shell"

]





def is_excluded_company(company, excluded_companies=None, job_url="", header_text=""):

    """

    Return (True, matched_name) if the job belongs to an excluded company

    (e.g. the user's current employer), checking card company name, URL, and job header.

    """

    blocked = [c.strip().lower() for c in (excluded_companies or []) if c and c.strip()]

    if not blocked:

        return False, ""



    haystacks = [

        (company or "").lower(),

        (job_url or "").lower(),

        (header_text or "").lower(),

    ]

    for b in blocked:

        if any(b in h for h in haystacks):

            return True, b

    return False, ""





def normalize_title(title):

    """Normalize job title into space-separated tokens while preserving .net, c++, c#."""

    s = (title or "").lower()

    s = s.replace(".net", " dotnet ").replace("c++", " cpp ").replace("c#", " csharp ")

    s = re.sub(r"[\(\)\[\]\{\}/\\\-–—,|:\.\+]+", " ", s)

    s = re.sub(r"\s+", " ", s).strip()

    return s





def evaluate_title(title, negative_keywords=None):

    """

    Fast pre-filter before opening a job tab.

    Returns (is_valid: bool, reason: str, title_bonus: int).

    """

    if not title:

        return False, "Empty title", 0



    norm = normalize_title(title)

    padded = f" {norm} "

    words = set(norm.split())



    # 1. Check excluded tech stacks (from config + built-in list)

    neg_list = list(negative_keywords or []) + EXTRA_EXCLUDED_STACKS

    for nk in neg_list:

        nk_norm = normalize_title(nk)

        if not nk_norm:

            continue

        if " " in nk_norm:

            if f" {nk_norm} " in padded:

                return False, f"Excluded stack in title: {nk}", 0

        else:

            if nk_norm in words:

                return False, f"Excluded stack in title: {nk}", 0



    # 2. Check excluded non-target job functions

    for phrase in EXCLUDED_ROLE_PHRASES:

        p_norm = normalize_title(phrase)

        if f" {p_norm} " in padded:

            # Allow frontend only if explicitly Full Stack + Python

            if p_norm in ("front end", "frontend") and "python" in words:

                continue

            return False, f"Non-target role: {phrase.strip()}", 0



    # 3. Check extreme seniority mismatch

    for sen in EXCLUDED_SENIORITY:

        s_norm = normalize_title(sen)

        if f" {s_norm} " in padded:

            return False, f"Seniority mismatch in title: {sen.strip()}", 0



    # 4. Require at least one target role/tech keyword

    has_target = any(f" {normalize_title(tk)} " in padded for tk in DEFAULT_TARGET_KEYWORDS)

    if not has_target:

        return False, "No target role/tech keyword in title", 0



    # 5. Compute title relevance bonus (0-20)

    bonus = 0

    high_value = ["python", "fastapi", "devops", "backend", "sre", "mlops", "cloud", "platform"]

    for hv in high_value:

        if hv in norm:

            bonus += 6

    bonus = min(bonus, 20)



    return True, "Title matched", bonus





def parse_experience_range(text):

    """Extract (min_exp, max_exp) in years from strings like '2 - 5 years' or '0-3 Yrs'."""

    if not text:

        return None, None

    m = re.search(r"(\d+)\s*(?:-|to|–)\s*(\d+)\s*(?:yrs?|years?)", text, re.IGNORECASE)

    if m:

        return int(m.group(1)), int(m.group(2))

    m_single = re.search(r"(\d+)\s*\+?\s*(?:yrs?|years?)", text, re.IGNORECASE)

    if m_single:

        val = int(m_single.group(1))

        return val, val + 2

    return None, None





def parse_days_ago(text):

    """Extract job posting age in days from Naukri header text."""

    if not text:

        return None

    low = text.lower()

    if any(k in low for k in ["just now", "few hours", "today", "hour ago", "hours ago", "min ago", "mins ago"]):

        return 0

    if "30+" in low:

        return 35

    m = re.search(r"(\d+)\s*\+?\s*days?\s*ago", low)

    if m:

        return int(m.group(1))

    m_w = re.search(r"(\d+)\s*weeks?\s*ago", low)

    if m_w:

        return int(m_w.group(1)) * 7

    return None





def parse_applicants(text):

    """Extract applicant count from Naukri header text like '48 Applicants'."""

    if not text:

        return None

    m = re.search(r"(\d+)\s*\+?\s*applicants?", text, re.IGNORECASE)

    if m:

        return int(m.group(1))

    return None





STAFFING_AGENCY_PATTERNS = [
    "hr solution", "hr services", "placement", "manpower", "staffing",
    "consultancy", "consulting solutions", "naukri e-hire", "e-hire",
    "spectraforce", "recruitment", "hiring for", "job portal"
]


def is_staffing_or_low_tier(company):
    """Detect third-party staffing/HR/placement agencies that rarely yield 12+ LPA direct product interviews."""
    low = (company or "").strip().lower()
    if not low:
        return False
    return any(pat in low for pat in STAFFING_AGENCY_PATTERNS)


def parse_salary_lpa(text):
    """
    Extract (min_lpa, max_lpa) from Naukri salary text.
    Handles '10-18 Lacs P.A.', '3.5 - 6 LPA', 'Up to 8 Lacs', '25,000 - 40,000/month'.
    Returns (None, None) if undisclosed.
    """
    if not text or "not disclosed" in text.lower():
        return None, None

    m_range = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(\d+(?:\.\d+)?)\s*(?:lacs?|lakhs?|lpa)\b",
        text,
        re.IGNORECASE,
    )
    if m_range:
        return float(m_range.group(1)), float(m_range.group(2))

    m_upto = re.search(
        r"(?:up\s*to|upto|max)\s*(\d+(?:\.\d+)?)\s*(?:lacs?|lakhs?|lpa)\b",
        text,
        re.IGNORECASE,
    )
    if m_upto:
        return 0.0, float(m_upto.group(1))

    m_single = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:lacs?|lakhs?|lpa)\b", text, re.IGNORECASE)
    if m_single:
        val = float(m_single.group(1))
        return val, val

    m_monthly = re.search(
        r"(?:₹|rs\.?|inr)?\s*([\d,]+)\s*(?:-|to|–)\s*([\d,]+)\s*(?:/|\s*per\s*)?(?:month|pm|p\.m\.)",
        text,
        re.IGNORECASE,
    )
    if m_monthly:
        lo = float(m_monthly.group(1).replace(",", "")) * 12 / 100000.0
        hi = float(m_monthly.group(2).replace(",", "")) * 12 / 100000.0
        return round(lo, 1), round(hi, 1)

    return None, None


def extract_job_metadata(job_page):

    """

    Single fast DOM evaluation to extract JD text, experience range,

    posting age, applicant count, and salary info from an open Naukri job page.

    """

    try:

        data = job_page.evaluate("""() => {
            const body = document.body ? document.body.innerText : '';
            const headerEl = document.querySelector("div[class*='jd-header'], section[class*='job-header'], div[class*='jhc__']");
            const headerText = headerEl ? headerEl.innerText : body.slice(0, 1500);
            const jdEl = document.querySelector("section[class*='job-desc'], div[class*='dang-inner-html'], div[class*='job-desc']");
            const jdText = jdEl ? jdEl.innerText : body.slice(0, 6000);

            const greenChecks = [];
            const redChecks = [];
            const criteriaNames = ['Early Applicant', 'Keyskills', 'Location', 'Work Experience', 'Industry', 'Department'];
            const headings = Array.from(document.querySelectorAll('*')).filter(
                el => el.innerText && el.innerText.includes('What may work for you')
            );
            if (headings.length) {
                let box = headings[headings.length - 1];
                for (let i = 0; i < 4 && box.parentElement; i++) {
                    box = box.parentElement;
                    if (box.innerText.includes('Keyskills') || box.innerText.includes('Work Experience')) break;
                }
                const rows = Array.from(box.querySelectorAll('li, div, p, span'));
                const seen = new Set();
                for (const row of rows) {
                    const txt = (row.innerText || '').trim();
                    const matchedCrit = criteriaNames.find(c => txt === c || (txt.startsWith(c) && txt.length < 35));
                    if (!matchedCrit || seen.has(matchedCrit)) continue;
                    seen.add(matchedCrit);
                    const icon = row.querySelector('i, svg, span[class*="icon"], span') || row.previousElementSibling;
                    let isGreen = null;
                    if (icon) {
                        const cls = (icon.getAttribute('class') || '').toLowerCase();
                        if (cls.includes('check') || cls.includes('tick') || cls.includes('green') || cls.includes('success')) {
                            isGreen = true;
                        } else if (cls.includes('cross') || cls.includes('close') || cls.includes('cancel') || cls.includes('red')) {
                            isGreen = false;
                        } else {
                            const rgb = window.getComputedStyle(icon).color || '';
                            const m = rgb.match(/rgb\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
                            if (m) {
                                const r = parseInt(m[1], 10), g = parseInt(m[2], 10), b = parseInt(m[3], 10);
                                if (g > r + 25 && g > b + 15) isGreen = true;
                                else isGreen = false;
                            }
                        }
                    }
                    if (isGreen === true) greenChecks.push(matchedCrit);
                    else if (isGreen === false) redChecks.push(matchedCrit);
                }
            }
            return { headerText, jdText, greenChecks, redChecks };
        }""")

    except Exception:

        return {"header_text": "", "jd_text": "", "min_exp": None, "max_exp": None, "days_ago": None, "applicants": None}



    header_text = data.get("headerText", "") or ""

    jd_text = data.get("jdText", "") or ""

    min_exp, max_exp = parse_experience_range(header_text)

    if min_exp is None:

        min_exp, max_exp = parse_experience_range(jd_text[:600])



    days_ago = parse_days_ago(header_text)

    applicants = parse_applicants(header_text)
    min_sal, max_sal = parse_salary_lpa(header_text)
    if max_sal is None:
        min_sal, max_sal = parse_salary_lpa(jd_text[:800])



    return {

        "header_text": header_text,

        "jd_text": jd_text,

        "min_exp": min_exp,

        "max_exp": max_exp,

        "days_ago": days_ago,

        "applicants": applicants,
        "min_salary_lpa": min_sal,
        "max_salary_lpa": max_sal,
        "green_checks": data.get("greenChecks", []),
        "red_checks": data.get("redChecks", []),

    }





def score_job(title, metadata, config, title_bonus=0, company=""):
    """
    Score a job (0-100) for recruiter call probability and 12+ LPA reliability.
    Returns dict: {should_apply, score, reason, matched_skills}.
    """
    profile = config.get("user_profile", {})
    user_exp = int(profile.get("total_experience_years", 2))
    min_match_score = int(config.get("min_match_score", 55))
    target_min_lpa = float(config.get("target_min_lpa", 10.0))

    min_exp = metadata.get("min_exp")
    max_exp = metadata.get("max_exp")
    days_ago = metadata.get("days_ago")
    applicants = metadata.get("applicants")
    max_salary_lpa = metadata.get("max_salary_lpa")
    jd_lower = (metadata.get("jd_text") or "").lower()

    # 1. Hard Experience Gate: skip senior 4+ yr roles AND skip 0-1 yr fresher roles
    if min_exp is not None and min_exp > user_exp + 1:
        return {
            "should_apply": False,
            "score": 0,
            "reason": f"Experience mismatch: requires {min_exp}+ yrs (profile: {user_exp} yrs)",
            "matched_skills": [],
        }
    if max_exp is not None and max_exp <= 1:
        return {
            "should_apply": False,
            "score": 0,
            "reason": f"Fresher/entry role (0-{max_exp} yrs) below 12 LPA target",
            "matched_skills": [],
        }

    # 2. Hard Salary Gate: reject jobs explicitly capped below 10 LPA
    if max_salary_lpa is not None and max_salary_lpa < target_min_lpa:
        return {
            "should_apply": False,
            "score": 0,
            "reason": f"Salary too low: max {max_salary_lpa} LPA < {target_min_lpa} LPA target",
            "matched_skills": [],
        }

    # 3. Staffing/HR consultancy gate: skip unless >= 10 LPA is explicitly disclosed
    if is_staffing_or_low_tier(company) and (max_salary_lpa is None or max_salary_lpa < target_min_lpa):
        return {
            "should_apply": False,
            "score": 10,
            "reason": f"Third-party staffing/HR agency without disclosed {target_min_lpa}+ LPA",
            "matched_skills": [],
        }

    # 3b. Naukri "What may work for you?" All-Green Gate
    green_checks = metadata.get("green_checks") or []
    red_checks = metadata.get("red_checks") or []
    ignore_criteria = {c.strip().lower() for c in config.get("ignore_green_criteria", []) if c}
    filtered_red = [c for c in red_checks if c.lower() not in ignore_criteria]
    if config.get("require_all_green", False) and (green_checks or red_checks):
        if filtered_red:
            return {
                "should_apply": False,
                "score": 30,
                "reason": f"Not all green in Naukri match ({len(green_checks)}/{len(green_checks)+len(red_checks)} green; X: {', '.join(filtered_red)})",
                "matched_skills": [],
            }

    # 2. Skill overlap in JD

    user_skills = [s.lower() for s in profile.get("skills", [])]

    skill_pool = list(dict.fromkeys(user_skills + CORE_SKILLS))

    matched_skills = []

    for sk in skill_pool:

        if re.search(rf"(?<![a-z0-9]){re.escape(sk)}(?![a-z0-9])", jd_lower):

            matched_skills.append(sk)



    # 3. Hidden JD stack mismatch gate (e.g., title says 'Software Engineer' but JD is Java/SAP/.NET)

    hidden_neg = ["java", "spring boot", ".net", "c#", "php", "sap ", "abap", "angular"]

    neg_hits = [

        h for h in hidden_neg

        if re.search(rf"(?<![a-z0-9]){re.escape(h.strip())}(?![a-z0-9])", jd_lower)

    ]

    if neg_hits and len(matched_skills) < 2:

        return {

            "should_apply": False,

            "score": 15,

            "reason": f"JD stack mismatch ({', '.join(neg_hits[:3])}) with low Python/DevOps match",

            "matched_skills": matched_skills,

        }



    # 4. Require genuine core skill overlap in JD (prevents generic titles with 0 Python/DevOps skills from passing on freshness alone)

    min_required_skills = 1 if title_bonus > 0 else 2

    if len(matched_skills) < min_required_skills:

        return {

            "should_apply": False,

            "score": 20,

            "reason": f"Insufficient Python/DevOps skill match in JD ({len(matched_skills)}/{min_required_skills} required)",

            "matched_skills": matched_skills,

        }



    # 4. Compute Call-Probability Score (0-100)

    score = 35 + title_bonus

    score += min(len(matched_skills) * 4, 25)



    # Freshness weighting

    if days_ago is not None:

        if days_ago <= 1:

            score += 20

        elif days_ago <= 3:

            score += 15

        elif days_ago <= 7:

            score += 10

        elif days_ago <= 14:

            score += 3

        elif days_ago > 21:

            score -= 15



    # Competition weighting

    if applicants is not None:

        if applicants < 50:

            score += 15

        elif applicants < 150:

            score += 8

        elif applicants < 400:

            score += 2

        elif applicants >= 1000:

            score -= 12



    if green_checks and not filtered_red:
        score += 20

    if max_salary_lpa is not None:
        if max_salary_lpa >= 12.0:
            score += 15
        elif max_salary_lpa >= target_min_lpa:
            score += 10

    score = max(0, min(score, 100))



    if score < min_match_score:

        return {

            "should_apply": False,

            "score": score,

            "reason": f"Low call-probability score ({score}/{min_match_score} min)",

            "matched_skills": matched_skills,

        }



    return {

        "should_apply": True,

        "score": score,

        "reason": "High-fit target",

        "matched_skills": matched_skills,

    }





def extract_latest_question(job_page):

    """Read the most recent bot question text inside Naukri's apply chatbot drawer."""

    try:

        q = job_page.evaluate("""() => {

            const selectors = [

                "div[class*='botMsg']",

                "li[class*='bot']",

                "div[class*='chatbot'] div[class*='msg']",

                "div[class*='chatBotContainer'] p",

                "div[class*='questionnaire'] label"

            ];

            let texts = [];

            for (const sel of selectors) {

                document.querySelectorAll(sel).forEach(el => {

                    const t = (el.innerText || '').trim();

                    if (t && t.length > 3) texts.push(t);

                });

            }

            return texts.length ? texts[texts.length - 1] : '';

        }""")

        return (q or "").lower()

    except Exception:

        return ""





def answer_for_question(question_text, combined_attr, profile):

    """Choose the best answer string based on actual chatbot question text and input attributes."""

    q = f"{question_text or ''} {combined_attr or ''}".lower()

    exp = str(profile.get("total_experience_years", 2))

    notice = str(profile.get("notice_period_days", 30))

    current_ctc = str(profile.get("current_ctc_lpa", "6"))

    expected_ctc = str(profile.get("expected_ctc_lpa", "12"))

    loc = profile.get("current_location", "Bengaluru")



    if any(k in q for k in ["expected", "exp ctc", "ectc", "salary expectation"]):

        return expected_ctc

    if any(k in q for k in ["current ctc", "cctc", "current salary", "present salary", "ctc", "salary", "lpa"]):

        return current_ctc

    if any(k in q for k in ["notice", "serving", "join", "lwd", "days"]):

        return notice

    if any(k in q for k in ["location", "city", "relocate", "preferred", "based"]):

        if any(k in q for k in ["comfortable", "willing", "relocate", "open to", "ok with"]):

            return "Yes"

        return loc

    if any(k in q for k in ["experience", "exp", "years", "how many year"]):

        return exp

    if any(k in q for k in ["comfortable", "willing", "agree", "confirm", "ready"]):

        return "Yes"

    return exp

