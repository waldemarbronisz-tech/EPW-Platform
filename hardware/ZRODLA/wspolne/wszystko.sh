#!/bin/sh
# Poprawki na kopiach projektów: wszystko.sh <źródła> <cel>
W="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal,Package_SO:Texas_R-PDSO-G8_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias,Sensor_Humidity:Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad"
for p in 1_CORE/CORE01 1_CORE/FRONT01 2_ADA/ADA01 2_ADA/FRONT02 3_KARIS-8/KARIS01 3_KARIS-8/FRONT03 4_ADA-Secure/SEC01 4_ADA-Secure/FRONT04; do n=$(basename $p); rm -rf $2/$n; cp -r $1/$p $2/; python3 $(dirname $0)/poprawki.py $2/$n "$W" 2>&1 | grep -v swig; python3 $(dirname $0)/modele.py $2/$n 2>&1 | grep Error; [ -f $(dirname $0)/../rep0/$n-erc.rpt ] || cp $(dirname $0)/../rep/$n-erc.rpt $(dirname $0)/../rep0/; python3 $(dirname $0)/schematy.py $2/$n $(dirname $0)/../rep0/$n-erc.rpt; done
