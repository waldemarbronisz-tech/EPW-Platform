# Fronty modułów EPW

| Moduł | Obraz | Płytka frontowa |
|---|---|---|
| CORE | `EPW_CORE_front.png` | FRONT01 rev. B.3 |
| ADA-16 | `EPW_ADA_front.png` | FRONT02 rev. C.3 |
| KARIS-8 | `EPW_KARIS-8_front.png` | FRONT03 rev. A.3 |
| ADA Secure | `EPW_ADA_Secure_front.png` | FRONT04 rev. A.4 |
| EPM | `EPW_EPM_front.png` | FRONT05 rev. D.1 |
| wszystkie | `EPW_RODZINA.jpg` | |

![Rodzina EPW](EPW_RODZINA.jpg)

- To rendery z projektów KiCad, nie zdjęcia. Obudowa jest uproszczona, wymiary z katalogu i z modelu 3D D9MG. Czarne pasy to żebra pokrywy, prawdziwy kolor może być inny.
- PNG mają przezroczyste tło i widok dokładnie z przodu, więc nadają się do Studio i EPW OS.
- `diody.json`: nazwa, kolor i położenie każdej diody na obrazie (część szerokości i wysokości), żeby program mógł zapalać je na rysunku. Klucze modułów są takie jak modele w `shared/module_catalog.py`; CORE, ADA Secure i EPM nie są jeszcze w katalogu.
- Diody ZŁA POLARYZACJA i 24V świecą sprzętowo. Program nie zna ich stanu wprost: nie pokazywać go jako zmierzonego.
- Diody RGB mają na płytce 1,6 x 1,6 mm (od 30.12). Jasność: rejestry 750 (cały moduł) i 751 (diody stanu i kanałów); w CORE steruje nią EPW OS bezpośrednio.
