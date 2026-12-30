#!/bin/bash
# składa całą rodzinę: paczka.sh
F=/home/claude/fin2; P=$F/EPW_RODZINA; rm -rf $P; mkdir -p $P/00_DOKUMENTACJA $P/RAPORTY $P/RECENZJE $P/ZRODLA
cp $F/dok/00/*.md $P/00_DOKUMENTACJA/; mv $P/00_DOKUMENTACJA/README.md $P/
cp /home/claude/repo_hw/shared/docs/MAPA_REJESTROW_EPW.xlsx $P/00_DOKUMENTACJA/
pr() { GEN=/home/claude/$1/gen PR=/home/claude/work/$1 python3 $F/gen/produkcja.py $F/k $F/src $P $2 2>&1 | grep -v swig | tail -1; }
pr revkn CORE01; pr revkn FRONT01; pr revjn ADA01; pr revjn FRONT02; pr revln KARIS01; pr revln FRONT03; pr revsn SEC01; pr revsn FRONT04; pr revq EPM01; pr revq FRONT05
for d in 01_CORE 02_ADA 03_KARIS 04_ADA_SECURE 05_EPM; do cp $F/dok/$d/*.md $P/$d/; done
for b in CORE01 FRONT01 ADA01 FRONT02 KARIS01 FRONT03 SEC01 FRONT04 EPM01 FRONT05; do cp $F/rep/$b-*.rpt $P/RAPORTY/; done
cp /home/claude/rec/*.md $P/RECENZJE/
for r in revkn:CORE01 revjn:ADA01 revln:KARIS01 revsn:SEC01 revq:EPM; do mkdir -p $P/ZRODLA/${r#*:}; (cd /home/claude/${r%:*}/gen; tar cf - --exclude=__pycache__ --exclude='epm01_revB*' --exclude='*_revC*' --exclude='petla*' --exclude='war.sh' .) | tar xf - -C $P/ZRODLA/${r#*:}; done
mkdir -p $P/ZRODLA/wspolne; (cd $F/gen; tar cf - --exclude=__pycache__ .) | tar xf - -C $P/ZRODLA/wspolne
find $P -name "*.kicad_prl" -delete
