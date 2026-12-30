# EPM: wymagania dla programu modułu (NIE ISTNIEJE)

- **Zadania:** A pomiar, B nadzór, C przebiegi, D łączność. Zator w C lub D nie może opóźnić A i B.
- **Mierniki:** SPI4 daje zegar i rozkazy, SPI1 odbiera mierniki 1 i 2, SPI2 miernik 3 z zegarem powrotnym RSCLK. CS1-CS3: na jednej linii danych wybrany najwyżej jeden. Zerować SPI1 i SPI2 przed ramką.
- **Kolejność startu:** zdjęte zezwolenia; reset i konfiguracja mierników; kalibracja z pamięci 0x50; skasowanie STATUS1 (IRQ1 wraca do 1); sprawdzenie, że OC1_N-OC3_N = 1; progi OILVL; dopiero potem zezwolenia.
- **U1502 (0x74):** po zerowaniu wyjścia mają same jedynki: najpierw zapisać zera, potem kierunek. Kierunek czytać co obieg: same jedynki = było zerowanie, ochrona wyłączona, zgłosić.
- **IRQ1** tylko dla progu prądu. Przerwań startu i błędów miernika nie da się zamaskować: na skasowanie jest ok. 4 ms (R135x, C135x). Przed zerowaniem miernika zdjąć zezwolenia.
- Próg prądu nie wyżej niż ok. 70 A: wyżej nasycony przekładnik może go nigdy nie osiągnąć.
- TRIPj z procesora: MTRIP1 = PE15, MTRIP2 = PD5, MTRIP3 = PD10, MTRIP4 = PC6 (styk K1), MTRIP5 = PD6 (styk K2); działa tylko przy żywym WD_KICK (1 kHz z pętli głównej). Impuls krótszy niż 0,3 s, sprzęt ucina po 0,3-0,9 s.
- **Przerwa między impulsami TRIP co najmniej 1,5 s.** Szybkie powtarzanie krótkich impulsów omija sprzętowy limit czasu, bo kondensator nie zdąży się naładować.
- Po zawieszeniu programu F_OK opada powoli: gdy MTRIP zostało na 1, rozkaz może chwilę migotać. Trzymać MTRIP w 1 tylko na czas impulsu.
- Co 10 s: porównanie nastaw mierników ze wzorcem i próba toru.
- Prąd odpływów większy od prądu szyn: źle założony albo oderwany przekładnik.
- **U1502, kolejność bitów:** P00-P02 EN11-EN13, P03 ENK1, P04-P06 EN21-EN23, P07 ENK2, P10-P12 EN31-EN33, P13 wolny (zostawić 0), P14 SEL, P15 SEH, P16 FLT_T, P17 FLT5. ENK1 = 1: próg, który wyłącza W1, zamyka też K1; ENK2 tak samo dla W2 i K2.
- **K1 i K2:** po rozkazie sprawdzić skutek (napięcie U2 albo stan stycznika) i zgłosić, gdy go nie ma. Oba przekaźniki naraz pobierają ok. 80 mA z przetwornicy pomiaru: nie włączać ich razem bez potrzeby.
- **Jasność:** rejestr 750 mnoży jasność RGB, 751 diody RUN, TX, RX, ERR (PWM). ERR nie mniej niż 10 %. Diody 24 V i ZŁA POLARYZACJA świecą wprost z zasilania.
- U1502 P17 (FLT5) = 0: zwarcie 5 V na froncie. FLT_T: wolne wyjście bez rezystora zgłasza przerwę. Zanik zasilania RS-485 daje RXD = 0 na stałe.
- PB3 to RSCLK1: SWO w programatorze wyłączone.
