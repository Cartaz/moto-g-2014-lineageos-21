#!/vendor/bin/sh
# Bring-up only (userdebug, permissive): snapshot system state every 20 s into
# /metadata/bringup (mounted in first stage, so it works even when init stalls
# before /data). Read it from TWRP by loop-mounting the metadata extent of cache.
D=/metadata/bringup
mkdir -p $D
echo "boot $(cat /proc/sys/kernel/random/boot_id) $(date)" >> $D/boots.txt
n=0
while true; do
    {
        echo "=== $(date) uptime: $(cat /proc/uptime)"
        for p in sys.boot_completed init.svc.adbd init.svc.surfaceflinger init.svc.zygote \
                 init.svc.bootanim init.svc.keystore2 sys.usb.config sys.usb.state \
                 persist.adb.nonblocking_ffs sys.usb.ffs.aio_compat sys.usb.ffs.ready; do
            echo "$p=$(getprop $p)"
        done
        echo "--- usb"
        cat /sys/class/android_usb/android0/state /sys/class/android_usb/android0/functions \
            /sys/class/android_usb/android0/enable 2>&1
        for p in $(pidof adbd); do
            echo "--- adbd $p"
            for t in /proc/$p/task/*; do echo "$(cat $t/comm) | $(cat $t/wchan) | $(cut -d' ' -f3 $t/stat)"; done
            ls -l /proc/$p/fd 2>&1 | grep -E "usb|ffs|aio" | head -20
        done
        echo "--- blocked / init children"
        ps -A -o PID,PPID,S,WCHAN,NAME 2>&1 | grep -vE " S +(do_sigsuspend|sys_epoll_wait|SyS_epoll_wait|futex_wait_queue_me|binder_thread_read|kthread|worker_thread|rescuer_thread|smpboot_thread_fn|do_wait|pipe_wait|poll_schedule_timeout|hrtimer_nanosleep|do_select|inet_csk_accept|sk_wait_data|unix_stream_recvmsg|skb_recv_datagram|SyS_wait4|wait_woken|devkmsg_read|do_syslog) "
        echo "--- mem"; head -4 /proc/meminfo
    } > $D/state.$((n % 3)).txt 2>&1
    ps -A -o PID,PPID,RSS,S,WCHAN,NAME > $D/ps.txt 2>&1
    dmesg > $D/dmesg.txt 2>&1
    logcat -d -b all -t 4000 > $D/logcat.txt 2>&1
    sync
    n=$((n + 1))
    sleep 20
done
