#!/system/bin/sh
# Dedicated charging controller. Never evaluates app-provided commands.
BAT=/sys/class/power_supply/battery
CONF=/data/user_de/0/it.casa.chargeguard/files/settings.conf
STATE=/data/local/chargeguard
mkdir -p "$STATE"
chmod 755 "$STATE"
echo $$ > "$STATE/pid"
phase=$(cat "$BAT/charging_enabled")
case "$phase" in 0|1) ;; *) phase=1;; esac
restore() { echo 1 > "$BAT/charging_enabled"; rm -f "$STATE/pid"; }
trap 'restore; exit 0' TERM INT HUP
while true; do
    active=0; low=40; high=60
    if [ -f "$CONF" ]; then
        read -r active low high extra < "$CONF"
        case "$active:$low:$high" in *[!0-9:]*|'') active=0; low=40; high=60;; esac
        if [ "$active" != 1 ] || [ -z "$low" ] || [ -z "$high" ] || [ "$low" -lt 5 ] || [ "$high" -gt 100 ] || [ "$low" -ge "$high" ] || [ -n "$extra" ]; then
            active=0; low=40; high=60
        fi
    fi
    level=$(cat "$BAT/capacity")
    result=OK
    case "$level" in ''|*[!0-9]*) phase=1; result=ERROR; level=0;;
        *) if [ "$active" = 0 ]; then phase=1
           elif [ "$level" -ge "$high" ]; then phase=0
           elif [ "$level" -le "$low" ]; then phase=1
           fi;;
    esac
    actual=$(cat "$BAT/charging_enabled")
    if [ "$actual" != "$phase" ]; then
        echo "$phase" > "$BAT/charging_enabled" || result=ERROR
        actual=$(cat "$BAT/charging_enabled")
        [ "$actual" = "$phase" ] || result=ERROR
    fi
    printf '%s %s %s %s %s %s %s\n' "$(date +%s)" "$level" "$actual" "$low" "$high" "$result" "$active" > "$STATE/status.tmp"
    chmod 644 "$STATE/status.tmp"
    mv -f "$STATE/status.tmp" "$STATE/status"
    sleep 15
done
