package io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase

import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Route
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.StopStatus
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.RouteRepository
import javax.inject.Inject

class MarkArrivalUseCase @Inject constructor(
    private val repository: RouteRepository
) {
    suspend operator fun invoke(route: Route, stopId: String): Route {
        val now = System.currentTimeMillis()
        val updatedStops = route.stops.map { stop ->
            when {
                stop.id == stopId && stop.status == StopStatus.CURRENT ->
                    stop.copy(actualArrivalTime = now, status = StopStatus.ARRIVED)
                else -> stop
            }
        }
        val updatedRoute = route.copy(stops = updatedStops)
        repository.updateRoute(updatedRoute)
        return updatedRoute
    }
}