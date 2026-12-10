/*
 * Stub for Qualcomm's libqsap_sdk (system/qcom/softap), which no longer
 * exists. libmdmcutback.so, pulled in by the qcril blob, links against it
 * only for SoftAP SAR cutback; without it rild can't dlopen qcril at all.
 * Both calls report failure, so cutback simply never applies to SoftAP.
 */
#include <stdint.h>

int qsap_get_operating_channel(int32_t *pchan) {
    if (pchan) *pchan = 0;
    return -1;
}

int wifi_qsap_set_tx_power(int32_t tx_power) {
    (void)tx_power;
    return -1;
}
