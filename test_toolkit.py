"""Offline checks for category inference, duplicate prevention and saved badges."""
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile

root = Path(__file__).resolve().parent
os.chdir(root)
t = runpy.run_path("toolkit.py")
env = t["discover"].__globals__
env["discovery_index"] = lambda: ({
    "exampleui": {"ExampleUI": {"frontend"}},
    "exampleml": {"ExampleML": {"machine learning"}},
    "exampledb": {"ExampleDB": {"database"}},
    "unclear": {"Unclear": {"library"}},
    "conflict": {"Conflict": {"server"}, "Conflict JS": {"ui"}},
}, {"Crystal"})
env["online_logo"] = lambda name: None
data = {"dependencies": dict.fromkeys(["example-ui","exampleml","exampledb","unclear",
                                      "conflict","@private/example-ui","not-in-index","react"],"1")}
hits = t["dependencies"]("package.json", json.dumps(data))
assert hits == {"ExampleUI","ExampleML","ExampleDB","React"}
assert t["discover"]("Crystal","language") == "Crystal"
assert t["dependencies"]("pubspec.yaml","name: exampledb\ndependencies:\n  exampleui: 1") == {"ExampleUI"}
with tempfile.TemporaryDirectory() as folder:
    shutil.copy("README.md",folder)
    shutil.copytree("assets/toolkit",Path(folder)/"assets/toolkit")
    os.chdir(folder)
    try:
        t["update"](hits)
        previous = Path("README.md").read_bytes()
        for name,group in [("ExampleUI","Frontend"),("ExampleDB","Data &amp; testing"),("ExampleML","AI &amp; data science")]:
            assert env["CATEGORIES"].pop(name) == group
            assert previous.count(f'alt="{name}"'.encode()) == 1
        t["update"](set())
        assert Path("README.md").read_bytes() == previous
    finally:
        os.chdir(root)
