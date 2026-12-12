package ai.campusconnect.collector.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import ai.campusconnect.collector.BuildConfig
import ai.campusconnect.collector.data.CollectorDatabase
import ai.campusconnect.collector.data.CollectorPreferences
import ai.campusconnect.collector.network.AndroidMessagePayload
import ai.campusconnect.collector.network.AndroidSyncRequest
import ai.campusconnect.collector.network.HeartbeatPayload
import ai.campusconnect.collector.network.IngestionApi
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

class NotificationSyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val config = CollectorPreferences(applicationContext).read()
        if (config.collectionPaused || config.backendUrl.isBlank() || config.deviceId.isBlank() || config.deviceToken.isBlank()) {
            return Result.success()
        }
        // Production collector traffic must use HTTPS. A developer can use an
        // Android Studio network-security-config in a separate debug flavor.
        val isDebugEmulatorUrl = BuildConfig.DEBUG && config.backendUrl.startsWith("http://10.0.2.2:8000")
        if (!config.backendUrl.startsWith("https://") && !isDebugEmulatorUrl) return Result.failure()

        val dao = CollectorDatabase.get(applicationContext).pendingNotificationDao()
        val pending = dao.nextBatch(BATCH_SIZE)

        return try {
            val client = api(config.backendUrl)
            val stats = CollectorPreferences(applicationContext).stats()
            val heartbeat = client.heartbeat(
                deviceId = config.deviceId,
                deviceToken = config.deviceToken,
                payload = HeartbeatPayload(
                    battery_level = DeviceTelemetry.batteryPercentage(applicationContext),
                    app_version = BuildConfig.VERSION_NAME,
                    pending_messages = dao.pendingCount(),
                    received_count = stats.receivedCount,
                    uploaded_count = stats.uploadedCount,
                    failed_sync_count = stats.failedCount,
                ),
            )
            if (!heartbeat.isSuccessful) return if (heartbeat.code() >= 500 || heartbeat.code() == 429) Result.retry() else Result.failure()
            if (pending.isEmpty()) return Result.success()
            val response = client.sync(
                deviceId = config.deviceId,
                deviceToken = config.deviceToken,
                request = AndroidSyncRequest(
                    device_id = config.deviceId,
                    battery_level = DeviceTelemetry.batteryPercentage(applicationContext),
                    app_version = BuildConfig.VERSION_NAME,
                    messages = pending.map {
                        AndroidMessagePayload(
                            source_name = it.sourceName,
                            message_text = it.messageText,
                            sender = it.sender,
                            received_at = it.receivedAt,
                            device_id = config.deviceId,
                            external_message_id = it.id,
                        )
                    },
                ),
            )
            val results = response.body()?.results.orEmpty()
            if (!response.isSuccessful || results.size != pending.size) {
                dao.markFailed(pending.map { it.id }, "HTTP ${response.code()}")
                CollectorPreferences(applicationContext).recordFailure()
                return if (response.code() >= 500 || response.code() == 429) Result.retry() else Result.failure()
            }
            val completed = pending.zip(results)
                .filter { (_, result) -> result.status in setOf("created", "duplicate_merged", "ignored_unapproved", "ignored_irrelevant") }
                .map { (record, _) -> record.id }
            if (completed.isNotEmpty()) {
                dao.deleteByIds(completed)
                CollectorPreferences(applicationContext).recordUploaded(completed.size)
            }
            val retryIds = pending.map { it.id } - completed.toSet()
            if (retryIds.isNotEmpty()) {
                val exhausted = pending
                    .filter { it.attemptCount + 1 >= MAX_ATTEMPTS && it.id in retryIds }
                    .map { it.id }
                if (exhausted.isNotEmpty()) {
                    dao.deleteByIds(exhausted)
                }
                val retryable = retryIds - exhausted.toSet()
                if (retryable.isNotEmpty()) {
                    dao.markFailed(retryable.toList(), "Backend did not accept message")
                }
                CollectorPreferences(applicationContext).recordFailure()
                if (retryable.isNotEmpty()) Result.retry() else Result.success()
            } else Result.success()
        } catch (exception: Exception) {
            dao.markFailed(pending.map { it.id }, exception.javaClass.simpleName)
            CollectorPreferences(applicationContext).recordFailure()
            Result.retry()
        }
    }

    private fun api(baseUrl: String): IngestionApi {
        val client = OkHttpClient.Builder().build()
        return Retrofit.Builder()
            .baseUrl("${baseUrl.removeSuffix("/")}/")
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(IngestionApi::class.java)
    }

    private companion object {
        const val BATCH_SIZE = 50
        const val MAX_ATTEMPTS = 10
    }
}
