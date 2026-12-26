import json, os, platform, shutil, statistics, subprocess, sys, time
from pathlib import Path
import psutil

ROOT = Path(__file__).resolve().parents[1]
PACKAGE, FILE = ROOT / "packages/LoomTelegram", ROOT / "packages/Loom/Sources/LoomCore/TextRollModel.swift"
WINDOWS = os.name == "nt"
WORK = Path("C:/b" if WINDOWS else "/tmp/b")
WORK.mkdir(exist_ok=True)
VARIANTS = {"index": [], "noindex": ["--disable-index-store"]}
FLAGS = ["--configuration", "debug", "--jobs", str(os.cpu_count()), "--manifest-cache", "none"] + (["-Xcxx", "-D_ALLOW_COMPILER_AND_STL_VERSION_MISMATCH"] if WINDOWS else [])
RESULTS = []


def long(path):
    return "\\\\?\\" + str(Path(path).resolve()) if WINDOWS else str(path)


def size(path):
    return sum(os.lstat(os.path.join(a, f)).st_size for a, _, fs in os.walk(long(path)) for f in fs) >> 20


def busy():
    now = psutil.cpu_times()
    return now.user + now.system + getattr(now, "nice", 0)


def build(kind, variant, pair):
    log = WORK / f"{kind}-{variant}-{pair}.log"
    before, start = busy(), time.time()
    with open(log, "w") as out:
        code = subprocess.run(["swift", "build", *FLAGS, *VARIANTS[variant], "--scratch-path", str(WORK / variant)], cwd=PACKAGE, stdout=out, stderr=subprocess.STDOUT).returncode
    one = dict(kind=kind, variant=variant, pair=pair, code=code, wall=round(time.time() - start, 1), cpu=round(busy() - before))
    RESULTS.append(one)
    print(json.dumps(one), flush=True)
    if code:
        print("\n".join(line[:400] for line in log.read_text(errors="replace").splitlines() if "rror" in line)[:3000], flush=True)
    return code


def order(pair):
    return list(VARIANTS)[:: 1 if pair % 2 == 0 else -1]


print(platform.platform(), os.cpu_count(), "cores", psutil.virtual_memory().total >> 30, "GB", flush=True)
subprocess.run(["swift", "--version"])
shutil.rmtree(long(WORK / "warmup"), ignore_errors=True)
VARIANTS["warmup"] = []
build("warmup", "warmup", 0)
del VARIANTS["warmup"]
shutil.rmtree(long(WORK / "warmup"), ignore_errors=True)
for pair in range(int(sys.argv[1])):
    for variant in order(pair):
        shutil.rmtree(long(WORK / variant), ignore_errors=True)
        build("clean", variant, pair)
print("size", {variant: size(WORK / variant) for variant in VARIANTS}, flush=True)
original = FILE.read_bytes()
for pair in range(-1, int(sys.argv[2])):
    for variant in order(pair):
        FILE.write_bytes(original + f"\nprivate func buildSpeedProbe() -> Int {{\n    {pair + 10}\n}}\n".encode())
        build("body" if pair >= 0 else "body-warmup", variant, pair)
FILE.write_bytes(original)
for kind in ("clean", "body"):
    for variant in VARIANTS:
        good = [one for one in RESULTS if (one["kind"], one["variant"], one["code"]) == (kind, variant, 0)]
        failed = sum(one["code"] != 0 for one in RESULTS if (one["kind"], one["variant"]) == (kind, variant))
        if good:
            print("RESULT", kind, variant, *(f"{key} {statistics.median(one[key] for one in good)} ({min(one[key] for one in good)}-{max(one[key] for one in good)})" for key in ("wall", "cpu")), "runs", len(good), "failed", failed, flush=True)
