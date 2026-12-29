cd /home/claude/revp/gen; cp /home/claude/revn/gen/{parts,make_lib,epm01,front05}.py . ; sed -i 's#work/revn#work/revp#g' parts.py make_lib.py epm01.py front05.py
D=/home/claude/work/revp; for b in EPM01 FRONT05; do [ -f $D/$b/$b.kicad_pcb ] && cp $D/$b/$b.kicad_pcb /tmp/$b.pcb; done
python3 latka.py && python3 make_lib.py && python3 epm01.py | grep -v "brak wolnego"; python3 front05.py | grep -v "brak wolnego"; python3 checks.py
for b in EPM01 FRONT05; do [ -f /tmp/$b.pcb ] && cp /tmp/$b.pcb $D/$b/$b.kicad_pcb; done
