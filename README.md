# Price Alert Bot 🛒

A small Python bot that watches product prices (Amazon.in, Flipkart, and
other shops) and alerts you when a price drops to your target.

- Watchlist in `watchlist.json` — product name, URL, target price
- Extracts the price from the page (₹ patterns + common shop selectors)
- Prints a clear alert, optionally sends Telegram / email
- Logs every check to `price_history.csv`
- Polite by design: slow check interval, pauses between requests

## Run it in VS Code (Windows)

1. **Clone the repo**
   ```powershell
   git clone https://github.com/pratapnanda907-netizen/price-alert-bot.git
   ```
   Or in VS Code: `Ctrl+Shift+P` → **Git: Clone** → paste the repo URL.
2. **Open the folder** in VS Code: File → Open Folder → `price-alert-bot`.
3. **Create a virtual environment** (Terminal → New Terminal):
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   ```
   VS Code may ask to select the interpreter — choose `.venv`.
4. **Install packages**
   ```powershell
   pip install -r requirements.txt
   ```
5. **Make your watchlist**
   ```powershell
   copy watchlist.example.json watchlist.json
   ```
   Edit `watchlist.json`: real product name, product page URL, and the
   target price (in ₹) at which you want an alert.
6. **Try the offline demo first** (no website is contacted):
   ```powershell
   python price_alert_bot.py --demo
   ```
7. **Check prices once**
   ```powershell
   python price_alert_bot.py --once
   ```
8. **Keep watching** (checks every 60 minutes; stop with `Ctrl+C`):
   ```powershell
   python price_alert_bot.py
   ```
   Change the interval with an environment variable, e.g.
   `$env:CHECK_INTERVAL_MINUTES = "30"`.

## Connect GitHub in VS Code

1. Click the **Accounts** icon (bottom-left) → **Sign in with GitHub**,
   or open **Source Control** (`Ctrl+Shift+G`) and sign in when asked.
2. After signing in, VS Code can clone, commit, push, and pull this repo
   directly from the Source Control panel.
3. Your changes: edit a file → Source Control → type a message →
   **Commit** → **Sync Changes** (push).

## Optional: Telegram alerts

Create a bot with [@BotFather](https://t.me/BotFather), then set
environment variables (never put tokens in code):

```powershell
$env:TELEGRAM_BOT_TOKEN = "your-bot-token"
$env:TELEGRAM_CHAT_ID = "your-chat-id"
python price_alert_bot.py
```

Email alerts work the same way with `SMTP_HOST`, `SMTP_USER`,
`SMTP_PASSWORD`, and `ALERT_EMAIL_TO`.

## Notes

- Some sites block automated requests or change their layout; if a price
  is not found, the bot says so and moves on.
- Keep the interval slow (30–60 minutes) and respect each site's terms.
- `watchlist.json` and `price_history.csv` are git-ignored — your
  personal list and history stay on your machine.
