# Płyta CORE

Płyta CORE01 pod Raspberry Pi: zasilanie 24 V z pomiarem prądu, szyny
5 V i 3,3 V, czujnik temperatury i wilgotności, wentylator, akumulator
podtrzymania, watchdog, diody stanu i cztery diody RGB. Źródłem prawdy
o tym, co płyta umie, jest dokument `CORE01_BOARD.md` w repozytorium —
Studio pokazuje tylko to, co tam opisano.

## Po lewej: nastawy z projektu

Wybór płyty (brak płyty = sterownik pracuje bez CORE01 i niczego nie
mierzy), korekta i próg alarmu temperatury, margines punktu rosy,
krzywa wentylatora (od jakiej temperatury startuje, od jakiej pełne
obroty, poniżej ilu obrotów alarm), zakresy napięć każdej szyny oraz
czas pracy z akumulatora, po którym sterownik sam bezpiecznie się
wyłącza.

Cztery diody RGB płyty mają reguły jak diody modułów: efekt stały albo
zależny od tagu BOOL, osobno dla prawdy i fałszu. **Tag o nieznanej
wartości albo złej jakości gasi diodę** — „brak alarmu = zielona" nie
świeci na zielono, gdy stanu alarmu nikt nie zna.

## Po prawej: płyta na żywo

Z podglądem na żywo Studio pyta sterownik o stan płyty. Front CORE
pokazuje diody w stanie **odczytanym** z pinów i z układu LP5012 — nie
w tym, który sterownik chciał ustawić. Tabela pomiarów: temperatura,
wilgotność, punkt rosy, napięcia i prąd, obroty wentylatora, zasilanie
sieciowe, praca z akumulatora, czy watchdog jest kopany i czy zapisy na
dysk są dozwolone. Brak odczytu to „brak odczytu", nie zero.

Niżej alarmy płyty i błędy czujników oraz lista pętli, które pilnuje
watchdog, z informacją, czy każda żyje. Zawieszona pętla zatrzymuje
kopanie watchdoga; płyta po kilku sekundach puszcza przekaźnik „STAN
CORE" i zapala ALARM.

Studio niczego na płycie nie przełącza — wentylator, diody i wyłączenie
są sprawą sterownika. Na sterowniku bez płyty strona mówi to wprost.
