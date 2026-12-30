cd /home/claude/revp/gen; python3 plac_epm01.py 6 > /tmp/plac.log 2>&1; cp /home/claude/work/revp/EPM01/EPM01.kicad_pcb /tmp/epm_plac_ok.kicad_pcb
WASKO=1 NW=6 IT=200 GR=magistrala,moc,logika python3 tras_epm01.py > /tmp/trl.log 2>&1
cp /tmp/epm_plac_ok.kicad_pcb /home/claude/work/revp/EPM01/EPM01.kicad_pcb; WASKO=1 NW=6 IT=250 GR=pomiar python3 tras_epm01.py > /tmp/trm.log 2>&1; echo KONIEC >> /tmp/trm.log
if grep -q "kłopoty: 0" /tmp/trl.log && grep -q "kłopoty: 0" /tmp/trm.log; then cp /tmp/epm_plac_ok.kicad_pcb /home/claude/work/revp/EPM01/EPM01.kicad_pcb; bash zloz.sh > /tmp/z.log 2>&1; else echo TRASY_ZLE > /tmp/nowa2.log; fi
