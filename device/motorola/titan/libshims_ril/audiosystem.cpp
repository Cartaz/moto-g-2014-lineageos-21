/*
 * The qcril blob (libril-qc-qmi-1.so) calls the pre-Android 9
 * android::AudioSystem::setErrorCallback(), which no longer exists, so rild
 * can't dlopen it. audioserver death notifications aren't needed by the RIL:
 * provide a no-op.
 */
namespace android {
class AudioSystem {
  public:
    static void setErrorCallback(void (*cb)(int));
};

void AudioSystem::setErrorCallback(void (*)(int)) {}
}  // namespace android
