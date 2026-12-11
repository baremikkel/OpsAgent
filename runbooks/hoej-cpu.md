# En proces bruger al CPU

## Symptomer
- Serveren er langsom, og kommandoer og SSH-login reagerer trægt.
- Load average er højere end antallet af CPU-kerner (`uptime`).
- Websider svarer langsomt eller med timeout, selvom tjenesterne kører.
- Overvågningen melder høj CPU, eller blæserne kører op på fysisk hardware.

## Undersøg
1. Se load og antal kerner: `uptime` og `nproc`. Load over antallet af kerner betyder, at processer venter.
2. Find de processer, der bruger mest CPU: `ps -eo pid,user,%cpu,%mem,etime,cmd --sort=-%cpu | head -n 10`
3. Følg udviklingen live: `top` (tryk `P` for at sortere efter CPU, `1` for at se hver kerne).
4. Se, om processen tilhører en systemd-tjeneste: `systemctl status <PID>`. Det viser tjenestens navn og cgroup.
5. Læs tjenestens log omkring det tidspunkt, hvor CPU-forbruget steg: `journalctl -u <tjeneste> --since "1 hour ago"`
6. Skeln mellem CPU og I/O: hvis `top` viser høj `wa` (I/O wait) og lav `us`/`sy`, er det disken og ikke CPU'en, der er flaskehalsen.

## Typiske årsager
- **Uendelig løkke eller fejl i et program:** én proces står fast på 100 % af en kerne.
- **Genstartsløkke:** en tjeneste crasher og bliver genstartet igen og igen (`Restart=always`). Tjek `NRestarts` i `systemctl show <tjeneste>`.
- **Planlagt job:** en backup, et cron-job eller en `apt`-opdatering kører på samme tid hver dag.
- **For meget trafik:** webserveren eller appen får flere forespørgsler, end den kan nå. Det kan også være et angreb eller en crawler.
- **Kompromitteret server:** en ukendt proces (ofte med et tilfældigt navn eller i `/tmp`) bruger CPU, f.eks. en kryptominer. Behandl det som en sikkerhedshændelse.

## Løsning
Løsningen udføres af et menneske med `sudo`. Agenten foreslår kun.
1. Hvis det er en kendt tjeneste med fejl: genstart den (`sudo systemctl restart <tjeneste>`), og find årsagen i loggen bagefter.
2. Genstartsløkke: stop tjenesten (`sudo systemctl stop <tjeneste>`), læs journalen, og ret fejlen, før den startes igen.
3. Planlagt job: flyt det til et roligere tidspunkt, eller sæt prioriteten ned med `nice`/`CPUWeight=` i unit-filen.
4. For meget trafik: begræns forespørgsler i nginx (`limit_req`), eller skalér op.
5. Ukendt proces: dræb den ikke med det samme. Gem `ps`-output og `ls -l /proc/<PID>/exe`, og eskalér som sikkerhedshændelse.
6. Bekræft med `uptime` og `top`, at load er faldet.

## Se også
- `man systemctl`: `status`, `show`, `restart`, `stop`
- `man journalctl`: `-u`, `--since`
- Runbook: "Nginx starter ikke"
