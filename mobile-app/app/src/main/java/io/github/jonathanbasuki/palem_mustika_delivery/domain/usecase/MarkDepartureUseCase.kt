package io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase

import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Route
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.RouteStatus
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.StopStatus
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.RouteRepository
import javax.inject.Inject

class MarkDepartureUseCase @Inject constructor(
    private val repository: RouteRepository
) {
    suspend operator fun invoke(route: Route, stopId: String): Route {
        val now = System.currentTimeMillis()
        val stopIndex = route.stops.indexOfFirst { it.id == stopId }
        val updatedStops = route.stops.mapIndexed { index, stop ->
            when {
                stop.id == stopId ->
                    stop.copy(actualDepartureTime = now, status = StopStatus.COMPLETED)
                index == stopIndex + 1 ->
                    stop.copy(status = StopStatus.CURRENT)
                else -> stop
            }
        }
        
        val isLastStop = stopIndex == route.stops.size - 1
        val updatedRoute = route.copy(
            stops = updatedStops,
            status = if (isLastStop) RouteStatus.COMPLETED else RouteStatus.IN_PROGRESS,
            completedAt = if (isLastStop) now else route.completedAt
        )
        
        if (isLastStop) {
            repository.completeRoute(updatedRoute)
        } else {
            repository.updateRoute(updatedRoute)
        }

        return updatedRoute
    }
}
