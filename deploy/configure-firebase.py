"""Set Firebase public web app configuration in the existing VPS .env safely."""
import os, re, tempfile
from pathlib import Path
p=Path(".env")
if not p.is_file(): raise SystemExit("Run this from the existing deployment directory after checking .env exists.")
print("Firebase Console: https://console.firebase.google.com/")
print("Enable Authentication > Google and Email/Password, and authorize tahirportfolio.com.")
print("Copy values from Project Settings > Your apps > Web app config.")
names={"FIREBASE_PROJECT_ID":r"[a-z][a-z0-9-]{4,62}","FIREBASE_AUTH_DOMAIN":r"[A-Za-z0-9.-]+","FIREBASE_API_KEY":r"[A-Za-z0-9_-]{15,200}","FIREBASE_APP_ID":r"[A-Za-z0-9:_-]{8,200}"}
existing=p.read_text().splitlines()
previous=dict(l.split("=",1) for l in existing if "=" in l and not l.startswith("#"))
values={}
for name,pattern in names.items():
    value=input(name+" (Enter to keep existing): ").strip() or previous.get(name,"")
    if not re.fullmatch(pattern,value): raise SystemExit("Invalid or missing "+name+"; nothing changed.")
    values[name]=value
if not values["FIREBASE_AUTH_DOMAIN"].endswith(".firebaseapp.com"):
    print("Custom auth domain: confirm it is configured for Firebase Authentication and serves the auth handler.")
    if input("Continue using custom auth domain? [y/N] ").lower()!="y": raise SystemExit("Nothing changed.")
lines=[l for l in existing if l.split("=",1)[0] not in values]
fd,tmp=tempfile.mkstemp(prefix=".env.firebase.",dir=".")
try:
    with os.fdopen(fd,"w") as f:f.write("\n".join(lines+[k+"="+v for k,v in values.items()])+"\n")
    os.chmod(tmp,0o600);os.replace(tmp,p)
finally:
    if os.path.exists(tmp):os.unlink(tmp)
print("Firebase Web config saved. Recreate the API container to apply it. No Google client secret is required by the new Firebase flow.")
