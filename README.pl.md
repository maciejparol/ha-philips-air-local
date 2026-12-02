<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/philips_air_local/brand/dark_logo@2x.png">
    <img alt="Air Local" src="custom_components/philips_air_local/brand/logo@2x.png" height="96">
  </picture>
</p>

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
- **Powietrze:** PM2.5, indeksy alergenów i gazów, wilgotność, temperatura
  i jakość powietrza jako dobra, umiarkowana, zła lub bardzo zła (skala
  Philipsa dla indeksu alergenów). Bieg, na którym wentylator naprawdę
  pracuje, niezależnie od trybu.
- **Filtry:** godziny i procent do wymiany każdego filtra, czujnik problemu,
  gdy trzeba go wyczyścić lub wymienić, i przycisk do wyzerowania licznika.
  Wyzerowanie filtra zeruje też licznik jego czyszczenia, bo nowy filtr
  jest czysty; urządzenia robią to same.
- **Błędy:** każdy bit błędu jako osobny czujnik (brak wody, urządzenie
  niezmontowane do końca, …), a nie jeden nieczytelny kod.
- **Firmware:** zainstalowana wersja jako encja aktualizacji.
- **Powiadomienia:** blueprint, który da znać w Home Assistant i na
  telefonie, gdy filtr, woda albo błąd wymaga uwagi.
- **Diagnostyka:** surowy status urządzenia z ukrytymi identyfikatorami;
  wystarczy, żeby dodać nowy model.
- **Języki:** angielski i 40 innych języków europejskich, od albańskiego
  po włoski.

## Powiadomienia

[![Zaimportuj blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmaciejparol%2Fha-philips-air-local%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fphilips_air_local%2Fproblems.yaml)

[Blueprint problemów](blueprints/automation/philips_air_local/problems.yaml)
daje znać, gdy filtr trzeba wyczyścić lub wymienić, zbiornik jest pusty,
urządzenie nie jest w pełni zmontowane albo zgłasza nieznany jeszcze błąd.
Każdy problem czeka wśród powiadomień Home Assistanta, aż zniknie; własne
akcje dodasz, żeby dowiedzieć się o nim także na telefonie. Treścią jest
nazwa czujnika i jego stan w języku Twojego Home Assistanta, np.
„Zbiornik na wodę: Pusty”.

## Urządzenia

Sprawdzone na prawdziwym sprzęcie:

| Model | Rodzaj | Firmware |
| --- | --- | --- |
| AC4220/12 | oczyszczacz | 0.2.3 |
| HU5710/00 | nawilżacz | 0.4.7 |

Home Assistant sam znajduje je w sieci po prefiksie MAC modułu Wi-Fi
(C8:93:46 i D0:BA:E4, oba MXCHIP) i pyta, czy je dodać; każde inne
urządzenie dodasz po adresie.

Inne urządzenia tej generacji (wersja Wi-Fi zaczyna się od
`AWS_Philips_AIR`, a status ma klucze w rodzaju `D03102`) dodajemy na
podstawie ich diagnostyki: załóż zgłoszenie **New device**.

Urządzenie obsługuje naraz tylko kilka połączeń lokalnych: AC4220 trzy,
a miejsce zwalnia się dopiero kilka minut po zakończeniu połączenia. Gdy
urządzenie odpowiada, ale nie przysyła statusu, mówią o tym **Ustawienia →
Naprawy**; zamknij wtedy inne integracje, aplikacje lub instancje Home
Assistant, które łączą się z nim w sieci lokalnej, na przykład starszą
integrację Philipsa.

## Znaki towarowe

Philips jest znakiem towarowym Koninklijke Philips N.V. Projekt nie jest
powiązany z firmami Philips ani Versuni ani przez nie wspierany.

## Licencja

[MIT](LICENSE)
