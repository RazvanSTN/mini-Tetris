# mini-Tetris

**Repository GitHub:** https://github.com/RazvanSTN/mini-Tetris

## Descriere

mini-Tetris este un clon de Tetris pentru desktop, scris în Python cu pygame. Aplicația are trei părți principale:

- **Ecran principal (meniu):** Play, Settings, Quit. Din Play se alege între modul Solo și Multiplayer. Din Settings se pot schimba skin-urile pieselor, tastele (keybinds) și sunetele (volum + mute).
- **Single player:** Tetris clasic, cu zonă de *hold*, coadă cu următoarele piese și scor / highscore păstrat între sesiuni.
- **Multiplayer 1v1:** un jucător face *Host* (deschide un port), celălalt face *Join* (introduce IP-ul și portul). Liniile completate trimit linii „garbage” către adversar, în stil tetr.io.

## Limbaje / tehnologii

- Python 3
- pygame (grafică, input, sunet)
- Module standard Python: `socket`, `threading`, `json` (rețea pentru multiplayer)
- Git / GitHub pentru lucrul în echipă

## Cerințe și instalare

**Pentru a rula jocul trebuie instalat `pygame`.**

```bash
pip install pygame
```

sau, din folderul proiectului:

```bash
pip install -r requirements.txt
```
sau
```
sudo apt install pygame
```

## Rulare / utilizare

```bash
git clone https://github.com/RazvanSTN/mini-Tetris.git
cd mini-Tetris
pip install -r requirements.txt
python home.py
```

Jocul pornește din `home.py`. Funcționează pe Windows și Linux.

**Multiplayer:**
1. Un jucător alege *Play → Multiplayer → Host* și introduce un port. Portul trebuie să fie accesibil celuilalt jucător (rețea locală, port forwarding sau o rețea virtuală de tip Hamachi).
2. Celălalt jucător alege *Play → Multiplayer → Join* și introduce IP-ul și portul gazdei.

Tastele pot fi schimbate din *Settings → Keybinds*.

## Structura proiectului

| Fișier / folder | Rol | 
|---|---|
| `home.py` | punct de intrare, meniul principal și setările |
| `game_loop.py` | partea grafică: desenarea tablei, pieselor, hold, next queue, input |
| `game.py` | logica jocului (fără pygame) |
| `board.py` | tabla de joc |
| `piece_logic.py` | piesele și rotațiile lor |
| `multiplayer.py` | conexiunea de rețea (un socket TCP, mesaje JSON) |
| `Skins/`, `Fonts/`, `Sounds/` | resurse (imagini, fonturi, sunete) |
| `requirements.txt` | dependențe |

## Capturi de ecran

<!-- Adăugați aici 2-3 capturi JPEG (meniu, solo, multiplayer), ex.: ![Solo](screenshots/solo.jpg) -->
![Multiplayer](MultiplayerDemo.png)

## Contribuția fiecărui membru

- **Serghei Tirulnic** (GitHub: T-Serghei): partea grafică, în principal `game_loop.py` și `home.py` (meniu, setări, skin-uri, hold și coada de piese, afișarea adversarului în multiplayer).
- **Răzvan** (GitHub: RazvanSTN): logica jocului (`piece_logic.py`, `board.py`, `game.py`) și partea de rețea (`multiplayer.py`).

## Dificultăți întâmpinate și soluții

- **Separarea logicii de grafică:** am ținut logica jocului independentă de pygame (`game.py` nu importă pygame), ca să putem lucra în paralel și să refolosim aceeași logică în solo și multiplayer.
- **Multiplayer prin socket:** sincronizarea stării jocului între doi jucători a fost rezolvată cu un thread în fundal pentru trimitere/primire și mesaje JSON, concepte invatate la SO care au fost dificile din invatarea sintaxei specifice Python; am ales metoda simplă cu port deschis, fără server central.
- **Lucrul simultan în echipă:** am folosit un repo Git comun și am împărțit fișierele pe responsabilități, ca să evităm conflictele la merge.