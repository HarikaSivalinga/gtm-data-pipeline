import requests
import time
from random import choice

BASE_URL = "http://localhost:8000"

# Retry function to handle 500 errors
def fetch_with_retry(url, params=None, retries=3, delay=1):
    for attempt in range(retries):
        try:
            response = requests.get(url, params=params)
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 500:
                print(f"500 error encountered, retrying... ({attempt+1}/{retries})")
                time.sleep(delay)
            else:
                response.raise_for_status()
        except requests.RequestException as e:
            print(f"Request failed: {e}")
            time.sleep(delay)
    print(f"Failed to fetch {url} after {retries} retries.")
    return None

# Step 1: Fetch all firms with pagination
def get_all_firms():
    firms = []
    page = 1
    per_page = 10
    while True:
        params = {"page": page, "per_page": per_page}
        data = fetch_with_retry(f"{BASE_URL}/firms", params=params)
        if not data:
            break

        # Extract firms from 'items' key
        items = data.get("items", [])
        firms.extend(items)

        if len(items) < per_page:
            break
        page += 1
    return firms

# Step 2: Fetch firm details
def get_firm_details(firm_id):
    firmographic = fetch_with_retry(f"{BASE_URL}/firms/{firm_id}/firmographic")
    contact = fetch_with_retry(f"{BASE_URL}/firms/{firm_id}/contact")
    return firmographic, contact

# Step 3: Simulate CRM and Email events
def post_crm_event(firm_id):
    payload = {"firm_id": firm_id, "action": "new_lead", "source": "CRM"}
    response = requests.post(f"{BASE_URL}/webhooks/crm", json=payload)
    return response.status_code, response.text

def post_email_event(firm_id):
    events = ["open", "click", "bounce"]
    payload = {"firm_id": firm_id, "email_event": choice(events), "email_id": "email123"}
    response = requests.post(f"{BASE_URL}/webhooks/email", json=payload)
    return response.status_code, response.text

# Main workflow
if __name__ == "__main__":
    print("Fetching all firms...")
    firms = get_all_firms()
    print(f"Total firms fetched: {len(firms)}\n")

    for firm in firms:
        firm_id = firm.get("id")
        firm_name = firm.get("name", "Unknown")
        
        print(f"--- Firm: {firm_name} ---")

        if firm_id:
            # Fetch firm details
            firmographic, contact = get_firm_details(firm_id)
            print("Firmographic:", firmographic)
            print("Contact:", contact)

            # Post CRM webhook
            crm_status, crm_response = post_crm_event(firm_id)
            print(f"CRM webhook response: {crm_status} - {crm_response}")

            # Post Email webhook
            email_status, email_response = post_email_event(firm_id)
            print(f"Email webhook response: {email_status} - {email_response}\n")
        else:
            print("No firm id available, skipping webhooks.\n")

        time.sleep(0.5)  # small delay to mimic real requests