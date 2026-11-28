# OpsAgent

En AI-agent, der overvåger og fejlsøger Linux-servere. Den er bygget med Claude, værktøjskald, RAG, MCP og LangGraph.

> 🚧 Under udvikling, december 2026. Se [træningsplanen](docs/traeningsplan-december-opsagent.md).

## Hvad den skal kunne
- **CLI:** `opsagent analyze /var/log/syslog` giver en struktureret diagnose af en logfil.
- **Agent:** `opsagent ask "Hvorfor er webserveren nede?"`. Agenten undersøger selv disk, services, processer og logs og slår op i dokumentation og runbooks.
- **MCP-server:** Fejlsøg serveren direkte fra Claude Code.
- **Sikkerhed:**
  - Værktøjerne er som standard kun læsende, og der er en allowlist over services.
  - Agenten må ikke ændre noget uden godkendelse fra et menneske.
  - En audit-log registrerer hvert værktøjskald.

## ⚠️ Sikkerhed
Fejlscenarier (`scenarios/break_things.sh`) og skrivende værktøjer må **kun** køres i en test-VM (`opstest`, Multipass) eller i WSL, aldrig på en rigtig maskine eller server.

## Kom i gang
```bash
git clone <repo-url> && cd opsagent
cp .env.example .env                       # indsæt din API-nøgle
cp config.example.toml config.local.toml   # tilpas til maskinen
```
Hele opsætningen for Ubuntu og Windows/WSL er beskrevet i [træningsplanen](docs/traeningsplan-december-opsagent.md#️-opsætning-på-to-maskiner).

## Daglig rytme med noter og feedback
Kør `/dagsstart` i Claude Code, når dagen begynder. Skriv noter i `notes/<dato>.md` undervejs. Kør `/dagsreview`, når du er færdig for dagen. Se [notes/README.md](notes/README.md).

## Struktur (planlagt)
```
src/opsagent/   kode (CLI, værktøjer, agent, RAG, MCP-server, LangGraph)
runbooks/       fejlsøgningsguides i markdown
scenarios/      scripts, der fremkalder fejl (kun i test-VM)
evals/          testlogs og evaluering
skills/         Agent Skills (linux-triage)
tests/          pytest
docs/           træningsplan og dokumentation
notes/          daglige noter med feedback fra Claude
.claude/skills/ /dagsstart og /dagsreview
```
