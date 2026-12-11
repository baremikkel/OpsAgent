# Disken er fuld

## Symptomer
- Fejl som "No space left on device" i logs eller fra programmer.
- Tjenester stopper eller kan ikke starte, fordi de ikke kan skrive logs, PID-filer eller midlertidige filer.
- `apt` fejler under installation eller opdatering.
- Databaser går i read-only-tilstand eller stopper.
- Login er langsomt, eller tab-completion i shellen fejler.

## Undersøg
1. Se fri plads på alle filsystemer: `df -h`
2. Se, om inodes er brugt op (mange små filer), selvom der er plads: `df -i`
3. Find de største mapper på det fulde filsystem: `sudo du -xh --max-depth=1 / | sort -h | tail -n 15`. Gå videre ned i den største mappe med samme kommando.
4. Se journalens størrelse: `journalctl --disk-usage`
5. Find store logfiler: `sudo find /var/log -type f -size +100M -exec ls -lh {} \;`
6. Find slettede filer, som en proces stadig holder åbne: `sudo lsof +L1`. Pladsen bliver først frigivet, når processen lukker filen.

## Typiske årsager
- **Logs, der vokser uden rotation:** en tjeneste logger meget (ofte en fejl i en løkke), og `logrotate` er ikke sat op til den fil.
- **Journalen er for stor:** systemd-journalen har ingen fornuftig grænse sat i `/etc/systemd/journald.conf`.
- **Slettet, men åben fil:** nogen har slettet en stor logfil, mens tjenesten kørte. `du` kan ikke se den, men `df` tæller den stadig.
- **Gamle kerner og pakkecache:** `/boot` er fuld af gamle kerner, eller `/var/cache/apt` er stor.
- **Docker eller containere:** gamle images, volumes og build-cache i `/var/lib/docker`.
- **Core dumps** i `/var/crash` eller `/var/lib/systemd/coredump`.

## Løsning
Løsningen udføres af et menneske med `sudo`. Agenten foreslår kun.
1. Ryd op i journalen: `sudo journalctl --vacuum-size=500M` (eller `--vacuum-time=7d`).
2. Pakkecache og gamle pakker: `sudo apt clean` og `sudo apt autoremove`.
3. Slettet, men åben fil: genstart den tjeneste, der holder filen (`sudo systemctl restart <tjeneste>`). Slet ikke filer i `/proc`.
4. Store logfiler: tøm en aktiv logfil med `sudo truncate -s 0 <fil>` i stedet for at slette den, så tjenesten kan blive ved med at skrive.
5. Forebyg: sæt `SystemMaxUse=` i `journald.conf`, og tilføj en `logrotate`-regel for tjenesten.
6. Bekræft med `df -h`, og genstart de tjenester, der stoppede på grund af pladsmangel.

## Se også
- `man journalctl`: `--disk-usage`, `--vacuum-size`, `--vacuum-time`
- `man systemctl`: `restart`, `list-units --failed`
- Runbook: "Nginx starter ikke"
