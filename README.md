# OpsAgent

En AI-agent, der overvåger og fejlsøger Linux-servere. Den er bygget med Claude, værktøjskald, RAG, MCP og LangGraph.

> 🚧 Under udvikling, december 2026. Se [træningsplanen](docs/traeningsplan-december-opsagent.md).

## Status
**Virker nu:** CLI'en analyserer en logfil og returnerer en valideret JSON-diagnose (severity, service, årsag, beviser, forslag til løsning og confidence). Resten nedenfor er planlagt.

## Hvad den skal kunne
- **CLI:** `opsagent <logfil>` giver en struktureret diagnose af en logfil. ✅
  Kommandoen hedder ikke `analyze` endnu. Med kun én kommando lægger Typer den sammen med selve programmet, og `analyze` bliver først en underkommando, når `ask` kommer til.
- **Agent:** `opsagent ask "Hvorfor er webserveren nede?"`. Agenten undersøger selv disk, services, processer og logs og slår op i dokumentation og runbooks.
- **MCP-server:** Fejlsøg serveren direkte fra Claude Code.
- **Sikkerhed:**
  - Værktøjerne er som standard kun læsende, og der er en allowlist over services.
  - Agenten må ikke ændre noget uden godkendelse fra et menneske.
  - En audit-log registrerer hvert værktøjskald.

## ⚠️ Sikkerhed
Fejlscenarier (`scenarios/break_things.sh`) og skrivende værktøjer må **kun** køres i en test-VM (`opstest`, Multipass) eller i WSL, aldrig på en rigtig maskine eller server.

## Kom i gang
Kræver Python 3.12 og [uv](https://docs.astral.sh/uv/).
```bash
git clone <repo-url> && cd opsagent
uv sync                                    # installerer afhængigheder og opsagent-kommandoen
cp .env.example .env                       # indsæt din API-nøgle og vælg model
cp config.example.toml config.local.toml   # tilpas til maskinen
```
Hele opsætningen for Ubuntu og Windows/WSL er beskrevet i [træningsplanen](docs/traeningsplan-december-opsagent.md#️-opsætning-på-to-maskiner).

## Brug
```bash
uv run opsagent evals/logs/nginx_config_error.log            # de sidste 50 linjer (standard)
uv run opsagent evals/logs/nginx_config_error.log --last 200 # de sidste 200 linjer
```

Resultatet skrives som ren JSON på stdout. Fejl og beskeder går til stderr, så outputtet kan sendes videre, f.eks. `| jq .severity`. Eksempel (forkortet):
```json
{
  "severity": "error",
  "service": "nginx",
  "probable_cause": "Ugyldig listen-parameter i nginx-konfigurationen ...",
  "evidence": ["[emerg] 19423#19423: invalid parameter \"listen\" in /etc/nginx/sites-enabled/default:23"],
  "suggested_fix": "Ret linje 23, og tjek med nginx -t ...",
  "confidence": 0.95
}
```

| Exit-kode | Betydning |
|---|---|
| 0 | Analysen lykkedes |
| 1 | Logfilen er tom |
| 2 | Forkert brug: filen findes ikke, er en mappe, eller `--last` er under 1 |

### ⚠️ Privatliv
Logfilen sendes til Anthropics API. Systemlogs indeholder brugernavne, IP-adresser og hostnavne, og der er endnu ingen rensning af dem. Brug derfor testlogs fra `evals/logs/` eller logs fra test-VM'en `opstest`, ikke din egen maskines `/var/log/syslog`.

## Tests
```bash
uv run pytest
```
API'et er mocket, så testene er gratis og kræver ingen API-nøgle. De dækker schemaet (`LogAnalysis`), normalisering af servicenavne, prisberegning og CLI'en (exit-koder, `--last` og JSON-output).

## Evaluering
`evals/` indeholder 15 testlogs med facit i `expected.json`. Kriterier og severity-skala står i [evals/README.md](evals/README.md).
```bash
uv run python evals/run_evals.py   # kalder API'et: koster ca. 0,01 USD pr. kørsel
```
Resultatet gemmes i `evals/results/<tidspunkt>.json`.

Seneste kørsel (3/12-2026, `claude-haiku-5-5`, 15 logs):

| Mål | Resultat |
|---|---|
| Severity | 93 % |
| Service | 80 % |
| Årsag (nøgleord i beviser) | 83 % |
| Pris for hele kørslen | ca. 0,01 USD |

## Daglig rytme med noter og feedback
Kør `/dagsstart` i Claude Code, når dagen begynder. Skriv noter i `notes/<dato>.md` undervejs. Kør `/dagsreview`, når du er færdig for dagen. Se [notes/README.md](notes/README.md).

## Struktur (planlagt)
```
src/opsagent/   kode (nu: CLI, schema, analyse, pris; senere: værktøjer, agent, RAG, MCP-server, LangGraph)
runbooks/       fejlsøgningsguides i markdown
scenarios/      scripts, der fremkalder fejl (kun i test-VM)
evals/          testlogs og evaluering
skills/         Agent Skills (linux-triage)
tests/          pytest
docs/           træningsplan og dokumentation
notes/          daglige noter med feedback fra Claude
.claude/skills/ /dagsstart og /dagsreview
```
