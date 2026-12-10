#!/vendor/bin/sh
# Bring-up only (userdebug, permissive): snapshot system state every 30 s into
# /data/local/tmp/bringup, readable from TWRP when adb is not usable.
D=/data/local/tmp/bringup
mkdir -p $D
n=0
while true; do
    {
        echo "=== $(date) uptime: $(cat /proc/uptime)"
        getprop | grep -E "boot_completed|init.svc.(adbd|surfaceflinger|zygote|system_server|bootanim)|sys.usb|adb|renderengine"
        echo "--- usb"
        cat /sys/class/android_usb/android0/state /sys/class/android_usb/android0/functions 2>&1
        for p in $(pidof adbd); do
            echo "--- adbd $p"
            for t in /proc/$p/task/*; do echo "$(cat $t/comm) $(cat $t/wchan) $(cat $t/stat | cut -d' ' -f3)"; done
            ls -l /proc/$p/fd 2>&1 | grep -E "usb|ffs|socket" | head -20
        done
        echo "--- mem"; head -5 /proc/meminfo
    } > $D/state.$((n % 4)).txt 2>&1
    ps -A -o PID,PPID,RSS,S,NAME > $D/ps.txt 2>&1
    dmesg > $D/dmesg.txt 2>&1
    n=$((n + 1))
    sleep 30
done
