import json, os, sys, math
from pathlib import Path
from datetime import date, timedelta
from urllib.request import Request, urlopen
from xml.etree import ElementTree

assets=Path(__file__).resolve().parent/'assets'
lime='#dcff83'; violet='#ba9bff'; white='#f6f4ff'; muted='#c1b9d4'
def start(w,h,cx='80%'):
 return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
 <defs><radialGradient id="bg" cx="{cx}" cy="48%" r="62%"><stop stop-color="#432783"/><stop offset=".57" stop-color="#231a3e"/><stop offset="1" stop-color="#151221"/></radialGradient>
 <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M32 0H0V32" fill="none" stroke="#c5baff" opacity=".09"/></pattern>
 <linearGradient id="fill" x2="0%" y2="100%"><stop stop-color="{lime}" stop-opacity=".32"/><stop offset="1" stop-color="{lime}" stop-opacity="0"/></linearGradient></defs>
 <style>@keyframes spin{{to{{transform:rotate(360deg)}}}}.orbit{{animation:spin 14s linear infinite}}.slow{{animation:spin 46s linear infinite reverse}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
 <rect width="100%" height="100%" rx="20" fill="url(#bg)"/><rect width="100%" height="100%" rx="20" fill="url(#grid)" stroke="#483b61" stroke-width="2"/>'''
def t(x,y,s,n=16,c=white,b=500,spacing=0,anchor='start',mono=False):
 return f'<text x="{x}" y="{y}" font-family="{"Consolas,monospace" if mono else "Arial,Helvetica,sans-serif"}" font-size="{n}" font-weight="{b}" letter-spacing="{spacing}" fill="{c}" text-anchor="{anchor}">{s}</text>'
def tag(x,y,s,c=lime,n=15,anchor='start'):return t(x,y,s,n,c,600,1.7,anchor,True)
def dot(x,y,r=5,c=lime):
 return ''.join(f'<circle cx="{x}" cy="{y}" r="{r*k}" opacity="{o}" fill="{c}"/>' for k,o in [(3,.09),(1.8,.2),(1,1)])
def save(name,s):
 s+='</svg>'
 ElementTree.fromstring(s)
 (assets/(name+'.svg')).write_text(s,encoding='utf8')

def fetch():
    query = "query { user(login: \"oli603\") { contributionsCollection { contributionCalendar { weeks { contributionDays { date contributionCount } } } } } }"
    request = Request("https://api.github.com/graphql", json.dumps({"query":query}).encode(),
                      {"Authorization":"Bearer "+os.environ["GH_TOKEN"], "Content-Type":"application/json","User-Agent":"oli603-profile"})
    with urlopen(request,timeout=45) as response:
        return json.load(response)

data=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")) if len(sys.argv)>1 else fetch()
if data.get("errors"):
    raise ValueError("GitHub could not return the contribution calendar")
weeks=data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
days=[d for w in weeks for d in w["contributionDays"]][-7:]
dates=[date.fromisoformat(d["date"]) for d in days]
if len(days)!=7 or any(b-a!=timedelta(days=1) for a,b in zip(dates,dates[1:])):
    raise ValueError("Expected seven consecutive days")
v=[d["contributionCount"] for d in days]
if any(type(n)!=int or n<0 for n in v):
    raise ValueError("Invalid contribution count")
span=dates[0].strftime("%d %b %Y" if dates[0].year!=dates[-1].year else "%d %b")+" – "+dates[-1].strftime("%d %b %Y")
print(span,v,sum(v))
s=start(1080,420,"70%")
s+=tag(35,46,"GITHUB   /   "+span.upper(),muted,18)+t(1044,49,f"{sum(v):,} contribution"+("" if sum(v)==1 else "s"),29,lime,700,-.7,"end")
s+="""<style>
@keyframes rise {0%,4% {transform:translateY(205px)} 20%,88% {transform:translateY(0)} 100% {transform:translateY(205px)}}
@keyframes readout {0%,12%,98%,100% {opacity:0} 22%,87% {opacity:1}}
@keyframes scan {from {transform:translateX(0)} to {transform:translateX(968px)}}
@media (prefers-reduced-motion:no-preference){
.column{animation:rise 10s cubic-bezier(.22,.69,.34,1) infinite both}
.count{animation:readout 10s ease infinite both}
.scan{animation:scan 5s ease-in-out infinite alternate}
}
</style>"""
s+='<defs><linearGradient id="face" x2="0%" y2="100%"><stop stop-color="#ba93ff"/><stop offset="1" stop-color="#503196"/></linearGradient><linearGradient id="high" x2="0%" y2="100%"><stop stop-color="#dfff8f"/><stop offset="1" stop-color="#668b39"/></linearGradient></defs>'
for j in range(9):
 s+=f'<path d="M{26+j*10} {358-j*11}h968" stroke="#71619c" opacity=".6"/>'
for j in range(29):
 s+=f'<path d="M{26+j*34} 358l80 -88" stroke="#7763aa" opacity=".6"/>'
for i,(n,d) in enumerate(zip(v,days)):
 x=107+i*144
 h=round(189*n/max(1,max(v)))
 y=331-h
 peak=n>0 and n==max(v)
 col=lime if peak else '#d8caff'

 delay=f"{i*.16}s"
 s+=f'<clipPath id="floor{i}"><path d="M-46 -300H78V-35H76L44 0H-46Z"/></clipPath>'
 s+=f'<g transform="translate({x} 331)"><g clip-path="url(#floor{i})"><g class="column" style="animation-delay:{delay}"><g transform="translate(0 {-h})">'
 s+=f'<path d="M-44 0h88v{h}h-88Z" fill="url(#{"high" if peak else "face"})"/><path d="M44 0l32 -35v{h}l-32 35Z" fill="{"#67853d" if peak else "#4b308a"}" stroke="{col}" stroke-opacity=".6"/><path d="M-44 0l32 -35h88L44 0Z" fill="{col}" stroke="white" stroke-width="1.4"/>'
 for k in range(12,h,12):
    s+=f'<path d="M-44 {k}h88l32 -35" fill="none" stroke="#18112c" opacity=".4"/>'

 s+='</g></g></g></g>'
 s+=f'<g class="count" style="animation-delay:{delay}">'+t(x+16,y-50,n,27,col,700,0,'middle')+'</g>'
 s+=tag(x,393,dates[i].strftime('%a').upper(),white,19,'middle')
s+='<path d="M26 358H994l80 -88" stroke="#b79bff" fill="none"/><g class="scan">'+dot(26,358,4)+'</g>'
save("signal",s)
