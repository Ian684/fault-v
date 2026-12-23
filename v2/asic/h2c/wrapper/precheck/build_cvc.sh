#!/usr/bin/env bash
# build_cvc.sh <cvc-1.1.7.tar.gz>: cvc_rv 1.1.7 (GPL-3.0, https://github.com/d-m-bailey/cvc, tag v1.1.7, the version of ChipFoundry's Dockerfile)
# into ~/fv2_asic/cvc/bin, without sudo. Run in WSL. Used by precheck.sh for the OEB check and the electrical rule check; nothing of it is in this repo.
# The four Ubuntu packages with the build tools are only unpacked (apt-get download checks their hashes), nothing is installed. Compiled with the flags
# and the source list of cvc's own src/Makefile.am, but without autotools: config.h is only read by exitfail.c and obstack.c.
set -euo pipefail
want=3e2fc0c072ca7934ea3d4aa43a360df8e09a86458cb4d5f87aa4d9050b1e3ad3
tar=$(realpath "$1"); echo "$want  $tar" | sha256sum -c --quiet
C=~/fv2_asic/cvc_src; t=$C/tools/usr; out=~/fv2_asic/cvc/bin; b=$(mktemp -d "$C/build.XXXX"); mkdir -p "$C/debs" "$C/tools" "$out"
if [ ! -x "$t/bin/bison" ]; then
  (cd "$C/debs" && apt-get download m4 bison flex libreadline-dev); for f in "$C"/debs/*.deb; do dpkg -x "$f" "$C/tools"; done
fi
tar -xzf "$tar" -C "$b" --strip-components=1; cd "$b/src"
export M4=$t/bin/m4 BISON_PKGDATADIR=$t/share/bison PATH=$t/bin:$PATH
bison -d -Wno-yacc -o cdlParser.cc cdlParser.yy; flex -o cdlScanner.cc cdlScanner.ll
printf '#define %s\n' '_GNU_SOURCE 1' 'HAVE_INTTYPES_H 1' 'HAVE_STDINT_H 1' 'HAVE_LIBINTL_H 1' 'STDC_HEADERS 1' 'PACKAGE "cvc_rv"' 'VERSION "1.1.7"' > config.h
sed -n '/^cvc_rv_SOURCES/,/^$/p' Makefile.am | tr -d '\\' | tr ' \t' '\n\n' | grep -E '\.(cc|c|C|cpp|yy|ll)$' | sed 's/\.[a-zA-Z]*$//' | sort -u > units.txt
compile() { local f; f=$(ls "$1".cc "$1".c "$1".C "$1".cpp 2>/dev/null | head -1)
  case $f in *.c) gcc -DHAVE_CONFIG_H -I. -I"$2/include" -O3 -w -c "$f" -o "$1.o";; *) g++ -DHAVE_CONFIG_H -I. -I"$2/include" -O3 -w -std=gnu++11 -c "$f" -o "$1.o";; esac; }
export -f compile; xargs -P "$(nproc)" -I{} bash -c 'compile {} "$0"' "$t" < units.txt
L=/usr/lib/x86_64-linux-gnu; g++ -static-libstdc++ -static-libgcc -o cvc_rv ./*.o -lz "$L/libreadline.so.8" "$L/libhistory.so.8" -lcurses 2> link.txt || { cat link.txt; exit 1; }
cp cvc_rv "$out/"; echo "$(wc -l < units.txt) units, $out/cvc_rv"; sha256sum "$out/cvc_rv"
