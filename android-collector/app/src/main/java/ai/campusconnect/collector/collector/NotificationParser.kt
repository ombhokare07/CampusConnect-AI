package ai.campusconnect.collector.collector

import android.service.notification.StatusBarNotification
import java.security.MessageDigest
import java.time.Instant

data class ParsedNotification(
    val id: String,
    val sourceName: String,
    val messageText: String,
    val sender: String?,
    val receivedAt: String,
    val incompleteContent: Boolean,
)

object NotificationParser {
    private val allowedPackages = setOf("com.whatsapp", "com.whatsapp.w4b")
    private val announcementCue = Regex(
        """\b(?:internship|internships|placement|placements|hackathon|workshop|seminar|scholarship|competition|recruitment|job\s+opportunit(?:y|ies)|registration|register|apply|application|applications|deadline|last\s+date|eligibility|vacancy|vacancies|exam|examination|assignment|submit|submission|official\s+notice|students\s+are\s+required|please\s+attend|shortlisted|selected\s+candidates)\b""",
        RegexOption.IGNORE_CASE,
    )
    private val placeholder = Regex("^(\\d+\\s+new messages?|new message|waiting for this message)\\.?$", RegexOption.IGNORE_CASE)

    fun parse(notification: StatusBarNotification): ParsedNotification? {
        val extras = notification.notification.extras
        val source = (extras.getCharSequence("android.conversationTitle")
            ?: extras.getCharSequence("android.title"))?.toString()?.trim().orEmpty()
        val text = (extras.getCharSequence("android.bigText")
            ?: extras.getCharSequence("android.text"))?.toString()?.trim().orEmpty()
        if (source.isBlank() || text.isBlank()) return null
        val sender = extras.getCharSequence("android.subText")?.toString()?.trim()?.ifBlank { null }
        val receivedAt = Instant.ofEpochMilli(notification.postTime).toString()
        return parseValues(notification.packageName, source, text, sender, receivedAt)
    }

    fun parseValues(
        packageName: String,
        source: String,
        text: String,
        sender: String?,
        receivedAt: String,
    ): ParsedNotification? {
        if (
            packageName !in allowedPackages ||
            source.isBlank() ||
            text.isBlank() ||
            !announcementCue.containsMatchIn(text) ||
            placeholder.matches(text)
        ) return null
        val stableInput = listOf(packageName, source, sender.orEmpty(), text, receivedAt).joinToString("|")
        return ParsedNotification(
            id = MessageDigest.getInstance("SHA-256").digest(stableInput.toByteArray()).joinToString("") { "%02x".format(it) },
            sourceName = source,
            messageText = text,
            sender = sender,
            receivedAt = receivedAt,
            incompleteContent = false,
        )
    }
}
