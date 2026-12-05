package ai.campusconnect.collector.network

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

data class AndroidSyncRequest(
    val device_id: String,
    val battery_level: Int? = null,
    val app_version: String,
    val messages: List<AndroidMessagePayload>,
)

data class AndroidMessagePayload(
    val source_type: String = "android_notification",
    val source_name: String,
    val message_text: String,
    val sender: String?,
    val received_at: String,
    val original_timestamp: String? = null,
    val media_available: Boolean = false,
    val device_id: String,
    val external_message_id: String,
)

data class IngestionResponse(val results: List<IngestionResult> = emptyList())
data class IngestionResult(val status: String)

data class HeartbeatPayload(
    val battery_level: Int?,
    val app_version: String,
    val pending_messages: Int,
    val received_count: Int,
    val uploaded_count: Int,
    val failed_sync_count: Int,
)

interface IngestionApi {
    @POST("api/v1/devices/heartbeat")
    suspend fun heartbeat(
        @Header("X-Device-ID") deviceId: String,
        @Header("X-Device-Token") deviceToken: String,
        @Body payload: HeartbeatPayload,
    ): Response<Unit>

    @POST("api/v1/ingestion/android")
    suspend fun sync(
        @Header("X-Device-ID") deviceId: String,
        @Header("X-Device-Token") deviceToken: String,
        @Body request: AndroidSyncRequest,
    ): Response<IngestionResponse>
}
