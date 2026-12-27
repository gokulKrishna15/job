import os

import sys

import json

import time

import random

import csv

import argparse

from datetime import datetime

from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

import intelligence
import weekly_review



# Force real-time log output for cloud runners

if hasattr(sys.stdout, "reconfigure"):

    try:

        sys.stdout.reconfigure(line_buffering=True)

    except Exception:

        pass



BASE_DIR = Path(__file__).parent

AUTH_FILE = BASE_DIR / "auth" / "storage_state.json"

CONFIG_FILE = BASE_DIR / "config.json"

LOG_DIR = BASE_DIR / "logs"

HISTORY_FILE = LOG_DIR / "application_history.csv"

SKIPPED_FILE = LOG_DIR / "skipped_jobs.csv"



def load_config():

    if not CONFIG_FILE.exists():

        raise FileNotFoundError(f"Configuration file missing: {CONFIG_FILE}")

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:

        return json.load(f)



def purge_previous_days_logs():

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    archive_dir = LOG_DIR / "archive"

    archive_dir.mkdir(parents=True, exist_ok=True)

    today_prefix = datetime.now().strftime("%Y-%m-%d")



    # Prune application_history.csv

    if HISTORY_FILE.exists():

        today_rows = []

        old_rows = []

        with open(HISTORY_FILE, "r", encoding="utf-8") as f:

            reader = csv.reader(f)

            header = next(reader, None)

            for row in reader:

                if row:

                    if row[0].startswith(today_prefix):

                        today_rows.append(row)

                    else:

                        old_rows.append(row)

        

        if old_rows:

            with open(archive_dir / "history_archive.csv", "a", newline="", encoding="utf-8") as f:

                writer = csv.writer(f)

                writer.writerows(old_rows)

                

            with open(HISTORY_FILE, "w", newline="", encoding="utf-8") as f:

                writer = csv.writer(f)

                writer.writerow(["Timestamp", "Job Title", "Company", "Location", "Job URL", "Status"])

                writer.writerows(today_rows)

            print(f"[DAILY CLEANUP] Archived {len(old_rows)} previous day records. Retained {len(today_rows)} entries for today.")



    # Prune skipped_jobs.csv

    if SKIPPED_FILE.exists():

        today_skips = []

        old_skips = []

        with open(SKIPPED_FILE, "r", encoding="utf-8") as f:

            reader = csv.reader(f)

            header = next(reader, None)

            for row in reader:

                if row:

                    if row[0].startswith(today_prefix):

                        today_skips.append(row)

                    else:

                        old_skips.append(row)

                        

        if old_skips:

            with open(archive_dir / "skipped_archive.csv", "a", newline="", encoding="utf-8") as f:

                writer = csv.writer(f)

                writer.writerows(old_skips)

                

            with open(SKIPPED_FILE, "w", newline="", encoding="utf-8") as f:

                writer = csv.writer(f)

                writer.writerow(["Timestamp", "Job Title", "Company", "Job URL", "Reason"])

                writer.writerows(today_skips)



def init_logs():

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    if not HISTORY_FILE.exists():

        with open(HISTORY_FILE, "w", newline="", encoding="utf-8") as f:

            writer = csv.writer(f)

            writer.writerow(["Timestamp", "Job Title", "Company", "Location", "Job URL", "Status"])

            

    if not SKIPPED_FILE.exists():

        with open(SKIPPED_FILE, "w", newline="", encoding="utf-8") as f:

            writer = csv.writer(f)

            writer.writerow(["Timestamp", "Job Title", "Company", "Job URL", "Reason"])



def log_application(title, company, location, url, status):

    init_logs()

    for attempt in range(4):

        try:

            with open(HISTORY_FILE, "a", newline="", encoding="utf-8") as f:

                writer = csv.writer(f)

                writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), title, company, location, url, status])

            break

        except Exception:

            time.sleep(0.5)



def log_skipped(title, company, url, reason):

    init_logs()

    for attempt in range(4):

        try:

            with open(SKIPPED_FILE, "a", newline="", encoding="utf-8") as f:

                writer = csv.writer(f)

                writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), title, company, url, reason])

            break

        except Exception:

            time.sleep(0.5)



def count_today_successful_applications():

    init_logs()

    count = 0

    today_prefix = datetime.now().strftime("%Y-%m-%d")

    if HISTORY_FILE.exists():

        with open(HISTORY_FILE, "r", encoding="utf-8") as f:

            reader = csv.reader(f)

            next(reader, None)  # skip header

            for row in reader:

                if row and len(row) >= 6 and row[0].startswith(today_prefix):

                    if row[5] in ["APPLIED", "APPLIED_WITH_QUESTIONNAIRE", "DRY_RUN_APPLIED"]:

                        count += 1

    return count



def load_applied_urls():

    init_logs()

    applied_urls = set()
    archive_history = LOG_DIR / "archive" / "history_archive.csv"
    for src_file in [HISTORY_FILE, archive_history]:
        if src_file.exists():
            with open(src_file, "r", encoding="utf-8", errors="replace") as f:
                reader = csv.reader(f)
                next(reader, None)  # skip header
                for row in reader:
                    if len(row) >= 5 and row[4].startswith("http"):
                        clean_u = row[4].split("?")[0]
                        applied_urls.add(clean_u)
                        applied_urls.add(row[4])
    return applied_urls
def load_today_company_counts():

    init_logs()

    counts = {}

    today_prefix = datetime.now().strftime("%Y-%m-%d")

    if HISTORY_FILE.exists():

        with open(HISTORY_FILE, "r", encoding="utf-8") as f:

            reader = csv.reader(f)

            next(reader, None)

            for row in reader:

                if row and len(row) >= 6 and row[0].startswith(today_prefix):

                    if row[5] in ["APPLIED", "APPLIED_WITH_QUESTIONNAIRE", "DRY_RUN_APPLIED"]:

                        comp = row[2].strip().lower()

                        counts[comp] = counts.get(comp, 0) + 1

    return counts





def boost_profile(page, config, dry_run=False):

    print("\n[PROFILE BOOST] Navigating to Naukri Profile...")

    target_headline = config.get("user_profile", {}).get(

        "headline", "DevOps Engineer & Backend Developer (Python / FastAPI / PostgreSQL)"

    )

    

    try:

        page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=25000)

        page.wait_for_timeout(3000)



        # Locate edit icon specifically by checking parent element text for 'Resume headline'

        edits = page.query_selector_all("span.edit, em.icon-edit, span.icon")

        headline_edit = None

        for ed in edits:

            try:

                parent_txt = ed.evaluate("e => e.parentElement ? e.parentElement.innerText : ''")

                if "Resume headline" in parent_txt:

                    headline_edit = ed

                    break

            except Exception:

                pass



        if not headline_edit:

            headline_edit = page.query_selector("div.resumeHeadline span.edit")



        if headline_edit:

            page.evaluate("e => e.click()", headline_edit)

            page.wait_for_timeout(2000)

            

            textarea = page.query_selector("textarea#resumeHeadlineTxt, textarea.resumeHeadline, textarea")

            if textarea:

                current_text = textarea.input_value().strip()

                

                if "Platform" in current_text or current_text != target_headline:

                    new_text = target_headline

                else:

                    if current_text.endswith("."):

                        new_text = current_text[:-1]

                    else:

                        new_text = current_text + "."



                if not dry_run:

                    textarea.fill(new_text)

                    page.wait_for_timeout(1000)

                    

                    save_btn = page.query_selector("div.profileEditDrawer button:has-text('Save'), button.btn-dark-ot:has-text('Save'), button:has-text('Save')")

                    if save_btn:

                        page.evaluate("e => e.click()", save_btn)

                        page.wait_for_timeout(3000)

                        print(f"[PROFILE BOOST SUCCESS!] Successfully updated profile headline to:\n '{new_text}'")

                    else:

                        print("[PROFILE BOOST] Could not locate save button for headline.")

                else:

                    print(f"[DRY-RUN] Would update headline from '{current_text}' to '{new_text}'")

            else:

                print("[PROFILE BOOST] Headline text area not found.")

        else:

            print("[PROFILE BOOST] Headline edit element not found on profile page.")

    except Exception as e:

        print(f"[PROFILE BOOST ERROR] Failed to boost profile: {e}")













def handle_questionnaire(job_page, config, dry_run=False):

    profile = config.get("user_profile", {})

    exp = str(profile.get("total_experience_years", 2))

    notice = str(profile.get("notice_period_days", 30))

    current_ctc = str(profile.get("current_ctc_lpa", "6"))

    expected_ctc = str(profile.get("expected_ctc_lpa", "10"))

    loc = profile.get("current_location", "Bengaluru")

    

    try:

        # Loop through up to 8 conversation rounds to answer sequential questions

        for round_num in range(8):

            job_page.wait_for_timeout(1200)



            # Check if chatbot already finished or show success

            body_txt = (job_page.inner_text("body") or "").lower()

            if any(k in body_txt for k in ["application sent", "applied successfully", "you have applied", "thank you for showing interest"]):

                return True



            action_taken = False



            # 1. Answer chip options / pills

            chips = job_page.query_selector_all("div.chipMsg, div[class*='chip'], span[class*='chip'], button[class*='chip'], li[class*='chip'], div[class*='bot-chip']")

            for chip in chips:

                try:

                    if chip.is_visible():

                        ctxt = (chip.inner_text() or "").strip()

                        if ctxt.lower() in [exp, notice, "yes", "2", "3", "30", "15", "immediate", loc.lower(), "10", "12", "any", "agree"]:

                            chip.evaluate("e => e.click()")

                            job_page.wait_for_timeout(600)

                            action_taken = True

                            break

                except Exception:

                    pass



            # 2. Answer radio buttons / checkboxes (e.g. Yes / Agree)

            radios = job_page.query_selector_all("label:has-text('Yes'), input[value='Yes'], button:has-text('Yes'), label:has-text('Agree')")

            for r in radios:

                try:

                    if r.is_visible():

                        r.evaluate("e => e.click()")

                        job_page.wait_for_timeout(400)

                        action_taken = True

                except Exception:

                    pass



            # 3. Fill text inputs / textareas

            inputs = job_page.query_selector_all("input[type='text'], input:not([type]), textarea, div[class*='chatbot'] input")

            for inp in inputs:

                try:

                    if inp.is_visible() and not inp.input_value():

                        placeholder = (inp.get_attribute("placeholder") or "").lower()

                        aria_label = (inp.get_attribute("aria-label") or "").lower()

                        combined = f"{placeholder} {aria_label}"

                        latest_q = intelligence.extract_latest_question(job_page)

                        answer = intelligence.answer_for_question(latest_q, combined, profile)

                        inp.fill(answer, timeout=1000)

                        

                        job_page.wait_for_timeout(300)

                        action_taken = True

                        

                        # Press Enter to send answer if in chat input

                        inp.press("Enter", timeout=1000)

                        job_page.wait_for_timeout(600)

                except Exception:

                    pass



            # 4. Click Next / Continue / Submit / Save button if visible

            btns = job_page.query_selector_all("button:has-text('Submit'), button:has-text('Save'), button:has-text('Next'), button:has-text('Continue'), button:has-text('Apply'), button.submit-btn, button[class*='send']")

            for b in btns:

                try:

                    if b.is_visible():

                        b.evaluate("e => e.click()")

                        job_page.wait_for_timeout(800)

                        action_taken = True

                        break

                except Exception:

                    pass



            if not action_taken:

                # If no interactive elements found in this pass, wait briefly before next check

                job_page.wait_for_timeout(1000)



        # Final wait for submission to register

        job_page.wait_for_timeout(2000)

        return True

            

    except Exception as e:

        print(f"[QUESTIONNAIRE LOG] Exception while answering questions: {e}")

        

    return True



def get_naukri_urls(kw, loc, exp, page_num, job_age=7):

    kw_slug = kw.lower().replace(" ", "-").replace("/", "-")

    loc_slug = loc.lower().replace(" ", "-")

    

    urls = []

    if page_num == 1:

        urls.append(f"https://www.naukri.com/{kw_slug}-jobs-in-{loc_slug}?experience={exp}&jobAge={job_age}&sort=f")

    else:

        urls.append(f"https://www.naukri.com/{kw_slug}-jobs-in-{loc_slug}-{page_num}?experience={exp}&jobAge={job_age}&sort=f")

        

    import urllib.parse

    urls.append(f"https://www.naukri.com/jobs-in-{loc_slug}?k={urllib.parse.quote(kw)}&experience={exp}&sort=f&pageNo={page_num}")

    return urls



def apply_to_jobs(page, config, dry_run=False, force_rerun=False):

    today_successful = count_today_successful_applications()

    min_completed_threshold = config.get("min_completed_target", 25)



    if today_successful >= min_completed_threshold and not force_rerun and not dry_run:

        print(f"\n==================================================")

        print(f" [DAILY SAFETY GUARD] Already applied to {today_successful} jobs today ({datetime.now().strftime('%Y-%m-%d')}).")

        print(f" Today's application run is already complete! Skipping job search to prevent extra runs.")

        print(f"==================================================")

        return



    applied_urls = load_applied_urls()

    company_apply_counts = load_today_company_counts()



    daily_limit = config.get("daily_apply_limit", 100)

    max_per_company = config.get("max_per_company_per_day", 2)

    job_age = config.get("job_age_days", 7)

    keywords = config.get("keywords", ["Backend Developer", "DevOps Engineer", "FastAPI Developer", "Python Developer", "MLOps Engineer"])

    negative_keywords = config.get("negative_keywords", ["Java", "Spring", "C++", ".NET", "ASP.NET", "C#", "PHP", "Angular", "Ruby", "Android", "iOS"])
    excluded_companies = config.get("excluded_companies", ["Lumbelite"])

    locations = config.get("locations", ["Bangalore"])

    exp = config.get("experience_years", 2)

    

    # Calculate fair quota per category to guarantee a balanced mix of roles across target applications

    per_keyword_cap = max(20, daily_limit // len(keywords)) + 10



    total_applied = 0
    run_start = time.time()
    cards_evaluated = 0
    skip_reasons = {}
    keyword_yield = {}
    applied_scores = []
    applied_companies = []

    def _track_skip(reason_str):
        key = reason_str.split(":")[0].split("(")[0].strip() or "Other"
        skip_reasons[key] = skip_reasons.get(key, 0) + 1

    print(f"\n[JOB SEARCH] Starting high-yield multi-role search. Target Daily Limit: {daily_limit}")

    print(f"[BALANCED DISTRIBUTION] Max per keyword category: {per_keyword_cap} jobs")

    print(f"[EXCLUSION FILTER] Excluding non-target tech stacks: {', '.join(negative_keywords)}")



    for kw in keywords:

        if total_applied >= daily_limit:

            break

            

        kw_applied = 0
        keyword_yield.setdefault(kw, {"evaluated": 0, "applied": 0})



        for loc in locations:

            if total_applied >= daily_limit or kw_applied >= per_keyword_cap:

                break



            for page_num in range(1, 13):

                if total_applied >= daily_limit or kw_applied >= per_keyword_cap:

                    break

                    

                target_urls = get_naukri_urls(kw, loc, exp, page_num, job_age=job_age)

                job_cards = []

                for search_url in target_urls:

                    print(f"\n[SEARCH: '{kw}' | Page {page_num}] Querying in '{loc}' -> {search_url}")



                    try:

                        page.goto(search_url, wait_until="domcontentloaded")

                        page.wait_for_timeout(3500)

                        

                        try:

                            page.wait_for_selector("div.cust-job-tuple, article.jobTuple, div.srp-jobtuple-wrapper, a.title", timeout=6000)

                        except Exception:

                            pass



                        # Extract job tuples (prefer outer wrapper to prevent nested card duplicates)

                        job_cards = page.query_selector_all("div.srp-jobtuple-wrapper, article.jobTuple")

                        if not job_cards:

                            job_cards = page.query_selector_all("div.cust-job-tuple, div.tuple, a.title")

                        

                        if not job_cards:

                            # Fallback query for titles if card wrappers differ

                            title_links = page.query_selector_all("a.title")

                            if title_links:

                                job_cards = title_links

                                print(f"[SEARCH] Found {len(title_links)} title links on page {page_num} for '{kw}'.")

                                break

                        else:

                            print(f"[SEARCH] Found {len(job_cards)} job cards on page {page_num} for '{kw}'.")

                            break

                    except Exception as e:

                        print(f"[SEARCH WARNING] Page fetch warning: {e}")



                if not job_cards:

                    print(f"[SEARCH] No more jobs found on page {page_num} for '{kw}'.")

                    break



                for card in job_cards:

                    if total_applied >= daily_limit or kw_applied >= per_keyword_cap:

                        print(f"[CATEGORY CAP] Quota for '{kw}' ({kw_applied}/{per_keyword_cap}) reached.")

                        break



                    try:

                        title_el = card.query_selector("a.title") if card.evaluate("e => e.tagName") != "A" else card

                        company_el = card.query_selector("a.comp-name, a.subTitle")

                        loc_el = card.query_selector("span.locWrd, span.location")



                        if not title_el:

                            continue



                        title = title_el.inner_text().strip()

                        company = company_el.inner_text().strip() if company_el else "Unknown"

                        location_text = loc_el.inner_text().strip() if loc_el else loc

                        job_url = title_el.get_attribute("href")



                        if not job_url:

                            continue



                        clean_url = job_url.split("?")[0]

                        if job_url in applied_urls or clean_url in applied_urls:

                            continue



                        # Mark URL as seen

                        applied_urls.add(job_url)

                        applied_urls.add(clean_url)



                        # Excluded company guard (e.g., current employer)
                        is_excl_comp, matched_comp = intelligence.is_excluded_company(company, excluded_companies, job_url=job_url)
                        if is_excl_comp:
                            print(f"[EXCLUDED COMPANY] Skipped: {title} @ {company} (Matches '{matched_comp}')")
                            _track_skip(f"Excluded company: {matched_comp}"); log_skipped(title, company, job_url, f"Excluded company: {matched_comp}")
                            continue

                        # Per-company daily cap to spread applications across diverse companies

                        company_key = company.strip().lower()

                        if company_apply_counts.get(company_key, 0) >= max_per_company:

                            print(f"[COMPANY CAP] Skipped: {title} @ {company} (Already applied {max_per_company}x today)")

                            _track_skip("Company daily cap"); log_skipped(title, company, job_url, f"Company daily cap ({max_per_company})")

                            continue



                        # Intelligent title & stack gatekeeper

                        title_ok, title_reason, title_bonus = intelligence.evaluate_title(title, negative_keywords)

                        if not title_ok:

                            print(f"[FILTERED TITLE] Skipped: {title} @ {company} ({title_reason})")

                            _track_skip(title_reason); log_skipped(title, company, job_url, title_reason)

                            continue



                        # Check if card has immediate apply or opens new tab

                        cards_evaluated += 1
                        keyword_yield[kw]["evaluated"] += 1
                        print(f"\n[EVALUATING] {title} at {company}")



                        # Ensure element is visible in view

                        try:

                            title_el.scroll_into_view_if_needed()

                        except Exception:

                            pass



                        # Open job in new tab using direct URL navigation (immune to DOM re-renders)

                        job_page = page.context.new_page()

                        try:

                            job_page.goto(job_url, wait_until="domcontentloaded", timeout=20000)

                            job_page.wait_for_timeout(2500)

                        except Exception as nav_e:

                            print(f"[TIMEOUT] Page load timed out for job: {title}")

                            job_page.close()

                            continue



                        # Check apply buttons

                        apply_btn = job_page.query_selector("button:has-text('Apply'), button#apply-button, button.apply-button")

                        easy_apply = job_page.query_selector("button:has-text('Apply on company site'), button:has-text('Walk-in')")



                        if easy_apply:

                            print(f"[SKIPPED] External company site application: {title} (Logged for 10 LPA Action Dashboard)")

                            _track_skip("External company site"); log_skipped(title, company, job_url, "External company site")

                            applied_urls.add(job_url)

                            job_page.close()

                            continue



                        # Intelligent JD, Experience, Freshness & Competition Gate

                        metadata = intelligence.extract_job_metadata(job_page)
                        is_excl_page, matched_page_comp = intelligence.is_excluded_company(
                            company, excluded_companies, job_url=job_url, header_text=metadata.get("header_text", "")
                        )
                        if is_excl_page:
                            print(f"[EXCLUDED COMPANY] Skipped on job page: {title} @ {company} (Matches '{matched_page_comp}')")
                            _track_skip(f"Excluded company: {matched_page_comp}"); log_skipped(title, company, job_url, f"Excluded company: {matched_page_comp}")
                            applied_urls.add(job_url)
                            job_page.close()
                            continue

                        eval_res = intelligence.score_job(title, metadata, config, title_bonus=title_bonus, company=company)

                        if not eval_res["should_apply"]:

                            print(f"[SMART SKIP] {title} @ {company} -> {eval_res['reason']}")

                            _track_skip(eval_res["reason"]); log_skipped(title, company, job_url, eval_res["reason"])

                            applied_urls.add(job_url)

                            job_page.close()

                            continue



                        job_score = eval_res["score"]

                        matched_skills_str = ", ".join(eval_res["matched_skills"][:5])

                        print(f"[SCORE: {job_score}/100] Skills: [{matched_skills_str}] | ExpMin: {metadata.get('min_exp')} | AgeDays: {metadata.get('days_ago')} | Applicants: {metadata.get('applicants')}")



                        if apply_btn:

                            btn_text = apply_btn.inner_text().strip().lower()

                            if "already applied" in btn_text or "applied" == btn_text:

                                print(f"[ALREADY APPLIED] Naukri indicates already applied for: {title}")

                                log_application(title, company, location_text, job_url, "ALREADY_APPLIED")

                                applied_urls.add(job_url)

                                job_page.close()

                                continue



                            if "limit reached" in btn_text or "quota" in btn_text or "daily limit" in btn_text:

                                print(f"[DAILY QUOTA REACHED] Naukri indicates daily quota reached for: {title}")

                                _track_skip("Daily quota reached"); log_skipped(title, company, job_url, "Daily quota reached")

                                applied_urls.add(job_url)

                                job_page.close()

                                continue





                            if not dry_run:

                                apply_btn.click()

                                job_page.wait_for_timeout(3500)

                                

                                # Check if chatbot drawer or questionnaire modal popped up

                                modal_ques = job_page.query_selector("div[class*='chatBotContainer'], div[class*='chatbot_Drawer'], div[class*='questionnaire'], div.apply-message")

                                if modal_ques:

                                    print(f"[QUESTIONNAIRE] Chatbot/Modal popped up for {title}. Auto-filling answers...")

                                    handle_questionnaire(job_page, config, dry_run=False)



                                # Verify button state after click to ensure application was confirmed by Naukri

                                confirm_btn = job_page.query_selector("button:has-text('Applied'), button:has-text('Application sent'), span:has-text('Applied'), div:has-text('applied successfully')")
                                confirm_text = (job_page.inner_text("body") or "").lower()
                                btn_after = ""
                                try:
                                    btn_now = job_page.query_selector("button#apply-button, button.apply-button")
                                    if btn_now:
                                        btn_after = (btn_now.inner_text() or "").strip().lower()
                                except Exception:
                                    pass
                                if confirm_btn or "applied" in btn_after or any(k in confirm_text for k in ["application sent", "application submitted", "applied successfully", "successfully applied", "you have applied", "already applied", "thank you for showing interest", "applied on"]):

                                    total_applied += 1

                                    kw_applied += 1

                                    company_apply_counts[company_key] = company_apply_counts.get(company_key, 0) + 1

                                    print(f"--> [SUCCESS {total_applied}/{daily_limit} | Score: {job_score}] Verified application sent: {title} @ {company}")

                                    keyword_yield[kw]["applied"] += 1
                                    applied_scores.append(job_score)
                                    applied_companies.append(company)
                                    log_application(title, company, location_text, job_url, "APPLIED")

                                else:

                                    print(f"[SKIPPED] Unconfirmed apply state for: {title} @ {company}")

                                    _track_skip("Unconfirmed apply state"); log_skipped(title, company, job_url, "Unconfirmed apply state")



                            else:

                                total_applied += 1

                                kw_applied += 1

                                company_apply_counts[company_key] = company_apply_counts.get(company_key, 0) + 1

                                print(f"--> [DRY-RUN {total_applied}/{daily_limit} | Score: {job_score}] Would click Apply for: {title} @ {company}")

                                keyword_yield[kw]["applied"] += 1
                                applied_scores.append(job_score)
                                applied_companies.append(company)
                                log_application(title, company, location_text, job_url, "DRY_RUN_APPLIED")



                            applied_urls.add(job_url)



                        else:

                            print(f"[SKIP] No direct Apply button found for: {title}")

                            _track_skip("No Apply button"); log_skipped(title, company, job_url, "No Apply button")

                            applied_urls.add(job_url)



                        job_page.close()

                        

                        # Humanized delay between applications

                        delay = random.uniform(1.8, 3.5)

                        time.sleep(delay)



                    except PlaywrightTimeoutError:

                        print(f"[TIMEOUT] Page load timed out for job: {title if 'title' in locals() else 'Unknown'}")

                    except Exception as ex:

                        print(f"[ERROR] Could not process job card: {ex}")



    print(f"\n==================================================")

    print(f"   BOT SUMMARY: Completed run. Applied to {total_applied} jobs.")
    try:
        weekly_review.append_run_diagnostics({
            "dry_run": dry_run,
            "duration_sec": round(time.time() - run_start, 1),
            "cards_evaluated": cards_evaluated,
            "applied_count": total_applied,
            "avg_applied_score": round(sum(applied_scores) / len(applied_scores), 1) if applied_scores else 0.0,
            "applied_companies": sorted(set(applied_companies)),
            "skip_reasons": skip_reasons,
            "keyword_yield": keyword_yield,
        })
    except Exception as diag_err:
        print(f"[DIAGNOSTICS WARNING] Could not save run telemetry: {diag_err}")

    print(f"==================================================")



def load_clean_storage_state():

    if not AUTH_FILE.exists():

        return None

    with open(AUTH_FILE, "r", encoding="utf-8") as f:

        state_data = json.load(f)

    clean_cookies = [

        c for c in state_data.get("cookies", [])

        if c.get("name") not in ["ak_bmsc", "bm_sv", "HOWTORT"]

    ]

    state_data["cookies"] = clean_cookies

    return state_data



def save_refreshed_session(context):

    """Save the latest context storage state back to auth file so cookies stay fresh."""

    try:

        AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)

        new_state = context.storage_state()

        with open(AUTH_FILE, "w", encoding="utf-8") as f:

            json.dump(new_state, f, indent=2)

        print("[SESSION REFRESH] Storage state saved - cookies refreshed for next run.")

    except Exception as e:

        print(f"[SESSION REFRESH WARNING] Could not save refreshed session: {e}")





def try_refresh_session(context, page):

    """

    Attempt to auto-refresh the short-lived nauk_at token.



    Naukri's backend automatically issues a new nauk_at cookie when the browser

    visits any authenticated Naukri page while the long-lived nauk_rt / nauk_sid

    cookies are still valid (~1 year from last login).



    Strategy:

      1. Navigate to Naukri home page (lightweight, always fast).

      2. If the server refreshed nauk_at, the new value is in the context.

      3. Immediately save the updated context back to storage_state.json.

      4. Return True if the page landed on an authenticated page, False otherwise.

    """

    print("[SESSION REFRESH] Attempting automatic token refresh via home page visit...")

    try:

        page.goto(

            "https://www.naukri.com/",

            wait_until="domcontentloaded",

            timeout=20000

        )

        page.wait_for_timeout(3000)



        # Check whether Naukri served an authenticated page

        current_url = page.url

        body_text = (page.inner_text("body") or "").lower()

        is_logged_in = (

            "login" not in current_url

            and "nlogin" not in current_url

            and any(k in body_text for k in ["my naukri", "logout", "jobs for you", "profile"])

        )



        # Always persist freshest cookies regardless of auth state

        save_refreshed_session(context)



        if is_logged_in:

            print("[SESSION REFRESH] Token refresh succeeded - nauk_at renewed by Naukri server.")

        else:

            print("[SESSION REFRESH WARNING] Home page did not confirm authenticated session.")

        return is_logged_in



    except Exception as e:

        print(f"[SESSION REFRESH ERROR] Could not complete refresh attempt: {e}")

        return False





def main():

    parser = argparse.ArgumentParser(description="Automated Daily Naukri Profile Booster & Job Applicator")

    parser.add_argument("--dry-run", action="store_true", help="Run search & checks without applying")

    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")

    parser.add_argument("--force", action="store_true", help="Force rerun even if today's run completed")

    args = parser.parse_args()



    config = load_config()

    is_dry_run = args.dry_run or config.get("dry_run", False)

    is_headless = args.headless or config.get("headless", False)



    # Perform daily log cleanup (retains only today's records for clean reporting)

    purge_previous_days_logs()



    storage_state_arg = load_clean_storage_state()

    if not storage_state_arg:

        print(f"[ERROR] Session authentication file not found at: {AUTH_FILE}")

        print("[ACTION REQUIRED] Please run 'python login.py' first to complete interactive login!")

        sys.exit(1)



    print("Starting Naukri Automation Bot...")

    print(f"Mode: {'[DRY RUN]' if is_dry_run else '[LIVE APPLY]'}")

    print(f"Headless: {is_headless}")



    with sync_playwright() as p:

        launch_args = [

            "--disable-blink-features=AutomationControlled",

            "--no-sandbox",

            "--disable-setuid-sandbox",

            "--disable-infobars",

            "--disable-dev-shm-usage",

            "--window-size=1920,1080"

        ]

        

        try:

            browser = p.chromium.launch(

                headless=is_headless,

                channel="chrome",

                slow_mo=config.get("slow_mo_ms", 200),

                args=launch_args

            )

        except Exception:

            browser = p.chromium.launch(

                headless=is_headless,

                slow_mo=config.get("slow_mo_ms", 200),

                args=launch_args

            )

        

        # Load saved persistent context with stealth parameters

        context = browser.new_context(

            storage_state=storage_state_arg,

            viewport={"width": 1920, "height": 1080},

            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",

            locale="en-US",

            timezone_id="Asia/Kolkata",

            extra_http_headers={

                "Accept-Language": "en-US,en;q=0.9",

                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",

                "sec-ch-ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',

                "sec-ch-ua-mobile": "?0",

                "sec-ch-ua-platform": '"Windows"'

            }

        )

        page = context.new_page()



        # Mask automation footprint

        page.add_init_script("""

            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });

            Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });

            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });

            window.chrome = { runtime: {} };

        """)



        # Step 1: Auto-refresh session — Naukri renews short-lived nauk_at via long-lived nauk_rt cookie.

        # This is the PERMANENT FIX for session expiry between GitHub Actions runs.

        # As long as nauk_rt (1-year cookie) is valid, nauk_at is renewed here automatically.

        try_refresh_session(context, page)



        # Step 2: Strict Pre-flight Auth Verification (profile page requires login)

        print("[AUTH CHECK] Verifying active session with Naukri...")

        page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=25000)

        page.wait_for_timeout(3000)



        current_url = page.url

        body_text = (page.inner_text("body") or "").lower()

        if "nlogin" in current_url or "login" in current_url or ("sign in" in body_text and "logout" not in body_text and "profile" not in body_text):

            print("\n" + "="*60)

            print(" [CRITICAL AUTH FAILURE] Session expired and auto-refresh FAILED!")

            print(" Both nauk_at AND nauk_rt appear expired. Run 'python login.py' to renew.")

            print(" (This normally only happens if you haven't logged in for 1+ year)")

            print("="*60 + "\n")

            browser.close()

            sys.exit(1)

        else:

            print("[AUTH CHECK SUCCESS] Session is actively authenticated as logged in user!")



        # 3. Profile Booster

        if config.get("enable_profile_boost", True):

            boost_profile(page, config, dry_run=is_dry_run)



        # 4. Job Search & Auto Apply

        apply_to_jobs(page, config, dry_run=is_dry_run, force_rerun=args.force)



        # 5. Persist refreshed cookies at end of run (keeps storage_state.json always current)

        save_refreshed_session(context)



        browser.close()



    # Generate daily intelligent action report & HTML dashboard

    try:

        import reporter

        reporter.generate_report()
        weekly_review.generate_weekly_review(days=7)

    except Exception as rep_err:

        print(f"[REPORT ERROR] Could not generate report: {rep_err}")



if __name__ == "__main__":

    main()



