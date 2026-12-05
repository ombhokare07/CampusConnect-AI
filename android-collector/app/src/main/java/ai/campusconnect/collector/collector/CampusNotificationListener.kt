package ai.campusconnect.collector.collector

import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import ai.campusconnect.collector.data.CollectorDatabase
import ai.campusconnect.collector.data.CollectorPreferences
import ai.campusconnect.collector.data.PendingNotification
import ai.campusconnect.collector.sync.SyncScheduler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

class CampusNotificationListener : NotificationListenerService() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        android.util.Log.d("CampusCollector", "Notification received from: ${sbn.packageName}")

        val parsed = NotificationParser.parse(sbn)

        if (parsed == null) {
            android.util.Log.d("CampusCollector", "Notification rejected by parser")
            return
        }

        android.util.Log.d(
            "CampusCollector",
            "Parsed source=${parsed.sourceName}, messagePresent=${parsed.messageText.isNotBlank()}"
        )
        val config = CollectorPreferences(applicationContext).read()
        if (config.collectionPaused) {
            android.util.Log.d("CampusCollector", "Collection is paused")
            return
        }

        if (!isAllowed(parsed.sourceName, config.allowlist)) {
            android.util.Log.d(
                "CampusCollector",
                "Group rejected. Source=${parsed.sourceName}, allowlist=${config.allowlist}"
            )
            return
        }

        android.util.Log.d("CampusCollector", "Notification accepted for local storage")

        scope.launch {
            val inserted = CollectorDatabase.get(applicationContext).pendingNotificationDao().insert(
                PendingNotification(
                    id = parsed.id,
                    sourceName = parsed.sourceName,
                    messageText = parsed.messageText,
                    sender = parsed.sender,
                    receivedAt = parsed.receivedAt,
                    incompleteContent = parsed.incompleteContent,
                ),
            )
            if (inserted != -1L) {
                CollectorPreferences(applicationContext).recordReceived()
                SyncScheduler.enqueueNow(applicationContext)
            }
        }
    }

    private fun isAllowed(sourceName: String, allowlist: Set<String>): Boolean {
        val normalized = sourceName.lowercase()
return allowlist.isNotEmpty() && allowlist.any { allowed ->
    normalized.contains(allowed.lowercase())
}
    }
}
