# En service crasher

## Symptomer
- `systemctl status <tjeneste>` viser `failed`, eller den skifter mellem `activating (auto-restart)` og `active`.
- `systemctl --failed` lister tjenesten.
- Tjenesten virker et stykke tid og forsvinder så, eller den svarer kun en gang imellem.
- Loggen viser den samme startbesked igen og igen.

## Undersøg
1. Se tilstand, exit-kode og de seneste loglinjer: `systemctl status <tjeneste>`. Linjen `Main PID: … (code=exited, status=…)` eller `(code=killed, signal=…)` fortæller, hvordan den døde.
2. Se, hvor mange gange systemd har genstartet den, og hvorfor den sidst stoppede: `systemctl show <tjeneste> -p NRestarts -p Result -p ExecMainStatus`
3. Læs journalen for tjenesten siden sidste opstart af maskinen: `journalctl -u <tjeneste> -b --no-pager -n 100`. Brug `-u` og `-b` sammen: `-u` vælger tjenesten, og `-b` begrænser til nuværende boot.
4. Find det tidspunkt, hvor den begyndte at fejle: `journalctl -u <tjeneste> --since "1 hour ago" -p warning`
5. Se, om kernen har dræbt den for at bruge for meget hukommelse: `journalctl -k -b | grep -i -E "out of memory|killed process"`
6. Se tjenestens unit-fil og genstartspolitik: `systemctl cat <tjeneste>`. Kig efter `Restart=`, `RestartSec=`, `ExecStart=` og `User=`.
7. Tjek, at der er plads på disken og i hukommelsen: `df -h` og `free -m`.

## Typiske årsager
- **Fejl i konfigurationen:** tjenesten validerer sin konfiguration ved start og stopper med exit-kode 1. Loggen viser fil og linje. For nginx: se runbooken "Nginx starter ikke".
- **Programmet findes ikke eller kan ikke køres:** `status=203/EXEC`. Stien i `ExecStart=` er forkert, eller filen mangler rettigheden til at køre.
- **Forkert bruger eller rettigheder:** `status=217/USER` eller "Permission denied" i loggen. Brugeren i `User=` findes ikke eller kan ikke læse sine filer.
- **Dræbt af kernen:** `signal=KILL` og "Out of memory" i `journalctl -k`. Tjenesten bruger mere hukommelse, end maskinen har.
- **Crash i programmet:** `signal=SEGV` eller `signal=ABRT`. Det er en fejl i selve programmet, ofte efter en opdatering.
- **Startgrænse nået:** "Start request repeated too quickly". systemd giver op efter for mange genstarter på kort tid (`StartLimitBurst=`), og tjenesten bliver stående som `failed`.
- **Stoppet manuelt:** `Result=success` og ingen fejl i loggen betyder, at nogen stoppede den. Det er ikke et crash.

## Løsning
Løsningen udføres af et menneske med `sudo`. Agenten foreslår kun.
1. Ret årsagen, som loggen og exit-koden peger på. Genstart ikke blindt en tjeneste, der crasher, før årsagen er fundet.
2. Hvis unit-filen er ændret: `sudo systemctl daemon-reload`.
3. Hvis startgrænsen er nået: `sudo systemctl reset-failed <tjeneste>`.
4. Start tjenesten: `sudo systemctl restart <tjeneste>`.
5. Bekræft med `systemctl status <tjeneste>`, og følg loggen et par minutter med `journalctl -u <tjeneste> -f`, så du ser, om den holder sig oppe.

## Se også
- `man systemctl`: `status`, `show`, `cat`, `reset-failed`, `daemon-reload`, `--failed`
- `man journalctl`: `-u`, `-b`, `-k`, `-p`, `--since`, `-f`
- Runbooks: "Nginx starter ikke", "Disken er fuld", "En proces bruger al CPU"
