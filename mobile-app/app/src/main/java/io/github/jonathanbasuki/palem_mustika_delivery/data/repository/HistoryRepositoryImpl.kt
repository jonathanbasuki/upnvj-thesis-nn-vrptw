package io.github.jonathanbasuki.palem_mustika_delivery.data.repository

import io.github.jonathanbasuki.palem_mustika_delivery.data.local.dao.HistoryDao
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.entity.HistoryEntity
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.RouteHistory
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.HistoryRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.json.Json
import javax.inject.Inject

class HistoryRepositoryImpl @Inject constructor(
    private val historyDao: HistoryDao,
    private val json: Json
) : HistoryRepository {

    override fun getAllHistory(): Flow<List<RouteHistory>> =
        historyDao.getAllHistory().map { entities ->
            entities.map { it.toDomain(json) }
        }

    override suspend fun deleteHistory(id: String) = historyDao.deleteById(id)

    override suspend fun getHistoryById(id: String): RouteHistory? =
        historyDao.getById(id)?.toDomain(json)
}

fun HistoryEntity.toDomain(json: Json) = RouteHistory(
    id = id,
    routeId = routeId,
    metadata = json.decodeFromString(metadataJson),
    stops = json.decodeFromString(stopsJson),
    startedAt = startedAt,
    completedAt = completedAt,
    totalDurationMinutes = totalDurationMinutes
)