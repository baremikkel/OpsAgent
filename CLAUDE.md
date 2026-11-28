# OpsAgent: kontekst til Claude

Det her er et **træningsprojekt**. Mikkel lærer AI-udvikling (Claude API, værktøjskald, ReAct, RAG, MCP, LangGraph) ved at bygge OpsAgent, en agent, der fejlsøger Linux-servere. Planen ligger i `docs/traeningsplan-december-opsagent.md`, og de daglige noter ligger i `notes/`.

## Sådan hjælper du bedst
- **Han skal selv skrive koden.** Forklar, giv hints, og peg på dokumentation. Skriv kun kode, når han udtrykkeligt beder om det.
- Han er uddannet softwareingeniør med erfaring i MLOps og Linux, så du skal ikke forklare det grundlæggende.
- Svar på dansk, medmindre han skriver på engelsk.

## Sikkerhedsregler (vigtige)
- `scenarios/break_things.sh` og skrivende værktøjer (f.eks. `restart_service`) må **kun** køre i test-VM'en `opstest` (Multipass) eller i WSL. Kør dem aldrig på hans desktop.
- Kør aldrig agenten som root eller med `sudo`.
- Brug ikke `shell=True`, og send ikke brugerinput eller modelinput direkte til shellen.
- `.env` og API-nøgler må aldrig committes eller skrives i noter.

## Projektet
- Python 3.12 med `uv`. Koden ligger i `src/opsagent/`, og testene i `tests/` (pytest).
- Konfiguration per maskine i `config.local.toml` (git-ignoreret), med `config.example.toml` som skabelon.
- Primær maskine: Ubuntu-desktop. Sekundær: Windows med WSL2.

## Plandage og skills
- Forløbet følger **plandage** P01–P26 og ikke kalenderen. Fremskridtet står i `notes/fremskridt.md`. Én dagsnote kan dække flere plandage.
- `/dagsstart` opretter dagens note med den næste plandag, der ikke er lavet. `/dagsstart næste` tilføjer den følgende plandag til samme note, og `/dagsstart PXX` vælger en bestemt plandag.
- `/dagsreview` gennemgår dagens note og kodeændringer, skriver feedback i noten og opdaterer `fremskridt.md`.
