# DIABLO OB56 Friend Request Panel

## Run
1. Install Python 3.10+.
2. Run `pip install -r requirements.txt`.
3. Run `python app.py`.
4. Open `http://127.0.0.1:5000`.

## Automatic JWT
Upload JSON/TXT files containing account UID and password fields. Select an imported account and leave the manual JWT field blank. The server requests a token from:

`https://all-in-one-jwt.lovable.app/token?uid=...&password=...`

The token response is expected to be JSON containing one of `token`, `jwt`, or `access_token` (also supported under a `data` object). If that service returns a different response shape, the response parser will need to be adjusted.

Recognized UID keys: `uid`, `bot_uid`, `account_id`, `accountId`.
Recognized password keys: `password`, `bot_password`, `pass`.

Credentials are kept server-side in short-lived in-memory sessions and are not returned to the browser. Use HTTPS in production. The token provider receives the selected account UID/password, so only use accounts you own and trust the provider.

## OB56 request
The panel extracts `account_id` from the JWT and submits one friend request per click with a 3-second cooldown. AES key/IV can be overridden using `OB56_AES_KEY` and `OB56_AES_IV` environment variables.
