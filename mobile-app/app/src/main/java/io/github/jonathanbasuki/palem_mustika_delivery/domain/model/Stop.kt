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
    val arrivalTime: String? = null,
    val departureTime: String? = null,
    val arrivalMinutes: Int? = null,
    val travelTimeFromPrevMin: Int? = null,
    val serviceTimeMin: Int = 0,           // 12
    val actualArrivalTime: Long? = null,   // epoch millis (set by driver)
    val actualDepartureTime: Long? = null,
    val customerInitial: String = "",      // "B11"
    val cluster: String = "",             // "B"
    val placeName: String = "",
    val openingHours: List<String> = emptyList(),
    val status: StopStatus = StopStatus.PENDING,
    val notes: String = ""
)

enum class RouteStatus { ACTIVE, IN_PROGRESS, COMPLETED, CANCELLED }
enum class StopStatus { PENDING, CURRENT, ARRIVED, COMPLETED, SKIPPED }