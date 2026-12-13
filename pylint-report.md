# Pylint-raportti

Pylint antaa seuraavan raportin sovelluksesta:

```
************* Module db
db.py:6:0: C0103: Constant name "_wal_enabled" doesn't conform to UPPER_CASE naming style (invalid-name)
db.py:15:4: W0603: Using the global statement (global-statement)
db.py:33:0: W0102: Dangerous default value [] as argument (dangerous-default-value)
db.py:51:0: W0102: Dangerous default value [] as argument (dangerous-default-value)

-----------------------------------------------------------------------------------------------------
Your code has been rated at 9.94/10 (previous run: 9.94/10, +0.01) -- below fail-under threshold (10)
```

Käyn tässä varoitukset läpi tyyppikohtaisesti ja perustelen, miksi kyseisiä asioita ei ole korjattu sovelluksessa.

## Globaaliin muuttujaan "_wal_enabled" liittyvät varoitukset

Pylint huomauttaa siitä, että globaalin muuttujan nimi on pienellä, ja että globaalia muuttujaa käytetään.
```
db.py:6:0: C0103: Constant name "_wal_enabled" doesn't conform to UPPER_CASE naming style (invalid-name)
db.py:15:4: W0603: Using the global statement (global-statement)
```
"_wal_enabled" on tosiaan globaali muuttuja, jolla pidetään kirjaa siitä, että tietokannan Write-Ahead Logging -ominaisuus on päällä.
Muuttujan käyttö on harkittua ja rajattua. Mielestäni vakiot tosiaan kirjoitetaan isolla ja muuttujat pienellä.

## W0102: Dangerous default value [] as argument (dangerous-default-value)

Tietokantakutsut on parametrisoitu SQL-injektion estämiseksi.
Jos SQL-kutsussa ei tarvita argumentteja, käyttää tietokantakutsun toteuttava funktio oletusarvona tyhjää listaa.
Varoitus tarkoittaa, että eri funktiokutsut jakavat lista-olio, joten tulee ongelmia, jos listaan tallennetaan jotain.
Listaan ei kuitenkaan tallenneta mitään, vaan sitä käytetään tyhjän listan oletusargumenttina tietokantakutsuissa.