# Autonomous Filesystem Agent (AI_DEVS 4 - Day 4)

Zautomatyzowany agent AI przeznaczony do analizy nieustrukturyzowanych notatek logistycznych i zarządzania wirtualnym systemem plików poprzez dedykowane API.

## 🚀 Główne Funkcjonalności

- **Inteligentna Ekstrakcja**: Wykorzystuje LLM (Gemini/OpenRouter) do wyciągania ustrukturyzowanych danych z chaotycznych notatek tekstowych.
- **Walidacja Pydantic**: Ścisła kontrola typów i formatów danych (slugowanie nazw, weryfikacja ilości towarów).
- **Deterministyczny Builder**: Generator akcji systemu plików (`createFile`, `createDirectory`, `reset`), który zapewnia powtarzalność operacji.
- **Async API Client**: Wydajne, asynchroniczne połączenie z serwerem API (tryb batch dla wielu akcji naraz).

## 🏗️ Architektura Projektu

1.  **Loader**: Pobiera i wypakowuje notatki Natana (`natan_notes.zip`).
2.  **ExtractorAgent**: Przesyła notatki do LLM wraz z precyzyjnym System Promptem i wymusza format JSON.
3.  **Data Models**: Klasy Pydantic (`FileTypeStructure`) weryfikują, czy LLM nie popełnił błędu.
4.  **Builder**: Mapuje wyekstrahowane dane na drzewo katalogów:
    - `/miasta/` – zapotrzebowanie miast (JSON).
    - `/osoby/` – wizytówki zarządców (Markdown z linkami).
    - `/towary/` – lokalizacja dostępnych towarów (Markdown z linkami).
5.  **API Handler**: Wysyła paczkę akcji do endpointu `/verify`.

## 🛠️ Instalacja i Konfiguracja

1. **Wirtualne środowisko**:
   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Plik .env**:
   Utwórz plik `.env` w głównym katalogu i uzupełnij klucze:
   ```env
   OPENROUTER_API_KEY=twoj_klucz
   AI_DEVS_API_KEY=twoj_klucz
   ```

## 🏃 Uruchomienie

Aby uruchomić pełny proces (pobranie -> ekstrakcja -> wysyłka):
```bash
python main.py
```

Możesz również przetestować samą ekstrakcję:
```bash
python agent.py
```

---
*Projekt zrealizowany w ramach kursu AI_DEVS 4.*
