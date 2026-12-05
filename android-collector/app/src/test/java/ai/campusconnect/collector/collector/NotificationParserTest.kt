package ai.campusconnect.collector.collector

import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class NotificationParserTest {
    @Test fun parsesEligibleWhatsAppAnnouncement() {
        val parsed = NotificationParser.parseValues(
            "com.whatsapp",
            "TE-COMP-OFFICIAL",
            "Hackathon registration closes tomorrow",
            "Placement Cell",
            "2026-11-28T10:00:00Z",
        )
        assertNotNull(parsed)
        assertFalse(parsed!!.incompleteContent)
    }

    @Test fun refusesOtherAppsAndHiddenPreview() {
        assertNull(NotificationParser.parseValues("com.example.chat", "TE-COMP-OFFICIAL", "Message", null, "2026-11-28T10:00:00Z"))
        val hidden = NotificationParser.parseValues("com.whatsapp", "TE-COMP-OFFICIAL", "5 new messages", null, "2026-11-28T10:00:00Z")
        assertTrue(hidden!!.incompleteContent)
    }

    @Test fun supportsWhatsAppBusinessAndStableDuplicateSuppressionId() {
        val first = NotificationParser.parseValues(
            "com.whatsapp.w4b", "College Notices", "Workshop at 2 PM", "Faculty", "2026-11-28T10:00:00Z",
        )
        val duplicate = NotificationParser.parseValues(
            "com.whatsapp.w4b", "College Notices", "Workshop at 2 PM", "Faculty", "2026-11-28T10:00:00Z",
        )
        assertNotNull(first)
        assertTrue(first!!.id.matches(Regex("[a-f0-9]{64}")))
        assertTrue(first.id == duplicate!!.id)
    }

    @Test fun rejectsMissingSourceOrContent() {
        assertNull(NotificationParser.parseValues("com.whatsapp", "", "Notice", null, "2026-11-28T10:00:00Z"))
        assertNull(NotificationParser.parseValues("com.whatsapp", "College Notices", "", null, "2026-11-28T10:00:00Z"))
    }
}
