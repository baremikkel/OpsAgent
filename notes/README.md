# Noter

- **Én note per arbejdsdag:** `notes/ÅÅÅÅ-MM-DD.md`, lavet ud fra [`_skabelon.md`](_skabelon.md).
- **Plandage:** Forløbet følger plandage (P01–P26) og ikke kalenderen. Dit fremskridt står i [`fremskridt.md`](fremskridt.md). Én arbejdsdag kan dække flere plandage, hvis du er i flow, eller en halv, hvis noget driller.

## Den daglige rytme
1. **Start:** Kør `/dagsstart`. Den finder **den næste plandag, du ikke har lavet**, og opretter dagens note med plandagens emne, mål og læsemateriale. Den fortæller også, om du er foran eller bagud.
2. **I løbet af dagen:** Skriv i noten, især under *Det har jeg lært* og *Spørgsmål og forvirring*.
3. **I flow og vil videre?** Kør `/dagsstart næste`. Den tilføjer den næste plandags mål til *samme* note. Skriv lige 2–3 linjer under *Det har jeg lært* om det, du lige har lavet, før du skifter emne.
4. **Slut:** Commit dit arbejde, og kør `/dagsreview`. Claude gennemgår noten og dine kodeændringer mod alle plandage i noten, skriver feedback nederst og opdaterer `fremskridt.md`.
5. Commit noten og `fremskridt.md`, og push.

## Andre kommandoer
- `/dagsstart P07`: arbejd på en bestemt plandag, f.eks. hvis du vil springe frem eller gentage noget.
- `/dagsreview 2026-12-03`: review en ældre dags note.

Noterne er en del af repoet. De viser din læringsproces, og det kan være en styrke over for arbejdsgivere. Skriv dem derfor, som om andre kan læse dem, og skriv aldrig API-nøgler eller andre hemmeligheder i dem.
