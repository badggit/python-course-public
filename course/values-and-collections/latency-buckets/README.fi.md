# Viivelokerot

Tämä jatkaa jakolaskua käsittelevän oppitunnin minieditoria: siellä löysit yhden viiveen lokeron
numeron, ja täällä lasket, montako viivettä päätyi kuhunkin lokeroon.

## Tehtävä

Kirjoita tiedostoon `solution.py` funktio
`bucket_counts(latencies_ms: list[int], size: int) -> dict[int, int]`. Se saa listan viiveitä
millisekunteina (kokonaislukuja, vähintään nolla) ja lokeron leveyden `size` (kokonaisluku, suurempi
kuin nolla) ja palauttaa sanakirjan: avain on lokeron numero, arvo on lokeroon päätyneiden viiveiden
määrä.

- Viiveen `ms` lokeron numero on `ms // size`: kun `size = 100`, viiveet 0-99 ms päätyvät
  lokeroon `0` ja 100-199 ms lokeroon `1`.
- Lokeroita, joissa ei ole viiveitä, ei ole sanakirjassa.
- Tyhjä lista antaa tyhjän sanakirjan `{}`.
- Sekä avaimet että arvot ovat `int`-arvoja. Funktio ei muuta alkuperäistä listaa.
- Avainten järjestystä ei tarkisteta: sanakirjoja verrataan operaattorilla `==`.

```python
bucket_counts([12, 40, 120], 100)
# {0: 2, 1: 1}
bucket_counts([99, 150, 199], 100)
# {0: 1, 1: 2}
bucket_counts([], 100)
# {}
```

## Miten tarkistat

```sh
uv run pycourse start latency-buckets
uv run pycourse check latency-buckets
uv run pycourse hint latency-buckets
```

`start` luo tiedoston `work/latency-buckets/solution.py`, jossa on tynkä.
