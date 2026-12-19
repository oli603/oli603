"""Add recognized technologies from GitHub. Never execute project files."""
import base64
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from xml.sax.saxutils import escape

OWNER = "oli603"
LANG = {"Go","Rust","Ruby","PHP","Swift","Kotlin","C","C++","C#","Scala","Elixir","Lua","R","Vue","Svelte","HTML","CSS","Java","JavaScript","TypeScript","Python","Dart","Haskell","Zig","Julia","Solidity","Shell","PowerShell","Objective-C","GDScript","Jupyter Notebook"}
PACKAGES = {
    "vue":"Vue", "nuxt":"Nuxt", "svelte":"Svelte", "@sveltejs/kit":"SvelteKit",
    "@angular/core":"Angular", "astro":"Astro", "react-native":"React Native",
    "expo":"Expo", "electron":"Electron", "three":"Three.js", "gsap":"GSAP",
    "zustand":"Zustand", "redux":"Redux", "@reduxjs/toolkit":"Redux",
    "@supabase/supabase-js":"Supabase", "supabase":"Supabase",
    "mongoose":"MongoDB", "mongodb":"MongoDB", "pymongo":"MongoDB",
    "mysql2":"MySQL", "mysql-connector-j":"MySQL", "mysql-connector-java":"MySQL",
    "redis":"Redis", "ioredis":"Redis", "graphql":"GraphQL", "drizzle-orm":"Drizzle",
    "sqlite3":"SQLite", "better-sqlite3":"SQLite", "sqflite":"SQLite",
    "fastify":"Fastify", "hono":"Hono", "jest":"Jest", "cypress":"Cypress",
    "pytest":"pytest", "pandas":"pandas", "numpy":"NumPy", "django":"Django",
    "flask":"Flask", "fastapi":"FastAPI", "torch":"PyTorch", "tensorflow":"TensorFlow",
    "scikit-learn":"scikit-learn", "langchain":"LangChain", "sqlalchemy":"SQLAlchemy",
    "spring-boot-starter-web":"Spring Boot", "supabase_flutter":"Supabase",
    "flutter_riverpod":"Riverpod", "flutter_bloc":"BLoC", "dio":"Dio",
    "gin":"Gin", "axum":"Axum", "rails":"Rails", "laravel/framework":"Laravel",
    "next":"Next.js","react":"React","tailwindcss":"Tailwind CSS","prisma":"Prisma",
    "express":"Express","vite":"Vite","pg":"PostgreSQL","@nestjs/core":"NestJS",
    "vitest":"Vitest","@playwright/test":"Playwright","socket.io":"Socket.IO",
}
FILES = {"pom.xml":"Maven", "build.gradle":"Gradle", "build.gradle.kts":"Gradle",
         "Dockerfile":"Docker", "go.mod":"Go", "Cargo.toml":"Rust", "Gemfile":"Ruby",
         "composer.json":"PHP", "tsconfig.json":"TypeScript", "pubspec.yaml":"Dart"}
MANIFESTS = {"package.json","composer.json","requirements.txt","pyproject.toml","pubspec.yaml","pom.xml","Cargo.toml"}
SKIP = {"node_modules","dist","vendor","target","build",".next","generated","Pods","examples","fixtures"}

def api(path):
    return json.loads(subprocess.check_output(["gh","api",path],timeout=45,stderr=subprocess.PIPE))

def dependencies(name, text):
    if name in ("package.json","composer.json"):
        obj=json.loads(text)
        keys=[k for group in ("dependencies","devDependencies","require","require-dev")
              for k in obj.get(group,{})]
    elif name=="pom.xml":
        keys=re.findall(r"<artifactId>\s*([^<\s]+)",text)
    elif name in ("pyproject.toml","Cargo.toml"):
        import tomllib
        obj=tomllib.loads(text)
        keys=list(obj.get("dependencies",{}))+list(obj.get("tool",{}).get("poetry",{}).get("dependencies",{}))
        keys+=[re.split(r"[\s<>=!~\[]",d)[0] for d in obj.get("project",{}).get("dependencies",[])]
    else:
        keys=re.findall(r"(?m)^\s*([\w.-]+)(?=\s*(?:[:<>=!~\[]|$))",text)
    return {PACKAGES[k.lower()] for k in keys if k.lower() in PACKAGES}

def scan(repo):
    base="repos/"+repo["full_name"]
    branch=quote(repo["default_branch"],safe="")
    if not api(base+"/commits?author="+OWNER+"&per_page=1&sha="+branch):
        return set()
    tree=api(base+"/git/trees/"+branch+"?recursive=1")
    found={repo["language"]} & LANG
    for item in tree["tree"]:
        p=PurePosixPath(item["path"])
        if item["type"]!="blob" or SKIP.intersection(p.parts):
            continue
        if p.name in FILES and not ({"ios","android","macos"} & set(p.parts)):
            found.add(FILES[p.name])
        if p.name in MANIFESTS and item.get("size",0)<250000:
            data=api(base+"/git/blobs/"+item["sha"])
            try:
                found.update(dependencies(p.name,base64.b64decode(data["content"]).decode("utf-8-sig")))
            except (ValueError,TypeError,AttributeError):
                print("Skipped a malformed manifest.")
    return found

def collect(private=False):
    found=set()
    for page in range(1,101):
        endpoint="user/repos?visibility=private" if private else "users/"+OWNER+"/repos?type=owner"
        batch=api(endpoint+f"&per_page=100&page={page}")
        for repo in batch:
            if repo["fork"] or repo["archived"] or not repo["size"] or repo["name"]==OWNER:
                continue
            if bool(repo["private"])!=private:
                continue
            try:
                found.update(scan(repo))
            except subprocess.CalledProcessError as err:
                if b"HTTP 409" not in err.stderr:
                    raise
        if len(batch)<100:
            return found
    raise RuntimeError("Repository pagination limit reached")

GROUPS = {
    "Mobile": {"Expo","React Native","Riverpod","BLoC","Dio","Dart"},
    "Languages": LANG - {"Dart","Vue","Svelte","HTML","CSS","Jupyter Notebook"},
    "Frontend": {"Angular","Astro","Electron","GSAP","Redux","Svelte","SvelteKit",
                 "Three.js","Vue","Zustand","Nuxt","HTML","CSS","React","Next.js","Vite","Tailwind CSS"},
    "Backend": {"Axum","Django","FastAPI","Fastify","Flask","Gin","GraphQL","Hono","Laravel",
                "Rails","Spring Boot","NestJS","Socket.IO","Express"},
    "Data &amp; testing": {"Cypress","Drizzle","Jest","MongoDB","MySQL","Redis","SQLAlchemy",
                "SQLite","Supabase","pytest","Playwright","Vitest","PostgreSQL","Prisma"},
    "AI &amp; data science": {"Jupyter Notebook","LangChain","NumPy","PyTorch","TensorFlow","pandas","scikit-learn"},
    "Development": {"Maven","Gradle","Docker"},
}
COLORS = ["#dcff83","#c5a9ff","#83e6ff","#dcff83","#c5a9ff","#dcff83","#83e6ff"]
ICONS = json.loads(Path("toolkit-icons.json").read_text(encoding="utf8"))
CATEGORIES = {n:g for g,items in GROUPS.items() for n in items}
assert (LANG | set(PACKAGES.values()) | set(FILES.values())) <= CATEGORIES.keys()


def badge(name):
    color = COLORS[list(GROUPS).index(CATEGORIES[name])]
    # A neutral code symbol is reserved for packages without a bundled logo.
    mark = ICONS.get(name, '<path d="M10 7L2 16l8 9M22 7l8 9-8 9M19 3l-6 26" stroke="currentColor" fill="none" stroke-width="3"/>')
    delay = sum(map(ord,name)) % 47 / 10
    size = min(18, 188 // len(name))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="180" height="58" viewBox="0 0 180 58">
 <defs><filter id="blur" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="4"/></filter></defs>
 <style>
 @keyframes float {{50% {{transform:translateY(-2.4px)}}}}
 @keyframes pulse {{0%,100% {{opacity:.18}} 50% {{opacity:.53}}}}
 @media (prefers-reduced-motion:no-preference) {{
 .icon {{animation:float 5s ease-in-out -{delay}s infinite}}
 .glow {{animation:pulse 5s ease-in-out -{delay}s infinite}}
 }}
 </style>
 <rect x="1" y="1" width="178" height="56" rx="12" fill="#1c172d" stroke="{color}" stroke-opacity=".32"/>
 <g transform="translate(13 14)" color="{color}" fill="{color}">
 <g class="icon"><circle class="glow" cx="16" cy="16" r="13" filter="url(#blur)" opacity=".26"/>{mark}</g></g>
 <text x="57" y="35" font-family="Arial,Helvetica,sans-serif" font-size="{size}" font-weight="600" fill="#f6f4ff">{escape(name)}</text>
</svg>
"""


def update(found):
    readme = Path("README.md")
    body = readme.read_text(encoding="utf8")
    start, end = "<!-- toolkit:auto -->", "<!-- /toolkit:auto -->"
    before, tail = body.split(start)
    old, after = tail.split(end)
    rows = {group: [] for group in GROUPS}
    extra = set()
    existing = set()
    for group, block in re.findall(r"<p><strong>(.*?)</strong></p>\s*<p>(.*?)</p>", old, re.S):
        for src, name in re.findall(r'<img src="assets/toolkit/([\w.-]+)" width="158" alt="([^"]+)"', block):
            if src.startswith("auto-"):
                extra.add(name)
            else:
                rows[group].append((src, name))
                existing.add(name)
    if not existing or not extra <= CATEGORIES.keys():
        raise ValueError("Check toolkit categories before regenerating")
    additions = (found & CATEGORIES.keys()) - existing - extra
    for name in sorted(extra | additions, key=str.lower):
        slug = name.lower().replace("+","plus").replace("#","sharp")
        file = Path("assets/toolkit/auto-"+re.sub("[^a-z0-9]+","-",slug)+".svg")
        file.write_text(badge(name), encoding="utf8")
        rows[CATEGORIES[name]].append((file.name,name))
    sections = []
    for group, items in rows.items():
        if items:
            lines = [f'  <img src="assets/toolkit/{src}" width="158" alt="{name}" />' for src,name in items]
            sections.append(f"<p><strong>{group}</strong></p>\n<p>\n"+"\n".join(lines)+"\n</p>")
    block = "\n"+"\n\n".join(sections)+"\n"
    readme.write_text(before+start+block+end+after,encoding="utf8")
    print("New badges:", sorted(additions))


if __name__=="__main__":
    update(collect("--private" in sys.argv))
