package io.github.jonathanbasuki.palem_mustika_delivery.domain.model

data class RouteHistory(
    val id: String,
    val routeId: String,
    val metadata: RouteMetadata,
    val stops: List<Stop>,
    val startedAt: Long,
    val completedAt: Long,
    val totalDurationMinutes: Int
)