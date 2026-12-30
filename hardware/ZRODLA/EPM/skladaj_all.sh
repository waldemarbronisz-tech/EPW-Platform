cd /home/claude/revq/gen; cp /tmp/epm_plac_ok.kicad_pcb /home/claude/work/revq/EPM01/EPM01.kicad_pcb
SKLADANIE=1 WASKO=1 python3 plytka_epm01.py 2>&1 | grep -v swig | tail -2
n=EPM01; sh /home/claude/fin2/gen/nowa.sh /home/claude/work/revq $n >/tmp/n.log 2>&1; python3 /home/claude/fin2/gen/recenzja.py /home/claude/fin2/k/$n >>/tmp/n.log 2>&1
sh /home/claude/fin2/gen/raport9.sh EPM01
