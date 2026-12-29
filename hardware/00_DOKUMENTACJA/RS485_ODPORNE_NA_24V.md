# RS-485 odporne na pomyłkowe 24 V

29.12.2026. Jeden układ dla CORE (dwie magistrale), ADA, ADA Secure, KARIS-8 i EPM. Policzone i narysowane, **nie zmierzone**.

## Po co

Na listwie RS-485 sąsiaduje z 24 V. Stary układ (ISO1410B, SM712) nie znosił takiej pomyłki: SM712 zaczyna przewodzić przy kilkunastu woltach i się przepala, a ISO1410B ma dużo niższą granicę na liniach.

## Układ (numery dla magistrali 5xx; CORE ma drugą 6xx)

| Element | Typ | Rola |
|---|---|---|
| U501 | ISO7731FDWR | izolacja sygnałów; bez zasilania logiki nadajnik jest wyłączony |
| U503 | THVD2410DR | nadajnik-odbiornik, linie znoszą trwale ±70 V |
| D501 | NUP3105LT1G | udary: nie przewodzi do 32 V, ogranicza do 59 V (5 A) i 66 V (8 A) |
| R505 | 100 Ω 2 W, 2512 | terminator |
| F501 | 1206L005/60WR | bezpiecznik samoczynny w szereg z R505; razem 104-120 Ω |
| R506 | 10 kΩ | ustala stan wyjścia odbiornika podczas nadawania |

Zworka J501 działa jak dotąd. Rezystorów polaryzacji nie ma: U503 sam rozpoznaje ciszę, przerwę i zwarcie linii.

## Co się dzieje przy pomyłce

| Pomyłka | Skutek |
|---|---|
| 24 V na A albo B, minus na 0 V magistrali | nic się nie niszczy, łączność stoi do poprawienia przewodu |
| 24 V odwrotnie | jak wyżej |
| 24 V między A i B, zworka zdjęta | nic się nie niszczy |
| 24 V między A i B, zworka założona | F501 odcina prąd; po odłączeniu zasilania sam wraca |

## Obliczenia przy 24 V i 30 V

| Napięcie A-B | Opór F501 na zimno | Prąd na początku | Moc w R505 | Moc w F501 |
|---|---|---|---|---|
| 24 V | 3.6 Ω | 232 mA | 5.4 W | 0.19 W |
| 24 V | 10.0 Ω | 218 mA | 4.8 W | 0.48 W |
| 24 V | 20.0 Ω | 200 mA | 4.0 W | 0.80 W |
| 30 V | 3.6 Ω | 290 mA | 8.4 W | 0.30 W |
| 30 V | 10.0 Ω | 273 mA | 7.4 W | 0.74 W |
| 30 V | 20.0 Ω | 250 mA | 6.2 W | 1.25 W |

Po zadziałaniu F501 bierze na siebie prawie całe napięcie i ok. 0,6 W: przy 24 V płynie 25 mA, w R505 zostaje 62 mW, przy 30 V płynie 20 mA, w R505 zostaje 40 mW.

Praca normalna: nadajnik 1,5-3,3 V na linii daje 12-32 mA, próg trzymania F501 to 50 mA (20 °C), 33 mA (60 °C), 23 mA (85 °C).
Terminator razem: 104-120 Ω.

## Granice

- **230 V na RS-485 niszczy układ.** Ochrona dotyczy 24 V DC.
- Na mrozie (poniżej ok. -10 °C) przy najgorszym F501 prąd 0,20 A może nie wystarczyć do zadziałania. Wtedy R505 grzeje się ok. 4 W ponad swoje 2 W. W ogrzewanej szafie to nie wystąpi; sprawdzić próbą.
- Powyżej 60 °C przy płytce F501 trzyma tylko 33 mA. Przy silnym nadajniku i założonej zworce zapas jest mały.
- R505 dostaje w pierwszej chwili ok. 5 W przy 24 V i do 8 W przy 30 V. Czas zadziałania F501 z karty: do 1,5 s przy 0,25 A. **Do próby na prototypie.**
- Drugi komplet zacisków A, B (ADA, ADA Secure, KARIS-8) łączy się z linią za tłumikiem, nie przez niego. Dla 24 V bez znaczenia, udary podawać raczej na pierwszy komplet.

## Dla programu

- Kierunki jak dotąd: TXD, RXD, DE. DE = 1 nadaje.
- **Zanik zasilania strony magistrali daje RXD = 0 na stałe** (tak działa ISO7731F). Program ma to rozpoznać jako usterkę magistrali, nie jako znaki.

## Próba na prototypie

1. Zasilacz 24 V z ograniczeniem 0,5 A. Po kolei: A-0V, B-0V, A-B, w obu kierunkach, po 10 minut, zworka zdjęta i założona.
2. Zmierzyć temperaturę R505 i F501 oraz czas zadziałania.
3. Po każdej próbie sprawdzić łączność 115 200 b/s na 100 m kabla.

Źródła danych: karty Texas Instruments (THVD2410, ISO7731), onsemi (NUP3105L), Littelfuse (1206L).
