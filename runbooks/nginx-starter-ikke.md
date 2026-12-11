# Nginx starter ikke

## Symptomer
- Webserveren svarer ikke, eller browseren melder "connection refused".
- `systemctl status nginx` viser `failed` eller `activating (auto-restart)`.
- Brugere ser "502 Bad Gateway" eller "504 Gateway Timeout". Så kører nginx, men backend-tjenesten bag den svarer ikke.
- Siden virkede før en deploy, en ændring i konfigurationen eller en pakkeopdatering.

## Undersøg
1. Se tjenestens tilstand og de seneste loglinjer: `systemctl status nginx`
2. Læs journalen for nginx siden sidste start: `journalctl -u nginx -b --no-pager -n 50`
3. Test konfigurationen uden at genstarte: `sudo nginx -t`. Fejlmeddelelsen angiver fil og linjenummer, f.eks. `/etc/nginx/sites-enabled/default:23`.
4. Se, om en anden proces allerede bruger port 80 eller 443: `sudo ss -tlnp | grep -E ':80|:443'`
5. Læs nginx' egen fejllog: `sudo tail -n 50 /var/log/nginx/error.log`
6. Tjek, at der er plads på disken: `df -h /var/log`. Nginx kan ikke starte, hvis den ikke kan skrive sin log eller PID-fil.

## Typiske årsager
- **Syntaksfejl i konfigurationen:** et manglende `;`, en ubalanceret `{ }` eller et ukendt direktiv. `nginx -t` viser linjen.
- **Port optaget:** `bind() to 0.0.0.0:80 failed (98: Address already in use)`. En anden webserver (apache2) eller en gammel nginx-proces kører stadig.
- **Fil findes ikke:** et `include`, et certifikat (`ssl_certificate`) eller en `root`-mappe, der peger på en sti, der er slettet eller omdøbt.
- **Rettigheder:** nginx-brugeren (`www-data`) kan ikke læse certifikatet eller skrive i logmappen.
- **Disken er fuld:** se runbooken "Disken er fuld".
- **502/504:** nginx kører, men upstream (f.eks. php-fpm eller en app på `127.0.0.1:8000`) er nede. Tjek den tjeneste i stedet.

## Løsning
Løsningen udføres af et menneske med `sudo`. Agenten foreslår kun.
1. Ret fejlen i den fil og linje, som `nginx -t` peger på.
2. Kør `sudo nginx -t` igen, indtil den melder `syntax is ok` og `test is successful`.
3. Genindlæs, hvis nginx allerede kører: `sudo systemctl reload nginx`. Genstart, hvis den er stoppet: `sudo systemctl restart nginx`.
4. Ved optaget port: find processen med `ss -tlnp`, og stop den rigtige tjeneste. Dræb ikke tilfældige processer.
5. Bekræft med `systemctl status nginx` og `curl -I http://localhost`.

## Se også
- `man systemctl`: `status`, `reload`, `restart`
- `man journalctl`: `-u`, `-b`, `-n`
- Runbook: "Disken er fuld"
