cd /home/claude/revp/gen; SKLADANIE=1 WASKO=1 python3 plytka_epm01.py 2>&1 | grep -v swig > /tmp/pl.log
python3 plytka_front05.py 2>&1 | grep -v swig | tail -1 >> /tmp/pl.log
for n in EPM01 FRONT05; do sh /home/claude/fin2/gen/nowa.sh /home/claude/work/revp $n; done > /tmp/nowa.log 2>&1
cd /home/claude/fin2; for n in EPM01 FRONT05; do python3 gen/recenzja.py k/$n; done
rm -rf one; mkdir one; for n in EPM01 FRONT05; do ln -s ../k/$n one/$n; done; sh gen/raporty.sh /home/claude/fin2/one /home/claude/fin2/rep > /tmp/nowa2.log 2>&1; echo KONIEC >> /tmp/nowa2.log
