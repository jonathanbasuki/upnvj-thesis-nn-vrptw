package io.github.jonathanbasuki.palem_mustika_delivery.domain.model

import kotlinx.serialization.Serializable

@Serializable
data class Route(
    val id: String = "",
    val metadata: RouteMetadata,
    val stops: List<Stop>,
    val status: RouteStatus = RouteStatus.ACTIVE,
    val createdAt: Long = System.currentTimeMillis(),
    val completedAt: Long? = null
)

@Serializable
data class RouteMetadata(
    val totalStops: Int,
    val totalDistance: Double,
    val estimatedDuration: Int,
    val generatedAt: String = "",
    val vehicleId: String = "",
    val driverName: String = "",
    val depotAddress: String = "",
    val depotLat: Double = 0.0,
    val depotLng: Double = 0.0,
    val onTimeRate: Double = 0.0
)
