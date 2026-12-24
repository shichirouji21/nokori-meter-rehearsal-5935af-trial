#!/bin/bash
# The commands of RELINKING.md for Linux, as they stand in the archive of the public scratch release, with a changed GMP.
# usage: relink.sh REPOSITORY TAG OUT
set -euo pipefail
repository=$1; tag=$2; mkdir -p "$3"; out=$(cd "$3" && pwd)
case $repository in */nokori-meter-rehearsal-*) ;; *) echo "this is for the scratch repositories only"; exit 1;; esac
case $(uname -m) in x86_64) cpu=x64;; aarch64) cpu=arm64;; esac
work=$(mktemp -d "$HOME/observation.XXXXXX"); cd "$work"
archive=nokori-meter-$tag-linux-$cpu.tar.gz
curl -fsSLO "https://github.com/$repository/releases/download/$tag/$archive"
curl -fsSLO "https://github.com/$repository/releases/download/$tag/SHA256SUMS"
grep " $archive\$" SHA256SUMS | sha256sum -c -
mkdir unpacked && tar -xzf "$archive" -C unpacked
python3 - "$work/unpacked/licenses/RELINKING.md" "$work" <<'PY'
import re, sys
text = open(sys.argv[1], encoding="utf-8").read()
part = lambda a, b: re.findall(r"```bash\n(.*?)```", text[text.index(a):text.index(b)], re.S)
mac, linux = part("## macOS", "## Linux"), part("## Linux", "## Using the result")
assert (len(mac), len(linux)) == (2, 1), (len(mac), len(linux))
# "prepare and change the source as above, then": the first block of the part for macOS, and the one for Linux.
open(sys.argv[2] + "/prepare.sh", "w").write("set -e\n" + mac[0]); open(sys.argv[2] + "/build.sh", "w").write("set -e\n" + linux[0])
PY
echo "== before"; unpacked/bin/nokori --version
echo "== prepare, in $work/unpacked/licenses"; cat prepare.sh; (cd unpacked/licenses && bash "$work/prepare.sh")
cd ~/nokori-relink
echo "== the change"
cat >> gmp-*/mpn/generic/mul.c <<'C'

#include <unistd.h>
__attribute__((constructor)) static void changed_by_a_recipient(void)
{
    static const char said[] = "this GMP was changed by a recipient\n";
    if (write(2, said, sizeof said - 1) < 0) return;
}
C
echo "== build, in $PWD"; cat "$work/build.sh"; bash "$work/build.sh" 2>&1 | tail -40
echo "== the result, in its place"
ls -l out/nokori; file out/nokori
cp out/nokori "$work/unpacked/libexec/nokori-meter/nokori"
"$work/unpacked/bin/nokori" --version > "$out/after.txt" 2>&1; cat "$out/after.txt"
printf 'this GMP was changed by a recipient\nnokori %s\n' "${tag#v}" | cmp - "$out/after.txt"
echo "== what was fetched"; cat downloads/acquisitions.jsonl | cut -c1-200
cp out/build-info.json "$out/"
echo "end: the commands of RELINKING.md for Linux gave a program with the changed GMP"
