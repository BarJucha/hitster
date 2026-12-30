# Hitster — Specyfikacja interfejsu (UI/UX) i mechanik rozgrywki

Dokument doprecyzowuje wygląd aplikacji, układ ekranów, obsługę myszką (Drag & Drop + kliknięcia), system kolorów graczy oraz dokładną maszynę stanów tury i odpowiadający jej kontrakt API. Stanowi pomost między zasadami gry ([ZASADY_GRY.md](./ZASADY_GRY.md)) a ogólną architekturą ([ARCHITEKTURA.md](./ARCHITEKTURA.md)).

---

## 1. Przepływ ekranów aplikacji

Aplikacja składa się z czterech głównych widoków:

1. **Ekran startowy / Połączenie ze Spotify**
   * Przycisk „Połącz ze Spotify” (OAuth 2.0) oraz wskaźnik statusu konta **Spotify Premium** i gotowości odtwarzacza Web Playback SDK.
   * Jeśli w bazie SQLite istnieje niedokończona gra, wyświetlany jest baner **„Wznów ostatnią grę”**.
2. **Konfiguracja gry (Lobby)**
   * **Lista graczy (2–6):** dodawanie nazw graczy oraz przypisanie unikalnego koloru żetonu (domyślnie przydzielanego automatycznie, z możliwością zmiany).
   * **Wybór źródła utworów:** zakładki:
     * *Gotowe playlisty* (z `curated_playlists.json`),
     * *Moje playlisty Spotify*,
     * *Wklej link do playlisty*.
   * Przy wybranej playliście widoczny jest **licznik świeżych utworów** (np. `72 / 100 niegranych`) oraz przycisk **„Wyczyść historię utworów”**.
   * Przycisk **„Rozpocznij grę”**.
3. **Stół gry (Główny widok rozgrywki)** — szczegółowo opisany w sekcjach 2–4.
4. **Ekran zwycięstwa (Podsumowanie)**
   * Wyróżnienie zwycięzcy (10 kart) w jego kolorze gracza, podgląd końcowych osi czasu wszystkich graczy oraz przyciski **„Zagraj ponownie (ci sami gracze)”** i **„Nowa gra”**.

---

## 2. Układ stołu gry (Layout 3-strefowy)

Interfejs jest projektowany pod ekran poziomy **16:9 (laptop / TV)** w **ciemnym motywie imprezowo-muzycznym** (wysoki kontrast, brak rażącego białego tła wieczorem).

```text
+---------------------------------------------------------------------------------+
|  [STREFA GÓRNA: POZOSTALI GRACZE — kompaktowe wiersze]                          |
|  +---------------------------------------------------------------------------+  |
|  | [●] ANIA  (4/10)  [● 3]   | 1984 |  | 1995 |  | 2003 |  | 2018 |  (ANIA)  |  |
|  +---------------------------------------------------------------------------+  |
|  | [●] KUBA  (3/10)  [● 2]   | 1979 |  | 2001 |  | 2012 |            (KUBA)  |  |
|  +---------------------------------------------------------------------------+  |
|  | [●] OLA   (5/10)  [● 1]   | 1981 |  | 1990 |  | 1999 |  | 2008 |  (OLA)   |  |
|  +---------------------------------------------------------------------------+  |
+=================================================================================+
|  [STREFA ŚRODKOWA: SCENA GŁÓWNA — AKTYWNY GRACZ (powiększona + podświetlona)]   |
|  ╔═══════════════════════════════════════════════════════════════════════════╗  |
|  ║  [●] MAREK (TURA)   Karty: 3/10   Żetony: [● 2]        (znak wodny: MAREK)║  |
|  ║                                                                           ║  |
|  ║   [ + ]   ┌─────────┐   [ + ]   ┌─────────┐   [ + ]   ┌─────────┐  [ + ]  ║  |
|  ║   slot 0  │  1987   │   slot 1  │  1999   │   slot 2  │  2015   │  slot 3 ║  |
|  ║           │  Tytuł  │           │  Tytuł  │           │  Tytuł  │         ║  |
|  ║           │  Autor  │           │  Autor  │           │  Autor  │         ║  |
|  ║           └─────────┘           └─────────┘           └─────────┘         ║  |
|  ╚═══════════════════════════════════════════════════════════════════════════╝  |
+=================================================================================+
|  [STREFA DOLNA: PANEL STEROWANIA TURY I ODTWARZACZ]                             |
|  [ ▶ Odtwórz / Powtórz ]  ━━━●────── 0:12 / 0:30  (Odsłuchania: 1/3)            |
|                                                                                 |
|   [ ? Zakryta karta (przeciągnij) ]     [ Pomiń (1●) ]  [ Zatwierdź wybór → ]   |
+---------------------------------------------------------------------------------+
```

### Szczegóły poszczególnych stref

#### Strefa górna — Pozostali gracze (1–5 wierszy)
* Każdy nieaktywny gracz zajmuje jeden kompaktowy wiersz z subtelnym obramowaniem w swoim kolorze i **nazwą gracza wyświetlaną jako duży znak wodny w tle („za talią”)** oraz czytelną etykietą po lewej stronie.
* Po lewej stronie wiersza znajdują się: nazwa gracza, licznik kart (`X/10`) oraz **stos/ikona jego kolorowego żetonu z liczbą posiadanych żetonów**.
* **Karty w widoku kompaktowym:** pokazują wyraźny, duży **ROK** oraz skrócony tytuł utworu. **Po najechaniu myszką** na kartę pojawia się dymek (tooltip) z pełnym tytułem, wykonawcą i rokiem.
* W **fazie sprzeciwu** żeton w wierszu każdego uprawnionego przeciwnika staje się aktywny (podświetlony, gotowy do przeciągnięcia myszką na środkową talię).

#### Strefa środkowa — Scena główna (Aktywny gracz)
* Talia aktualnego gracza jest **przeniesiona na środek, powiększona i wyraźnie podświetlona** (poświata w kolorze gracza + duży znak wodny z jego imieniem za talią).
* **Karty w widoku powiększonym:** pokazują duży **ROK**, tytuł oraz wykonawcę (bez okładek — maksymalna czytelność).
* **Przestrzenie między kartami (sloty / przedziały):**
  * Pomiędzy każdą parą kart oraz przed pierwszą i po ostatniej karcie znajduje się widoczna przestrzeń (przedział).
  * Podczas przeciągania karty lub żetonu (albo najechania myszką) wolny przedział płynnie się rozszerza i podświetla w kolorze aktualnie działającego gracza.
  * Przy większej liczbie kart (np. 7–9) szerokość kart skaluje się płynnie, aby cała oś czasu mieściła się na ekranie 16:9 bez ucinania.

#### Strefa dolna — Odtwarzacz i przyciski akcji
* **Lewa część (Audio):** przycisk Odtwórz/Pauza/Powtórz, pasek postępu fragmentu (np. 30 s) oraz wyraźny wskaźnik użytych odsłuchań (`0/3`, `1/3`, `2/3`, `3/3`).
* **Środek (Aktywna karta):**
  * przed zatwierdzeniem — zakryta karta ze znakiem zapytania (źródło do przeciągnięcia Drag & Drop na wybrany przedział),
  * po odkryciu — powiększony podgląd odkrytego utworu i baner z wynikiem tury.
* **Prawa część (Akcje fazy):** kontekstowe przyciski dostępne wyłącznie w danej fazie tury (brak zbędnego szumu wizualnego).

---

## 3. Styl wizualny i paleta kolorów graczy

* **Tło główne:** głęboki ciemny granat/grafit (`#0D101B`), powierzchnie kart: `#171C2E`, tekst główny: `#F4F6FB`, tekst pomocniczy: `#9BA3BC`.
* **6 wyrazistych, dobrze rozróżnialnych kolorów graczy** (stosowanych dla żetonów, poświaty aktywnej talii i oznaczeń przedziałów):

| Gracz | Nazwa koloru | Kod HEX | Zastosowanie |
| :---: | :--- | :---: | :--- |
| 1 | **Cyjan neonowy** | `#00E5FF` | Żeton, obramowanie talii, podświetlenie slotu |
| 2 | **Magenta / Róż** | `#FF3B9A` | Żeton, obramowanie talii, podświetlenie slotu |
| 3 | **Bursztyn / Złoto** | `#FFB800` | Żeton, obramowanie talii, podświetlenie slotu |
| 4 | **Szmaragd** | `#00E676` | Żeton, obramowanie talii, podświetlenie slotu |
| 5 | **Fiolet elektryczny** | `#A855F7` | Żeton, obramowanie talii, podświetlenie slotu |
| 6 | **Koral / Czerwień** | `#FF5733` | Żeton, obramowanie talii, podświetlenie slotu |

> **Dostępność wizualna:** każdy kolorowy żeton zawiera dodatkowo **inicjał (lub 2–3 pierwsze litery) imienia gracza**, dzięki czemu nawet przy słabszym rozróżnianiu barw zawsze jednoznacznie widać, do kogo należy żeton położony na przedziale.

---

## 4. Interakcje myszką (Drag & Drop + kliknięcie)

Wszystkie akcje obsługiwane są myszką — domyślnie przez **przeciągnij i upuść (Drag & Drop)** z równoległą obsługą **kliknięcia** (wygodne na touchpadzie):

1. **Wskazanie przedziału przez aktywnego gracza:**
   * *Drag & Drop:* chwyć zakrytą kartę z dolnego panelu i upuść w wybranym przedziale na powiększonej talii.
   * *Kliknięcie:* kliknij bezpośrednio w wybrany przedział — zakryta karta przeniesie się w to miejsce.
   * *Zmiana decyzji:* przed kliknięciem **„Zatwierdź wybór”** kartę można dowolnie przesunąć do innego przedziału (przeciągając ją albo klikając inny przedział).
2. **Wskazanie przedziału przez przeciwników (faza sprzeciwu):**
   * *Drag & Drop:* przeciągnij kolorowy żeton z górnego wiersza wybranego przeciwnika i upuść go w dowolnym **wolnym** przedziale na środkowej talii.
   * *Kliknięcie:* kliknij żeton w górnym wierszu przeciwnika (zostanie zaznaczony), a następnie kliknij wolny przedział na środkowej talii.
   * *Ograniczenia widoczne od razu w UI:*
     * przedział zajęty przez zakrytą kartę aktywnego gracza jest zablokowany,
     * przedział, na którym leży już czyjś żeton, jest zablokowany (max 1 żeton na przedział),
     * przeciwnik, który wyłożył już 1 żeton w tej turze, ma nieaktywny stos żetonów (max 1 żeton na przeciwnika),
     * kliknięcie położonego już żetonu (przed odkryciem karty) zdejmuje go z powrotem do wiersza przeciwnika — umożliwia poprawę pomyłki.

---

## 5. Maszyna stanów tury (State Machine)

Każda tura przechodzi przez ściśle zdefiniowane stany zarządzane przez backend. Zapewnia to ochronę przed przypadkowymi kliknięciami oraz gwarancję spójności reguł.

```mermaid
stateDiagram-v2
    [*] --> CHOOSE_ACTION

    CHOOSE_ACTION --> LISTENING_AND_PLACING : Losuj utwór
    CHOOSE_ACTION --> GUARANTEED_REVEALED : Kup kartę (3 żetony)

    LISTENING_AND_PLACING --> LISTENING_AND_PLACING : Odtwórz / Powtórz (max 3x)
    LISTENING_AND_PLACING --> LISTENING_AND_PLACING : Pomiń utwór (1 żeton -> nowy utwór)
    LISTENING_AND_PLACING --> CHALLENGING : Zatwierdź wybrany przedział

    CHALLENGING --> CHALLENGING : Dodaj / usuń żeton sprzeciwu
    CHALLENGING --> REVEALED : Odkryj kartę

    REVEALED --> GAME_FINISHED : Ktoś ma 10 kart
    REVEALED --> CHOOSE_ACTION : Zakończ turę (+ opcjonalny 1 żeton)

    GUARANTEED_REVEALED --> GAME_FINISHED : Aktywny gracz ma 10 kart
    GUARANTEED_REVEALED --> CHOOSE_ACTION : Zakończ turę (+ opcjonalny 1 żeton)

    GAME_FINISHED --> [*]
```

### Opis poszczególnych faz

1. **`CHOOSE_ACTION` (Początek tury)**
   * Aktywny gracz ma do wyboru:
     * **„Losuj utwór”** (standardowa tura),
     * **„Kup gwarantowaną kartę (3 żetony)”** (aktywne tylko gdy gracz ma $\ge 3$ żetony).
2. **`LISTENING_AND_PLACING` (Odsłuch i wybór miejsca)**
   * Utwór jest wylosowany (zakryty). Dostępne akcje:
     * **Odtwórz / Powtórz** (limit: 3 odsłuchania dla bieżącego utworu),
     * **Pomiń utwór (1 żeton)** (aktywne gdy gracz ma $\ge 1$ żeton; odrzuca utwór, losuje nowy, resetuje licznik odsłuchań do `0/3`),
     * **Umieszczenie / przestawienie zakrytej karty** w wybranym przedziale na osi czasu,
     * **„Zatwierdź wybór”** (aktywne dopiero po wybraniu przedziału — blokuje pozycję karty i przechodzi do fazy sprzeciwu).
3. **`CHALLENGING` (Faza sprzeciwu)**
   * Pozostali gracze mogą dokładać po max 1 kolorowym żetonie w wolnych przedziałach środkowej talii (lub pominąć sprzeciw, jeśli wszyscy zgadzają się z wyborem).
   * Przycisk **„Odkryj kartę!”** zamyka fazę i uruchamia rozstrzygnięcie.
4. **`REVEALED` / `GUARANTEED_REVEALED` (Odkrycie i zakończenie tury)**
   * Zakryta karta odwraca się, ujawniając **rok, tytuł i wykonawcę**.
   * Jeśli wygrał przeciwnik — karta zostaje dodana do jego osi czasu w poprawne chronologicznie miejsce (wiersz tego gracza krótko się podświetla).
   * Wszystkie żetony użyte w fazie sprzeciwu przepadają (wracają do banku).
   * **Sprawdzenie zwycięstwa:** jeśli jakikolwiek gracz osiągnął **10 kart**, gra natychmiast przechodzi do ekranu zwycięstwa (`GAME_FINISHED`).
   * Jeśli gra trwa dalej: wyświetla się prosty wybór **„Przyznaj 1 żeton bonusowy (opcjonalnie)”** (przyciski z imionami graczy w ich kolorach lub „Bez żetonu”) oraz przycisk **„Następna tura”**.

---

## 6. Reguła matematyczna przedziałów i rozstrzygania

Aby uniknąć jakichkolwiek błędów brzegowych (zwłaszcza dla **tego samego roku wydania**), backend i frontend stosują jednoznaczne indeksowanie przedziałów:

* Jeśli talia aktywnego gracza zawiera $N$ kart posortowanych rosnąco po roku wydania ($c_0, c_1, \dots, c_{N-1}$), to istnieje dokładnie **$N + 1$ przedziałów** o indeksach $0, 1, \dots, N$:
  * **przedział `0`** (przed pierwszą kartą): poprawny, gdy $\text{rok} \le c_0.\text{rok}$,
  * **przedział `i`** ($0 < i < N$, między $c_{i-1}$ a $c_i$): poprawny, gdy $c_{i-1}.\text{rok} \le \text{rok} \le c_i.\text{rok}$,
  * **przedział `N`** (po ostatniej karcie): poprawny, gdy $\text{rok} \ge c_{N-1}.\text{rok}$.
* Zastosowanie nieostrych nierówności ($\le$, $\ge$) automatycznie realizuje zasadę, że przy **tym samym roku wydania** poprawne jest położenie karty zarówno przed, jak i po istniejącej karcie.
* **Kolejność rozstrzygania przy odkryciu:**
  1. Najpierw sprawdzany jest przedział **aktywnego gracza** — jeśli jest poprawny, wygrywa aktywny gracz (zapewnia to pierwszeństwo przy remisie roku).
  2. Jeśli aktywny gracz się pomylił, sprawdzane są przedziały ze zgłoszonych żetonów sprzeciwu — wygrywa przeciwnik, którego przedział spełnia warunek (karta trafia do **jego** talii w automatycznie wyznaczone miejsce chronologiczne).
  3. Jeśli żaden przedział nie jest poprawny, karta trafia na **stos odrzucony**.

---

## 7. Szczegółowe endpointy API dla mechanik tury

Rozszerzenie ogólnego kontraktu z [ARCHITEKTURA.md](./ARCHITEKTURA.md) o konkretne akcje maszyny stanów:

| Endpoint | Metoda | Payload (wejście) | Działanie backendu |
| :--- | :---: | :--- | :--- |
| `/api/games/{id}/turn/draw` | `POST` | — | Losuje ukryty utwór (z uwzględnieniem historii LRU), przechodzi do `LISTENING_AND_PLACING`. |
| `/api/games/{id}/turn/buy-card` | `POST` | — | Pobiera 3 żetony, losuje i odkrywa kartę w talii aktywnego gracza; przechodzi do `GUARANTEED_REVEALED` (lub `GAME_FINISHED`). |
| `/api/games/{id}/turn/skip` | `POST` | — | Pobiera 1 żeton, przenosi bieżący utwór na stos odrzucony (i do historii), losuje nowy utwór z `play_count = 0`. |
| `/api/games/{id}/turn/place` | `POST` | `{ "slot_index": int }` | Zatwierdza wybrany przedział aktywnego gracza, przechodzi do `CHALLENGING`. |
| `/api/games/{id}/turn/challenges` | `PUT` | `{ "challenges": [{ "player_id", "slot_index" }] }` | Waliduje (max 1 żeton/gracza, wolne przedziały, dostępność żetonów) i zapisuje żetony sprzeciwu w SQLite. |
| `/api/games/{id}/turn/reveal` | `POST` | — | Odkrywa kartę, rozstrzyga zwycięzcę rundy, usuwa zużyte żetony sprzeciwu, sprawdza warunek 10 kart (`REVEALED` lub `GAME_FINISHED`). |
| `/api/games/{id}/turn/finish` | `POST` | `{ "bonus_token_player_id": str \| null }` | Opcjonalnie dodaje 1 żeton wybranemu graczowi, przełącza na kolejnego gracza (`CHOOSE_ACTION`). |

> Każdy z powyższych endpointów zwraca kompletny, aktualny obiekt `GameStateResponse` (zawsze bez metadanych nieodkrytej karty w fazach `LISTENING_AND_PLACING` i `CHALLENGING`), dzięki czemu frontend po każdej akcji ma spójny stan do wyrenderowania.
