package io.github.jonathanbasuki.palem_mustika_delivery.data.remote

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import retrofit2.http.GET
import retrofit2.http.Query

interface DirectionsApiService {
    @GET("maps/api/directions/json")
    suspend fun getDirections(
        @Query("origin")         origin: String,
        @Query("destination")    destination: String,
        @Query("waypoints")      waypoints: String? = null,
        @Query("mode")           mode: String = "driving",
        @Query("departure_time") departureTime: String = "now",
        @Query("traffic_model")  trafficModel: String = "best_guess",
        @Query("key")            apiKey: String
    ): DirectionsResponse
}

@Serializable
data class DirectionsResponse(
    val routes: List<DirectionsRoute> = emptyList(),
    val status: String = "",
    @SerialName("error_message")
    val errorMessage: String? = null
)

@Serializable
data class DirectionsRoute(
    val legs: List<RouteLeg> = emptyList(),
    @SerialName("overview_polyline")
    val overviewPolyline: OverviewPolyline
)

@Serializable
data class RouteLeg(
    val distance: TextValue,
    val duration: TextValue,
    @SerialName("duration_in_traffic")
    val durationInTraffic: TextValue? = null,
    @SerialName("start_address")
    val startAddress: String = "",
    @SerialName("end_address")
    val endAddress: String = "",
    val steps: List<RouteStep> = emptyList()
)

@Serializable
data class RouteStep(
    val polyline: OverviewPolyline
)

@Serializable
data class TextValue(
    val text: String = "",
    val value: Int = 0
)

@Serializable
data class OverviewPolyline(
    val points: String = ""
)
