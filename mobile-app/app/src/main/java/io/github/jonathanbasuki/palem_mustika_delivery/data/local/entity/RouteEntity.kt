package io.github.jonathanbasuki.palem_mustika_delivery.data.local.entity

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "routes")
data class RouteEntity(
    @PrimaryKey val id: String,
    val metadataJson: String,      // serialized JSON
    val stopsJson: String,         // serialized JSON
    val status: String,
    val createdAt: Long,
    val completedAt: Long? = null
)

@Entity(tableName = "history")
data class HistoryEntity(
    @PrimaryKey val id: String,
    val routeId: String,
    val metadataJson: String,
    val stopsJson: String,
    val startedAt: Long,
    val completedAt: Long,
    val totalDurationMinutes: Int
)