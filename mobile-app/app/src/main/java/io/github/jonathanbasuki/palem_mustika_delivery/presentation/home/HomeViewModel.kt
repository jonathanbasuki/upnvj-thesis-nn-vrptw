package io.github.jonathanbasuki.palem_mustika_delivery.presentation.home


import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Route
import io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase.GetActiveRouteUseCase
import kotlinx.coroutines.flow.*
import javax.inject.Inject

data class HomeUiState(
    val isLoading: Boolean = true,
    val activeRoute: Route? = null,
    val error: String? = null
)

@HiltViewModel
class HomeViewModel @Inject constructor(
    private val getActiveRoute: GetActiveRouteUseCase
) : ViewModel() {
    private val _uiState = MutableStateFlow(HomeUiState())
    val uiState: StateFlow<HomeUiState> = _uiState.asStateFlow()

    init {
        loadActiveRoute()
    }

    private fun loadActiveRoute() {
        getActiveRoute()
            .onEach { route ->
                _uiState.update { it.copy(isLoading = false, activeRoute = route, error = null) }
            }
            .catch { e ->
                _uiState.update { it.copy(isLoading = false, error = e.message) }
            }
            .launchIn(viewModelScope)
    }
}