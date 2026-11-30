# Vježba 3 – Kamere
Klijent je u `klijent.py`. Traži UNIPU email i lozinku pri pokretanju

## Pokretanje
Zadatak 0 je rađen na nastavi. 
Ostali su na serveru koji sam podigao lokalno doma.

```
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
make dev
```

Radi na `http://127.0.0.1:8000`. Prije prvog pokretanja klijenta registriraj se
preko `http://127.0.0.1:8000/docs` (`POST /auth/register`) i spremi lozinku.

Klijent:

```
pip install aiohttp
python klijent.py <bazni_url> <nacin>
```

Primjer: `python klijent.py http://127.0.0.1:8000 mjerenje`

Načini: `kamere`, `mjerenje`, `scenariji`, `retry`, `backoff`, `opterecenje`,
`opterecenje-retry`.

## Zadatak 0 (rađeno na nastavi)

Rute na serveru:

| Metoda | Ruta |
|---|---|
| GET | /health |
| POST | /auth/register |
| POST | /auth/login |
| GET | /kamere |
| GET | /kamere/{kamera_id}/ocitanje |

Registracija je preko Swaggera `POST /auth/register`, a lozinku sam spremio u .gitignore.
Prijava je `POST /auth/login`, JWT se šalje u zaglavlju `Authorization: Bearer <token>`.

Kamere: PU-01, PU-02, RO-01, RO-02, PO-01, PO-02, ulazi sjever/jug.

## Zadatak 1 (interval: jutro)

| Način dohvata | Trajanje (s) | Uspješnih |
|---|---|---|
| Sekvencijalno | 1.808 | 6 |
| Konkurentno, najviše 2 | 0.905 | 6 |
| Konkurentno, najviše 6 | 0.302 | 6 |

Svako očitanje traje oko 0,3 s. Sekvencijalno je 6 × 0,3 ≈ 1,8 s, s 2 zahtjeva
istodobno ide u 3 runde (≈ 0,9 s), a sa 6 sve odjednom (≈ 0,3 s).
Broj vozila je nasumičan pa se zbrojevi razlikuju.

## Zadatak 2

**2.1 – PU-02, HTTP statusi**

| Zahtjev | Status |
|---|---|
| normalno | 200 |
| poteskoce, pokusaj=1 | 503 |
| poteskoce, pokusaj=2 | 200 |

**2.2 – retry:** na 503 ili timeout se zahtjev ponavlja uz veći `pokusaj`, najviše
3 puta. Za PU-02 (poteskoce): pokušaj 1 → 503, pokušaj 2 → 200.

**2.3 – backoff, RO-02 (poteskoce, timeout 1 s):**

```
RO-02: pokušaj 1 → timeout
  Čekanje prije sljedećeg pokušaja: 0.5 s
RO-02: pokušaj 2 → timeout
  Čekanje prije sljedećeg pokušaja: 1 s
RO-02: pokušaj 3 → timeout
```

RO-02 čeka 3 s, a timeout je 1 s, pa svaki pokušaj istekne.

**2.4 – 160 zahtjeva odjednom** (bez semafora, `TCPConnector(limit=160)`):

| | |
|---|---|
| 200 na prvom pokušaju | 119 |
| 429 na prvom pokušaju | 41 |
| Retry-After | 30 |

Server prihvaća najviše 120 istodobnih očitanja, ostali dobiju 429.

**2.5 – čekanje nakon 429:** klijent pročita `Retry-After`, pričeka toliko i ponovi
samo taj zahtjev. Od 40 odbijenih zahtjeva, 40 je naknadno uspjelo.


**3 - Pokus sa studentima:** nemam studenta doma, ali to smo radili na nastavi. Inače mi je zamisao bila doma na 5 različitih uređaja napravit jedan DDoS napad pa onda tako ali ne vidim svrhu kad smo vec radili na nastavi.