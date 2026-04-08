package io.github.jonathanbasuki.palem_mustika_delivery.data.repository

import android.util.Log
import com.google.firebase.firestore.FirebaseFirestore
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.dao.HistoryDao
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.dao.RouteDao
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.entity.HistoryEntity
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.entity.RouteEntity
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.*
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.RouteRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.tasks.await
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.util.UUID
import javax.inject.Inject

class RouteRepositoryImpl @Inject constructor(
    private val routeDao: RouteDao,
    private val historyDao: HistoryDao,
    private val firestore: FirebaseFirestore,
    private val json: Json
) : RouteRepository {

    override fun getActiveRoute(): Flow<Route?> =
        routeDao.getActiveRoute().map { entity ->
            entity?.toDomain(json)
        }

    override suspend fun saveRoute(route: Route) {
        // Always save locally first
        routeDao.insertRoute(route.toEntity(json))
        
        // Try to sync to Firestore
        try {
            firestore.collection("routes").document(route.id).set(route.toFirestoreMap()).await()
        } catch (e: Exception) {
            Log.e("RouteRepository", "Firestore sync failed: ${e.message}")
        }
    }

    override suspend fun updateRoute(route: Route) {
        routeDao.updateRoute(route.toEntity(json))
        try {
            firestore.collection("routes").document(route.id).set(route.toFirestoreMap()).await()
        } catch (e: Exception) {
            Log.e("RouteRepository", "Firestore update failed: ${e.message}")
        }
    }

    override suspend fun deleteRoute(id: String) {
        routeDao.deleteById(id)
        try {
            firestore.collection("routes").document(id).delete().await()
        } catch (e: Exception) {
            Log.e("RouteRepository", "Firestore delete failed: ${e.message}")
        }
    }

    override suspend fun getRouteById(id: String): Route? =
        routeDao.getRouteById(id)?.toDomain(json)

    override fun getRouteByIdFlow(id: String): Flow<Route?> =
        routeDao.getRouteByIdFlow(id).map { it?.toDomain(json) }

    override suspend fun completeRoute(route: Route) {
        val completedRoute = route.copy(
            status = RouteStatus.COMPLETED,
            completedAt = System.currentTimeMillis()
        )
        routeDao.updateRoute(completedRoute.toEntity(json))

        // Save to history
        val history = HistoryEntity(
            id = UUID.randomUUID().toString(),
            routeId = route.id,
            metadataJson = json.encodeToString(route.metadata),
            stopsJson = json.encodeToString(route.stops),
            startedAt = route.createdAt,
            completedAt = System.currentTimeMillis(),
            totalDurationMinutes = route.metadata.estimatedDuration
        )
        historyDao.insertHistory(history)
        
        try {
            firestore.collection("routes").document(route.id).update("status", RouteStatus.COMPLETED.name).await()
        } catch (e: Exception) {
            Log.e("RouteRepository", "Firestore completion sync failed: ${e.message}")
        }
    }
}

// Extension functions
fun Route.toEntity(json: Json) = RouteEntity(
    id = id,
    metadataJson = json.encodeToString(metadata),
    stopsJson = json.encodeToString(stops),
    status = status.name,
    createdAt = createdAt,
    completedAt = completedAt
)

fun RouteEntity.toDomain(json: Json) = Route(
    id = id,
    metadata = json.decodeFromString(metadataJson),
    stops = json.decodeFromString(stopsJson),
    status = RouteStatus.valueOf(status),
    createdAt = createdAt,
    completedAt = completedAt
)

fun Route.toFirestoreMap() = mapOf(
    "id" to id,
    "totalStops" to metadata.totalStops,
    "totalDistance" to metadata.totalDistance,
    "status" to status.name,
    "createdAt" to createdAt
)