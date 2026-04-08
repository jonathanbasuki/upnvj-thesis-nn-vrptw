package io.github.jonathanbasuki.palem_mustika_delivery.presentation.route

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.*
import io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase.*
import com.google.android.gms.maps.model.LatLng
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.jonathanbasuki.palem_mustika_delivery.data.remote.DirectionsApiService
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.RouteRepository
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.Json
import javax.inject.Inject
import javax.inject.Named

data class RouteSegment(
    val points: List<LatLng>,
    val stopId: String? = null,
    val isRoadPath: Boolean = false
)

data class RouteUiState(
    val isLoading: Boolean = false,
    val route: Route? = null,
    val currentStopIndex: Int = 0,
    val polylinePoints: List<LatLng> = emptyList(),
    val routeSegments: List<RouteSegment> = emptyList(), 
    val error: String? = null,
    val isRouteStarted: Boolean = false,
    val elapsedTimeSeconds: Long = 0L
)

@OptIn(ExperimentalCoroutinesApi::class)
@HiltViewModel
class RouteViewModel @Inject constructor(
    private val saveRouteUseCase: SaveRouteUseCase,
    private val markArrivalUseCase: MarkArrivalUseCase,
    private val markDepartureUseCase: MarkDepartureUseCase,
    private val routeRepository: RouteRepository,
    private val directionsApiService: DirectionsApiService,
    @Named("maps_api_key") private val apiKey: String
) : ViewModel() {

    private val _routeId = MutableStateFlow<String?>(null)
    private val _routeState = MutableStateFlow(RouteUiState())
    val routeState: StateFlow<RouteUiState> = _routeState.asStateFlow()

    private var directionsJob: Job? = null

    init {
        _routeId
            .filterNotNull()
            .flatMapLatest { id -> routeRepository.getRouteByIdFlow(id) }
            .onEach { route ->
                if (route != null) {
                    val currentIdx = route.stops.indexOfFirst {
                        it.status == StopStatus.CURRENT || it.status == StopStatus.PENDING || it.status == StopStatus.ARRIVED
                    }
                    
                    val finalIdx = if (currentIdx == -1 && route.status == RouteStatus.COMPLETED) {
                        route.stops.size
                    } else {
                        currentIdx.coerceAtLeast(0)
                    }
                    
                    val isStarted = route.status == RouteStatus.IN_PROGRESS || route.status == RouteStatus.COMPLETED
                    
                    _routeState.update { 
                        it.copy(
                            route = route,
                            currentStopIndex = finalIdx,
                            isRouteStarted = isStarted,
                            isLoading = false
                        )
                    }
                    
                    val segments = _routeState.value.routeSegments
                    val hasRoadPaths = segments.any { it.isRoadPath }
                    
                    if (segments.isEmpty()) {
                        generateFallbackSegments(route)
                        fetchDirections(route)
                    } else if (!hasRoadPaths) {
                        fetchDirections(route)
                    }
                }
            }
            .launchIn(viewModelScope)
    }

    fun loadRouteById(routeId: String) {
        if (_routeId.value != routeId) {
            _routeState.value = RouteUiState(isLoading = true)
            _routeId.value = routeId
        }
    }

    private fun generateFallbackSegments(route: Route) {
        if (route.stops.isEmpty()) return
        val hasDepot = route.metadata.depotLat != 0.0
        val segments = mutableListOf<RouteSegment>()
        val depot = if (hasDepot) LatLng(route.metadata.depotLat, route.metadata.depotLng) else null

        if (hasDepot) {
            segments.add(RouteSegment(listOf(depot!!, LatLng(route.stops[0].lat, route.stops[0].lng)), route.stops[0].id, false))
            for (i in 1 until route.stops.size) {
                segments.add(RouteSegment(listOf(LatLng(route.stops[i-1].lat, route.stops[i-1].lng), LatLng(route.stops[i].lat, route.stops[i].lng)), route.stops[i].id, false))
            }
            segments.add(RouteSegment(listOf(LatLng(route.stops.last().lat, route.stops.last().lng), depot), "depot", false))
        } else {
            for (i in 1 until route.stops.size) {
                segments.add(RouteSegment(listOf(LatLng(route.stops[i-1].lat, route.stops[i-1].lng), LatLng(route.stops[i].lat, route.stops[i].lng)), route.stops[i].id, false))
            }
        }
        _routeState.update { it.copy(routeSegments = segments) }
    }

    private fun fetchDirections(route: Route) {
        if (route.stops.isEmpty() || apiKey.isBlank()) return
        
        directionsJob?.cancel()
        directionsJob = viewModelScope.launch {
            try {
                val hasDepot = route.metadata.depotLat != 0.0
                val depotCoords = "${route.metadata.depotLat},${route.metadata.depotLng}"
                val origin = if (hasDepot) depotCoords else "${route.stops.first().lat},${route.stops.first().lng}"
                val destination = if (hasDepot) depotCoords else "${route.stops.last().lat},${route.stops.last().lng}"
                
                val waypointList = if (hasDepot) {
                    route.stops.map { "${it.lat},${it.lng}" }
                } else {
                    if (route.stops.size > 2) route.stops.subList(1, route.stops.size - 1).map { "${it.lat},${it.lng}" } else emptyList()
                }
                
                val waypoints = if (waypointList.isNotEmpty()) "optimize:false|" + waypointList.joinToString("|") else null

                val response = directionsApiService.getDirections(origin = origin, destination = destination, waypoints = waypoints, apiKey = apiKey)

                if (response.status == "OK" && response.routes.isNotEmpty()) {
                    val segments = response.routes[0].legs.mapIndexed { index, leg ->
                        val roadPoints = leg.steps.flatMap { step -> decodePolyline(step.polyline.points) }
                        val stopId = if (hasDepot) {
                            if (index < route.stops.size) route.stops[index].id else "depot"
                        } else {
                            if (index + 1 < route.stops.size) route.stops[index + 1].id else null
                        }
                        RouteSegment(points = roadPoints, stopId = stopId, isRoadPath = true)
                    }
                    _routeState.update { it.copy(routeSegments = segments, error = null) }
                } else {
                    val errorMsg = response.errorMessage ?: "API Error: ${response.status}"
                    _routeState.update { it.copy(error = errorMsg) }
                }
            } catch (e: Exception) {
                _routeState.update { it.copy(error = "No connection to Google Maps") }
            }
        }
    }

    private fun decodePolyline(encoded: String): List<LatLng> {
        val poly = ArrayList<LatLng>()
        var index = 0; val len = encoded.length; var lat = 0; var lng = 0
        while (index < len) {
            var b: Int; var shift = 0; var result = 0
            do { b = encoded[index++].code - 63; result = result or (b and 0x1f shl shift); shift += 5 } while (b >= 0x20)
            lat += if (result and 1 != 0) (result shr 1).inv() else result shr 1
            shift = 0; result = 0
            do { b = encoded[index++].code - 63; result = result or (b and 0x1f shl shift); shift += 5 } while (b >= 0x20)
            lng += if (result and 1 != 0) (result shr 1).inv() else result shr 1
            poly.add(LatLng(lat.toDouble() / 1E5, lng.toDouble() / 1E5))
        }
        return poly
    }

    fun startRoute() {
        val route = _routeState.value.route ?: return
        if (_routeState.value.isRouteStarted) return
        val updatedStops = route.stops.mapIndexed { index, stop ->
            if (index == 0 && stop.status == StopStatus.PENDING) stop.copy(status = StopStatus.CURRENT) else stop
        }
        viewModelScope.launch { saveRouteUseCase(route.copy(stops = updatedStops, status = RouteStatus.IN_PROGRESS)) }
    }

    fun markArrival(stopId: String) {
        viewModelScope.launch { val r = _routeState.value.route ?: return@launch; markArrivalUseCase(r, stopId) }
    }

    fun markDeparture(stopId: String) {
        viewModelScope.launch { val r = _routeState.value.route ?: return@launch; markDepartureUseCase(r, stopId) }
    }
}
