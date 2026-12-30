"""Interactive VPS-only OAuth configuration. Never prints the client secret."""
import getpass, os, re, stat, tempfile
from pathlib import Path

path = Path(".env")
if not path.is_file():
    raise SystemExit("Run the staging installer first.")
print("Google Cloud Console: https://console.cloud.google.com/auth/clients")
print("Create a Web application OAuth client with these exact redirect URIs:")
print("  http://127.0.0.1:18480/auth/callback")
print("  https://tahirportfolio.com/auth/callback")
print("Use the Google account that owns the site. Do not paste credentials into chat.")
mode = "stage" if os.getenv("TAHIR_CONFIGURE_STAGE_ONLY") == "1" else (input("Configure for staging or production? [stage/prod, default stage]: ").strip() or "stage")
if mode not in ("stage", "prod"):
    raise SystemExit("Invalid mode.")
if mode == "prod" and input("Production mode requires completed stage testing. Type READY: ") != "READY":
    raise SystemExit("No configuration changed.")
origin = "http://127.0.0.1:18480" if mode == "stage" else "https://tahirportfolio.com"
old = path.read_text()
existing = dict(line.split("=", 1) for line in old.splitlines() if "=" in line and not line.startswith("#"))
client = input("Google OAuth Client ID (Enter to keep existing): ").strip() or existing.get("GOOGLE_CLIENT_ID", "")
secret = getpass.getpass("Google OAuth Client Secret (hidden; Enter to keep existing): ").strip() or existing.get("GOOGLE_CLIENT_SECRET", "")
if not re.fullmatch(r"[A-Za-z0-9_.-]+\.apps\.googleusercontent\.com", client):
    raise SystemExit("Invalid Google OAuth Client ID; no changes made.")
if not re.fullmatch(r"[A-Za-z0-9_-]{10,256}", secret):
    raise SystemExit("Invalid or missing OAuth client secret; no changes made.")
keys = {"GOOGLE_CLIENT_ID":client, "GOOGLE_CLIENT_SECRET":secret, "PUBLIC_ORIGIN":origin}
lines = [line for line in old.splitlines() if line.split("=",1)[0] not in keys]
fd, temp = tempfile.mkstemp(prefix=".env.", dir=".")
try:
    with os.fdopen(fd,"w") as f:
        f.write("\n".join(lines + [f"{k}={v}" for k,v in keys.items()])+"\n")
    os.chmod(temp, stat.S_IRUSR | stat.S_IWUSR)
    os.replace(temp,path)
finally:
    if os.path.exists(temp): os.unlink(temp)
print("OAuth configuration saved privately. Restart the stack to apply it.")
