package ai.campusconnect.collector.data

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase
import android.content.Context

@Entity(tableName = "pending_notifications")
data class PendingNotification(
    @PrimaryKey val id: String,
    val sourceName: String,
    val messageText: String,
    val sender: String?,
    val receivedAt: String,
    val incompleteContent: Boolean,
    val attemptCount: Int = 0,
    val lastError: String? = null,
)

@Dao
interface PendingNotificationDao {
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insert(notification: PendingNotification): Long

    @Query("SELECT * FROM pending_notifications ORDER BY receivedAt ASC LIMIT :limit")
    suspend fun nextBatch(limit: Int): List<PendingNotification>

    @Query("SELECT COUNT(*) FROM pending_notifications")
    suspend fun pendingCount(): Int

    @Query("DELETE FROM pending_notifications WHERE receivedAt < :cutoff")
    suspend fun deleteOlderThan(cutoff: String): Int

    @Query("DELETE FROM pending_notifications WHERE id IN (:ids)")
    suspend fun deleteByIds(ids: List<String>): Int

    @Query("UPDATE pending_notifications SET attemptCount = attemptCount + 1, lastError = :error WHERE id IN (:ids)")
    suspend fun markFailed(ids: List<String>, error: String): Int
}

@Database(entities = [PendingNotification::class], version = 1, exportSchema = true)
abstract class CollectorDatabase : RoomDatabase() {
    abstract fun pendingNotificationDao(): PendingNotificationDao

    companion object {
        @Volatile private var INSTANCE: CollectorDatabase? = null

        fun get(context: Context): CollectorDatabase = INSTANCE ?: synchronized(this) {
            INSTANCE ?: Room.databaseBuilder(
                context.applicationContext,
                CollectorDatabase::class.java,
                "campusconnect_collector.db",
            ).build().also { INSTANCE = it }
        }
    }
}
