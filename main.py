import os
import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

# ------------- CONFIG -------------
SITE_URL = "https://dashood.com/"

# Option A (recommended): set DISCORD_WEBHOOK as an environment variable on Railway
# Option B: fallback to the raw webhook string below if env var missing
DISCORD_WEBHOOK = os.environ.get(
    "DISCORD_WEBHOOK",
    "https://discord.com/api/webhooks/1473377335419076816/vxSZ_vd2S7WiaUEhctwr3Fi3sNJFR7Nssc4uBMWYlUAlFHqUbUdD7egcOUyUyakcN8a8"
)

# file to persist last seen link (prevents duplicate posts when restarted)
LAST_LINK_FILE = "last_link.txt"

# interval between checks (seconds). 300 = 5 minutes
CHECK_INTERVAL = 300

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
}
# -----------------------------------

def read_last_link():
    try:
        with open(LAST_LINK_FILE, "r", encoding="utf-8") as f:
            return f.read().strip() or None
    except FileNotFoundError:
        return None

def save_last_link(link):
    with open(LAST_LINK_FILE, "w", encoding="utf-8") as f:
        f.write(link)

def send_embed(webhook_url, link, title_text=None):
    embed = {
        "title": "🎮 New game published!",
        "description": f"[👉 Click here to play]({link})",
        "color": 65311,  # decimal for 0x00ff9f
        "footer": {"text": "Source: dashood.com"}
    }

    # If we have a nicer title, put it in the embed
    if title_text:
        embed["fields"] = [{"name": "Game", "value": title_text, "inline": False}]

    payload = {"embeds": [embed]}
    try:
        r = requests.post(webhook_url, json=payload, timeout=10)
        r.raise_for_status()
        print("✅ Sent embed to Discord")
    except Exception as e:
        print("❌ Failed to send webhook:", e)

def find_roblox_link_from_site(html, base_url):
    soup = BeautifulSoup(html, "html.parser")
    # look for anchors referencing roblox.com/games
    for a in soup.find_all("a", href=True):
        href = a["href"]
        full = urljoin(base_url, href)
        if "roblox.com/games" in full:
            return full
    return None

def is_valid_roblox_game_url(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=True)
        final = r.url  # after redirects
        # must be HTTP 200, contain /games/ and not be a request-error page
        if r.status_code == 200 and "/games/" in final and "request-error" not in final:
            # grab a page title if available
            title = None
            try:
                soup = BeautifulSoup(r.text, "html.parser")
                title_tag = soup.find("title")
                if title_tag:
                    title = title_tag.text.strip()
            except:
                title = None
            return final, title
    except Exception as e:
        print("   (link check failed)", e)
    return None, None

def main():
    print("Starting monitor for", SITE_URL)
    last_link = read_last_link()
    if last_link:
        print("Last link loaded from file:", last_link)

    while True:
        try:
            resp = requests.get(SITE_URL, headers=HEADERS, timeout=15)
            if resp.status_code != 200:
                print("Could not fetch site (status)", resp.status_code)
            else:
                candidate = find_roblox_link_from_site(resp.text, SITE_URL)
                if candidate:
                    print("Found candidate link:", candidate)
                    final_url, title = is_valid_roblox_game_url(candidate)
                    if final_url:
                        print("Validated final URL:", final_url)
                        if final_url != last_link:
                            print("🚨 New valid game detected:", final_url)
                            send_embed(DISCORD_WEBHOOK, final_url, title_text=title)
                            last_link = final_url
                            save_last_link(last_link)
                        else:
                            print("No change — same link as before.")
                    else:
                        print("Candidate link not a valid game (404 / request-error / or redirect).")
                else:
                    print("No roblox game link found on page.")
        except Exception as e:
            print("Error while checking site:", e)

        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()
