# Nähdään elokuvissa -sivusto


**Kurssin tietokannat ja web-ohjelmointi kurssityö**

Sovelluksessa käyttäjät pystyvät merkitsemään, milloin ja missä ovat katsoneet elokuvia muiden käyttäjien kanssa. Näytökseen kirjataan aika ja paikka (esim. "Tennispalatsi 3"). Näytökseen merkitään myös keiden käyttäjien kanssa elokuva on nähty. Tämä on pakollinen tieto, eli palveluun kirjataan vain yhdessä muiden käyttäjien kanssa katsottuja elokuvia. Duplikaattitapahtumaa ei voi lisätä, eli tapahtuman täytyy erota muista ainakin elokuvan, ajan, tai paikan suhteen.

Käyttäjä voi lisätä näytökseen myös avainsanoja elokuvan genreen ja tapahtuman luonteeseen liittyen. Omat avainsanojen lisäykset voi peruuttaa näytöksen sivulla.

Käyttäjä voi kommentoida näytöksiä. Omia kommentteja voi muokata ja poistaa.

Käyttäjä voi lisätä itsensä mihin tahansa näytökseen.

Koska näytökset ovat kaikkien yhteisiä, niin niitä ei voi poistaa tai muokata miten sattuu. Kaikki alunperin tapahtumaan merkityt käyttäjät (mukaanlukien lisääjä) saa viiden minuutin ajan muokata tapahtumaa tai poistaa sen kokonaan. Muutoin käyttäjät voivat poistaa ainoastaan itsensä tapahtumasta. Kun viimeinen käyttäjä poistaa itsensä, myös katsomiskerta tuhoutuu.

Näytöksiä voi selata ja hakea sijainnin, osallistujien, elokuvan, tägien, ja/tai kommenttien sisällön perusteella.

Käyttäjäsivulla näkee käyttäjästä tilastoja, näytökset, joihin on osallistunut, ja omat kommentit.
<br><br>

**Kielet**

Sovelluksen käyttöliittymän ja README.md-tiedoston kieli on suomi. Sovelluksen teknisen toteutuksen (koodi, tietokanta, commit-viestit) kieli on englanti.

**Tehokkuus**

schema.sql:ään on toteutettu viisi indeksiä.
Näitä on testattu sadalla tuhannella näytöksellä, joissa on kymmenen viestiä, kymmenen tagia, ja 3-5 käyttäjää. Käyttäjiä tietokannassa oli 1000.
Sivun latausajat (etusivu/hakusivu) kolmella eri indeksikonfiguraatiolla:

| Konfiguraatio               | Viimeksi lisätyt ensin | Näytösaika: vanhin ensin | Nimi (Ö-A)  |
|-----------------------------|------------------------|--------------------------|-------------|
| Ilman indeksejä             | 0,3 s                  | 0,3-0,5 s                | 0,4–0,5 s   |
| Vain Events-taulun indeksit | 0,3 s                  | 0,3 s                    | 0,3–0,4 s   |
| Kaikki indeksit             | enintään 0,04 s        | 0,04 s                   | 0,08–0,21 s |

Mittaukset tehtiin ensimmäisestä ja toisesta sivusta, sekä joistakin myöhemmistä sivuista kuten 2009.
Myöhemmin tulevat sivut olivat järestään hieman hitaampia kuin ensimmäinen sivu.
Tuloksista nähdään, että tagauksien ja viestien indeksointi on paljon tärkeämpää suorituskyvyn kannalta kuin näytösten indeksointi.
Nämä tiedot haetaan omilla SQL-kyselyillään events.py:n näytöstenhakufunktiossa search().
Tulokset voivat viitata siihen, että search() saattaisi tehostua, jos koko haun toteuttaisi yhtenä aika monimutkaisena SQL-kyselynä.
Toisaalta indeksit nopeuttavat hakua mukavasti, ja testatulla tietomäärällä search() toimii tarpeeksi hyvin.


**Ohjeet sovelluksen kokeiluun omalla koneella:**


Sovellus käyttää tietokantana SQLite3:ea. Sen tulee olla asennettuna, tällä tai vastaavalla komennolla:
```
sudo dnf install sqlite3
```


Ohjelman ajamiseen suositellaan virtuaaliympäristöä, joka luodaan seuraavasti:
```
python3 -m venv venv
```


Virtuaaliympäristö käynnistetään seuraavasti:
```
source venv/bin/activate
```


Seuraavalla komennolla poistutaan virtuaaliympäristöstä:
```
deactivate
```

Kun SQLite3 on asennettuna, ja virtuaaliympäristö päällä, voit luoda esimerkkidatalla populoidun tietokannan komennolla (jos haluat tyhjän tietokannan käytä komentoa "sqlite3 database.db < schema.sql"):
```
python3 seed.py
```


Sovellus käyttää Flaskia, joka asennetaan virtuaaliympäristössä seuraavasti:
```
pip install flask
```


Sovellus käynnistetään komennolla
```
flask run
```
