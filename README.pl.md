# Philips Air Local

[English](README.md)

Integracja Home Assistant dla oczyszczaczy i nawilżaczy powietrza Philips
z generacji „Air+”. Rozmawia z każdym urządzeniem bezpośrednio w sieci
lokalnej, bez konta w chmurze, i ma pokazywać wszystko, co urządzenie
zgłasza: nie tylko tryby, ale też filtry, błędy i firmware.

> **Stan:** w budowie. Nic jeszcze nie zostało wydane.

## Co będzie robić

- **Sterowanie:** zasilanie, tryby i prędkości wentylatora, docelowa
  wilgotność, podświetlenie, timery, blokada rodzicielska, dźwięki i każde
  inne ustawienie, które urządzenie przyjmuje.
- **Powietrze:** PM2.5, indeksy alergenów i gazów, wilgotność, temperatura.
- **Filtry:** godziny i procent do wymiany każdego filtra, czujnik problemu,
  gdy trzeba go wyczyścić lub wymienić, i przycisk do wyzerowania licznika.
- **Błędy:** każdy bit błędu jako osobny czujnik (brak wody, wyjęty
  zbiornik, …), a nie jeden nieczytelny kod.
- **Firmware:** zainstalowana wersja jako encja aktualizacji.
- **Powiadomienia:** blueprint, który da znać w Home Assistant i na
  telefonie, gdy filtr, woda albo błąd wymaga uwagi.
- **Diagnostyka:** surowy status urządzenia z ukrytymi identyfikatorami;
  wystarczy, żeby dodać nowy model.

## Urządzenia

Sprawdzone na prawdziwym sprzęcie:

| Model | Rodzaj | Firmware |
| --- | --- | --- |
| AC4220/12 | oczyszczacz | 0.2.3 |
| HU5710/00 | nawilżacz | 0.4.7 |

Inne urządzenia tej generacji (wersja Wi-Fi zaczyna się od
`AWS_Philips_AIR`, a status ma klucze w rodzaju `D03102`) dodajemy na
podstawie ich diagnostyki: załóż zgłoszenie **New device**.

## Znaki towarowe

Philips jest znakiem towarowym Koninklijke Philips N.V. Projekt nie jest
powiązany z firmami Philips ani Versuni ani przez nie wspierany.

## Licencja

[MIT](LICENSE)
