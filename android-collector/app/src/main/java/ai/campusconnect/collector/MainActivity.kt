package ai.campusconnect.collector

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import ai.campusconnect.collector.data.CollectorConfig
import ai.campusconnect.collector.data.CollectorDatabase
import ai.campusconnect.collector.data.CollectorPreferences
import ai.campusconnect.collector.sync.SyncScheduler
import com.google.android.material.switchmaterial.SwitchMaterial
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {

    private lateinit var preferences: CollectorPreferences
    private lateinit var collectionSwitch: SwitchMaterial
    private lateinit var backendUrl: EditText
    private lateinit var deviceId: EditText
    private lateinit var deviceToken: EditText
    private lateinit var status: TextView
    private lateinit var stats: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        preferences = CollectorPreferences(applicationContext)

        collectionSwitch = findViewById(R.id.collectionSwitch)
        backendUrl = findViewById(R.id.backendUrlInput)
        deviceId = findViewById(R.id.deviceIdInput)
        deviceToken = findViewById(R.id.deviceTokenInput)
        status = findViewById(R.id.statusText)
        stats = findViewById(R.id.statsText)

        findViewById<Button>(R.id.saveButton).setOnClickListener {
            save()
        }

        findViewById<Button>(R.id.notificationAccessButton).setOnClickListener {
            startActivity(
                Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS")
            )
        }

        findViewById<Button>(R.id.batteryButton).setOnClickListener {
            startActivity(
                Intent(
                    Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
                    Uri.parse("package:$packageName")
                )
            )
        }

        SyncScheduler.schedule(applicationContext)
    }

    override fun onResume() {
        super.onResume()
        render()
    }

    private fun save() {
        preferences.save(
            CollectorConfig(
                backendUrl = backendUrl.text.toString(),
                deviceId = deviceId.text.toString(),
                deviceToken = deviceToken.text.toString(),
                collectionPaused = !collectionSwitch.isChecked
            )
        )

        SyncScheduler.schedule(applicationContext)
        SyncScheduler.enqueueNow(applicationContext)

        Toast.makeText(
            this,
            "Settings saved",
            Toast.LENGTH_SHORT
        ).show()

        render()
    }

    private fun render() {
        val config = preferences.read()

        backendUrl.setText(config.backendUrl)
        deviceId.setText(config.deviceId)
        deviceToken.setText(config.deviceToken)

        collectionSwitch.isChecked = !config.collectionPaused

        val notificationAccess =
            Settings.Secure.getString(
                contentResolver,
                "enabled_notification_listeners"
            )?.contains(packageName) ?: false

        val backendConfigured =
            config.backendUrl.startsWith("https://") ||
                (BuildConfig.DEBUG &&
                    config.backendUrl.startsWith("http://10.0.2.2:8000"))

        status.text = buildString {
            append("Notification access: ")
            append(if (notificationAccess) "granted" else "not granted")

            append("\nCollector: ")
            append(if (config.collectionPaused) "paused" else "active")

            append("\nCollection mode: Automatic")

            append("\nBackend: ")
            append(if (backendConfigured) "configured" else "HTTPS URL required")

            append("\nDevice: ")
            append(
                if (
                    config.deviceId.isBlank() ||
                    config.deviceToken.isBlank()
                ) "not provisioned" else "configured"
            )
        }

        val collectorStats = preferences.stats()

        lifecycleScope.launch {
            val buffered =
                CollectorDatabase.get(applicationContext)
                    .pendingNotificationDao()
                    .pendingCount()

            stats.text =
                "Received: ${collectorStats.receivedCount} | " +
                "Uploaded: ${collectorStats.uploadedCount} | " +
                "Failed syncs: ${collectorStats.failedCount}\n" +
                "Buffered: $buffered | " +
                "Last successful sync: " +
                (collectorStats.lastSuccessfulSync ?: "never")
        }
    }
}
