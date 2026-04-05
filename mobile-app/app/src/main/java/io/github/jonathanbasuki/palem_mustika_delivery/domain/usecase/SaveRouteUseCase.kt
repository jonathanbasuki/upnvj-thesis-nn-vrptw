package io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase

import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Route
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.RouteRepository
import javax.inject.Inject

class SaveRouteUseCase @Inject constructor(
    private val repository: RouteRepository
) {
    suspend operator fun invoke(route: Route) = repository.saveRoute(route)
}