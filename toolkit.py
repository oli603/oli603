"""Add recognized technologies from GitHub. Never execute project files."""
from functools import lru_cache
from http.client import HTTPException
from urllib.request import urlopen
import xml.etree.ElementTree as ET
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

# Public catalogs are fetched wholesale. Only public catalog titles can become
# new badges. A missing catalog must not remove previously published badges.
def public_data(path):
    try:
        with urlopen("https://raw.githubusercontent.com/"+path, timeout=25) as response:
            return response.read(8_000_000).decode("utf-8")
    except (OSError, UnicodeError, HTTPException):
        print("Catalog unavailable:",path.split("/")[0])
        return ""


def normalized(name):
    return re.sub("[^a-z0-9]", "",name.lower().replace("+","plus").replace("#","sharp"))


def valid_title(title):
    return bool(re.fullmatch(r"[A-Za-z0-9.][A-Za-z0-9. +#_-]{0,27}",title) and normalized(title))


@lru_cache(maxsize=1)
def discovery_index():
    def entries(path):
        try:
            values=json.loads(public_data(path))
            return [x for x in values if isinstance(x,dict)]
        except (ValueError,TypeError):
            return []
    tech=entries("devicons/devicon/master/devicon.json")
    labels=entries("simple-icons/simple-icons/develop/data/simple-icons.json")
    titles={}
    for row in labels:
        label=row.get("title","")
        if valid_title(label):
            titles.setdefault(normalized(label),set()).add(label)
    languages=public_data("github-linguist/linguist/main/lib/linguist/languages.yml")
    programming={x for x in re.findall(r"(?m)^([^ #\n][^:\n]*):\n  type: programming\s*$",languages)
                 if valid_title(x)}
    index={}
    for entry in tech:
        slug=entry.get("name","")
        if not valid_title(slug):
            continue
        label=next(iter(titles[normalized(slug)])) if len(titles.get(normalized(slug),()))==1 else slug.capitalize()
        tags={x.lower().replace("-"," ") for x in entry.get("tags",[]) if isinstance(x,str)}
        for alias in [slug,*entry.get("altnames",[])]:
            if isinstance(alias,str) and valid_title(alias):
                index.setdefault(normalized(alias),{})[label]=tags
    print("Discovery catalog:",len(index),"technology keys,",len(programming),"languages")
    return index,programming


def infer_group(tags, manifest):
    rules=[
        ("AI &amp; data science","machine learning|deep learning|data science|data analysis|ai|artificial intelligence|computer vision|visualization|plotting|nlp|neural network|math"),
        ("Data &amp; testing","database|storage|sql|nosql|orm|testing|test|unit testing|e2e|data|cache|database management"),
        ("Mobile","mobile|android|ios|react native|flutter|mobile development"),
        ("Frontend","frontend|front end|ui|css|html|design|web components|react|vuejs library|static site generator|browser|animation|web design"),
        ("Development","linter|build|compiler|documentation|package|package manager|ide|devops|deployment|ci|cd|code quality|editor|transpiler|bundler|version control|formatter|automation|container"),
        ("Backend","backend|back end|server|api|http|websockets|networking|server side|microservices|web server|runtime|cloud|nodejs"),
    ]
    for category,keywords in rules:
        if tags.intersection(keywords.split("|")):
            return category
    if "framework" in tags and tags & {"java","php","ruby","go","rust","python"}:
        return "Backend"
    if "framework" in tags and manifest=="pubspec.yaml":
        return "Mobile"
    return None


def discover(key, manifest):
    if not isinstance(key,str) or not key:
        return None
    if key.lower() in PACKAGES:
        return PACKAGES[key.lower()]
    index,programming=discovery_index()
    if manifest=="language":
        if key not in programming:
            return None
        label,group=key,"Languages"
    else:
        # No fuzzy matching, substrings or guesses based on a private scope.
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,60}",key):
            return None
        candidates=index.get(normalized(key),{})
        if len(candidates)!=1:
            return None
        label,tags=next(iter(candidates.items()))
        group=infer_group(tags,manifest)
        if not group:
            return None
    canonical=normalized(label)
    for known in CATEGORIES:
        if normalized(known)==canonical:
            return known
    CATEGORIES[label]=group
    return label


def dependencies(name, text):
    if name in ("package.json","composer.json"):
        obj=json.loads(text)
        keys=[k for group in ("dependencies","devDependencies","require","require-dev")
              for k in obj.get(group,{})]
    elif name=="pubspec.yaml":
        keys=[]
        active=False
        indent=None
        for line in text.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line[0].isspace():
                active=line.split(":")[0] in ("dependencies","dev_dependencies")
                indent=None
            elif active:
                depth=len(line)-len(line.lstrip())
                if indent is None:
                    indent=depth
                if depth==indent:
                    keys.append(line.strip().split(":")[0])
    elif name=="pom.xml":
        keys=re.findall(r"<artifactId>\s*([^<\s]+)",text)
    elif name in ("pyproject.toml","Cargo.toml"):
        import tomllib
        obj=tomllib.loads(text)
        keys=list(obj.get("dependencies",{}))+list(obj.get("tool",{}).get("poetry",{}).get("dependencies",{}))
        keys+=[re.split(r"[\s<>=!~\[]",d)[0] for d in obj.get("project",{}).get("dependencies",[])]
    else:
        keys=re.findall(r"(?m)^\s*([\w.-]+)(?=\s*(?:[:<>=!~\[]|$))",text)
    return {hit for k in keys if (hit:=discover(k,name))}

def scan(repo):
    base="repos/"+repo["full_name"]
    branch=quote(repo["default_branch"],safe="")
    if not api(base+"/commits?author="+OWNER+"&per_page=1&sha="+branch):
        return set()
    tree=api(base+"/git/trees/"+branch+"?recursive=1")
    primary=repo["language"]
    language=primary if primary in LANG else discover(primary,"language")
    found={language} if language else set()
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


# Download entire public catalogs so no project or dependency names leave GitHub.
SOURCES = ("simple-icons", "devicon-plain", "devicon", "material-icon-theme")
ALIASES = {"React Native":"react", "C++":"cplusplus", "C#":"csharp",
           "Vue":"vuedotjs", "Three.js":"threedotjs", "Maven":"apachemaven",
           "GDScript":"godotengine", "Jupyter Notebook":"jupyter",
           "Shell":"gnubash", "Rails":"rubyonrails", "HTML":"html5"}

@lru_cache(maxsize=None)
def catalog(source):
    url = f"https://raw.githubusercontent.com/iconify/icon-sets/master/json/{source}.json"
    try:
        with urlopen(url, timeout=20) as response:
            data = json.loads(response.read(24_000_000))
        if data["prefix"] == source and isinstance(data["icons"], dict):
            return data
    except (OSError, ValueError, KeyError, TypeError, HTTPException):
        print("Unable to read", source, "this run")
    return {"icons": {}}


def vector(data, icon):
    # Rebuild only plain geometry. Never embed arbitrary remote SVG markup.
    width = icon.get("width", data.get("width", 16))
    height = icon.get("height", data.get("height", 16))
    if any(type(n) is not int or not 1 <= n <= 4096 for n in (width, height)):
        return None
    body = icon["body"]
    if len(body) > 120000 or "<!" in body or "<?" in body:
        return None
    root = ET.fromstring("<g>"+body+"</g>")
    if not len(root):
        return None
    for element in root.iter():
        if element.tag not in {"g","path","rect","circle","ellipse","polygon","polyline","line"}:
            return None
        if (element.text or "").strip() or (element.tail or "").strip():
            return None
        for key, value in element.attrib.items():
            if key in {"fill","stroke"}:
                if not re.fullmatch(r"currentColor|none|#[0-9a-fA-F]{3,8}",value):
                    return None
            elif key in {"fill-rule","clip-rule","stroke-linecap","stroke-linejoin"}:
                if value not in {"nonzero","evenodd","round","square","bevel","butt","miter"}:
                    return None
            elif key in {"d","points","x","y","width","height","r","rx","ry","cx","cy",
                         "x1","x2","y1","y2","opacity","stroke-width","fill-opacity","stroke-opacity"}:
                if not re.fullmatch(r"[MmZzLlHhVvCcSsQqTtAaEe0-9., +\t\r\n-]+",value):
                    return None
            else:
                return None
    return f'<svg width="32" height="32" viewBox="0 0 {width} {height}">'+ET.tostring(root,encoding="unicode")+"</svg>"


def online_logo(name):
    slug = re.sub("[^a-z0-9]+","-",name.lower()).strip("-")
    keys = [ALIASES[name]] if name in ALIASES else [slug, slug.replace("-","")]
    for source in SOURCES:
        data = catalog(source)
        for key in keys:
            icon = data["icons"].get(key)
            if not icon:
                continue
            try:
                logo = vector(data, icon)
            except (ET.ParseError, KeyError, ValueError, TypeError):
                continue
            if logo:
                return f"<!-- online-logo: {source}/{key} -->"+logo
    return None


def badge(name):
    color = COLORS[list(GROUPS).index(CATEGORIES[name])]
    # A neutral code symbol is reserved for packages without a bundled logo.
    mark = ICONS.get(name) or online_logo(name) or ('<path d="M10 7L2 16l8 9M22 7l8 9-8 9M19 3l-6 26" stroke="currentColor" fill="none" stroke-width="3"/>')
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
                if group not in rows or not valid_title(name):
                    raise ValueError("Unrecognized saved toolkit row")
                CATEGORIES.setdefault(name,group)
                extra.add(name)
            else:
                rows[group].append((src, name))
                existing.add(name)
    if not existing or not extra <= CATEGORIES.keys():
        raise ValueError("Check toolkit categories before regenerating")
    used = {normalized(n) for n in existing | extra}
    additions = set()
    for candidate in sorted(found & CATEGORIES.keys()):
        if normalized(candidate) not in used:
            used.add(normalized(candidate))
            additions.add(candidate)
    for name in sorted(extra | additions, key=str.lower):
        slug = name.lower().replace("+","plus").replace("#","sharp")
        file = Path("assets/toolkit/auto-"+re.sub("[^a-z0-9]+","-",slug)+".svg")
        cached = file.is_file() and "<!-- online-logo: " in file.read_text(encoding="utf8")
        if name in ICONS or not cached:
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
