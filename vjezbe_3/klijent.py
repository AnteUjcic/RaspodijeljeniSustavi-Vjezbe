import argparse
import asyncio
from collections import Counter
from dataclasses import dataclass
from getpass import getpass
from time import perf_counter
from urllib.parse import quote

import aiohttp

INTERVAL = "jutro"
BROJ_ZAHTJEVA = 160


@dataclass
class Odgovor:
    status: int | str
    ocitanje: object = None
    retry_after: str | None = None

# Nulti zadatak 0.
async def prijava(sesija, url, email, lozinka):
    async with sesija.post(
        f"{url}/auth/login",
        json={"unipu_email": email, "lozinka": lozinka},
        allow_redirects=False,
    ) as odgovor:
        if odgovor.status != 200:
            raise ValueError(f"Prijava nije uspjela (HTTP {odgovor.status}).")
        podaci = await odgovor.json()

    token = podaci.get("access_token") or podaci.get("token")
    if not isinstance(token, str) or not token:
        raise ValueError("JWT nije pronaden u odgovoru prijave. Provjeri shemu u /docs.")
    sesija.headers["Authorization"] = f"Bearer {token}"


async def popis_kamera(sesija, url):
    async with sesija.get(f"{url}/kamere", allow_redirects=False) as odgovor:
        if odgovor.status != 200:
            raise ValueError(f"Popis kamera nije dostupan (HTTP {odgovor.status}).")
        podaci = await odgovor.json()

    kamere = podaci.get("kamere") if isinstance(podaci, dict) else podaci
    if not isinstance(kamere, list) or not kamere:
        raise ValueError("Ocekivan je neprazan popis kamera. Provjeri shemu u /docs.")

    oznake = []
    for kamera in kamere:
        oznaka = kamera.get("oznaka") or kamera.get("kamera_id") or kamera.get("id")
        if not isinstance(oznaka, str) or "grad" not in kamera or "ulaz" not in kamera:
            raise ValueError("Nedostaje oznaka, grad ili ulaz kamere. Provjeri /docs.")
        print(f"{oznaka} | {kamera['grad']} | {kamera['ulaz']}")
        oznake.append(oznaka)
    return oznake
# Nulti zadatak 0.


# Prvi zadatak 1.
async def izmjeri_dohvat(sesija, url, kamere):
    print(f"\nInterval: {INTERVAL}")
    print("Nacin | Trajanje (s) | Uspjesna ocitanja")
    pocetak = perf_counter()
    odgovori = []
    for kamera in kamere:
        odgovori.append(await dohvati_ocitanje(sesija, url, kamera))
    ispisi_mjerenje("Sekvencijalno", pocetak, odgovori)

    for granica in (2, 6):
        semafor = asyncio.Semaphore(granica)

        async def dohvati_uz_semafor(kamera):
            async with semafor:
                return await dohvati_ocitanje(sesija, url, kamera)

        pocetak = perf_counter()
        odgovori = await asyncio.gather(*(dohvati_uz_semafor(kamera) for kamera in kamere))
        ispisi_mjerenje(f"Konkurentno (najvise {granica})", pocetak, odgovori)
# Prvi zadatak 1.

# Drugi zadatak 2.

# 2.1
async def dohvati_ocitanje(sesija, url, kamera, scenarij="normalno", pokusaj=1, timeout=5):
    """Posalji tocno jedan zahtjev i vrati njegov ishod."""
    putanja = f"{url}/kamere/{quote(kamera, safe='')}/ocitanje"
    parametri = {"interval": INTERVAL, "scenarij": scenarij, "pokusaj": pokusaj}
    try:
        async with sesija.get(
            putanja, params=parametri, timeout=aiohttp.ClientTimeout(total=timeout),
            allow_redirects=False,
        ) as odgovor:
            if odgovor.status == 200:
                return Odgovor(200, ocitanje=await odgovor.json())
            await odgovor.read()
            return Odgovor(odgovor.status, retry_after=odgovor.headers.get("Retry-After"))
    except asyncio.TimeoutError:
        return Odgovor("timeout")
    except aiohttp.ClientError as greska:
        return Odgovor(type(greska).__name__)
# 2.1

# 2.2
async def dohvati_s_retry(sesija, url, kamera, scenarij="normalno", timeout=5, ispisi=False):
    """Vrati pokusaje redom; prvi i zadnji trebaju za zavrsni izvjestaj."""
    pokusaji = []
    for broj in range(1, 4):
        odgovor = await dohvati_ocitanje(sesija, url, kamera, scenarij, broj, timeout)
        pokusaji.append(odgovor)
        if ispisi:
            print(f"{kamera}: pokusaj {broj} -> {odgovor.status}")

        if odgovor.status == 200 or broj == 3:
            break
        if odgovor.status in (503, "timeout"):
            cekanje = 0.5 * 2 ** (broj - 1)
        elif odgovor.status == 429:
            if odgovor.retry_after is None:
                break
            try:
                cekanje = int(odgovor.retry_after)
            except ValueError:
                break
            if cekanje < 0:
                break
        else:
            break
        if ispisi:
            print(f"  Cekanje prije sljedeceg pokusaja: {cekanje:g} s")
        await asyncio.sleep(cekanje)
    return pokusaji
# 2.2




# 2.4 i 2.5
async def izmjeri_opterecenje(sesija, url, ponavljaj):
    kamera = "PU-02"
    if ponavljaj:
        pokusaji = await asyncio.gather(*(
            dohvati_s_retry(sesija, url, kamera) for _ in range(BROJ_ZAHTJEVA)
        ))
    else:
        odgovori = await asyncio.gather(*(
            dohvati_ocitanje(sesija, url, kamera) for _ in range(BROJ_ZAHTJEVA)
        ))
        pokusaji = [[odgovor] for odgovor in odgovori]

    prvi = [zapisi[0] for zapisi in pokusaji]
    statusi = Counter(odgovor.status for odgovor in prvi)
    zaglavlja = sorted({
        odgovor.retry_after or "(nema zaglavlja)"
        for odgovor in prvi if odgovor.status == 429
    })
    print(f"Prvi pokusaji: HTTP 200 = {statusi.pop(200, 0)}, HTTP 429 = {statusi.pop(429, 0)}")
    if statusi:
        print(f"Ostali ishodi: {dict(statusi)}")
    print(f"Retry-After za prve 429: {', '.join(zaglavlja) if zaglavlja else '(nema odgovora 429)'}")
    if ponavljaj:
        uspjeli = sum(z[0].status == 429 and z[-1].status == 200 for z in pokusaji)
        print(f"Nakon prvog statusa 429 naknadno uspjelo: {uspjeli}")
# 2.4 i 2.5

def ispisi_mjerenje(naziv, pocetak, odgovori):
    trajanje = perf_counter() - pocetak
    uspjesna = sum(odgovor.status == 200 for odgovor in odgovori)
    print(f"{naziv} | {trajanje:.3f} | {uspjesna}/{len(odgovori)}")


async def pokreni(url, nacin):
    email = input("UNIPU email: ").strip()
    lozinka = getpass("Lozinka: ")
    opterecenje = nacin in ("opterecenje", "opterecenje-retry")
    konektor = aiohttp.TCPConnector(limit=BROJ_ZAHTJEVA if opterecenje else 6)
    async with aiohttp.ClientSession(
        connector=konektor, timeout=aiohttp.ClientTimeout(total=10),
    ) as sesija:
        await prijava(sesija, url, email, lozinka)

        if nacin == "kamere":
            await popis_kamera(sesija, url)
        elif nacin == "mjerenje":
            kamere = await popis_kamera(sesija, url)
            await izmjeri_dohvat(sesija, url, kamere)
        elif nacin == "scenariji":
            for scenarij, broj in (("normalno", 1), ("poteskoce", 1), ("poteskoce", 2)):
                odgovor = await dohvati_ocitanje(sesija, url, "PU-02", scenarij, broj)
                print(f"PU-02 | {scenarij} | pokusaj {broj} -> {odgovor.status}")
        elif nacin == "retry":
            await dohvati_s_retry(sesija, url, "PU-02", "poteskoce", ispisi=True)
        elif nacin == "backoff":
            await dohvati_s_retry(sesija, url, "RO-02", "poteskoce", timeout=1, ispisi=True)
        elif opterecenje:
            await izmjeri_opterecenje(sesija, url, ponavljaj=nacin == "opterecenje-retry")


def main():
    parser = argparse.ArgumentParser(description="Klijent za vjezbu 3")
    parser.add_argument("bazni_url", help="Bazni URL 127.0.0.1:8000, bez /docs")
    parser.add_argument("nacin", choices=(
        "kamere", "mjerenje", "scenariji", "retry", "backoff",
        "opterecenje", "opterecenje-retry",
    ))
    argumenti = parser.parse_args()
    try:
        asyncio.run(pokreni(argumenti.bazni_url.rstrip("/"), argumenti.nacin))
    except ValueError as greska:
        parser.exit(1, f"Greska: {greska}\n")
    except asyncio.TimeoutError:
        parser.exit(1, "Greska: isteklo je vrijeme cekanja na posluzitelj.\n")
    except aiohttp.ClientError as greska:
        parser.exit(1, f"HTTP greska: {type(greska).__name__}. Provjeri URL i mrezu.\n")


if __name__ == "__main__":
    main()


