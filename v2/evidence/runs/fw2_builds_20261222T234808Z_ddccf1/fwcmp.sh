# fwcmp.sh <dir with builds.tsv, old/, new/>: builds every row with both sources and compares the images
src=$1; w=$(mktemp -d /tmp/fwcmp.XXXX); export src w; cp -r $src/old $src/new $w/
one() { IFS=$'\t' read -r i d f <<< "$1"; for v in old new; do o=$w/$i/$v; mkdir -p $o; cp $src/$d/fv2_model.h $o/; bash $w/$v/build.sh $o "$f" > $o/log 2>&1 || echo "BUILD_FAIL" > $o/rc; done
 a=$(cat $w/$i/old/fw.imem.bin $w/$i/old/fw.data.bin 2>/dev/null | sha256sum | cut -c1-16); b=$(cat $w/$i/new/fw.imem.bin $w/$i/new/fw.data.bin 2>/dev/null | sha256sum | cut -c1-16)
 s=SAME; [ $a = $b ] || s=DIFF; [ -e $w/$i/old/rc ] && s=OLD_FAIL; [ -e $w/$i/new/rc ] && s=$s/NEW_FAIL; printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$s" "$d" "$f" $a $b "$(stat -c %s $w/$i/old/fw.imem.bin 2>/dev/null)>$(stat -c %s $w/$i/new/fw.imem.bin 2>/dev/null)"; }
export -f one; tr '\n' '\0' < $src/builds.tsv | xargs -0 -P 14 -I{} bash -c 'one "$1"' _ {} | sort > $src/result.tsv; cut -f1 $src/result.tsv | sort | uniq -c; rm -rf $w
