"""Verify the stage health and anonymous-access gate; no real OAuth user is created."""
import urllib.request, urllib.error, json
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
for path in ["/","/watch.html","/intro.mp4","/games/blockcraft.html","/games/land-it-or-die.html","/games/castle-tower-fight.html","/games/mathnova.html","/games/chopper.html","/games/neon-rainbow-clock/","/profile.html","/leaderboard.html"]:
    check(path,303)
for path in ["/api/me","/api/leaderboard/blockcraft"]: check(path,401)
check("/login.html",200)
check("/api/health",200)
print("PASS: health, login page, and protected portfolio/game routes")
with urllib.request.urlopen(base+"/auth/status") as r: print("Google configured:",json.load(r)["configured"])
