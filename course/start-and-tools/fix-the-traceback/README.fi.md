# Korjaa jäljitys

Päivystäjä teki skriptin lokiraporttia varten, ja se kaatuu heti yhteenvedon ensimmäisellä rivillä.
Sinun pitää lukea jäljitys ja korjata funktio.

## Tehtävä

Tiedostossa `solution.py` on jo funktio `summary_line(level: str, count: int) -> str`, mutta se
kaatuu. Aja tarkistus ja etsi sen tulosteesta raportti kaatuneesta testistä. Koko tulosteen
viimeinen rivi on yhteenveto `3 failed`, ja tarvitsemasi tiedot ovat ylempänä, kaatumisen
yksityiskohdissa:

```text
>       return level + ": " + count + " lines"
               ^^^^^^^^^^^^^^^^^^^^
E       TypeError: can only concatenate str (not "int") to str

solution.py:3: TypeError
```

Merkki `>` osoittaa kaatuneen koodirivin, rivi, jossa on `E`, kertoo poikkeuksen tyypin ja
viestin, ja `solution.py:3` on tiedosto ja rivinumero.

Funktion pitää palauttaa lokitason yhteenvetorivi:

- `summary_line("ERROR", 3)` - `"ERROR: 3 lines"`;
- `summary_line("WARN", 0)` - `"WARN: 0 lines"`;
- `summary_line("ERROR", 1)` - `"ERROR: 1 line"`: yhdelle riville sana on yksikössä.

`level` on yksi tasoista `DEBUG`, `INFO`, `WARN`, `ERROR`, ja `count` on kokonaisluku, joka on
vähintään nolla.

## Miten tarkistat

```sh
uv run pycourse start fix-the-traceback
uv run pycourse check fix-the-traceback
uv run pycourse hint fix-the-traceback
```

`start` luo tiedoston `work/fix-the-traceback/solution.py`, jossa on funktion kaatuva versio.
Komennon `check` tulosteessa jokaisella kaatuneella testillä on lohko, jossa on `>`, rivi `E` ja
`solution.py:3`.
