# EPM: wymagania dla programu modułu (NIE ISTNIEJE)

- **Zadania:** A pomiar, B nadzór, C przebiegi, D łączność. Zator w C lub D nie może opóźnić A i B.
- **Mierniki:** SPI4 daje zegar i rozkazy, SPI1 odbiera mierniki 1 i 2, SPI2 mierniki 3 i 4 z zegarem powrotnym RSCLK. CS1-CS4: na jednej linii danych wybrany najwyżej jeden. Zerować SPI1 i SPI2 przed ramką.
- **Kolejność startu:** zdjęte zezwolenia; reset i konfiguracja mierników; kalibracja z pamięci 0x50; skasowanie STATUS1 (IRQ1 wraca do 1); sprawdzenie, że OC1_N-OC4_N = 1; progi OILVL; dopiero potem zezwolenia.
- **U1502 (0x74):** po zerowaniu wyjścia mają same jedynki: najpierw zapisać zera, potem kierunek. Kierunek czytać co obieg: same jedynki = było zerowanie, ochrona wyłączona, zgłosić.
- **IRQ1** tylko dla progu prądu. Przerwań startu i błędów miernika nie da się zamaskować: na skasowanie jest ok. 4 ms (R135x, C135x). Przed zerowaniem miernika zdjąć zezwolenia.
- Próg prądu nie wyżej niż ok. 70 A: wyżej nasycony przekładnik może go nigdy nie osiągnąć.
- TRIPj z procesora: MTRIP1 = PE15, MTRIP2 = PD5, MTRIP3 = PD10; działa tylko przy żywym WD_KICK (1 kHz z pętli głównej). Impuls krótszy niż 0,3 s, sprzęt ucina po 0,3-0,9 s.
- Co 10 s: porównanie nastaw mierników ze wzorcem i próba toru.
- Suma prądów odpływów porównywana z szynami: wykrywa oderwany przekładnik.
- U1502 P17 (FLT5) = 0: zwarcie 5 V na froncie. FLT_T: wolne wyjście bez rezystora zgłasza przerwę. Zanik zasilania RS-485 daje RXD = 0 na stałe.
- PB3 to RSCLK1: SWO w programatorze wyłączone.
