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

    private val scope =
        CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val packageName = sbn.packageName

        // The parser remains responsible for accepting only
        // supported WhatsApp / WhatsApp Business notifications.
        val parsed = NotificationParser.parse(sbn) ?: return

        val config =
            CollectorPreferences(applicationContext).read()

        if (config.collectionPaused) {
            return
        }

        scope.launch {
            val dao =
                CollectorDatabase.get(applicationContext)
                    .pendingNotificationDao()

            val cutoff =
                java.time.Instant.now()
                    .minusSeconds(QUEUE_RETENTION_SECONDS)
                    .toString()

            dao.deleteOlderThan(cutoff)

            if (dao.pendingCount() >= MAX_QUEUE_SIZE) {
                android.util.Log.w(
                    "CampusCollector",
                    "Queue full; notification not buffered"
                )
                return@launch
            }

            val inserted = dao.insert(
                PendingNotification(
                    id = parsed.id,
                    sourceName = parsed.sourceName,
                    messageText = parsed.messageText,
                    sender = parsed.sender,
                    receivedAt = parsed.receivedAt,
                    incompleteContent = parsed.incompleteContent
                )
            )

            if (inserted != -1L) {
                CollectorPreferences(applicationContext)
                    .recordReceived()

                SyncScheduler.enqueueNow(applicationContext)

                android.util.Log.d(
                    "CampusCollector",
                    "Notification buffered from $packageName"
                )
            }
        }
    }

    private companion object {
        const val MAX_QUEUE_SIZE = 500
        const val QUEUE_RETENTION_SECONDS =
            30L * 24L * 60L * 60L
    }
}
