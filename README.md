<img src="assets/icon.svg" width="64" height="64" alt="">

# Moto G 2014 (`titan`) — LineageOS 21 (Android 14)

Porting, bring-up, retrofit dynamic partitions e ottimizzazione performance/RAM di **LineageOS 21 (Android 14)** per **Motorola Moto G 2014 (`titan` / XT1068, Qualcomm MSM8226)**.

## Stato (dicembre 2026)

LineageOS 21 è compilato, installato e avviato sul dispositivo reale (primo flash il 10 dicembre 2026). Dopo il bring-up (RIL, Wi-Fi, Bluetooth, adb, keystore2) sono state eseguite 13 iterazioni di ottimizzazione misurate: l'ultima (iterazioni 11–13) riduce tutti gli avvii a freddo misurati del 13,5–48,8% e il picco di RAM da 595 a 546 MB rispetto alla baseline di confronto. La tabella con gli esiti KEEP/REVERT è nella [Fase 6 del piano](docs/PLAN_LINEAGEOS_21.md).

Il prossimo passo (gennaio 2027) è lo studio di fattibilità di un kernel mainline 6.x.

## Hardware target

| Parametro | Valore |
| :--- | :--- |
| Modello / Codename | Motorola Moto G 2014 (`titan` / `titan_umtsds`) |
| SoC | Qualcomm Snapdragon 400 (`MSM8226`, 4× Cortex-A7 @ 1.19 GHz, 32-bit ARMv7) |
| GPU / Display | Adreno 305 @ 450 MHz — 720×1280 @ 60 Hz (qualità visiva 100% preservata) |
| RAM | 1 GB (~885 MB utilizzabili) |
| Kernel | Linux `3.4.113` (no eBPF) |
| Partizioni stock | `boot` 10 MB · `recovery` 10 MB · `system` 1.10 GiB · `cache` 534 MiB · `userdata` 5.51 GiB |
| Retrofit `super` | `system + cache` = **`1,717,698,560` B (`1.60 GiB`)** — tabella GPT Motorola intatta |

## Architettura del porting

* **Base OS:** [`LineageOS-UL/android`](https://github.com/LineageOS-UL/android) branch `lineage-21.0` (Android 14, già patchato per kernel legacy senza eBPF e HAL `qcom-caf/msm8974`).
* **Kernel 3.4 & MSM8226 bring-up:** basato sul lavoro di [`Moto-Legacy`](https://github.com/Moto-Legacy) (`android_kernel_motorola_msm8226` 3.4.113 con `titan_defconfig`, `android_device_motorola_msm8226-common`, retrofit `super` + `twrp-super`) adattato al device tree `titan` e ai blob verificati dal dispositivo reale.
* **Sicurezza al primo posto:** nessuna modifica a GPT/bootloader/EFS, test preliminari in RAM via `fastboot boot`, backup completo locale (fuori da git) di tutte le partizioni critiche e dati utente prima di qualsiasi flash.
* **Ottimizzazioni integrate:** `ro.config.low_ram=true`, `cortex-a7`, profilo No-SIM solo Wi-Fi con 36 APK rimossi, `SCHED_FIFO` per UI e `RenderThread`, PowerHAL, USAP pool, ZRAM 512 MB, patch HWC, preservazione di `ChargeGuard`. (`vmalloc=240M` è stato provato e scartato.)

## Piano operativo

Consulta il piano passo-passo completo in [docs/PLAN_LINEAGEOS_21.md](docs/PLAN_LINEAGEOS_21.md).

## Struttura repository

* [docs/PLAN_LINEAGEOS_21.md](docs/PLAN_LINEAGEOS_21.md) — Piano dettagliato fase per fase con gate di sicurezza e procedure di rollback.
* `device/motorola/titan/` — Device tree del `titan`.
* `local_manifests/titan.xml` — Manifest locale per il sync dei sorgenti.
* `tools/twrp-super.py` — Preparazione di TWRP per il retrofit `super`.
* `scripts/` — Build (`apply_los21_patches.py`, `in_ubuntu22.sh`, `make_super_split.sh`) e, dalla precedente fase su LineageOS 17.1, ottimizzazione e rollback (`titan_opt.sh`, `99-titan-opt.rc`, `generate_build_prop.py`, `rollback.sh`).
* *(Esclusi da git via `.gitignore`)*: `backups/`, `lineage-21.0/`, `work/`, `.perf-bench/`.
