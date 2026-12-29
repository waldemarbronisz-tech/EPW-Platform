#!/bin/sh
# Składanie EPM od rozmieszczenia do raportów
cd /home/claude/revm/gen && python3 plac_epm01.py 7 >/dev/null && (python3 plytka_epm01.py 2>&1 | tail -3) && python3 plytka_front05.py | tail -2
cd /home/claude/fin
for n in EPM01 FRONT05; do rm -rf k/$n; cp -r /home/claude/work/revm/$n k/; python3 gen/poprawki.py k/$n Package_SO:HVSSOP-8-1EP_3x3mm_P0.65mm_EP1.57x1.89mm_ThermalVias,Package_SO:Texas_R-PDSO-G8_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias 2>&1 | grep -v swig; python3 gen/schematy.py k/$n rep0/$n-erc.rpt; python3 gen/modele.py k/$n 2>&1 | grep "brył"; done

