#!/usr/bin/env python3
"""Price Alert Bot — watch product prices and alert when they drop.

Reads watchlist.json (copy watchlist.example.json), fetches each product
page politely (slow interval, normal user-agent), extracts the price,
compares with your target, prints an alert, and logs history to CSV.

Optional alerts via environment variables (never put secrets in code):
  TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID   -> Telegram message
  (email hook stub included; configure SMTP_* env vars to enable)

Usage:
  python price_alert_bot.py --once     # check once and exit
  python price_alert_bot.py            # loop every CHECK_INTERVAL_MINUTES
  python price_alert_bot.py --demo     # offline demo with a mock page
"""

import argparse
import csv
import json
import os
import re
import smtplib
import sys
import time
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    requests = None
    BeautifulSoup = None

BASE_DIR = Path(__file__).resolve().parent
WATCHLIST_FILE = BASE_DIR / "watchlist.json"
HISTORY_FILE = BASE_DIR / "price_history.csv"
CHECK_INTERVAL_MINUTES = int(os.getenv("CHECK_INTERVAL_MINUTES", "60"))
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}

# Common price selectors (Amazon.in, Flipkart, generic shops)
PRICE_SELECTORS = [
    ".a-price .a-offscreen",          # Amazon
    "#priceblock_ourprice",
    "div.Nx9bqj",                     # Flipkart
    "div._30jeq3",
    "[itemprop='price']",
    ".price",
    ".product-price",
    ".selling-price",
]
PRICE_PATTERN = re.compile(r"₹\s?([\d,]+(?:\.\d{1,2})?)")


def parse_price(text: str):
    """'₹1,499.00' -> 1499.0 ; returns None if not a price."""
    if not text:
        return None
    match = PRICE_PATTERN.search(text.replace("\xa0", " "))
    if not match:
        cleaned = re.sub(r"[^\d.]", "", text)
        try:
            return float(cleaned) if cleaned else None
        except ValueError:
            return None
    return float(match.group(1).replace(",", ""))


def extract_price(html: str):
    """Find the product price in page HTML. Returns float or None."""
    if BeautifulSoup is not None:
        soup = BeautifulSoup(html, "html.parser")
        for selector in PRICE_SELECTORS:
            tag = soup.select_one(selector)
            if tag:
                price = parse_price(tag.get("content") or tag.get_text(" ", strip=True))
                if price:
                    return price
        # JSON-LD structured data often carries the exact price
        for script in soup.find_all("script", type="application/ld+json"):
            match = re.search(r'"price"\s*:\s*"?([\d,]+(?:\.\d+)?)"?', script.get_text())
            if match:
                return float(match.group(1).replace(",", ""))
        text = soup.get_text(" ")
    else:
        text = re.sub(r"<[^>]+>", " ", html)
    prices = [parse_price(m) for m in PRICE_PATTERN.findall(text)]
    prices = [p for p in prices if p and p > 0]
    return min(prices) if prices else None


def fetch_price(url: str):
    if requests is None:
        raise RuntimeError("Missing packages. Run: pip install -r requirements.txt")
    response = requests.get(url, headers=HEADERS, timeout=20)
    response.raise_for_status()
    return extract_price(response.text)


def load_watchlist():
    if not WATCHLIST_FILE.exists():
        print(f"watchlist.json not found. Copy watchlist.example.json to watchlist.json first.")
        return []
    with WATCHLIST_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def log_history(name, url, price, target):
    new_file = not HISTORY_FILE.exists()
    with HISTORY_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["checked_at", "product", "price", "target_price", "url"])
        writer.writerow([datetime.now().isoformat(timespec="seconds"), name, price, target, url])


def send_telegram(message: str):
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat_id and requests):
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message},
            timeout=15,
        )
    except requests.RequestException as exc:
        print(f"Telegram alert failed: {exc}")


def send_email(subject: str, body: str):
    host, user = os.getenv("SMTP_HOST"), os.getenv("SMTP_USER")
    password, to_addr = os.getenv("SMTP_PASSWORD"), os.getenv("ALERT_EMAIL_TO")
    if not all([host, user, password, to_addr]):
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to_addr
    msg.set_content(body)
    try:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=20) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:
        print(f"Email alert failed: {exc}")


def alert(name, price, target, url):
    message = f"PRICE DROP: {name} is now ₹{price:,.0f} (target ₹{target:,.0f})\n{url}"
    print("\n" + "=" * 60)
    print(message)
    print("=" * 60 + "\n")
    send_telegram(message)
    send_email(f"Price drop: {name}", message)


def check_once(watchlist):
    for item in watchlist:
        name = item.get("name", "Product")
        url = item.get("url", "")
        target = float(item.get("target_price", 0))
        try:
            price = fetch_price(url)
        except Exception as exc:  # network, HTTP, parsing — keep going
            print(f"[{name}] could not fetch price: {exc}")
            continue
        if price is None:
            print(f"[{name}] price not found on page (site may block bots or layout changed).")
            continue
        print(f"[{name}] current ₹{price:,.0f} | target ₹{target:,.0f}")
        log_history(name, url, price, target)
        if target and price <= target:
            alert(name, price, target, url)
        time.sleep(5)  # be polite between requests


DEMO_HTML = """
<html><body>
  <h1>Demo Wireless Earbuds</h1>
  <div class="Nx9bqj">₹1,299</div>
  <span class="mrp">M.R.P. ₹2,999</span>
</body></html>
"""


def run_demo():
    print("Demo mode (offline mock page, no website is contacted)\n")
    price = extract_price(DEMO_HTML)
    print(f"[Demo Wireless Earbuds] current ₹{price:,.0f} | target ₹1,499")
    if price and price <= 1499:
        alert("Demo Wireless Earbuds", price, 1499, "https://example.com/earbuds")
    print("Demo OK. Edit watchlist.json with real products and run --once.")


def main():
    parser = argparse.ArgumentParser(description="Price Alert Bot")
    parser.add_argument("--once", action="store_true", help="check once and exit")
    parser.add_argument("--demo", action="store_true", help="offline demo with a mock page")
    args = parser.parse_args()

    if args.demo:
        run_demo()
        return 0

    watchlist = load_watchlist()
    if not watchlist:
        return 1
    print(f"Watching {len(watchlist)} product(s).")
    while True:
        check_once(watchlist)
        if args.once:
            return 0
        print(f"Next check in {CHECK_INTERVAL_MINUTES} minutes. Ctrl+C to stop.")
        try:
            time.sleep(CHECK_INTERVAL_MINUTES * 60)
        except KeyboardInterrupt:
            print("\nStopped.")
            return 0


if __name__ == "__main__":
    sys.exit(main())
