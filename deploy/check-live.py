"""Read-only public check. Never signs in or writes scores."""
import json, urllib.request, urllib.error
BASE="https://tahirportfolio.com"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=urllib.request.build_opener(NoRedirect)
def get(path):
    try:
        with opener.open(BASE+path,timeout=12) as r:
            return r.status,r.headers,r.read(262144)
    except urllib.error.HTTPError as e:
        return e.code,e.headers,e.read(262144)
checks=[("/api/health",200),("/auth/status",200),("/login.html",200),("/",200),("/api/me",401)]
checks.extend(("/api/leaderboard/"+g,200) for g in ("blockcraft","land-it-or-die","castle-tower-fight","mathnova","chopper","neon-rainbow-clock"))
ok=True
for path,expected in checks:
    try:
        code,headers,body=get(path)
        passed=code==expected
        if path=="/api/health" and passed: passed=json.loads(body).get("status")=="ok"
        print(("PASS" if passed else "FAIL"),path,"HTTP",code)
        ok=ok and passed
    except Exception as exc:
        print("FAIL",path,type(exc).__name__);ok=False
print("Public checks passed. Real account login and score submission still need manual verification." if ok else "New release not fully verified. Do not assume it is live.")
raise SystemExit(0 if ok else 1)
