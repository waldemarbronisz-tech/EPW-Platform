# użycie: freerouting.sh <przebiegi> <limit sekund> <nazwa: core|front>; czyta /tmp/<nazwa>.dsn, zapisuje /tmp/<nazwa>.ses
N=${3:-core}; mkdir -p /tmp/fr_$N; cd /tmp/fr_$N; rm -f /tmp/$N.ses
xvfb-run -a java -jar /home/claude/fr/freerouting-1.9.0.jar -de /tmp/$N.dsn -do /tmp/$N.ses -mp ${1:-20} -mt 1 -da > /tmp/fr_$N.log 2>&1 &
P=$!
for i in $(seq 1 ${2:-240}); do sleep 1; [ -s /tmp/$N.ses ] && sleep 2 && break; kill -0 $P 2>/dev/null || break; done
pkill -P $P; kill $P 2>/dev/null; pkill -f "/tmp/$N.dsn"; true
