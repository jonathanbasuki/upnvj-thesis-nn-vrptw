package io.github.jonathanbasuki.palem_mustika_delivery.utils

import android.content.Context
import android.util.Log
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Route
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.RouteMetadata
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Stop
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.StopStatus
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.util.UUID

object JsonParser {
    fun parseRouteJson(jsonString: String): Route? {
        return try {
            val root = Json.parseToJsonElement(jsonString).jsonObject

            // METADATA
            val meta    = root["metadata"]!!.jsonObject
            val metrics = meta["metrics"]!!.jsonObject
            val depot   = meta["depot"]?.jsonObject

            val metadata = RouteMetadata(
                totalStops        = metrics["total_stops"]?.jsonPrimitive?.content?.toIntOrNull() ?: 0,
                totalDistance     = metrics["total_distance_km"]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                estimatedDuration = metrics["total_time_min"]?.jsonPrimitive?.content?.toDoubleOrNull()?.toInt() ?: 0,
                depotAddress      = depot?.get("address")?.jsonPrimitive?.content ?: "",
                depotLat          = depot?.get("lat")?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                depotLng          = depot?.get("lng")?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                onTimeRate        = metrics["on_time_rate_pct"]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0
            )

            // STOPS (from routes[0], skip depots)
            val routesArr = root["routes"]?.jsonArray ?: run {
                Log.e("JsonParser", "No routes array")
                return null
            }

            // Support multiple routes — flatten all customer stops
            // For single route (your case): routesArr[0]
            val firstRoute = routesArr[0].jsonObject
            val routeId    = firstRoute["route_id"]?.jsonPrimitive?.content ?: UUID.randomUUID().toString()
            val allStops   = firstRoute["stops"]?.jsonArray ?: run {
                Log.e("JsonParser", "No stops in route")
                return null
            }

            val stops = allStops.mapNotNull { el ->
                val s    = el.jsonObject
                val type = s["type"]?.jsonPrimitive?.content
                if (type == "depot") return@mapNotNull null  // skip depot

                val order = s["order"]?.jsonPrimitive?.content?.toIntOrNull() ?: 0

                Stop(
                    id              = UUID.randomUUID().toString(),
                    sequence        = order,
                    cleanedName     = s["cleaned_name"]?.jsonPrimitive?.content ?: "Stop $order",
                    originalName    = s["original_name"]?.jsonPrimitive?.content ?: "",
                    address         = s["address"]?.jsonPrimitive?.content ?: "",
                    lat             = s["lat"]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                    lng             = s["lng"]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0,
                    arrivalTime     = s["arrival_time"]?.jsonPrimitive?.content,
                    departureTime   = s["departure_time"]?.jsonPrimitive?.content,
                    arrivalMinutes  = s["arrival_minutes"]?.jsonPrimitive?.content?.toIntOrNull(),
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

            Log.d("JsonParser", "Parsed ${stops.size} stops from route $routeId")

            Route(
                id       = routeId,
                metadata = metadata,
                stops    = stops
            )

        } catch (e: Exception) {
            Log.e("JsonParser", "Parse error: ${e.message}", e)
            null
        }
    }
}