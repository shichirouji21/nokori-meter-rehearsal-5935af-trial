"""What a Mac with an Intel processor gets from the documented commands when the newest release has no archive for it.
Runs only in a scratch repository. Nothing that is no macOS x86-64 program is started; if one is installed, this ends at
once with status 3 and says so.

usage: intel.py CHECKOUT REPOSITORY MISE OUT [CPU]"""

import json
import os
import re
import subprocess
import sys

checkout, repository, mise, out = sys.argv[1:5]
CPU = sys.argv[5] if len(sys.argv) > 5 else "x86_64"
sys.path.insert(0, os.path.join(checkout, ".github/scripts/release"))
import documented  # noqa: E402
import package  # noqa: E402

LIFTED = {"MISE_MINIMUM_RELEASE_AGE": "0s"}
VERSION, OLD = package.declared_version(checkout), "1.0.0"
if repository == documented.REPOSITORY or "rehearsal" not in repository:
    sys.exit("this is for the scratch repositories only")
os.makedirs(out)
log, results = open(os.path.join(out, "log.txt"), "w", encoding="utf-8"), []


def say(text):
    print(text, flush=True)
    log.write(text + "\n")
    log.flush()


def blocks(where):
    with open(os.path.join(checkout, where[0]), encoding="utf-8") as f:
        return [documented.for_repository(b, repository) if documented.REPOSITORY in b else b for b in documented.commands(f.read(), where[1])]


def run(command, home, more=(), path=""):
    env = dict({"HOME": home, "PATH": path + os.path.dirname(mise) + ":/usr/bin:/bin:/usr/sbin:/sbin", "NO_COLOR": "1", "CLAUDE_SECURESTORAGE_CONFIG_DIR": ""}, **dict(more))
    here = os.path.join(home, "here")
    os.makedirs(here, exist_ok=True)
    p = subprocess.run(["/bin/bash", "-c", command], cwd=here, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def programs(home):
    """Every program below HOME, with what `file` says. Mise itself is not below it."""
    found = {}
    for base, _dirs, files in os.walk(home):
        for name in files:
            path = os.path.join(base, name)
            if os.path.islink(path):
                continue
            with open(path, "rb") as f:
                head = f.read(4)
            if head in (b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe") or head[:2] == b"MZ":
                found[path[len(home) + 1:]] = subprocess.run(["file", "-b", path], stdout=subprocess.PIPE).stdout.decode().strip().split("\n")[0]
    return found


def look(name, home, command, status, output):
    _status, listed = run("mise ls --json 2>/dev/null", home)
    there = programs(home)
    strange = {p: w for p, w in there.items() if not re.fullmatch(r"Mach-O 64-bit executable %s" % CPU, w)}
    try:
        tools = {k: [(v["version"], v["installed"]) for v in vs] for k, vs in json.loads(listed).items()}
    except (ValueError, KeyError, TypeError, AttributeError):
        tools = listed[-400:]
    result = {"route": name, "command": command.strip(), "exit status": status, "mise ls": tools, "programs": there, "archives named": sorted(set(re.findall(r"nokori-meter-v[\w.-]+?\.tar\.gz", output)))}
    results.append(result)
    say("== %s\n$ %s\n%s\nexit status %d\n%s" % (name, command.strip(), output.rstrip()[-3000:], status, json.dumps(result, indent=1)))
    if strange:
        result["STOP"] = strange
        finish("STOP: installed, and no macOS %s program: %s. Nothing of it was started" % (CPU, strange), 3)
    launchers = [p for p in there if p.endswith("/bin/nokori")]
    for p in launchers:
        code, said = run("'%s' --version" % os.path.join(home, p), home)
        result.setdefault("starts", {})[p] = [code, said.strip()]
        say("starts: %s -> %d %s" % (p, code, said.strip()))


def finish(text, code):
    say(text)
    with open(os.path.join(out, "observation.json"), "w", encoding="utf-8") as f:
        json.dump({"repository": repository, "cpu": CPU, "version": VERSION, "routes": results, "end": text}, f, indent=1)
    sys.exit(code)


def home(name):
    path = os.path.join(os.path.realpath(out), "homes", name)
    os.makedirs(path)
    return path


say("uname: %s; %s" % (os.uname().machine, run("mise --version; sw_vers", home("about"))[1].strip()))
unpinned, = blocks(documented.UNPINNED)
pinned, = blocks(documented.PINNED)
first = home("written")
for name, where, command, more in (
        ("without a version, as written", first, unpinned, {}),
        ("upgrade of what that installed, as mise does it", first, "mise upgrade", {}),
        ("upgrade of the same, limit lifted", first, "mise upgrade", LIFTED),
        ("without a version, limit lifted", home("lifted"), unpinned, LIFTED),
        ("version %s" % VERSION, home("new"), pinned, {}),
        ("version %s" % OLD, home("old"), pinned.replace("@" + VERSION, "@" + OLD), {})):
    status, output = run(command, where, more)
    look(name + (" (MISE_MINIMUM_RELEASE_AGE=0s)" if more else ""), where, command, status, output)
hand = home("by-hand")
get = blocks(documented.BY_HAND)[0]
status, output = run(get, hand)
look("by hand, the first block of the guide", hand, get, status, output)
result = results[-1]
result["files left"] = {n: os.path.getsize(os.path.join(hand, "here", n)) for n in sorted(os.listdir(os.path.join(hand, "here")))}
say("files left by the first block: %s" % result["files left"])
finish("end: every route was observed, and nothing else than macOS %s programs was installed" % CPU, 0)
