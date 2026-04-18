package io.github.jonathanbasuki.palem_mustika_delivery.utils

import android.content.Context
import android.util.Log
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Route
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.RouteMetadata
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Stop
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.StopStatus
import kotlinx.serialization.json.*
import java.util.UUID

object JsonParser {

    fun parseRouteJson(jsonString: String): Route? {
        return try {
            val root = Json.parseToJsonElement(jsonString).jsonObject

            // Metadata
            val meta    = root["metadata"]!!.jsonObject
            val metrics = meta["metrics"]!!.jsonObject
            val depot   = meta["depot"]?.jsonObject

            val metadata = RouteMetadata(
                totalStops        = metrics["total_stops"]?.jsonPrimitive?.content?.toIntOrNull() ?: 0,
                totalDistance     = metrics["total_distance_km"]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                estimatedDuration = metrics["total_time_min"]?.jsonPrimitive?.content?.toDoubleOrNull()?.toInt() ?: 0,
                generatedAt       = meta["generated_at"]?.jsonPrimitive?.content ?: "",
                depotAddress      = depot?.get("address")?.jsonPrimitive?.content ?: "",
                depotLat          = depot?.get("lat")?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                depotLng          = depot?.get("lng")?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                onTimeRate        = metrics["on_time_rate_pct"]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0
            )

            // Stops
            val routesArr = root["routes"]?.jsonArray ?: return null
            val firstRoute = routesArr[0].jsonObject
            val routeId    = firstRoute["route_id"]?.jsonPrimitive?.content ?: UUID.randomUUID().toString()
            val allStops   = firstRoute["stops"]?.jsonArray ?: return null

            var prevDepartureMin = 0 // Tracks the cumulative time from depot

            val stops = allStops.mapNotNull { el ->
                val s = el.jsonObject
                val type = s["type"]?.jsonPrimitive?.content
                if (type == "depot") {
                    // Update baseline for the first customer stop
                    prevDepartureMin = s["elapsed_departure_min"]?.jsonPrimitive?.content?.toIntOrNull() ?: 0
                    return@mapNotNull null
                }

                val order = s["order"]?.jsonPrimitive?.content?.toIntOrNull() ?: 0
                val arrivalMin = s["elapsed_arrival_min"]?.jsonPrimitive?.content?.toIntOrNull() ?: 0
                val departureMin = s["elapsed_departure_min"]?.jsonPrimitive?.content?.toIntOrNull() ?: arrivalMin

                // Calculate travel time from prev location
                val travelTime = (arrivalMin - prevDepartureMin).coerceAtLeast(0)
                prevDepartureMin = departureMin // update for next stop

                Stop(
                    id              = UUID.randomUUID().toString(),
                    sequence        = order,
                    cleanedName     = s["cleaned_name"]?.jsonPrimitive?.content ?: "Stop $order",
                    originalName    = s["original_name"]?.jsonPrimitive?.content ?: "",
                    address         = s["address"]?.jsonPrimitive?.content ?: "",
                    lat             = s["lat"]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                    lng             = s["lng"]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                    arrivalTime     = s["_ref_arrival_time"]?.jsonPrimitive?.content,
                    departureTime   = s["_ref_departure_time"]?.jsonPrimitive?.content,
                    arrivalMinutes  = arrivalMin,
                    travelTimeFromPrevMin = travelTime,
                    serviceTimeMin  = s["service_time_min"]?.jsonPrimitive?.content?.toIntOrNull() ?: 0,
                    customerInitial = s["customer_initial"]?.jsonPrimitive?.content ?: "",
                    cluster         = s["cluster"]?.jsonPrimitive?.content ?: "",
                    placeName       = s["place_name"]?.jsonPrimitive?.content ?: "",
                    openingHours    = (s["opening_hours"] as? JsonArray)
                        ?.mapNotNull { it.jsonPrimitive.contentOrNull }
                        ?: emptyList(),
                    status          = StopStatus.PENDING
                )
            }.sortedBy { it.sequence }

            Route(
                id       = routeId,
                metadata = metadata,
                stops    = stops
            )

        } catch (e: Exception) {
            Log.e("JsonParser", "Parse error: ${e.message}")
            null
        }
    }
}
