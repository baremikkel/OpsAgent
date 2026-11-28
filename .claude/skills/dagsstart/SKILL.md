---
name: dagsstart
description: Opretter dagens note i notes/ ud fra skabelonen og udfylder dagens emne og mål fra træningsplanen. Bruges, når Mikkel starter en arbejdsdag på OpsAgent.
disable-model-invocation: true
---

# Dagsstart

Opret dagens note til OpsAgent-træningsforløbet.

1. **Find datoen.** Brug dagens dato (kør `date +%F`). Hvis brugeren har angivet en dato som argument (`$ARGUMENTS`), så brug den i stedet.
2. **Tjek, om noten findes.** Hvis `notes/<dato>.md` allerede findes, så lad den være og fortæl, at den findes. Overskriv den aldrig.
3. **Find dagen i planen.** Læs `docs/traeningsplan-december-opsagent.md`, og find afsnittet for datoen (f.eks. `### Tirsdag 1/12`). Hvis datoen ikke findes i planen (fridag, buffer eller efter forløbet), så skriv det i noten og spørg, hvad brugeren vil arbejde på.
4. **Opret noten.** Kopiér `notes/_skabelon.md` til `notes/<dato>.md`, og udfyld:
   - overskriften med dato, ugenummer og ugedag
   - **Dagens emne fra planen** med overskriften fra planen
   - **Mål for i dag** med dagens øvelser som afkrydsningspunkter (`- [ ]`)
   - under **Læst** og **Kursus** dagens læsemateriale og kursusmoduler med links fra planen, så brugeren bare kan udfylde pointerne
5. **Se på i går.** Hvis gårsdagens note har punkter under **I morgen**, eller hvis feedbacken fra Claude har forslag til næste dag, så tilføj dem som ekstra mål.
6. **Giv et kort overblik** i chatten (3–5 linjer): hvad dagen handler om, og hvad det vigtigste at nå er. Skriv ikke koden for brugeren. Det er et træningsforløb.
