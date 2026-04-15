import requests
import time
import csv

BASE_URL = "http://localhost:8000"  # Change if your mock server is running on a different host/port
MAX_RETRIES = 3
RETRY_DELAY = 1  # seconds


# Function to handle GET requests with retry for 500 and 429 errors
def fetch_with_retry(url, params=None, retries=MAX_RETRIES, delay=RETRY_DELAY):
    for attempt in range(retries):
        try:
            response = requests.get(url, params=params)
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 500:
                print(f"500 error encountered, retrying... ({attempt+1}/{retries})")
                time.sleep(delay)
            elif response.status_code == 429:
                print(f"429 Too Many Requests, retrying in {delay} seconds... ({attempt+1}/{retries})")
                time.sleep(delay)
                delay *= 2  # exponential backoff
            else:
                response.raise_for_status()
        except requests.RequestException as e:
            print(f"Request failed: {e}")
            time.sleep(delay)
    print(f"Failed to fetch {url} after {retries} retries.")
    return None


# Function to post webhook with retry for 500 and 429 errors
def post_with_retry(url, payload, retries=MAX_RETRIES, delay=RETRY_DELAY):
    for attempt in range(retries):
        try:
            response = requests.post(url, json=payload)
            if response.status_code == 200:
                return response.status_code, response.json()
            elif response.status_code in [500, 429]:
                print(f"{response.status_code} error encountered, retrying... ({attempt+1}/{retries})")
                time.sleep(delay)
                delay *= 2
            else:
                response.raise_for_status()
        except requests.RequestException as e:
            print(f"POST request failed: {e}")
            time.sleep(delay)
    return None, {"error": f"Failed after {retries} retries"}


# Function to fetch all firms with pagination
def get_all_firms():
    firms = []
    page = 1
    per_page = 10
    while True:
        params = {"page": page, "per_page": per_page}
        data = fetch_with_retry(f"{BASE_URL}/firms", params=params)
        if not data:
            break
        items = data.get("items", [])
        firms.extend(items)
        if len(items) < per_page:
            break
        page += 1
    return firms


def main():
    # Setup CSV logging
    csv_file = "firm_results.csv"
    fieldnames = ["firm_id", "firm_name", "CRM_status", "CRM_response", "Email_status", "Email_response"]
    csvfile = open(csv_file, "w", newline="", encoding="utf-8")
    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
    writer.writeheader()

    # Fetch all firms
    print("Fetching all firms...")
    firms = get_all_firms()
    print(f"Total firms fetched: {len(firms)}\n")

    for firm in firms:
        firm_id = firm.get("id")
        firm_name = firm.get("name", "Unknown")
        print(f"--- Firm: {firm_name} ---")

        if not firm_id:
            print("No firm_id available, skipping webhooks.\n")
            writer.writerow({
                "firm_id": "N/A",
                "firm_name": firm_name,
                "CRM_status": "Skipped",
                "CRM_response": "Skipped",
                "Email_status": "Skipped",
                "Email_response": "Skipped"
            })
            continue

        # Fetch firmographics
        firmographic = fetch_with_retry(f"{BASE_URL}/firms/{firm_id}/firmographic")
        if firmographic:
            # Handle inconsistency: num_lawyers vs lawyer_count
            num_lawyers = firmographic.get("num_lawyers") or firmographic.get("lawyer_count")
            firmographic["num_lawyers"] = num_lawyers
            print(f"Firmographic: {firmographic}")
        else:
            print(f"Failed to fetch firmographics for {firm_name}")

        # Fetch contact info
        contact = fetch_with_retry(f"{BASE_URL}/firms/{firm_id}/contact")
        if contact:
            print(f"Contact: {contact}")
        else:
            print(f"Failed to fetch contact for {firm_name}")

        # Post CRM webhook
        crm_payload = {"firm_id": firm_id, "action": "new_lead", "source": "CRM"}
        crm_status, crm_response = post_with_retry(f"{BASE_URL}/webhooks/crm", crm_payload)
        print(f"CRM webhook response: {crm_status} - {crm_response}")

        # Post Email webhook
        email_payload = {"firm_id": firm_id, "email_event": "open", "email_id": f"email_{firm_id}"}
        email_status, email_response = post_with_retry(f"{BASE_URL}/webhooks/email", email_payload)
        print(f"Email webhook response: {email_status} - {email_response}\n")

        # Write to CSV
        writer.writerow({
            "firm_id": firm_id,
            "firm_name": firm_name,
            "CRM_status": crm_status,
            "CRM_response": crm_response,
            "Email_status": email_status,
            "Email_response": email_response
        })

    csvfile.close()
    print(f"All results saved to {csv_file}")


if __name__ == "__main__":
    main()