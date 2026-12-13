# Piano Passo-Passo Sicuro: LineageOS 21 (Android 14) su Moto G 2014 (`titan`)

Obiettivo: portare **LineageOS 21 (Android 14)** sul Motorola Moto G 2014 (`titan` / `XT1068`, MSM8226, kernel Linux `3.4.113`, 1 GB RAM) massimizzando la sicurezza contro brick/perdita dati e integrando fin da subito le ottimizzazioni per 1 GB RAM senza alcun degrado visivo (`720×1280` nativi).

---

## Principi di Sicurezza Non Negoziabili

1. **Mai toccare la tabella GPT né partizioni critiche di boot/modem:** il bootloader Motorola accetta solo GPT firmate. Useremo **Retrofit Dynamic Partitions** (`super` su `system` + `cache` esistenti = `1,717,698,560` byte = `1.60 GiB`), quindi la GPT resta 100% stock e il ritorno a LineageOS 17.1 è sempre reversibile al 100%.
2. **Backup completo verificato con SHA-256 prima di ogni flash:** dump locale (in `backups/`, escluso da git) di:
   - Partizioni critiche irreplicabili: `pds`, `hob`, `dhob`, `fsg`, `fsc`, `modemst1`, `modemst2`, `cid`, `utags`, `persist`, `modem`, `aboot`, `sbl1`, `rpm`, `tz`, `logo`.
   - Sistema corrente per rollback immediato: `boot`, `recovery`, `system` (immagine raw compressa), lista app + dati utente (WhatsApp, `it.casa.chargeguard`, `/system/etc/chargeguard.sh`, `/system/etc/init/chargeguard.rc`, `/sdcard`).
   - File critici Wi-Fi della ROM attuale (`WIFI-FIXED`: `/firmware`, `/vendor/firmware/wlan/*`, `/vendor/etc/wifi/*`, `/system/lib/modules/wlan.ko` se presente).
3. **`fastboot boot` (solo RAM) prima di ogni `fastboot flash`:** sia la TWRP patchata per `super` sia i nuovi `boot.img` vengono testati in RAM prima di scrivere sulla eMMC.
4. **Batteria >= 70% e cavo USB stabile** prima di ogni operazione di flash/sideload.
5. **Nessun degrado visivo:** risoluzione nativa `720×1280`, densità `288 dpi`, animazioni fluide.

---

## Fase 0 — Backup Totale di Emergenza ("Paracadute Assoluto")

**Nessuna modifica al telefono** in questa fase, solo letture via `adb root`.

1. Creare `backups/pre-los21/` (escluso da git) e scaricare:
   - Tutte le partizioni EFS/IMEI/identità/bootloader (`pds`, `modemst1`, `modemst2`, `fsg`, `fsc`, `hob`, `dhob`, `cid`, `utags`, `persist`, `modem`, `boot`, `recovery`).
   - Immagine completa compressa di `system` (`mmcblk0p36`) così com'è ora (con tutte le ottimizzazioni LOS 17.1 già verificate) + backup del `/system/build.prop` originale già presente in `backups/original/`.
   - Backup `/sdcard` (inclusi backup WhatsApp/media) + APK e script `ChargeGuard` (`/system/etc/chargeguard.sh`, `/system/etc/init/chargeguard.rc`, APK di `it.casa.chargeguard`).
   - Dump dei blob proprietari funzionanti del telefono (soprattutto Wi-Fi `WCNSS`/`prima`, audio, sensori, display, Bluetooth, EGL Adreno 305) per confronto con `Moto-Legacy/proprietary_vendor_motorola`.
2. Calcolare e salvare `SHA256SUMS` e verificare l'integrità degli archivi.
3. **Gate di uscita Fase 0:** tutti i dump presenti, non vuoti e verificati. Solo dopo si procede.

---

## Fase 1 — Ambiente di Build sull'Host (CachyOS Linux, 18 thread, 659 GB liberi)

1. Installare gli strumenti mancanti sull'host:
   - `repo` (Google repo tool), `git-lfs`, `ccache`, `jdk17-openjdk` / `jdk21-openjdk`, `bc`, `bison`, `flex`, `gperf`, `lz4`, `lzop`, `python-protobuf`, `schedtool`, `squashfs-tools`, `xmlstarlet`, `ncurses5-compat-libs` (o build container Ubuntu 22.04 via Docker/Podman/Distrobox se emergono incompatibilità glibc/host su Arch/CachyOS — **scelta fortemente consigliata**: un container Ubuntu 22.04 garantisce 0 errori di toolchain AOSP/GCC 4.9!).
2. Configurare `ccache` (`50 GB`) e verificare RAM+Swap (15 GiB RAM + 15 GiB Swap già attivi; aggiungere eventualmente un swapfile temporaneo +16 GiB se `soong`/linking `libwebview`/`art` saturano la RAM).
3. Inizializzare l'albero sorgente **fuori dai file tracciati da git** (es. `~/android/lineage-21.0/` o `./lineage-21.0/` git-ignored):
   ```bash
   repo init -u https://github.com/LineageOS-UL/android.git -b lineage-21.0 --git-lfs --depth=1 --no-clone-bundle
   ```
   (`--depth=1` risparmia ~100+ GB di disco e ore di download mantenendo l'intero codice sorgente `lineage-21.0`).
4. **Gate di uscita Fase 1:** `repo sync` completato senza errori (~120–150 GB su disco) e container/toolchain pronti.

---

## Fase 2 — Device Tree `titan`, Kernel 3.4.113 e Local Manifest

Qui uniamo il meglio di **LineageOS-UL 21.0** e **Moto-Legacy (MSM8226)** creando i nostri repository/sottocartelle puliti per `titan`:

1. **Local manifest (`local_manifests/titan.xml`)** versionato in questa repo:
   - Kernel: `Moto-Legacy/android_kernel_motorola_msm8226` (Linux `3.4.113`, già contiene `arch/arm/configs/titan_defconfig` e le patch kernel 3.4 per Android moderno).
   - Common tree: fork/adattamento di `Moto-Legacy/android_device_motorola_msm8226-common` allineato alle API di **LineageOS-UL `lineage-21.0`** (che include già `hardware/qcom-caf/msm8974/{audio,display,media}`, `system/tools/dtbtool`, `device/qcom/sepolicy-legacy`).
   - Device tree `device/motorola/titan`: costruito combinando:
     - Struttura retrofit dynamic partitions di `Moto-Legacy/android_device_motorola_falcon` (`TARGET_MSM8226_DYNAMIC_PARTITIONS := true`).
     - Specifiche hardware di `titan` (`LineageOS/android_device_motorola_titan` + `MotoDevelopment/android_device_motorola_titan` + file reali estratti dal telefono): display 720p 5", dual-speaker audio mixer paths, fotocamere 8MP/2MP, sensori (`ak09911`, `lis3dh`, `ct406`), `libinit_titan`, `titan_defconfig`, `board-info.txt`.
     - **Dimensioni esatte verificate sul telefono reale (`mmcblk0p36` + `mmcblk0p35`):**
       - `BOARD_BOOTIMAGE_PARTITION_SIZE := 10444800`
       - `BOARD_RECOVERYIMAGE_PARTITION_SIZE := 10526720`
       - `BOARD_SUPER_PARTITION_SIZE := 1717698560`
       - `BOARD_SUPER_PARTITION_SYSTEM_DEVICE_SIZE := 1157627904`
       - `BOARD_SUPER_PARTITION_CACHE_DEVICE_SIZE := 560070656`
       - `BOARD_SUPER_PARTITION_METADATA_DEVICE := system`
       - `BOARD_SUPER_PARTITION_BLOCK_DEVICES := system cache`
       - `BOARD_TITAN_DYNAMIC_PARTITIONS_SIZE := 1713504256`
       - `BOARD_SUPER_EMPTY_PARTITIONS := metadata:titan_dynamic_partitions:16777216`
       - `BOARD_VENDORIMAGE_PARTITION_SIZE := 125829120` (120 MiB)
       - `BOARD_SYSTEMIMAGE_PARTITION_SIZE := 1562509312` (~1490 MiB)
   - Vendor blobs: `Moto-Legacy/proprietary_vendor_motorola` (`titan/` + `msm8226-common/`) verificati contro i blob estratti dal dispositivo nella Fase 0 (specialmente **WCNSS / Wi-Fi** per non perdere il fix `WIFI-FIXED`).
2. **Audit patch kernel 3.4 su `LineageOS-UL 21.0`:**
   - Verificare quali patch di `Moto-Legacy/patches` sono già presenti in `LineageOS-UL` (`bionic` `MADV_WIPEONFORK` / `O_PATH fstat` / `renameat2`, `tombstoned` `O_TMPFILE`, `binder` `TXN_SECURITY_CTX`, `netbpfload`/BPF-less) e applicare solo le eventuali mancanti in `patches/` versionate nella nostra repo!
3. **Configurazioni di base per 1 GB RAM + Zero-SIM + Zero-Visual-Loss:**
   - `ro.config.low_ram=true` (Android 14 Go / low-RAM framework profile).
   - `TARGET_CPU_VARIANT := cortex-a7` e `TARGET_CPU_VARIANT_RUNTIME := cortex-a7` (fix del vecchio `krait` mismatch).
   - `androidboot.selinux=permissive` inizialmente per il bring-up (con `androidboot.apex.early_adbd=true` in `userdebug` così `adb` + `logcat` funzionano anche se il boot si ferma presto!).
   - Rimuovere pacchetti superflui in fase di build per tenere `system.img` snello (< 1.25 GiB) e RAM libera alta.
   - Integrare `ChargeGuard` (40–60%) direttamente nel build (`chargeguard.sh` + `chargeguard.rc`) così la protezione batteria resta attiva dal primo avvio.
4. **Gate di uscita Fase 2:** manifest, device tree e patch committati sulla repo GitHub.

---

## Fase 3 — Compilazione Incrementale (Host-Only, Zero Rischi sul Telefono)

Compiliamo a stadi per isolare subito gli errori senza perdere ore:

1. **Stadio 3A — Solo Kernel + DTB (`mka bootimage`):**
   - Compilare `zImage` + `dt.img` con `titan_defconfig` e GCC 4.9 (`TARGET_KERNEL_CLANG_COMPILE := false`).
   - Verificare che `boot.img` sia `<= 10,444,800` byte! (Se sfora, attivare compressione `LZMA`/`XZ` su kernel/ramdisk).
2. **Stadio 3B — HALs & Vendor (`mka vendorimage`):**
   - Compilare HAL display/audio/media `msm8974`, `libinit_titan`, shim/blob vendor; verificare `vendor.img <= 120 MiB`.
3. **Stadio 3C — Build completa (`mka bacon`):**
   - Produrre lo zip flashabile `lineage-21.0-*-UNOFFICIAL-titan.zip` + verificare dimensioni di `system.img`, `vendor.img`, `boot.img`, `super_empty.img`.
4. **Gate di uscita Fase 3:** `mka bacon` termina con successo e tutte le immagini rispettano i limiti di partizione al byte.

---

## Fase 4 — Preparazione & Test Non-Distruttivo di TWRP Retrofit (`fastboot boot`)

**Nessun flash permanente** fino a verifica completa:

1. Scaricare `twrp-3.7.0_9-0-titan.img` (e come fallback `twrp-3.5.0_9-0-titan.img`, versione già collaudata da Moto-Legacy su `falcon`) da `dl.twrp.me/titan/`.
2. Patchare la cmdline con `twrp-super.py` aggiungendo solo:
   - `androidboot.super_partition=system`
   - `androidboot.boot_devices=msm_sdcc.1`
3. Riavviare in bootloader (`adb reboot bootloader`) e avviare la TWRP **solo in RAM**:
   ```bash
   fastboot boot twrp-3.x.x_9-0-titan-super.img
   ```
4. Verificare da `adb shell` in TWRP che touchscreen, USB/ADB, montaggio partizioni e backup Nandroid funzionino perfettamente.
5. Fare un ulteriore **backup Nandroid completo** su PC prima di toccare `system`/`cache`/`data`.
6. **Gate di uscita Fase 4:** TWRP-super si avvia in RAM, vede correttamente i block device e abbiamo un backup Nandroid aggiuntivo.

---

## Fase 5 — Primo Flash & Bring-Up Controllato di LineageOS 21

1. **Wipe pulito richiesto dal salto Android 10 → 14:** Format Data / Wipe Dalvik-Cache-System-Data in TWRP-super (necessario perché la struttura di `/data` e SELinux contexts cambiano radicalmente tra Android 10 e 14).
2. **Sideload della build:**
   ```bash
   adb sideload lineage-21.0-*-UNOFFICIAL-titan.zip
   ```
   (Lo script OTA crea i metadati `super` su `system` + `cache`, scrive `boot`, `system` e `vendor` senza toccare la GPT.)
3. **Debug al primo boot (grazie a `early_adbd=true`):**
   - Collegati in tempo reale con `adb logcat` e `dmesg`/`/proc/kmsg` fin da `early-init`.
   - Verificare in sequenza:
     1. Kernel boot & mount `super` (`system`, `vendor`, `metadata`).
     2. `init` + APEX mount + `servicemanager` / `hwservicemanager`.
     3. `surfaceflinger` + Adreno 305 EGL + display 720×1280 60Hz (zero glitch).
     4. `zygote` + `system_server` + `SystemUI` → arrivo al Setup Wizard / Home!
     5. **Checklist hardware critica:** Wi-Fi (connessione + scan + DHCP), touchscreen, audio/speaker, ricarica + ChargeGuard, rotazione/sensori, sleep/wake (deep sleep senza kernel panic), Bluetooth, fotocamera.
4. **Iterazione rapida sui bug di bring-up:** ogni fix viene applicato sui sorgenti, ricompilato con `ccache` (pochi minuti) e testato con `fastboot boot` (per fix kernel/init) o `adb sideload` (per fix framework/vendor).

---

## Fase 6 — Ottimizzazione Estrema di LineageOS 21 su 1 GB RAM (Metodologia `perf-ram-optimizer`)

Una volta che LineageOS 21 fa boot stabile con Wi-Fi, display, audio e ChargeGuard funzionanti:

1. **Porting del nostro benchmark harness** (`.perf-bench/run_bench.py`) su Android 14 e raccolta della **Baseline LineageOS 21**.
2. **Ottimizzazioni a basso livello (una alla volta, misurate con KEEP/REVERT):**
   - `vmalloc=240M` in `BOARD_KERNEL_CMDLINE` (+160 MB di `LowMem` diretta!).
   - ZRAM + `zram_writeback` / tuning `swappiness` / `lmkd` (Android 14 usa `lmkd` PSI/vmpressure: su kernel 3.4 senza PSI va tarato con `ro.lmk.use_psi=false` e `use_minfree_levels=true`!).
   - Profilo No-SIM/No-RIL (`ro.radio.noril=1` + rimozione servizi RIL/telephony inutilizzati).
   - Tuning HWUI/SurfaceFlinger/Adreno 305/GPU `msm-adreno-tz` + CPU `interactive` + I/O `noop` ereditati e rivalidati dalla nostra ricerca su `titan`.
   - *(Opzionale, se termicamente sicuro)* test dell'overclock nativo CPU da DTB (`1.19 → 1.30/1.40 GHz` su CPR corner 3) compilato direttamente nel kernel DTS e validato sotto stress termico.
3. **Ripristino dati utente:** reinstallazione app necessarie (WhatsApp, ChargeGuard, ecc.) e verifica 24h di stabilità/deep-sleep/batteria.

### Stato del loop di ottimizzazione (dicembre 2026)

Harness: `.perf-bench/los21/run_bench.py` (17 interazioni a frame + 13 avvii app, budget 60 Hz). Storico in `.perf-bench/los21/history.json`.

| Iterazione | Modifica | Esito |
| :--- | :--- | :--- |
| 01 | Seme del pool di entropia da `msm_rng` al probe (kernel) | **KEEP**: boot −85% (keymaster/vold non restano più bloccati in `getrandom()`) |
| 02 | 4 core sempre attivi (niente mpdecision) + governor `interactive` reattivo | **KEEP**: scroll Impostazioni p50 21→11 ms, avvii a freddo −3..−11% |
| 03 | Buffer age HWUI | REVERT |
| 04 | Watermark VM (`extra_free_kbytes`, swappiness) | REVERT: allocstall quasi raddoppiati, +34 MB di picco RAM |
| 05 | Job `bg-dexopt` (speed-profile) eseguito come di notte | **KEEP**: avvii a freddo −12..−52%, −30 MB di RAM idle |
| 06 | zram con 4 stream di compressione | REVERT: regressioni diffuse, +78 MB di RAM idle |
| 07 | HWC2On1Adapter: inoltro della surface damage + composizione MDP basata su cache prima di quella basata sul carico | superata dalla 08 (digitazione p50 24→53 ms) |
| 08 | Come la 07, ma in cache solo i layer statici da ≥20 frame | **KEEP**: pannello volume p50 46→14 ms, avvio a freddo Impostazioni −25%, Browser −40%, digitazione p99 101→69 ms |
| 09 | `vmalloc=240M` (kernel cmdline, +164 MB LowMem / −164 MB HighMem) | REVERT (harness v3): riduce `VmallocChunk` a 50 MB; tutti gli 11 cold-start +5..+13%, RAM idle +30 MB, multitask 0→8/18 LMK kill |
| 10 | Rimozione `config_defaultPinnerServiceFiles` (116→9.5 MB Mlocked) | REVERT: su Linux 3.4 senza MGLRU `kswapd0` sfratta il codice eseguibile di `framework`/`services`/`boot*.oat` entrando in spirale di refault (27m45s CPU); cold-start +100..+225% |
| 11 | Profilo No-SIM Wi-Fi-only (`TeleService`/RIL/qmuxd/netmgrd rimossi), stop `logcatd`/`traced`/`adb.trace_mask`, `logd` 4M→256K, 36 APK bloat/no-hardware rimossi | **KEEP**: RAM idle −38 MB, picco −43 MB, swap idle dimezzato (192→93 MB), 11/11 cold-start più veloci, `settings-page-open` −33%, `contacts-scroll` −34%, `multitask` −28%, `super` −70 MB |
| 12 | Fix `CONFIG_RT_GROUP_SCHED` (`/dev/cpuctl/*/cpu.rt_runtime_us`, sblocca vero `SCHED_FIFO` per UI + `RenderThread`) + `cpu.shares` + fix `power-8226.c` (`LAUNCH`→`boost`, `INTERACTION`→`boostpulse` 180 ms) + Zygote **USAP Pool** + eMMC `read_ahead=128KB`/`iostats=0` | **KEEP**: `gallery-cold` −34%, `settings-page-open` −42%, `typing` −17%, `lock-unlock` p99 −33%, `browser-webapp` 8/8 (`gfx p95` −64%), `multitask` p50 −31% / p95 −38%, swap picco 211 MB |
| 13 | Skip `SplashScreen` starting window (`ActivityRecord.java`, toggle `persist.sys.titan.no_splash=1`) + skip probe EGL 10-bit Adreno 305 (`EglManager.cpp`) + `heapstartsize=16m` + **ZRAM 512 MB** (LZ4, 1 stream) + USAP 1 worker/250 ms + `cpu.shares` 8:1 | **KEEP**: **11/11 cold-start −13.5..−48.8% (media −23.9% p50, −28.7% p95)** — `recorder` **486 ms (< 500 ms!)**, `gallery` 551 ms (−49%), `contacts` 615 ms (−33%), `browser` 1424 ms (−20%), `settings-page-open` 374 ms (**−53.5%**), `warm-start` 107 ms (−26%), `multitask` 999 ms (**−43.5%**), SystemUI `shade`/`notif`/`lock` −9.5..−11.6%, RAM picco −49 MB, swap picco −82 MB |

Note tecniche verificate sperimentalmente su hardware `titan` (dicembre 2026):
- **Overclock CPU DTB (`1.30–1.50 GHz`):** testato su `speed0-bin-v2` con loop di calcolo puro (`awk`) — `1190.4 MHz` = 7002 ms vs `1497.6 MHz` = 6887 ms (+1.6% = ~1209.6 MHz, `L=63`). Il PLL `APCS_SH_PLL` dell'MSM8226 è hardware-locked da Qualcomm in silicio a ~1.20 GHz (revertito per evitare OC finto).
- **ART `speed-profile` vs full `speed`:** su 884 MB RAM la compilazione full `-m speed` ha peggiorato 4/5 cold-start del +17..+52% per l'espansione 4× degli `.odex` in page-cache; `speed-profile` resta la strategia ottimale.

Integrate nella build da `scripts/apply_los21_patches.py` e `device/motorola/titan/`:
- patch HWC in `hardware/qcom-caf/msm8974/display/libhwcomposer` e `hardware/interfaces/graphics/composer/2.1/utils/hwc2on1adapter`;
- tuning CPU/PowerHAL in `init.qcom.rc` e `vendor/qcom/opensource/power/power-8226.c`;
- profilo No-SIM Wi-Fi-only + debloat 36 APK + stop `logcatd`/`traced` (`msm8226.mk`, `init.target.rc`, `init_titan.cpp`, `removepackages/Android.mk`, `overlay/.../config.xml`);
- scheduler real-time `SCHED_FIFO` + `cpu.shares` + USAP pool + eMMC `read_ahead=128KB` + ZRAM 512 MB (`init.target.rc`, `fstab.qcom`, `msm8226.mk`);
- skip `SplashScreen` starting window (`ActivityRecord.java`) e skip probe EGL 10-bit (`EglManager.cpp`).

La strategia di dexopt resta `bg-dexopt` `speed-profile` (verifica al primo boot, profilatura incrementale in idle).

Le scene più pesanti di SystemUI (`shade-pull` 38 ms, `quick-settings` 42 ms, `lock-unlock` 61 ms) hanno guadagnato ~10–12% in Iter 11–13 grazie a `SCHED_FIFO` + `PowerHAL` + meno swap; il residuo è legato al tetto hardware della GPU Adreno 305 a 450 MHz con 720p a piena qualità visiva.

---

## Roadmap — Lavori del prossimo mese (gennaio 2027)

Rimandati per il budget dati limitato di dicembre 2026 (sorgenti kernel e toolchain da scaricare).

1. **Studio di fattibilità kernel mainline 6.x** (base: port postmarketOS di `titan` / `msm8226`).
   - Grafica: niente blob Adreno su mainline, serve Mesa/freedreno (driver `msm` DRM) al posto di `libGLES*_adreno`; verificare composer (drm_hwcomposer) e gralloc (minigbm/gbm_gralloc).
   - Inventario dei sottosistemi: display, touch, Wi-Fi WCN3620 (`wcn36xx`), BT, audio, modem/RIL (QMI), fotocamera, sensori, ricarica/fuel gauge, suspend.
   - Decisione GO/NO-GO motivata prima di qualsiasi flash, con il kernel 3.4 come fallback.
2. **Alternativa a basso rischio sul 3.4:** backport di PSI (per `lmkd`), `MemAvailable`, zram/zsmalloc più recenti.

---

## Procedura di Rollback Garantito (Ritorno a LineageOS 17.1 in < 5 minuti)

Se in qualsiasi momento vuoi tornare esattamente al telefono di oggi (LineageOS 17.1 ottimizzato + tutti i dati):

1. `adb reboot bootloader` (o tasti `Vol-` + `Power`).
2. `fastboot flash boot backups/pre-los21/boot.img`
3. `fastboot flash recovery backups/pre-los21/recovery.img`
4. Avviare la TWRP originale, ripristinare `system` (sovrascrive i metadati `super` e ripristina l'ext4 originale di LOS 17.1), formattare `cache` in ext4 e ripristinare il backup di `userdata`/`/sdcard`.
5. Riavviare → telefono identico al 100% allo stato pre-esperimento.
