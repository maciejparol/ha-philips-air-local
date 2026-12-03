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
  niezmontowane do końca, wyłączenie z braku wody, …), a nie jeden
  nieczytelny kod.
- **Firmware:** zainstalowana wersja jako encja aktualizacji.
- **Powiadomienia:** blueprint, który da znać w Home Assistant i na
  telefonie, gdy filtr, woda albo błąd wymaga uwagi.
- **Diagnostyka:** surowy status urządzenia z ukrytymi identyfikatorami;
  wystarczy, żeby dodać nowy model.
- **Języki:** angielski i 40 innych języków europejskich, od albańskiego
  po włoski.

## Dashboard

**Ustawienia → Dashboardy → Dodaj dashboard → Philips Air Local** dodaje
dashboard, który sam buduje się z Twoich urządzeń. Gdy jest ich co
najmniej dwa, na początku jest **Przegląd**: każde urządzenie ze
sterowaniem, wskaźnikami i filtrami, a jego nagłówek prowadzi do jego
strony. Potem każde urządzenie ma osobną stronę z nazwą, pomieszczeniem
i modelem w nagłówku:

- **Sterowanie:** biegi i tryby oczyszczacza albo docelowa wilgotność
  i tryby nawilżacza, a do tego bieg, na którym wentylator naprawdę
  pracuje, wyłącznik czasowy i problemy, które zatrzymują urządzenie.
- **Powietrze:** to, czemu urządzenie służy, na wskaźniku, potem każdy
  pomiar z trendem i wykres z ostatniej doby. PM2.5 i indeks alergenów
  oczyszczacza mają kolory jego pierścienia, od niebieskiego do
  czerwonego (PM2.5 w skali 12/35/55 µg/m³ z europejskich instrukcji
  Philipsa); wilgotność nawilżacza idzie od za suchej do za wilgotnej,
  zielona od 40 do 60 %.
- **Filtry:** ile zostało z każdego filtra, czy któryś wymaga uwagi,
  i przycisk do wyzerowania licznika po wyczyszczeniu lub wymianie. Pyta
  najpierw, bo zastępowanego licznika nie da się odzyskać.
- **Ustawienia** i **Diagnostyka:** każde ustawienie urządzenia oraz
  sygnał, restarty, kod błędu, model i firmware. Nagłówek Diagnostyka
  otwiera stronę urządzenia z plikiem diagnostyki.

Problem widać na górze strony, dopóki trwa. Urządzenie dodane później samo
dostaje swoją stronę. Identyczne urządzenia o tej samej nazwie rozróżnia
pomieszczenie, np. „Oczyszczacz · Sypialnia”, a gdy i ono się powtarza,
numer w kolejności dodania; zmiana nazwy w Home Assistant zmienia nazwę
strony. W surowej konfiguracji dashboardu wybierzesz urządzenia i ich
kolejność albo pominiesz przegląd lub diagnostykę:

```yaml
strategy:
  type: custom:philips-air-local
  devices: [<id urządzenia>, <id urządzenia>]
  overview: false
  diagnostics: false
```

## Powiadomienia

[![Zaimportuj blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmaciejparol%2Fha-philips-air-local%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fphilips_air_local%2Fproblems.yaml)

[Blueprint problemów](blueprints/automation/philips_air_local/problems.yaml)
daje znać, gdy filtr trzeba wyczyścić lub wymienić, zbiornik jest pusty,
urządzenie nie jest w pełni zmontowane, nawilżacz sam wyłączył się z braku
wody i czeka na ponowne włączenie albo urządzenie zgłasza nieznany jeszcze
błąd.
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

Opisane na podstawie statusów udostępnionych przez ich właścicieli, ale
niesprawdzone tutaj; ich diagnostyka mówi `"verified": false`, a każda
wiadomość, że działają albo nie działają, się przyda:

| Model | Rodzaj | Firmware | Taki sam jak | Źródło |
| --- | --- | --- | --- | --- |
| AC0950/80, AC0951/13 | oczyszczacz | 0.3.3 | | kongo09/philips-airpurifier-coap [#158](https://github.com/kongo09/philips-airpurifier-coap/issues/158), [#163](https://github.com/kongo09/philips-airpurifier-coap/issues/163), [#230](https://github.com/kongo09/philips-airpurifier-coap/issues/230) |
| AC2210/10, AC2220/10, AC2221/13 | oczyszczacz | 0.2.1, 0.2.3 | | kongo09/philips-airpurifier-coap [#288](https://github.com/kongo09/philips-airpurifier-coap/issues/288), [#306](https://github.com/kongo09/philips-airpurifier-coap/issues/306), [#307](https://github.com/kongo09/philips-airpurifier-coap/issues/307), [#345](https://github.com/kongo09/philips-airpurifier-coap/issues/345), tinkerologie/ha-philips-airpurifier [#26](https://github.com/tinkerologie/ha-philips-airpurifier/issues/26), [#58](https://github.com/tinkerologie/ha-philips-airpurifier/issues/58) |
| AC3220/10 | oczyszczacz | 0.1.9 | AC4220, bez czujnika gazu | kongo09/philips-airpurifier-coap [#181](https://github.com/kongo09/philips-airpurifier-coap/issues/181) |
| AC4221/11 | oczyszczacz | 0.1.9, 0.2.3 | AC4220 | kongo09/philips-airpurifier-coap [#160](https://github.com/kongo09/philips-airpurifier-coap/issues/160), [#416](https://github.com/kongo09/philips-airpurifier-coap/issues/416) |
| HU1509/00, HU1510 | nawilżacz | 0.3.9 | | kongo09/philips-airpurifier-coap [#200](https://github.com/kongo09/philips-airpurifier-coap/issues/200), [homebridge-philips-airplus](https://github.com/kerdofficial/homebridge-philips-airplus) |
| HU4209/00 | nawilżacz | 0.7.1, 0.7.7 | | kongo09/philips-airpurifier-coap [#353](https://github.com/kongo09/philips-airpurifier-coap/issues/353), tinkerologie/ha-philips-airpurifier [#62](https://github.com/tinkerologie/ha-philips-airpurifier/issues/62) |

Home Assistant sam znajduje te urządzenia w sieci po ich module Wi-Fi
firmy MXCHIP (po dowolnym z jej prefiksów MAC albo nazwie hosta
zaczynającej się od `mxchip`) i pyta, czy je dodać; każde inne urządzenie
dodasz po adresie. Gdy raz zobaczy urządzenie w sieci, rozpozna je po
adresie MAC także pod nowym IP, niezależnie od tego, jak zostało dodane.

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
