import requests
import csv
import time
import re

def clean_html(raw_html):
    """Removes HTML tags (like <p>, <li>) for cleaner CSV cells."""
    if not raw_html:
        return ""
    cleanr = re.compile('<.*?>')
    text = re.sub(cleanr, '', raw_html)
    return text.replace('&nbsp;', ' ').replace('\n', ' ').strip()

def scrape_intel_full_details():
    # --- CONFIGURATION ---
    # URL 1: The Search API (Uses POST)
    search_url = "https://intel.wd1.myworkdayjobs.com/wday/cxs/intel/External/jobs"
    
    # URL 2: The Detail API Base (Uses GET)
    # We will append the 'externalPath' to this later.
    detail_base_url = "https://intel.wd1.myworkdayjobs.com/wday/cxs/intel/External"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    # [CRITICAL] Use a Session to fix the "0 Results" bug
    session = requests.Session()
    
    all_job_paths = []
    limit = 20
    offset = 0
    total_jobs_found = 0

    # ---------------------------------------------------------
    # PHASE 1: Get the list of ALL Job IDs (Pagination Fix)
    # ---------------------------------------------------------
    print("--- PHASE 1: Collecting all Job URLs ---")
    
    while True:
        payload = {
            "appliedFacets": {},
            "limit": limit,
            "offset": offset,
            "searchText": ""
        }

        try:
            # We use POST for the search list (as shown in your image)
            response = session.post(search_url, json=payload, headers=headers)
            
            if response.status_code != 200:
                print(f"Error on offset {offset}: {response.status_code}")
                break

            data = response.json()
            
            # Capture total count on the first run
            if offset == 0:
                total_jobs_found = data.get("total", 0)
                print(f"API reports {total_jobs_found} total jobs available.")

            current_batch = data.get("jobPostings", [])
            
            if not current_batch:
                print("No more jobs in batch. Phase 1 complete.")
                break

            # Save the 'externalPath' (e.g., "/job/Location/Title_ID")
            for job in current_batch:
                if "externalPath" in job:
                    all_job_paths.append(job["externalPath"])

            print(f"Collected {len(all_job_paths)}/{total_jobs_found} job links...")

            offset += limit
            
            # Stop if we have found all jobs
            if len(all_job_paths) >= total_jobs_found and total_jobs_found > 0:
                break
            
            time.sleep(1) # Be polite

        except Exception as e:
            print(f"Critical Error in Phase 1: {e}")
            break

    print(f"\n--- PHASE 2: Fetching Full Details for {len(all_job_paths)} Jobs ---")
    
    # ---------------------------------------------------------
    # PHASE 2: Visit each Job URL to get the JSON file
    # ---------------------------------------------------------
    full_job_data = []
    
    for index, path in enumerate(all_job_paths):
        # Construct the specific URL for this job's JSON
        # Example: .../wday/cxs/intel/External/job/Israel.../Title_ID
        full_detail_url = detail_base_url + path
        
        try:
            # We use GET for the detail JSON (Standard for Workday CXS)
            r = session.get(full_detail_url, headers=headers)
            
            if r.status_code == 200:
                job_json = r.json()
                info = job_json.get("jobPostingInfo", {})
                
                # Extract the data you want
                record = {
                    "Job_ID": info.get("jobReqId", "N/A"),
                    "Title": info.get("title", "N/A"),
                    "Posted_Date": info.get("postedOn", "N/A"),
                    "Location": info.get("location", "N/A"),
                    "Time_Type": info.get("timeType", "N/A"),
                    "Description_Clean": clean_html(info.get("jobDescription")), # The text without HTML
                    "Full_JSON_Url": full_detail_url,
                    "Apply_Url": info.get("externalUrl")
                }
                
                full_job_data.append(record)
                
                # Print progress every 10 jobs
                if (index + 1) % 10 == 0:
                    print(f"Scraped details for job {index + 1}/{len(all_job_paths)}")
            else:
                print(f"Failed to get details for {path} (Status: {r.status_code})")

            # Sleep to prevent blocking (important when doing 200+ requests)
            time.sleep(0.5)

        except Exception as e:
            print(f"Error on job {index}: {e}")

    # ---------------------------------------------------------
    # PHASE 3: Save to CSV
    # ---------------------------------------------------------
    if full_job_data:
        filename = "intel_full_job_details.csv"
        keys = full_job_data[0].keys()
        
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(full_job_data)
            
        print(f"\nSUCCESS: Saved {len(full_job_data)} detailed jobs to '{filename}'")
    else:
        print("No data collected.")

if __name__ == "__main__":
    scrape_intel_full_details()