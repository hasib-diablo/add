# DIABLO OB56 Friend Request Panel

## Run locally
1. Install Python 3.10+.
2. `pip install -r requirements.txt`
3. Configure the 16-byte AES values from your authorized integration:
   - `OB56_AES_KEY`
   - `OB56_AES_IV`
4. Run: `python app.py`
5. Open `http://127.0.0.1:5000`.

## Account file support
Upload `.json` or `.txt` files. Recognized UID keys: `uid`, `bot_uid`, `account_id`, `accountId`.
Recognized password keys: `password`, `bot_password`, `pass`.
Password values are detected but never returned to the browser.

## Important
The provided account JSON contains UID/password pairs, while the supplied OB56 request script requires a JWT Bearer token. The panel does not guess or invent a login endpoint, so you must provide a valid JWT. The imported UID/password records are not automatically converted into tokens.

The panel sends one request per click with a 3-second cooldown. Do not use it for unsolicited or bulk requests.
