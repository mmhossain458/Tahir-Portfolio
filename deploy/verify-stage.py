"""Verify the stage health and anonymous-access gate; no real OAuth user is created."""
import urllib.request, urllib.error, urllib.parse, json
base="http://127.0.0.1:18480"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=urllib.request.build_opener(NoRedirect)
def check(path,code):
    try:
        with opener.open(base+path,timeout=10) as r:
            assert r.status==code,(path,r.status)
    except urllib.error.HTTPError as e:
        assert e.code==code,(path,e.code)
        if code==303: assert e.headers["Location"]=="/login.html"
for path in ["/","/watch.html","/intro.mp4","/games/blockcraft.html","/games/land-it-or-die.html","/games/castle-tower-fight.html","/games/mathnova.html","/games/chopper.html","/games/neon-rainbow-clock/","/leaderboard.html"]:
    check(path,200)
check("/profile.html",303)
check("/api/me",401)
check("/api/leaderboard/blockcraft",200)
check("/login.html",200)
check("/api/health",200)
print("PASS: health, login page, and public portfolio/game routes and protected profile")
with urllib.request.urlopen(base+"/auth/status") as r: status=json.load(r)
print("Firebase configured:", status.get("firebase_configured",False))
if status.get("firebase_configured"):
    with urllib.request.urlopen(base+"/auth/firebase/config") as r: config=json.load(r)
    assert all(config.get(k) for k in ("apiKey","authDomain","projectId","appId"))
    print("PASS Firebase public web configuration. Actual Google and email sign-in must be tested in the browser.")
else:
    print("Firebase not configured. Guest access and existing local account login remain available.")
