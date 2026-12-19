# Fotosorteerder

Een klein programma voor Windows dat al je foto's van je iPhone en je laptop in één nette verzameling zet.

Alles gebeurt op je eigen laptop. Geen internet, geen AI, geen upload. Het programma leest alleen de datum en de plek die je telefoon al in elke foto opslaat.

## Wat het doet

Het **kopieert** je foto's naar een nieuwe map. Je originelen blijven precies staan waar ze stonden.

```
Gesorteerd/
  Foto's/
    2024/
      03 Maart/
      08 Augustus/
        2024-08-10 Barcelona, Spanje (6 dagen)/
  Video's/2024/05 Mei/
  Screenshots/2023/
  WhatsApp/2022/
  Zonder datum/
  Rapport fotosorteerder.html
```

* **Dubbele foto's** worden maar één keer bewaard. Ook als dezelfde foto als HEIC én JPG bestaat.
* **Uitjes en reizen** krijgen een eigen map met plaatsnaam, op basis van de plek in de foto. Thuis herkent het programma zelf: de plek waar je op de meeste dagen foto's maakt.
* **Live Photo-filmpjes** blijven naast hun foto staan.
* **Screenshots en WhatsApp-plaatjes** gaan apart, zodat je echte foto's overzichtelijk blijven.
* **Opnieuw draaien kan altijd.** Het programma onthoudt wat al gesorteerd is en voegt alleen nieuwe foto's toe. Handig om elke maand even te doen.

## Zo gebruik je het

1. Zorg dat iCloud je foto's echt op je laptop zet. In iCloud voor Windows: Foto's, Opties, vink **Download originelen** aan (of hoe het in jouw versie heet). Anders moeten ze tijdens het sorteren nog worden gedownload.
2. Dubbelklik op **Fotosorteerder.exe**. Windows kan de eerste keer waarschuwen omdat het programma niet van een bekende uitgever komt: klik op *Meer informatie* en dan *Toch uitvoeren*.
3. Voeg alle mappen toe waar foto's staan. Je iCloud-map staat er meestal al in.
4. Kies een doelmap met genoeg ruimte. Het programma controleert dat zelf.
5. Klik eerst op **Proefronde**. Je krijgt een rapport te zien met wat er gaat gebeuren, zonder dat er iets gekopieerd wordt.
6. Klopt het? Klik op **Sorteren**.

Ben je tevreden met de nieuwe verzameling, dan kun je zelf besluiten de oude mappen op te ruimen. Het programma verwijdert nooit iets.

## Bouwen (voor de techniek)

Bij elke wijziging in deze map bouwt GitHub Actions automatisch `Fotosorteerder.exe` (workflow *Fotosorteerder bouwen*). Het bestand staat bij de laatste run onder *Artifacts*.

Zelf draaien met Python: `pip install -r requirements.txt`, maak `plaatsen.csv` met `maak_plaatsen.py` (zie de workflow) en start `python fotosorteerder.py`.
