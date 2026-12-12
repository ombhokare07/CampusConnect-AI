package ai.campusconnect.collector.data

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

data class CollectorConfig(
    val backendUrl: String = "",
    val deviceId: String = "",
    val deviceToken: String = "",
    val collectionPaused: Boolean = true
)

data class CollectorStats(
    val receivedCount: Int,
    val uploadedCount: Int,
    val failedCount: Int,
    val lastSuccessfulSync: String?
)

class CollectorPreferences(context: Context) {

    private val preferences =
        EncryptedSharedPreferences.create(
            context,
            "collector_secure_settings",
            MasterKey.Builder(context)
                .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
                .build(),
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
        )

    fun read(): CollectorConfig =
        CollectorConfig(
            backendUrl = preferences
                .getString(BACKEND_URL, "")!!
                .trim()
                .removeSuffix("/"),

            deviceId = preferences
                .getString(DEVICE_ID, "")!!
                .trim(),

            deviceToken = preferences
                .getString(DEVICE_TOKEN, "")!!,

            collectionPaused = preferences
                .getBoolean(COLLECTION_PAUSED, true)
        )

    fun save(config: CollectorConfig) {
        preferences.edit()
            .putString(
                BACKEND_URL,
                config.backendUrl.trim().removeSuffix("/")
            )
            .putString(DEVICE_ID, config.deviceId.trim())
            .putString(DEVICE_TOKEN, config.deviceToken)
            .putBoolean(
                COLLECTION_PAUSED,
                config.collectionPaused
            )
            .apply()
    }

    fun stats(): CollectorStats =
        CollectorStats(
            receivedCount = preferences.getInt(RECEIVED_COUNT, 0),
            uploadedCount = preferences.getInt(UPLOADED_COUNT, 0),
            failedCount = preferences.getInt(FAILED_COUNT, 0),
            lastSuccessfulSync =
                preferences.getString(LAST_SUCCESSFUL_SYNC, null)
        )

    fun recordReceived() = increment(RECEIVED_COUNT)

    fun recordFailure() = increment(FAILED_COUNT)

    fun recordUploaded(count: Int) {
        preferences.edit()
            .putInt(
                UPLOADED_COUNT,
                preferences.getInt(UPLOADED_COUNT, 0) + count
            )
            .putString(
                LAST_SUCCESSFUL_SYNC,
                java.time.Instant.now().toString()
            )
            .apply()
    }

    private fun increment(key: String) {
        preferences.edit()
            .putInt(key, preferences.getInt(key, 0) + 1)
            .apply()
    }

    companion object {
        private const val BACKEND_URL = "backend_url"
        private const val DEVICE_ID = "device_id"
        private const val DEVICE_TOKEN = "device_token"
        private const val COLLECTION_PAUSED = "collection_paused"

        private const val RECEIVED_COUNT = "received_count"
        private const val UPLOADED_COUNT = "uploaded_count"
        private const val FAILED_COUNT = "failed_count"
        private const val LAST_SUCCESSFUL_SYNC =
            "last_successful_sync"
    }
}
