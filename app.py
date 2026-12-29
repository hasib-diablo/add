import os, re, json, base64, time, threading, secrets
from flask import Flask, request, jsonify, render_template_string
from Crypto.Cipher import AES
import requests

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

HOST = os.getenv("OB56_HOST", "clientbp.ppmainecoonghj.com")
PATH = "/RequestAddingFriend"
AES_KEY = os.getenv("OB56_AES_KEY", "4>!?DMF*4U+:T$.4")
AES_IV = os.getenv("OB56_AES_IV", "tru1*eN!tIC.b}j~")
TOKEN_API = "https://all-in-one-jwt.lovable.app/token"
_account_sessions = {}
_account_lock = threading.Lock()
RELEASE_VERSION = "OB56"
UNITY_VERSION = "2018.4.12f1"

# One request per 3 seconds per running server; no bulk sending.
_last_request = 0.0
_lock = threading.Lock()

PAGE = r"""
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DIABLO OB56 FRIEND REQUEST</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#08090d;color:#f4f4f6;font:15px system-ui,Arial}
.wrap{max-width:920px;margin:36px auto;padding:18px}.brand{font-weight:900;letter-spacing:2px;font-size:25px;color:#fff}.brand span{color:#b66cff}
.sub{color:#9b9ba8;margin:6px 0 24px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.card{background:#12131b;border:1px solid #292536;border-radius:16px;padding:20px;box-shadow:0 12px 35px #0005}
h2{font-size:16px;margin:0 0 14px}label{display:block;color:#bdbbc9;font-size:13px;margin:12px 0 6px}input,select,textarea{width:100%;background:#090a10;color:#fff;border:1px solid #353244;border-radius:9px;padding:12px;font:inherit}
input[type=file]{padding:9px}button{border:0;border-radius:10px;padding:13px 18px;background:#a855f7;color:white;font-weight:800;cursor:pointer;width:100%;margin-top:16px}button:disabled{opacity:.5}
.note{font-size:12px;color:#9693a3;line-height:1.5}.log{white-space:pre-wrap;overflow-wrap:anywhere;min-height:120px;background:#08090d;border:1px solid #292536;border-radius:10px;padding:13px;color:#cfcbd9}
.status{margin-top:10px;font-weight:700}.good{color:#70e2a1}.bad{color:#ff8585}
@media(max-width:700px){.wrap{margin:12px auto}.grid{grid-template-columns:1fr}.brand{font-size:21px}}
</style></head><body><main class="wrap">
<div class="brand">⚡ DIABLO <span>OB56</span></div><div class="sub">FRIEND REQUEST CONTROL PANEL</div>
<div class="grid">
<section class="card"><h2>01 / ACCOUNT FILES</h2>
<label>Import JSON or TXT</label><input id="files" type="file" accept=".json,.txt" multiple>
<button id="load">LOAD ACCOUNT FILES</button><div id="accounts" class="note" style="margin-top:12px">No account file loaded.</div>
<p class="note">Supported fields include uid, bot_uid, account_id, password and bot_password. Files are parsed locally by this server; credentials are not shown in the page.</p>
</section>
<section class="card"><h2>02 / REQUEST</h2>
<label>Choose account UID (optional)</label><select id="account"><option value="">Manual / JWT UID</option></select>
<label>JWT access token (optional manual override)</label><textarea id="token" rows="2" placeholder="Leave blank to auto-generate from selected UID/password"></textarea>
<label>Target player UID</label><input id="target" inputmode="numeric" placeholder="Target UID">
<button id="send">SEND ONE FRIEND REQUEST</button>
<div id="status" class="status"></div>
</section>
</div>
<section class="card" style="margin-top:16px"><h2>LIVE RESPONSE</h2><div id="log" class="log">Panel ready. Import JSON/TXT accounts; select one to auto-generate its JWT.</div></section>
<p class="note">This panel sends one request per click and applies a short server-side cooldown. Account UID/password files do not automatically create JWT tokens; a valid JWT is still required unless you add the game's official login flow.</p>
</main>
<script>
let loaded=[];let accountSession="";
const $=id=>document.getElementById(id);
function log(v){$('log').textContent=typeof v==='string'?v:JSON.stringify(v,null,2)}
$('load').onclick=async()=>{let fs=[...$('files').files];if(!fs.length){log('Choose at least one .json or .txt file.');return}
let fd=new FormData();fs.forEach(f=>fd.append('files',f));
try{let r=await fetch('/api/accounts',{method:'POST',body:fd});let d=await r.json();if(!r.ok)throw Error(d.error||'Import failed');loaded=d.accounts||[];accountSession=d.session_id||'';$('account').innerHTML='<option value="">Manual / JWT UID</option>'+loaded.map((a,i)=>`<option value="${i}">${a.uid||'Unknown UID'} (file ${a.file})</option>`).join('');$('accounts').textContent=`Loaded ${loaded.length} account record(s) from ${fs.length} file(s). Passwords are hidden.`;log(d)}catch(e){log(e.message)}};
$('send').onclick=async()=>{let token=$('token').value.trim(),target=$('target').value.trim(),idx=$('account').value;
if(!/^\d+$/.test(target)){log('Target UID must be numeric.');return}
$('send').disabled=true;$('status').textContent='Sending…';
try{let r=await fetch('/api/send',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token,target_uid:target,account_index:idx===''?null:Number(idx),account_session:accountSession})});let d=await r.json();log(d);$('status').textContent=d.ok?'Request completed.':'Request failed.';$('status').className='status '+(d.ok?'good':'bad')}catch(e){log(e.message);$('status').textContent='Request failed.';$('status').className='status bad'}finally{$('send').disabled=false}};
</script></body></html>
"""

def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7f
        n >>= 7
        if n: b |= 0x80
        out.append(b)
        if not n: return bytes(out)

def jwt_uid(token):
    try:
        part = token.split(".")[1]
        part += "=" * (-len(part) % 4)
        data = json.loads(base64.urlsafe_b64decode(part))
        return int(data.get("account_id", 0))
    except Exception:
        return 0

def parse_json_obj(obj, filename, rows):
    if isinstance(obj, list):
        for x in obj: parse_json_obj(x, filename, rows)
    elif isinstance(obj, dict):
        uid = next((obj[k] for k in ("uid","bot_uid","account_id","accountId") if obj.get(k) is not None), None)
        pwd = next((obj[k] for k in ("password","bot_password","pass") if obj.get(k) is not None), None)
        if uid is not None or pwd is not None:
            rows.append({"uid":str(uid or ""), "password":str(pwd or ""), "has_password":bool(pwd), "file":filename})

def parse_txt(text, filename, rows):
    # Supports key=value blocks and simple UID:PASSWORD lines.
    blocks = re.split(r"\n\s*\n", text)
    for block in blocks:
        vals = {}
        for line in block.splitlines():
            m = re.match(r"\s*([A-Za-z0-9_-]+)\s*[:=]\s*(.*?)\s*$", line)
            if m: vals[m.group(1).lower()] = m.group(2)
        uid = next((vals[k] for k in ("uid","bot_uid","account_id","accountid") if vals.get(k)), "")
        pwd = next((vals[k] for k in ("password","bot_password","pass") if vals.get(k)), "")
        if not uid and not pwd:
            for line in block.splitlines():
                m = re.match(r"\s*(\d{5,})\s*[:|,]\s*(\S+)\s*$", line)
                if m: uid,pwd=m.groups(); break
        if uid or pwd: rows.append({"uid":str(uid), "password":str(pwd), "has_password":bool(pwd), "file":filename})

@app.get("/")
def home(): return render_template_string(PAGE)

@app.post("/api/accounts")
def accounts():
    rows=[]
    files=request.files.getlist("files")
    if not files: return jsonify(error="No files received"),400
    for f in files:
        name=f.filename or "upload"
        ext=os.path.splitext(name)[1].lower()
        raw=f.read()
        try: content=raw.decode("utf-8-sig")
        except UnicodeDecodeError: continue
        try:
            if ext==".json":
                parse_json_obj(json.loads(content),name,rows)
            elif ext==".txt":
                parse_txt(content,name,rows)
        except Exception:
            continue
    session_id=secrets.token_urlsafe(24)
    with _account_lock:
        _account_sessions[session_id] = {"created": time.time(), "accounts": rows}
        for key, value in list(_account_sessions.items()):
            if time.time() - value["created"] > 3600:
                _account_sessions.pop(key, None)
        while len(_account_sessions) > 100:
            _account_sessions.pop(next(iter(_account_sessions)))
    safe_rows=[{"uid":r["uid"],"has_password":r["has_password"],"file":r["file"]} for r in rows]
    return jsonify(accounts=safe_rows, count=len(rows), session_id=session_id)

@app.post("/api/send")
def send():
    global _last_request
    data=request.get_json(silent=True) or {}
    token=str(data.get("token","")).strip()
    target=str(data.get("target_uid","")).strip()
    if not target.isdigit(): return jsonify(ok=False,error="Target UID must be numeric"),400
    if not token:
        session_id=str(data.get("account_session",""))
        index=data.get("account_index")
        with _account_lock:
            session=_account_sessions.get(session_id)
            account=(session["accounts"][index] if session and isinstance(index,int) and 0 <= index < len(session["accounts"]) else None)
        if not account:
            return jsonify(ok=False,error="Select an imported account or paste a JWT manually."),400
        if not account.get("uid") or not account.get("password"):
            return jsonify(ok=False,error="Selected account is missing UID or password."),400
        try:
            token_response=requests.get(TOKEN_API,params={"uid":account["uid"],"password":account["password"]},timeout=25)
            token_response.raise_for_status()
            token_data=token_response.json()
            nested=token_data.get("data") if isinstance(token_data.get("data"),dict) else {}
            token=token_data.get("token") or token_data.get("jwt") or token_data.get("access_token") or nested.get("token") or nested.get("jwt") or nested.get("access_token") or ""
            if not isinstance(token,str) or not token.strip():
                return jsonify(ok=False,error="Token service response did not contain token, jwt or access_token.",token_service_status=token_response.status_code),502
            token=token.strip()
        except (requests.RequestException, ValueError) as e:
            return jsonify(ok=False,error="JWT auto-generation failed: "+str(e)),502
    own=jwt_uid(token)
    if not own: return jsonify(ok=False,error="Could not read account_id from JWT payload. Check the token."),400
    if len(AES_KEY)!=16 or len(AES_IV)!=16:
        return jsonify(ok=False,error="Server AES configuration missing. Set OB56_AES_KEY and OB56_AES_IV to the 16-byte values configured for your authorized integration."),500
    with _lock:
        now=time.time()
        if now-_last_request < 3:
            return jsonify(ok=False,error="Please wait 3 seconds before the next request."),429
        _last_request=now
    proto=b"\x08"+varint(own)+b"\x10"+varint(int(target))+b"\x18"+varint(22)
    pad=16-len(proto)%16
    encrypted=AES.new(AES_KEY.encode(),AES.MODE_CBC,AES_IV.encode()).encrypt(proto+bytes([pad])*pad)
    headers={
      "X-Unity-Version":UNITY_VERSION,"X-GA":"v1 1","ReleaseVersion":RELEASE_VERSION,
      "Content-Type":"application/x-www-form-urlencoded","User-Agent":"Dalvik/2.1.0 (Linux; U; Android 11; SM-A305F)",
      "Connection":"Keep-Alive","Authorization":"Bearer "+token,"X-GA-SV":str(own)
    }
    try:
        resp=requests.post("https://"+HOST+PATH,data=encrypted,headers=headers,timeout=20)
        return jsonify(ok=resp.ok,status=resp.status_code,response=resp.text[:500])
    except requests.RequestException as e:
        return jsonify(ok=False,error=str(e)),502

if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.getenv("PORT","5000")))
