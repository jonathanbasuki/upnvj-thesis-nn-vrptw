package io.github.jonathanbasuki.palem_mustika_delivery.data.local
import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.dao.HistoryDao
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.dao.RouteDao
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.entity.HistoryEntity
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.entity.RouteEntity

@Database(
    entities = [RouteEntity::class, HistoryEntity::class],
    version = 1,
    exportSchema = false
)
@TypeConverters(Converters::class)
abstract class AppDatabase : RoomDatabase() {
    abstract fun routeDao(): RouteDao
    abstract fun historyDao(): HistoryDao
}

class Converters {
    @TypeConverter
    fun fromString(value: String?): List<String> =
        value?.split(",")?.filter { it.isNotEmpty() } ?: emptyList()

    @TypeConverter
    fun fromList(list: List<String>): String = list.joinToString(",")
}