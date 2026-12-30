#!/bin/sh
# rendery.sh: buduje sceny i liczy wszystkie ujęcia
cd /home/claude/fin; mkdir -p rend/ENGINEERING rend/MARKETING rend/TRANSPARENT
[ -n "$BUDUJ" ] && python3 gen/scena.py buduj m3d cad bl
for u in CORE ADA KARIS-8 ADA_Secure EPM; do
 Z=""; for w in przod34 tyl34 gora otwarty rozbity inzynierski; do Z="$Z $w,/home/claude/fin/rend/ENGINEERING/EPW_${u}_$w.png,1400,980,18"; done
 python3 gen/scena.py render bl/$u/EPW_$u.blend $Z reklama,/home/claude/fin/rend/MARKETING/EPW_${u}_reklama.png,1600,1000,36 przezroczysty,/home/claude/fin/rend/TRANSPARENT/EPW_${u}.png,1400,980,18
done
python3 gen/scena.py render bl/FAMILY_LINEUP/EPW_RODZINA.blend rodzina,/home/claude/fin/rend/ENGINEERING/EPW_RODZINA.png,2000,1250,20 rodzina_reklama,/home/claude/fin/rend/MARKETING/EPW_RODZINA_reklama.png,1920,1080,48 przezroczysty,/home/claude/fin/rend/TRANSPARENT/EPW_RODZINA.png,2000,1250,20
echo KONIEC
