#!/bin/sh
# nowa.sh <praca> <płytka>: kopia projektu, poprawki wspólne, znaczniki zasilania, bryły, raporty KiCad 9
W="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal,Package_SO:Texas_R-PDSO-G8_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias,Sensor_Humidity:Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad,Package_SO:HVSSOP-8-1EP_3x3mm_P0.65mm_EP1.57x1.89mm_ThermalVias"
F=/home/claude/fin2; n=$2; rm -rf $F/k/$n; cp -r $1/$n $F/k/$n
python3 $F/gen/spod.py $F/k/$n 2>&1 | grep -v swig
python3 $F/gen/poprawki.py $F/k/$n "$W" 2>&1 | grep -v swig
chroot /opt/q kicad-cli sch erc --severity-all -o $F/rep0/$n-erc.rpt $F/k/$n/$n.kicad_sch >/dev/null 2>&1
python3 $F/gen/schematy.py $F/k/$n $F/rep0/$n-erc.rpt
python3 $F/gen/modele.py $F/k/$n 2>&1 | grep brył
mkdir -p $F/one; rm -rf $F/one/*; ln -s $F/k/$n $F/one/$n; sh $F/gen/raporty.sh $F/one $F/rep
