import json
import subprocess
import sys

class Colors:
    """ANSI color constants for terminal output."""
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'

def print_success(msg):
    """Prints a green success message with a checkmark."""
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")

def print_error(msg):
    """Prints a red error message."""
    print(f"{Colors.RED}Error: {msg}{Colors.END}")

def print_info(msg):
    """Prints a cyan informational message."""
    print(f"{Colors.CYAN}{msg}{Colors.END}")

def print_header(msg):
    """Prints a bold yellow header section."""
    print(f"\n{Colors.BOLD}{Colors.YELLOW}=== {msg} ==={Colors.END}")

def get_adc_credentials():
    """
    Fetches the Application Default Credentials (ADC) token and the current 
    gcloud project to use as the quota project.
    """
    print_info("Fetching ADC credentials and quota project from gcloud...")
    try:
        # Get ADC token for API authorization
        token = subprocess.check_output(
            ['gcloud', 'auth', 'application-default', 'print-access-token'], 
            text=True
        ).strip()
    except subprocess.CalledProcessError:
        print_error("Could not get ADC token. Run 'gcloud auth application-default login'.")
        sys.exit(1)
        
    try:
        # Get the currently configured gcloud project for X-Goog-User-Project header
        quota_project = subprocess.check_output(
            ['gcloud', 'config', 'get-value', 'project'], 
            text=True
        ).strip()
        
        if not quota_project:
            print_error("No project found in gcloud config. Run 'gcloud config set project <PROJECT_ID>'.")
            sys.exit(1)
            
        return token, quota_project
    except subprocess.CalledProcessError:
        print_error("Could not determine quota project from gcloud config.")
        sys.exit(1)

def fetch_billing_accounts(token):
    """Fetches all billing accounts the authenticated user has access to."""
    url = "https://cloudbilling.googleapis.com/v1/billingAccounts"
    
    curl_cmd = [
        "curl", "-s", "-X", "GET",
        "-H", f"Authorization: Bearer {token}",
        "-H", "Content-Type: application/json",
        url
    ]
    
    print_info("Fetching available billing accounts...")
    try:
        result = subprocess.check_output(curl_cmd, text=True)
        data = json.loads(result)
        return data.get("billingAccounts", [])
    except (subprocess.CalledProcessError, json.JSONDecodeError) as e:
        print_error(f"Failed to fetch billing accounts: {e}")
        sys.exit(1)

def display_billing_accounts_and_select(accounts):
    """Displays a menu for the user to select a billing account."""
    if not accounts:
        print_error("No billing accounts found.")
        sys.exit(1)
        
    print_header("Available Billing Accounts")
    for idx, account in enumerate(accounts, start=1):
        name = account.get("displayName", "Unknown Account")
        account_id = account.get("name", "").split("/")[-1]
        is_open = account.get("open", False)
        status = f"{Colors.GREEN}Open{Colors.END}" if is_open else f"{Colors.RED}Closed{Colors.END}"
        print(f"[{idx}] {Colors.BOLD}{name}{Colors.END} ({account_id}) - {status}")

    while True:
        if len(accounts) == 1:
            choice = input(f"\nSelect a billing account (1) or 'q' to quit [default 1]: ").strip()
            if choice == "" or choice == "1": return accounts[0]
        else:
            choice = input(f"\nSelect a billing account (1-{len(accounts)}) or 'q' to quit: ").strip()
            
        if choice.lower() == 'q': sys.exit(0)
        if choice.isdigit() and 1 <= int(choice) <= len(accounts):
            return accounts[int(choice) - 1]
        print_error("Invalid choice.")

def get_endpoint(location):
    """Returns the regional Discovery Engine API endpoint."""
    if not location or location == "global":
        return "https://discoveryengine.googleapis.com"
    return f"https://{location}-discoveryengine.googleapis.com"

def fetch_billing_configs(billing_account_id, quota_project, token):
    """
    Lists all BillingAccountLicenseConfigs for a billing account.
    Uses the global endpoint to see all distributions across regions.
    """
    url = f"https://discoveryengine.googleapis.com/v1alpha/billingAccounts/{billing_account_id}/billingAccountLicenseConfigs"
    
    curl_cmd = [
        "curl", "-s", "-X", "GET",
        "-H", f"Authorization: Bearer {token}",
        "-H", "Content-Type: application/json",
        "-H", f"X-Goog-User-Project: {quota_project}",
        url
    ]
    
    print_info(f"Fetching subscriptions for Billing Account {billing_account_id}...")
    try:
        result = subprocess.check_output(curl_cmd, text=True)
        data = json.loads(result)
        
        if "error" in data:
            print_error(f"API Error: {data['error'].get('message', 'Unknown error')}")
            return []
            
        all_configs = data.get("billingAccountLicenseConfigs", [])
        return [c for c in all_configs if c.get("state") == "ACTIVE"]
    except Exception as e:
        print_error(f"Request failed: {e}")
        return []

def select_target_location():
    """Prompts for target region (global, us, eu)."""
    locations = ["global", "us", "eu"]
    print_header("Select Target Location")
    for idx, loc in enumerate(locations, start=1):
        print(f"[{idx}] {loc}")
    
    while True:
        choice = input(f"\nSelect location (1-3) [default 1]: ").strip()
        if choice == "" or choice == "1": return "global"
        if choice.isdigit() and 1 <= int(choice) <= 3: return locations[int(choice) - 1]
        print_error("Invalid choice.")

def get_project_number(project_id):
    """Converts a Project ID string to its numeric Project Number."""
    try:
        return subprocess.check_output(
            ['gcloud', 'projects', 'describe', project_id, '--format', 'value(projectNumber)'],
            text=True
        ).strip()
    except subprocess.CalledProcessError:
        print_error(f"Could not resolve Project ID '{project_id}'.")
        return None

def get_project_id_from_number(project_number):
    """Resolves a Project Number back to a human-readable Project ID."""
    try:
        return subprocess.check_output(
            ['gcloud', 'projects', 'describe', project_number, '--format', 'value(projectId)'],
            text=True
        ).strip()
    except subprocess.CalledProcessError:
        return "Unknown Project"

def fetch_single_config(config_name, quota_project, token):
    """Refreshes the state of a specific BillingAccountLicenseConfig."""
    url = f"https://discoveryengine.googleapis.com/v1alpha/{config_name}"
    curl_cmd = [
        "curl", "-s", "-X", "GET",
        "-H", f"Authorization: Bearer {token}",
        "-H", "Content-Type: application/json",
        "-H", f"X-Goog-User-Project: {quota_project}",
        url
    ]
    try:
        result = subprocess.check_output(curl_cmd, text=True)
        return json.loads(result)
    except Exception:
        return None

def select_project():
    """Search-based project selection with gcloud filtering."""
    while True:
        print_header("Identify Target Project")
        search_term = input("Enter Project ID or search term (e.g. 'my-app'): ").strip()
        if not search_term: continue
        if search_term.lower() == 'q': return None

        print_info(f"Searching for matches...")
        try:
            filter_str = f"projectId ~ {search_term} OR name ~ {search_term}"
            result = subprocess.check_output(
                ['gcloud', 'projects', 'list', '--filter', filter_str, '--limit', '20', '--format', 'json(projectId,name)'],
                text=True
            ).strip()
            projects = json.loads(result)
        except Exception:
            projects = []

        if not projects:
            if input(f"No results. Use '{search_term}' manually? (y/n): ").lower() == 'y': return search_term
            continue

        print_header("Matching Projects")
        for idx, p in enumerate(projects, start=1):
            print(f"[{idx}] {p['projectId']} ({p.get('name', 'N/A')})")
        
        choice = input(f"\nSelect (1-{len(projects)}), 'y' to use '{search_term}', or 'r' to search again: ").lower()
        if choice.isdigit() and 1 <= int(choice) <= len(projects):
            return projects[int(choice) - 1]['projectId']
        if choice == 'y': return search_term

def distribute_licenses(config_name, quota_project, token, available_count, current_distributions):
    """Distributes licenses from billing account to a project."""
    target_project_id = select_project()
    if not target_project_id: return

    project_number = get_project_number(target_project_id)
    if not project_number: return

    location = select_target_location()
    
    # Check if project already has licenses in this location
    existing_count = 0
    existing_config_id = None
    match_prefix = f"projects/{project_number}/locations/{location}/"
    for d_name, d_count in current_distributions.items():
        if d_name.startswith(match_prefix):
            existing_count, existing_config_id = int(d_count), d_name.split("/")[-1]
            break

    print_info(f"\nTarget: {target_project_id} | Location: {location.upper()}")
    count = input(f"Number of licenses (Max {available_count}): ").strip()
    if not count.isdigit() or not (0 < int(count) <= available_count):
        print_error("Invalid count."); return

    count = int(count)
    if existing_count > 0:
        print(f"Project has {Colors.YELLOW}{existing_count}{Colors.END}. New total: {Colors.BOLD}{existing_count + count}{Colors.END}")
        if input("Update existing config? (y/n): ").lower() != 'y': return
    elif input(f"Distribute {count} licenses? (y/n): ").lower() != 'y': return

    # API Request
    url = f"{get_endpoint(location)}/v1alpha/{config_name}:distributeLicenseConfig"
    payload = {"projectNumber": project_number, "location": location, "licenseCount": str(count)}
    if existing_config_id: payload["licenseConfigId"] = existing_config_id

    curl_cmd = [
        "curl", "-s", "-X", "POST",
        "-H", f"Authorization: Bearer {token}", "-H", "Content-Type: application/json",
        "-H", f"X-Goog-User-Project: {quota_project}", "-d", json.dumps(payload), url
    ]
    
    try:
        res = json.loads(subprocess.check_output(curl_cmd, text=True))
        if "error" in res: print_error(res['error'].get('message'))
        else: print_success("Distributed successfully!")
    except Exception as e: print_error(f"Failed: {e}")

def retract_licenses(config, quota_project, token):
    """Retracts licenses from a project back to the billing account."""
    distributions = config.get("licenseConfigDistributions", {})
    dist_list = [(n, int(c)) for n, c in distributions.items() if int(c) > 0]
    
    if not dist_list:
        print_info("No active distributions found."); return

    print_header("Active Distributions")
    project_cache = {}
    for idx, (name, count) in enumerate(dist_list, start=1):
        p_num, loc = name.split("/")[1], name.split("/")[3]
        if p_num not in project_cache: project_cache[p_num] = get_project_id_from_number(p_num)
        print(f"[{idx}] {Colors.BOLD}{project_cache[p_num]}{Colors.END} ({p_num}) - {loc.upper()} - {Colors.YELLOW}{count} Licenses{Colors.END}")

    choice = input(f"\nSelect to retract (1-{len(dist_list)}) or 'c': ").strip()
    if not choice.isdigit() or not (1 <= int(choice) <= len(dist_list)): return
    
    sel_name, sel_count = dist_list[int(choice) - 1]
    loc = sel_name.split("/")[3]

    print(f"\n{Colors.YELLOW}{Colors.BOLD}WARNING: Retraction is restricted to once per PST day per project config.{Colors.END}")
    is_full = input(f"Full retraction of {sel_count}? (y/n) [default y]: ").lower() != 'n'
    
    ret_count = sel_count
    if not is_full:
        ret_count = input(f"Count to retract (Max {sel_count}): ").strip()
        if not ret_count.isdigit() or not (0 < int(ret_count) <= sel_count): return
        ret_count = int(ret_count)

    if input(f"Confirm retract {ret_count} licenses? (y/n): ").lower() != 'y': return

    url = f"{get_endpoint(loc)}/v1alpha/{config['name']}:retractLicenseConfig"
    payload = {"licenseConfig": sel_name, "fullRetract": is_full}
    if not is_full: payload["licenseCount"] = str(ret_count)

    curl_cmd = [
        "curl", "-s", "-X", "POST",
        "-H", f"Authorization: Bearer {token}", "-H", "Content-Type: application/json",
        "-H", f"X-Goog-User-Project: {quota_project}", "-d", json.dumps(payload), url
    ]
    
    try:
        res = json.loads(subprocess.check_output(curl_cmd, text=True))
        if "error" in res: print_error(res['error'].get('message'))
        else: print_success("Retracted successfully!")
    except Exception as e: print_error(f"Failed: {e}")

def main():
    """Main application loop."""
    print(f"{Colors.BOLD}{Colors.CYAN}=== Google Cloud License Distribution Tool ==={Colors.END}\n")
    token, quota_project = get_adc_credentials()
    
    accounts = fetch_billing_accounts(token)
    selected_account = display_billing_accounts_and_select(accounts)
    billing_id = selected_account.get("name", "").split("/")[-1]

    configs = fetch_billing_configs(billing_id, quota_project, token)
    if not configs: print_error("No active subscriptions."); sys.exit(0)

    print_header("Active Subscriptions")
    for idx, c in enumerate(configs, start=1):
        dist = c.get("licenseConfigDistributions", {})
        total, used = int(c.get("licenseCount", 0)), sum(int(v) for v in dist.values())
        print(f"[{idx}] {Colors.BOLD}{c.get('subscriptionDisplayName')}{Colors.END} | Avail: {total-used}/{total}")

    sel_idx = input(f"\nSelect subscription (1-{len(configs)}): ").strip()
    if not sel_idx.isdigit() or not (1 <= int(sel_idx) <= len(configs)): sys.exit(0)
    selected_config = configs[int(sel_idx) - 1]

    while True:
        curr = fetch_single_config(selected_config["name"], quota_project, token)
        dist = curr.get("licenseConfigDistributions", {})
        total, used = int(curr.get("licenseCount", 0)), sum(int(v) for v in dist.values())
        avail = total - used

        print_header(f"Managing: {curr.get('subscriptionDisplayName')}")
        print(f"Total: {total} | Distributed: {Colors.YELLOW}{used}{Colors.END} | Available: {Colors.CYAN}{avail}{Colors.END}")
        
        choice = input(f"\n[1] Distribute  [2] Retract  [q] Quit: ").strip().lower()
        if choice == '1' and avail > 0: distribute_licenses(curr["name"], quota_project, token, avail, dist)
        elif choice == '1': print_error("No licenses available.")
        elif choice == '2': retract_licenses(curr, quota_project, token)
        elif choice == 'q': break

if __name__ == "__main__":
    main()
