package io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase

import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Route
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.RouteRepository
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject

class GetActiveRouteUseCase @Inject constructor(
    private val repository: RouteRepository
) {
    operator fun invoke(): Flow<Route?> = repository.getActiveRoute()
}