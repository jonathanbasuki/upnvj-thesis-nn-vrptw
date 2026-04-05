package io.github.jonathanbasuki.palem_mustika_delivery.presentation.route

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.jonathanbasuki.palem_mustika_delivery.data.remote.VrpApiService
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Customer
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.SolveSelectedRequest
import io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase.SaveRouteUseCase
import io.github.jonathanbasuki.palem_mustika_delivery.utils.JsonParser
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.launch
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import javax.inject.Inject

// Each stage shown to user while pipeline runs
enum class PipelineStage {
    IDLE,
    CLEANING,       // step1
    GEOCODING,      // step2 — longest step
    CLUSTERING,     // step3
    SOLVING,        // step4
    EVALUATING,     // step5+6
    DONE,
    ERROR
}

data class SelectCustomersUiState(
    val isLoadingList: Boolean          = false,
    val customers: List<Customer>       = emptyList(),
    val filteredCustomers: List<Customer> = emptyList(),
    val selectedIds: Set<String>        = emptySet(),
    val clusters: List<String>          = emptyList(),
    val activeCluster: String?          = null,
    val searchQuery: String             = "",
    val pipelineStage: PipelineStage    = PipelineStage.IDLE,
    val solvedRouteId: String?          = null,
    val error: String?                  = null,
    val geocodeWarning: String?         = null,   // partial geocode failure
)

@OptIn(FlowPreview::class)
@HiltViewModel
class SelectCustomersViewModel @Inject constructor(
    private val vrpApiService: VrpApiService,
    private val saveRouteUseCase: SaveRouteUseCase,
) : ViewModel() {
    private val _state = MutableStateFlow(SelectCustomersUiState())
    val state: StateFlow<SelectCustomersUiState> = _state.asStateFlow()

    private val _searchFlow = MutableStateFlow("")

    init {
        loadCustomers()

        // Debounced search + cluster filter
        combine(
            _searchFlow.debounce(300),
            _state.map { it.activeCluster }.distinctUntilChanged()
        ) { q, cluster -> q to cluster }
            .onEach { (q, cluster) -> applyFilter(q, cluster) }
            .launchIn(viewModelScope)
    }

    // Load customer list
    fun loadCustomers() {
        viewModelScope.launch {
            _state.update { it.copy(isLoadingList = true, error = null) }
            try {
                val response = vrpApiService.getCustomers(limit = 1000)
                _state.update {
                    it.copy(
                        isLoadingList     = false,
                        customers         = response.customers,
                        filteredCustomers = response.customers,
                        clusters          = response.clusters,
                    )
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(
                        isLoadingList = false,
                        error = "Cannot reach server: ${e.message}\n" +
                                "Make sure the server is running."
                    )
                }
            }
        }
    }

    // Selection
    fun toggleSelection(customerId: String) {
        _state.update { s ->
            val newSet = if (customerId in s.selectedIds)
                s.selectedIds - customerId
            else
                s.selectedIds + customerId
            s.copy(selectedIds = newSet)
        }
    }

    fun selectAll() {
        val ids = _state.value.filteredCustomers.map { it.id }.toSet()
        _state.update { it.copy(selectedIds = it.selectedIds + ids) }
    }

    fun clearSelection() {
        _state.update { it.copy(selectedIds = emptySet()) }
    }

    // Filtering
    fun setSearchQuery(q: String) {
        _searchFlow.value = q
        _state.update { it.copy(searchQuery = q) }
    }

    fun setClusterFilter(cluster: String?) {
        _state.update { it.copy(activeCluster = cluster) }
    }

    private fun applyFilter(query: String, cluster: String?) {
        val filtered = _state.value.customers.filter { c ->
            val matchCluster = cluster == null ||
                    c.cluster.equals(cluster, ignoreCase = true)
            val matchSearch  = query.isBlank() ||
                    c.customerCleaned.contains(query, ignoreCase = true) ||
                    c.address.contains(query, ignoreCase = true) ||
                    c.customerInitial.contains(query, ignoreCase = true)
            matchCluster && matchSearch
        }
        _state.update { it.copy(filteredCustomers = filtered) }
    }

    // Solve — runs full pipeline on server
    fun solveRoute() {
        val ids = _state.value.selectedIds.toList()
        if (ids.size < 2) {
            _state.update { it.copy(error = "Select at least 2 destinations") }
            return
        }

        viewModelScope.launch {
            // Show pipeline stages sequentially so user knows what's happening.
            // The actual work is all server-side; we just update the label
            // while waiting for the HTTP response.
            _state.update {
                it.copy(
                    pipelineStage  = PipelineStage.CLEANING,
                    error          = null,
                    geocodeWarning = null,
                )
            }

            try {
                // Simulate stage progression so the UI feels responsive
                // while the server does the real work.
                // The HTTP call below is blocking; stages advance before it.
                val stageJob = launch {
                    kotlinx.coroutines.delay(800)
                    _state.update { it.copy(pipelineStage = PipelineStage.GEOCODING) }
                    // Geocoding is slowest — keep showing it longest
                    kotlinx.coroutines.delay(3000)
                    _state.update { it.copy(pipelineStage = PipelineStage.CLUSTERING) }
                    kotlinx.coroutines.delay(600)
                    _state.update { it.copy(pipelineStage = PipelineStage.SOLVING) }
                    kotlinx.coroutines.delay(800)
                    _state.update { it.copy(pipelineStage = PipelineStage.EVALUATING) }
                }

                // The actual API call — blocks until server finishes all steps
                val response = vrpApiService.solveSelected(
                    SolveSelectedRequest(customer_ids = ids)
                )
                stageJob.cancel()  // stop stage animation

                // Check for partial geocode failures
                val summary = response["_summary"]
                val failedList = summary?.jsonObject?.get("failed")?.jsonArray
                    ?.mapNotNull { it.jsonPrimitive.contentOrNull } ?: emptyList()
                val geocodeWarning = if (failedList.isNotEmpty())
                    "⚠ ${failedList.size} location(s) could not be geocoded and were skipped:\n" +
                            failedList.joinToString(", ")
                else null

                val route = JsonParser.parseRouteJson(response.toString())
                    ?: throw Exception("Server returned an invalid route format.")

                saveRouteUseCase(route)

                _state.update {
                    it.copy(
                        pipelineStage  = PipelineStage.DONE,
                        solvedRouteId  = route.id,
                        geocodeWarning = geocodeWarning,
                    )
                }

            } catch (e: Exception) {
                _state.update {
                    it.copy(
                        pipelineStage = PipelineStage.ERROR,
                        error = e.message ?: "Unknown error from server",
                    )
                }
            }
        }
    }

    fun dismissError() {
        _state.update { it.copy(error = null, pipelineStage = PipelineStage.IDLE) }
    }
}