import requests
import time
import random
import os

# --- CONFIG ---
BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise EnvironmentError("BOT_TOKEN environment variable is not set. Please set it before running.")
CHANNEL_ID = "@iranishadch"

MONITORS = {
    "Splus": {
        "url": "https://im-server.splus.ir/apiws",
        "type": "status_match",
        "status": 400
    },
    "Bale": {
        "url": "https://next-ws.bale.ai/ws/",
        "type": "status_match",
        "status": 400
    },

    "Rubika": {
        "url": "https://getdcmess.iranlms.ir/",
        "method": "HEAD",
        "type": "status_match",
        "status": 200
    }

    
}

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

CHECK_INTERVAL = 60
THRESHOLD = 3

# --- HELPERS ---

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")

# --- TELEGRAM ---

def send_to_channel(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHANNEL_ID, 
        "text": message, 
        "parse_mode": "Markdown"
    }
    try:
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code != 200:
            log(f"Channel post failed: {r.text}")
    except Exception as e:
        log(f"Network error posting to channel: {e}")


def build_status_message(domain_states, trigger_name, is_now_up):
    # Add a header explaining what just changed
    if is_now_up:
        message = f"✅ *ACCESS RESTORED: {trigger_name}*\n\n"
    else:
        message = f"❌ *ACCESS LOST: {trigger_name}*\n\n"
        
    # Build the dashboard
    message += "📊 *Current Service Status:*\n"
    for name, is_up in domain_states.items():
        state_emoji = "✅ UP" if is_up else "❌ DOWN"
        message += f"• {name}: {state_emoji}\n"
        
    return message



# --- NETWORK ---

def safe_request(config, retries=3, delay=2):
    method = config.get("method", "GET")
    for attempt in range(retries):
        try:
            r = requests.request(method, config["url"], headers=HEADERS, timeout=20)
            r.encoding = 'utf-8' 
            return r
        except Exception as e:
            time.sleep(delay)
    return None

# --- MONITOR LOGIC ---

def check_site(name, config):
    response = safe_request(config)
    if response is None:
        return False

    if config["type"] == "status_match":
        log(f"DEBUG {name}: The VPS got status code {response.status_code}")
        return response.status_code == config["status"]

    text = response.text

    if config["type"] == "keyword_present":
        return config["keyword"] in text
    elif config["type"] == "keyword_absent":
        return config["keyword"] not in text and response.status_code != 503

    return False

# --- MAIN LOOP ---

def main():
    domain_states = {name: False for name in MONITORS}
    consecutive_successes = {name: 0 for name in MONITORS}
    consecutive_fails = {name: 0 for name in MONITORS}

    log(f"Channel-Only Monitor started for {CHANNEL_ID}...")

    while True:
        try:
            for name, config in MONITORS.items():
                is_up = check_site(name, config)

                if is_up:
                    consecutive_successes[name] += 1
                    consecutive_fails[name] = 0  # Reset the fail counter

                    if not domain_states[name] and consecutive_successes[name] >= THRESHOLD:
                        log(f"{name} is UP (Confirmed)")
                        domain_states[name] = True  # <-- IMPORTANT: Update state BEFORE building message
                        
                        board = build_status_message(domain_states, name, True)
                        send_to_channel(board)

                else:
                    consecutive_fails[name] += 1
                    consecutive_successes[name] = 0  # Reset the success counter

                    if domain_states[name] and consecutive_fails[name] >= THRESHOLD:
                        log(f"{name} is DOWN (Confirmed)")
                        domain_states[name] = False  # <-- IMPORTANT: Update state BEFORE building message
                        
                        board = build_status_message(domain_states, name, False)
                        send_to_channel(board)


        except Exception as e:
            log(f"Main loop error: {e}")

        time.sleep(CHECK_INTERVAL + random.randint(1, 10))

if __name__ == "__main__":
    main()
