package io.github.jonathanbasuki.palem_mustika_delivery.domain.model

import kotlinx.serialization.Serializable

@Serializable
data class Stop(
    val id: String,
    val sequence: Int,
    val cleanedName: String,
    val originalName: String = "",
    val address: String = "",
    val lat: Double,
    val lng: Double,
    val arrivalTime: String? = null,       // "08:06"
    val departureTime: String? = null,     // "08:18"
    val arrivalMinutes: Int? = null,       // 486 (minutes since midnight)
    val serviceTimeMin: Int = 0,           // 12
    val actualArrivalTime: Long? = null,   // epoch millis (set by driver)
    val actualDepartureTime: Long? = null,
    val customerInitial: String = "",      // "B11"
    val cluster: String = "",             // "B"
    val placeName: String = "",           // "Apotek K-24 Pesanggrahan Jakarta Barat"
    val openingHours: List<String> = emptyList(),
    val status: StopStatus = StopStatus.PENDING,
    val notes: String = ""
)

enum class RouteStatus { ACTIVE, IN_PROGRESS, COMPLETED, CANCELLED }
enum class StopStatus { PENDING, CURRENT, ARRIVED, COMPLETED, SKIPPED }