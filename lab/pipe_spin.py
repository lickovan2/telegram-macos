import glob, json, os, shutil, statistics, subprocess, sys, time
from pathlib import Path
import psutil

ROOT, WORK = Path(__file__).resolve().parents[1], Path("C:/b")
PACKAGE, FILE = ROOT / "packages/LoomTelegram", ROOT / "packages/Loom/Sources/LoomCore/TextRollModel.swift"
WORK.mkdir(exist_ok=True)
FLAGS = ["--configuration", "debug", "--jobs", str(os.cpu_count()), "--manifest-cache", "none", "-Xcxx", "-D_ALLOW_COMPILER_AND_STL_VERSION_MISMATCH", "--scratch-path", "C:\\b\\s"]
SWIFT = Path(os.environ["SDKROOT"]).parents[5]
PLACES = [path for path in SWIFT.rglob("dispatch.dll") if "usr\\bin" in str(path) and "x86_64" not in str(path)]
RESULTS = []
print(os.cpu_count(), "cores", PLACES, flush=True)
libraries = {"stock": WORK / "stock.dll", "rebuilt": Path("C:/d/rebuilt/dispatch.dll"), "patched": Path("C:/d/patched/dispatch.dll")}
shutil.copy2(next(path for path in PLACES if "Toolchains" in str(path)), libraries["stock"])
print({name: path.stat().st_size for name, path in libraries.items()}, flush=True)


def busy():
    now = psutil.cpu_times()
    return now.user + now.system


def build(kind, library):
    for place in PLACES:
        for _ in range(20):
            try:
                shutil.copy2(libraries[library], place)
                break
            except PermissionError:
                time.sleep(0.5)
    assert all(place.stat().st_size == libraries[library].stat().st_size for place in PLACES)
    before, start = busy(), time.time()
    with open(WORK / f"{kind}-{library}-{len(RESULTS)}.log", "w") as out:
        process = subprocess.Popen(["swift", "build", *FLAGS], cwd=PACKAGE, stdout=out, stderr=subprocess.STDOUT)
        known, loaded = {}, set()
        while process.poll() is None:
            try:
                children = psutil.Process(process.pid).children(recursive=True)
            except psutil.Error:
                children = []
            for child in children:
                try:
                    if child.name().lower() == "swift-build.exe":
                        spent = child.cpu_times()
                        known[child.pid] = spent.user + spent.system
                        if time.time() - start < 5:
                            loaded.update(entry.path for entry in child.memory_maps() if entry.path.lower().endswith("\\dispatch.dll"))
                except (psutil.Error, OSError):
                    pass
            time.sleep(0.5)
            if time.time() - start > 1500:
                print("HUNG", kind, library, flush=True)
                subprocess.run(["taskkill", "/f", "/t", "/pid", str(process.pid)])
    one = dict(kind=kind, library=library, code=process.returncode, wall=round(time.time() - start, 1), cpu=round(busy() - before), swift_build=round(sum(known.values()), 1), loaded=[(path[-40:], os.path.getsize(path)) for path in sorted(loaded)])
    RESULTS.append(one)
    print(json.dumps(one), flush=True)


def edit(number):
    FILE.write_bytes(original + f"\nprivate func buildSpeedProbe() -> Int {{\n    {number}\n}}\n".encode())


original = FILE.read_bytes()
build("warmup", "stock")
for pair in range(5):
    for library in ("stock", "patched")[:: 1 if pair % 2 == 0 else -1]:
        shutil.rmtree("\\\\?\\C:\\b\\s", ignore_errors=True)
        build("clean", library)
edit(0)
build("warmup", "stock")
for turn in range(5):
    for number, library in enumerate(("stock", "patched")[:: 1 if turn % 2 == 0 else -1]):
        edit(10 * turn + number + 1)
        build("body", library)
for turn in range(5):
    for library in ("stock", "patched")[:: 1 if turn % 2 == 0 else -1]:
        build("noop", library)
FILE.write_bytes(original)
for kind in ("clean", "body", "noop"):
    for library in libraries:
        good = [one for one in RESULTS if (one["kind"], one["library"], one["code"]) == (kind, library, 0)]
        if good:
            print("RESULT", kind, library, *(f"{key} {statistics.median(one[key] for one in good)} ({min(one[key] for one in good)}-{max(one[key] for one in good)})" for key in ("wall", "cpu", "swift_build")), "runs", len(good), "failed", sum(one["code"] != 0 for one in RESULTS if (one["kind"], one["library"]) == (kind, library)), flush=True)
