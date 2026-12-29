#!/bin/sh
# glb.sh <katalog z projektami> <wyjście>: GLB (render) i STEP (inżynieria)
for p in $1/*/; do n=$(basename $p)
 E="env KICAD6_3DMODEL_DIR=/usr/share/kicad/3dmodels KICAD7_3DMODEL_DIR=/usr/share/kicad/3dmodels"
 chroot /opt/q $E kicad-cli pcb export glb -f --subst-models --include-pads --include-silkscreen --include-soldermask -o $2/$n.glb $p$n.kicad_pcb >/dev/null 2>&1
 chroot /opt/q $E kicad-cli pcb export step -f --subst-models -o $2/$n.step $p$n.kicad_pcb > /tmp/step-$n.log 2>&1
 ls -la $2/$n.glb $2/$n.step | awk '{print $5,$9}'; done
