
package ai.campusconnect.collector.collector

import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class NotificationParserTest {

    @Test
    fun parsesAnnouncementLikeWhatsAppNotificationWithoutGroupAllowlist() {
        val parsed = NotificationParser.parseValues(
            "com.whatsapp",
            "Personal Chat",
            "Hackathon registration closes tomorrow",
            "Sender",
            "2026-11-28T10:00:00Z",
        )

        assertNotNull(parsed)
        assertFalse(parsed!!.incompleteContent)
    }

    @Test
    fun acceptsWhatsAppBusinessNotifications() {
        val parsed = NotificationParser.parseValues(
            "com.whatsapp.w4b",
            "College Notices",
            "Workshop at 2 PM",
            "Faculty",
            "2026-11-28T10:00:00Z",
        )

        assertNotNull(parsed)
    }

    @Test
    fun rejectsOtherAppsAndNonAnnouncementPreviews() {
        assertNull(
            NotificationParser.parseValues(
                "com.example.chat",
                "College Notices",
                "Message",
                null,
                "2026-11-28T10:00:00Z",
            )
        )

        assertNull(
            NotificationParser.parseValues(
                "com.whatsapp",
                "College Notices",
                "5 new messages",
                null,
                "2026-11-28T10:00:00Z",
            )
        )
        assertNull(
            NotificationParser.parseValues(
                "com.whatsapp",
                "Personal Chat",
                "Happy birthday! See you tomorrow.",
                "Sender",
                "2026-11-28T10:00:00Z",
            )
        )
    }

    @Test
    fun supportsStableDuplicateSuppressionId() {
        val first = NotificationParser.parseValues(
            "com.whatsapp.w4b",
            "College Notices",
            "Workshop at 2 PM",
            "Faculty",
            "2026-11-28T10:00:00Z",
        )

        val duplicate = NotificationParser.parseValues(
            "com.whatsapp.w4b",
            "College Notices",
            "Workshop at 2 PM",
            "Faculty",
            "2026-11-28T10:00:00Z",
        )

        assertNotNull(first)
        assertTrue(first!!.id.matches(Regex("[a-f0-9]{64}")))
        assertTrue(first.id == duplicate!!.id)
    }

    @Test
    fun rejectsMissingSourceOrContent() {
        assertNull(
            NotificationParser.parseValues(
                "com.whatsapp",
                "",
                "Notice",
                null,
                "2026-11-28T10:00:00Z",
            )
        )

        assertNull(
            NotificationParser.parseValues(
                "com.whatsapp",
                "College Notices",
                "",
                null,
                "2026-11-28T10:00:00Z",
            )
        )
    }
}
