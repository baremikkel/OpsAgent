---
name: dagsstart
description: Starter en arbejdsdag på OpsAgent. Finder den næste plandag, der ikke er lavet, i notes/fremskridt.md og opretter dagens note. Med "næste" tilføjes den følgende plandag til dagens note (arbejde forud). Med "P07" vælges en bestemt plandag.
disable-model-invocation: true
argument-hint: "[næste | PXX]"
---

# Dagsstart

Forløbet følger **plandage** (P01–P26) i `notes/fremskridt.md` og ikke kalenderen. Noter navngives efter kalenderdato (`notes/<ÅÅÅÅ-MM-DD>.md`), og én note kan dække flere plandage.

## 1. Find ud af, hvad der skal ske
- **Dato:** `date +%F` og ugedagen.
- Læs `notes/fremskridt.md`, og find **næste plandag**: den første linje, der ikke er `[x]`. En linje markeret 🟡 delvist tæller som ikke færdig, så den fortsætter man med.
- Tjek, om `notes/<dato>.md` findes, og læs i så fald feltet **Plandage**.
- Ud fra argumentet (`$ARGUMENTS`):

| Argument | Dagens note findes ikke | Dagens note findes |
|---|---|---|
| *(intet)* | Opret noten med **næste plandag** | Overskriv ikke noten. Vis, hvilke plandage den dækker, og foreslå `/dagsstart næste`, hvis de ser færdige ud. |
| `næste` | Som *(intet)* | **Tilføj** den første plandag, der hverken er `[x]` eller allerede står i noten, til samme note |
| `PXX` | Opret noten med plandag PXX | Tilføj PXX til samme note |

## 2. Hent plandagens indhold
Find afsnittet i `docs/traeningsplan-december-opsagent.md`. Plandagens dato står i `fremskridt.md`, f.eks. `P02 · 1/12` → `### Tirsdag 1/12`. Brug:
- **Øvelse** som mål med afkrydsning (`- [ ]`)
- **Læs** og **Kursus** med links

## 3. Skriv noten
**Ny note:** Kopiér `notes/_skabelon.md` til `notes/<dato>.md`, og udfyld:
- overskriften med dato og ugedag
- **Plandage** (f.eks. `P02`)
- **Tempo** (se nedenfor)
- afsnittet `## 🎯 Mål: P02 <emne>` med målene
- **Læst** og **Kursus** med plandagens læsemateriale og kursusmoduler som punkter, så brugeren kan udfylde pointerne

**Tilføj til en eksisterende note (arbejde forud):**
- Tilføj plandagen til feltet **Plandage** (f.eks. `P02, P03`), og opdatér **Tempo**.
- Indsæt et nyt afsnit `## 🎯 Mål: P03 <emne>` lige efter det sidste mål-afsnit.
- Tilføj P03's læsemateriale og kursus under **Læst** og **Kursus**, markeret med `(P03)`.
- Ret ikke i noget, brugeren selv har skrevet.

**Ekstra mål:** Hvis den forrige note har punkter under **I morgen** eller i feedbacken under **Forslag til i morgen**, så tilføj dem som mål i det første mål-afsnit.

## 4. Tempo
Sammenlign plandagens planlagte dato med dagens dato. Tæl kun arbejdsdage i planen; søndage og 24.–26.12 og 1.1 er fri.
- Plandagen ligger **efter** i dag: "N dage foran planen"
- Den ligger **før** i dag: "N dage bagud". Nævn, at bufferen 4.–8. januar kan opsamle det.
- Ellers: "på planen"

## 5. Svar i chatten (højst 5 linjer)
- Hvilke plandage dagens note nu dækker, og tempoet.
- Det vigtigste at nå i dag.
- **Hvis det er arbejde forud:** Mind kort om at skrive 2–3 linjer under *Det har jeg lært* om det, der lige er lavet, før der skiftes emne.
- **Hvis brugeren er 3 eller flere dage foran:** Foreslå at bruge en del af forspringet på dybde frem for fart, f.eks. flere tests, bedre evaluering eller at læse de valgfrie artikler.
- **Hvis det er en fridag:** Sig det venligt, men hjælp alligevel.

Skriv ikke koden for brugeren. Det er et træningsforløb.
