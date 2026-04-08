package io.github.jonathanbasuki.palem_mustika_delivery.domain.repository

import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Route
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.RouteHistory
import kotlinx.coroutines.flow.Flow

interface RouteRepository {
    fun getActiveRoute(): Flow<Route?>
    suspend fun saveRoute(route: Route)
    suspend fun updateRoute(route: Route)
    suspend fun deleteRoute(id: String)
    suspend fun getRouteById(id: String): Route?
    fun getRouteByIdFlow(id: String): Flow<Route?>
    suspend fun completeRoute(route: Route)
}

interface HistoryRepository {
    fun getAllHistory(): Flow<List<RouteHistory>>
    suspend fun deleteHistory(id: String)
    suspend fun getHistoryById(id: String): RouteHistory?
}