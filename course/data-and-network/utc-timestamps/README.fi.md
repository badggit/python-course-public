# Aika UTC-muodossa

Tämä jatkaa datetime-oppitunnin minieditoria: sama funktio, mutta nyt paketin testit tarkistavat
myös reunatapaukset.

## Tehtävä

Kirjoita tiedostoon `solution.py` funktio `to_utc(text: str) -> str`. Se saa ISO 8601
-aikaleiman, jossa on siirtymä UTC-ajasta, ja palauttaa saman hetken UTC-ajassa
`datetime.isoformat()`-merkkijonona.

- Siirtymä voi olla mikä tahansa: `+02:00`, `-05:00`, `+05:30` tai `Z`. Vastauksessa on aina
  siirtymä `+00:00`, myös kun syötteessä on `Z`.
- Hetki siirretään, sitä ei merkitä uudelleen: `10:00+02:00` on UTC-ajassa `08:00`. Jos aika
  ylittää keskiyön, myös päivämäärä vaihtuu.
- `datetime`-arvon tarkkuus on mikrosekunti. Nollasta poikkeavat sekunnin osat `isoformat()`
  kirjoittaa kuudella numerolla: `10:00:00.250+02:00` antaa `08:00:00.250000+00:00`, ja jos sekunnin
  osa on nolla, se jää tuloksesta kokonaan pois.
- Aikaleima ilman siirtymää, esimerkiksi `2026-03-01T10:00:00`, ei nimeä hetkeä: `ValueError`.
  `astimezone(UTC)` ei nosta sille virhettä, vaan ottaa hiljaa koneen paikallisen vyöhykkeen,
  joten `tzinfo` tarkistetaan itse.
- Teksti, joka ei ole aikaleima, antaa myös `ValueError`-poikkeuksen. Syöte on muodossa, jonka
  `datetime.fromisoformat` ymmärtää. Ääripäivämääriä, joiden hetki UTC-ajassa menee vuosien 1-9999
  ulkopuolelle (niitä `datetime` ei pysty tallentamaan), testit eivät tarkista.

```python
to_utc("2026-03-01T10:00:00+02:00")
# '2026-03-01T08:00:00+00:00'
to_utc("2026-03-01T23:30:00-05:00")
# '2026-03-02T04:30:00+00:00'
to_utc("2026-03-01T10:00:00")
# ValueError
```

## Miten tarkistat

```sh
uv run pycourse start utc-timestamps
uv run pycourse check utc-timestamps
uv run pycourse hint utc-timestamps
```

`start` luo tiedoston `work/utc-timestamps/solution.py`, jossa on tynkä.
