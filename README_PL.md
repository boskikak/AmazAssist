# AmazAssist Bridge — dodatek Home Assistant

**Wersja 1.0.0 · Home Assistant OS / Supervised**

[English](README.md) · [Installation (EN)](docs/INSTALLATION.md)

AmazAssist Bridge odbiera nagrania z aplikacji AmazAssist na telefonie, dekoduje dźwięk Opus, uruchamia potok Assist w Home Assistant i przekazuje odpowiedź do zegarka.

## Funkcje

- Sterowanie głosowe w sieci lokalnej
- Dekodowanie Opus do WAV i przetwarzanie przez Assist
- Wyświetlanie odpowiedzi i błędów na zegarku
- Autoryzacja wspólnym tokenem (`X-Token`)
- Obsługa architektur `amd64` i `aarch64`

## Wymagania

- Home Assistant OS lub Supervised ze sklepem dodatków
- Skonfigurowany potok Assist z rozpoznawaniem mowy
- Aplikacja AmazAssist na zegarku i telefonie (dystrybuowana oddzielnie, w becie przez kod QR)
- Dostęp telefonu do portu TCP `8765` serwera Home Assistant

## Instalacja

Przeczytaj [instrukcję instalacji (EN)](docs/INSTALLATION.md).

**Uwaga:** aplikacja zegarka **nie znajduje się** w tym repozytorium. Kod QR / link do Zepp Store zostanie udostępniony osobno.

## Bezpieczeństwo i ograniczenia

- Wersja beta działa w LAN; **nie wystawiaj portu `8765` bezpośrednio do internetu** (HTTP bez TLS).
- Ustaw długi, losowy token i wpisz ten sam w ustawieniach aplikacji telefonu.
- `/health` jest publiczny; `/audio` i `/result` wymagają nagłówka `X-Token`.
- Dodatek przeznaczony jest dla HA OS / Supervised, nie HA Container.
- Przed usunięciem lokalnej instalacji zapisz token. Nie uruchamiaj dwóch instancji na porcie `8765`.

## Zgłaszanie błędów

Zgłaszaj problemy w GitHub Issues, dołączając wersję HA i dodatku, opis kroków oraz logi bez danych poufnych. **Nie publikuj tokenów ani nagrań.**

## Licencja

Licencja publiczna nie została jeszcze wybrana. Przed ogłoszeniem projektu jako open source należy dodać plik `LICENSE`.
