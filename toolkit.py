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

def badge(name):
    template=Path("assets/toolkit/react.svg").read_text(encoding="utf8")
    initials={"C++":"C++","C#":"C#","PostgreSQL":"PG","React Native":"RN","Spring Boot":"SB",
              "FastAPI":"FA","TypeScript":"TS","MySQL":"MY","MongoDB":"MG"}.get(name,name[:2].upper())
    size=min(18,185//len(name))
    mark=f'<text x="16" y="22" text-anchor="middle" font-family="monospace" font-size="{15 if len(initials)>2 else 19}" font-weight="bold">{escape(initials)}</text>'
    return template.split('opacity=".26"/>')[0]+'opacity=".26"/>'+mark+'</g></g>'+f'<text x="57" y="35" font-family="Arial,Helvetica,sans-serif" font-size="{size}" font-weight="600" fill="#f6f4ff">{escape(name)}</text></svg>'

def update(found):
    readme=Path("README.md")
    body=readme.read_text(encoding="utf8")
    start,end="<!-- toolkit:auto -->","<!-- /toolkit:auto -->"
    before,tail=body.split(start)
    old,after=tail.split(end)
    names=lambda s:set(re.findall(r'assets/toolkit/[^"]+" width="158" alt="([^"]+)"',s))
    allowed=LANG|set(PACKAGES.values())|set(FILES.values())
    extra=((names(old)|found)&allowed)-names(before)
    lines=[]
    for name in sorted(extra,key=str.lower):
        slug=name.lower().replace("+","plus").replace("#","sharp")
        file=Path("assets/toolkit/auto-"+re.sub("[^a-z0-9]+","-",slug)+".svg")
        file.write_text(badge(name),encoding="utf8")
        lines.append(f'  <img src="{file.as_posix()}" width="158" alt="{name}" />')
    block="\n"
    if lines:
        block+='<p><strong>More tools from my projects</strong></p>\n<p>\n'+"\n".join(lines)+"\n</p>\n"
    readme.write_text(before+start+block+end+after,encoding="utf8")
    print("New badges:", sorted(extra-names(old)))

if __name__=="__main__":
    update(collect("--private" in sys.argv))
