mkdir -p /tmp/frw9; cd /tmp/frw9; rm -f /tmp/core.ses
xvfb-run -a java -jar /home/claude/fr/freerouting-1.9.0.jar -de /tmp/core.dsn -do /tmp/core.ses -mp ${1:-20} -mt 1 -da > /tmp/fr.log 2>&1 &
P=$!
for i in $(seq 1 ${2:-240}); do sleep 1; [ -s /tmp/core.ses ] && sleep 2 && break; kill -0 $P 2>/dev/null || break; done
pkill -P $P; kill $P 2>/dev/null; pkill -f freerouting-1.9.0.jar; true
