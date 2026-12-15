#!/usr/bin/env bash
# Fremkalder fejl, som OpsAgent skal finde. KUN til test-VM'en opstest.
#
# Brug:  scenarios/break_things.sh <scenarie>
#   disk            fyld rodfilsystemet, så der kun er ~300 MB tilbage
#   service-stop    stop nginx
#   service-config  indsæt et ugyldigt direktiv i nginx-konfigurationen og genstart (fejler)
#   cpu             CPU-stress med stress-ng i baggrunden (stopper selv efter CPU_SECONDS)
#   reset           ryd op efter alle scenarier
#   status          vis disk, nginx og stress-ng
set -euo pipefail

# --- Vagt: tilladelsesliste, ikke forbudsliste -------------------------------
# Stop på alle maskiner, der ikke er opstest, også dem vi ikke har tænkt på (desktop, WSL).
REQUIRED_HOST="opstest"
if [[ "$(hostname)" != "$REQUIRED_HOST" ]]; then
    echo "STOP: break_things.sh må kun køre på '$REQUIRED_HOST', ikke på '$(hostname)'." >&2
    exit 1
fi

STATE_DIR="/var/tmp/opsagent"          # /tmp er en tmpfs i RAM på opstest, så brug /var/tmp
FILL_FILE="$STATE_DIR/fyld"
KEEP_FREE_MB=300
NGINX_SITE="$(readlink -f /etc/nginx/sites-enabled/default)"   # følg symlinket til den rigtige fil
NGINX_BACKUP="$STATE_DIR/nginx-default.bak"
STRESS_PID="$STATE_DIR/stress-ng.pid"
CPU_SECONDS="${CPU_SECONDS:-600}"

mkdir -p "$STATE_DIR"

break_disk() {
    local avail_mb size_mb
    avail_mb="$(df --output=avail -BM / | tail -1 | tr -dc '0-9')"
    size_mb=$((avail_mb - KEEP_FREE_MB))
    if ((size_mb <= 0)); then
        echo "Disken har allerede under ${KEEP_FREE_MB} MB fri. Intet gjort."
        return
    fi
    fallocate -l "${size_mb}M" "$FILL_FILE"
    echo "Lavede $FILL_FILE på ${size_mb} MB."
    df -h /
}

break_service_stop() {
    sudo systemctl stop nginx
    echo "nginx er stoppet."
}

break_service_config() {
    if [[ ! -f "$NGINX_BACKUP" ]]; then
        sudo cp "$NGINX_SITE" "$NGINX_BACKUP"
    fi
    # Ukendt direktiv lige efter den første "server {": nginx -t fejler med fil og linjenummer.
    sudo sed -i '0,/server {/s//server {\n\topsagent_ugyldig_direktiv on;/' "$NGINX_SITE"
    if sudo systemctl restart nginx; then
        echo "Advarsel: nginx genstartede alligevel. Tjek $NGINX_SITE." >&2
    else
        echo "nginx kunne ikke genstarte (forventet). Backup: $NGINX_BACKUP"
    fi
}

break_cpu() {
    if ! command -v stress-ng >/dev/null; then
        echo "stress-ng mangler. Installer den med: sudo apt install stress-ng" >&2
        exit 1
    fi
    nohup stress-ng --cpu 0 --timeout "${CPU_SECONDS}s" >/dev/null 2>&1 &
    echo $! >"$STRESS_PID"
    echo "stress-ng kører i ${CPU_SECONDS} s (pid $(cat "$STRESS_PID"))."
}

reset_all() {
    rm -f "$FILL_FILE"
    if [[ -f "$STRESS_PID" ]]; then
        kill "$(cat "$STRESS_PID")" 2>/dev/null || true
        rm -f "$STRESS_PID"
    fi
    pkill -x stress-ng 2>/dev/null || true
    if [[ -f "$NGINX_BACKUP" ]]; then
        sudo cp "$NGINX_BACKUP" "$NGINX_SITE"
        sudo rm -f "$NGINX_BACKUP"
    fi
    sudo nginx -t
    sudo systemctl restart nginx
    echo "Nulstillet."
    show_status
}

show_status() {
    echo "--- disk";      df -h / | tail -1
    echo "--- nginx";     systemctl is-active nginx || true
    echo "--- stress-ng"; pgrep -x stress-ng >/dev/null && echo "kører" || echo "kører ikke"
}

case "${1:-}" in
    disk)           break_disk ;;
    service-stop)   break_service_stop ;;
    service-config) break_service_config ;;
    cpu)            break_cpu ;;
    reset)          reset_all ;;
    status)         show_status ;;
    *)
        sed -n '4,10p' "$0" | sed 's/^# \{0,1\}//' >&2
        exit 2
        ;;
esac
