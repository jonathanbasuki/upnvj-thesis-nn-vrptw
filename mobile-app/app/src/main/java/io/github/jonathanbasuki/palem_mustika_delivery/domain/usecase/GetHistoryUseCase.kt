package io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase

import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.RouteHistory
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.HistoryRepository
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject

class GetHistoryUseCase @Inject constructor(
    private val repository: HistoryRepository
) {
    operator fun invoke(): Flow<List<RouteHistory>> = repository.getAllHistory()
}