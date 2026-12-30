#!/bin/sh
# ERC i DRC w KiCad 9 na prawdziwych ścieżkach (bez dowiązań). raport9.sh <płytka>...
F=/home/claude/fin2
for n in "$@"; do rm -f $F/rep/$n-*.rpt
 chroot /opt/q kicad-cli sch erc --severity-all -o $F/rep/$n-erc.rpt $F/k/$n/$n.kicad_sch >/dev/null 2>&1
 chroot /opt/q kicad-cli pcb drc --severity-all --schematic-parity -o $F/rep/$n-drc.rpt $F/k/$n/$n.kicad_pcb >/dev/null 2>&1
 for t in erc drc; do echo "$n $t: $(grep '^\[' $F/rep/$n-$t.rpt | cut -d] -f1 | sort | uniq -c | tr '\n' ' ') błędy: $(grep -c '; error' $F/rep/$n-$t.rpt) $(grep -E 'Found.*(unconn|Foot)' $F/rep/$n-$t.rpt | tr '\n' ' ')"; done; done
