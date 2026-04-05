package io.github.jonathanbasuki.palem_mustika_delivery.presentation.route

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.*
import io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase.*
import com.google.android.gms.maps.model.LatLng
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.jonathanbasuki.palem_mustika_delivery.data.remote.DirectionsApiService
import io.github.jonathanbasuki.palem_mustika_delivery.data.remote.VrpApiService
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.RouteRepository
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.Json
import javax.inject.Inject
import javax.inject.Named

data class RouteSegment(
    val points: List<LatLng>,
    val stopId: String? = null
)

data class RouteUiState(
    val isLoading: Boolean = false,
    val route: Route? = null,
    val currentStopIndex: Int = 0,
    val polylinePoints: List<LatLng> = emptyList(),
    val routeSegments: List<RouteSegment> = emptyList(), // New field for colored segments
    val currentSegmentPoints: List<LatLng> = emptyList(),
    val error: String? = null,
    val isRouteStarted: Boolean = false,
    val elapsedTimeSeconds: Long = 0L
)

data class CreateRouteState(
    val customers: List<Customer> = emptyList(),
    val selectedCustomers: Set<String> = emptySet(),
    val searchQuery: String = "",
    val isLoading: Boolean = false,
    val previewCustomer: Customer? = null,
    val error: String? = null
)

@HiltViewModel
class RouteViewModel @Inject constructor(
    private val saveRouteUseCase: SaveRouteUseCase,
    private val markArrivalUseCase: MarkArrivalUseCase,
    private val markDepartureUseCase: MarkDepartureUseCase,
    private val routeRepository: RouteRepository,
    private val directionsApiService: DirectionsApiService,
    private val vrpApiService: VrpApiService,
    private val json: Json,
    @Named("maps_api_key") private val apiKey: String
) : ViewModel() {

    private val _routeState = MutableStateFlow(RouteUiState())
    val routeState: StateFlow<RouteUiState> = _routeState.asStateFlow()

    fun loadRouteById(routeId: String) {
        viewModelScope.launch {
            _routeState.update { it.copy(isLoading = true) }
            try {
                val route = routeRepository.getRouteById(routeId)
                if (route != null) {
                    val currentIdx = route.stops.indexOfFirst {
                        it.status == StopStatus.CURRENT || it.status == StopStatus.PENDING || it.status == StopStatus.ARRIVED
                    }.coerceAtLeast(0)
                    _routeState.update {
                        it.copy(
                            isLoading = false,
                            route = route,
                            currentStopIndex = currentIdx,
                            isRouteStarted = route.status == RouteStatus.IN_PROGRESS || route.status == RouteStatus.COMPLETED
                        )
                    }
                    fetchDirections(route)
                    fetchCurrentSegment(route, currentIdx)
                } else {
                    _routeState.update { it.copy(isLoading = false, error = "Route not found") }
                }
            } catch (e: Exception) {
                _routeState.update { it.copy(isLoading = false, error = e.message) }
            }
        }
    }

    private fun fetchDirections(route: Route) {
        if (route.stops.isEmpty()) return

        viewModelScope.launch {
            try {
                val hasDepot = route.metadata.depotLat != 0.0
                val depotCoords = "${route.metadata.depotLat},${route.metadata.depotLng}"
                val origin = if (hasDepot) depotCoords else "${route.stops.first().lat},${route.stops.first().lng}"
                val destination = if (hasDepot) depotCoords else "${route.stops.last().lat},${route.stops.last().lng}"
                
                val waypoints = if (hasDepot) {
                    route.stops.joinToString("|") { "${it.lat},${it.lng}" }
                } else {
                    if (route.stops.size > 2) {
                        route.stops.subList(1, route.stops.size - 1).joinToString("|") { "${it.lat},${it.lng}" }
                    } else null
                }

                val response = directionsApiService.getDirections(
                    origin = origin,
                    destination = destination,
                    waypoints = waypoints,
                    apiKey = apiKey
                )

                if (response.status == "OK" && response.routes.isNotEmpty()) {
                    val overviewPoints = decodePolyline(response.routes[0].overviewPolyline.points)
                    
                    // Parse detailed segments for each leg
                    val segments = response.routes[0].legs.mapIndexed { index, leg ->
                        val points = leg.steps.flatMap { decodePolyline(it.polyline.points) }
                        val stopId = route.stops.getOrNull(index)?.id
                        RouteSegment(points, stopId)
                    }
                    
                    _routeState.update { it.copy(
                        polylinePoints = overviewPoints,
                        routeSegments = segments
                    ) }
                }
            } catch (e: Exception) {}
        }
    }

    private fun fetchCurrentSegment(route: Route, currentIdx: Int) {
        if (!routeState.value.isRouteStarted || route.status == RouteStatus.COMPLETED) {
            _routeState.update { it.copy(currentSegmentPoints = emptyList()) }
            return
        }

        viewModelScope.launch {
            try {
                val currentStop = route.stops.getOrNull(currentIdx) ?: return@launch
                val origin = if (currentIdx == 0) {
                    if (route.metadata.depotLat != 0.0) "${route.metadata.depotLat},${route.metadata.depotLng}"
                    else "${currentStop.lat},${currentStop.lng}"
                } else {
                    val prev = route.stops[currentIdx - 1]
                    "${prev.lat},${prev.lng}"
                }
                val destination = "${currentStop.lat},${currentStop.lng}"

                val response = directionsApiService.getDirections(origin = origin, destination = destination, apiKey = apiKey)
                if (response.status == "OK" && response.routes.isNotEmpty()) {
                    val points = decodePolyline(response.routes[0].overviewPolyline.points)
                    _routeState.update { it.copy(currentSegmentPoints = points) }
                }
            } catch (e: Exception) {}
        }
    }

    private fun decodePolyline(encoded: String): List<LatLng> {
        val poly = ArrayList<LatLng>()
        var index = 0
        val len = encoded.length
        var lat = 0
        var lng = 0

        while (index < len) {
            var b: Int
            var shift = 0
            var result = 0
            do {
                b = encoded[index++].code - 63
                result = result or (b and 0x1f shl shift)
                shift += 5
            } while (b >= 0x20)
            val dlat = if (result and 1 != 0) (result shr 1).inv() else result shr 1
            lat += dlat

            shift = 0
            result = 0
            do {
                b = encoded[index++].code - 63
                result = result or (b and 0x1f shl shift)
                shift += 5
            } while (b >= 0x20)
            val dlng = if (result and 1 != 0) (result shr 1).inv() else result shr 1
            lng += dlng

            val p = LatLng(lat.toDouble() / 1E5, lng.toDouble() / 1E5)
            poly.add(p)
        }
        return poly
    }

    fun startRoute() {
        val route = _routeState.value.route ?: return
        if (_routeState.value.isRouteStarted) return

        val updatedStops = route.stops.mapIndexed { index, stop ->
            if (index == 0 && stop.status == StopStatus.PENDING) stop.copy(status = StopStatus.CURRENT) else stop
        }
        val updatedRoute = route.copy(stops = updatedStops, status = RouteStatus.IN_PROGRESS)
        viewModelScope.launch {
            saveRouteUseCase(updatedRoute)
            _routeState.update { it.copy(route = updatedRoute, isRouteStarted = true) }
            fetchCurrentSegment(updatedRoute, 0)
        }
    }

    fun markArrival(stopId: String) {
        viewModelScope.launch {
            val route = _routeState.value.route ?: return@launch
            val updated = markArrivalUseCase(route, stopId)
            _routeState.update { it.copy(route = updated) }
        }
    }

    fun markDeparture(stopId: String) {
        viewModelScope.launch {
            val route = _routeState.value.route ?: return@launch
            val updated = markDepartureUseCase(route, stopId)
            val nextIdx = updated.stops.indexOfFirst { it.status == StopStatus.CURRENT || it.status == StopStatus.PENDING }
            _routeState.update { it.copy(route = updated, currentStopIndex = nextIdx.coerceAtLeast(0)) }
            if (nextIdx != -1) fetchCurrentSegment(updated, nextIdx)
            else if (updated.status == RouteStatus.COMPLETED && updated.metadata.depotLat != 0.0) fetchDepotReturnSegment(updated)
            else _routeState.update { it.copy(currentSegmentPoints = emptyList()) }
        }
    }

    private fun fetchDepotReturnSegment(route: Route) {
        viewModelScope.launch {
            try {
                val lastStop = route.stops.last()
                val origin = "${lastStop.lat},${lastStop.lng}"
                val destination = "${route.metadata.depotLat},${route.metadata.depotLng}"
                val response = directionsApiService.getDirections(origin = origin, destination = destination, apiKey = apiKey)
                if (response.status == "OK" && response.routes.isNotEmpty()) {
                    val points = decodePolyline(response.routes[0].overviewPolyline.points)
                    _routeState.update { it.copy(currentSegmentPoints = points) }
                }
            } catch (e: Exception) {}
        }
    }
}
