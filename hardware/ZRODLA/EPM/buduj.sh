cd /home/claude/revq/gen; D=/home/claude/work/revq; for b in EPM01 FRONT05; do [ -f $D/$b/$b.kicad_pcb ] && cp $D/$b/$b.kicad_pcb /tmp/$b.pcb; done
python3 make_lib.py && python3 epm01.py | grep -v "brak wolnego"; python3 front05.py | grep -v "brak wolnego"; python3 checks.py
for b in EPM01 FRONT05; do [ -f /tmp/$b.pcb ] && cp /tmp/$b.pcb $D/$b/$b.kicad_pcb; done
