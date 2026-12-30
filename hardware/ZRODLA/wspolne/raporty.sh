#!/bin/sh
# ERC i DRC w KiCad 9 (chroot). Użycie: raporty.sh <katalog> <wyjście>
for p in $1/*/; do n=$(basename $p)
 chroot /opt/q kicad-cli sch erc --severity-all -o $2/$n-erc.rpt $p$n.kicad_sch >/dev/null 2>&1
 chroot /opt/q kicad-cli pcb drc --severity-all --schematic-parity -o $2/$n-drc.rpt $p$n.kicad_pcb >/dev/null 2>&1
 for t in erc drc; do echo "$n $t $(grep -A1 '^\[' $2/$n-$t.rpt | paste - - - 2>/dev/null | grep -o '^\[[a-z_]*\]\|; *\(error\|warning\)' | paste - - | sort | uniq -c | tr '\n' ' ')"; done
done
