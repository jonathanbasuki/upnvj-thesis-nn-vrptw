package io.github.jonathanbasuki.palem_mustika_delivery.presentation.history

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.RouteHistory
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.HistoryRepository
import io.github.jonathanbasuki.palem_mustika_delivery.domain.usecase.GetHistoryUseCase
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.launch
import javax.inject.Inject

data class HistoryUiState(
    val isLoading: Boolean = true,
    val history: List<RouteHistory> = emptyList(),
    val selectedHistory: RouteHistory? = null,
    val error: String? = null
)

@HiltViewModel
class HistoryViewModel @Inject constructor(
    private val getHistoryUseCase: GetHistoryUseCase,
    private val historyRepository: HistoryRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(HistoryUiState())
    val uiState: StateFlow<HistoryUiState> = _uiState.asStateFlow()

    init {
        loadHistory()
    }

    private fun loadHistory() {
        getHistoryUseCase()
            .onEach { history ->
                _uiState.update { it.copy(isLoading = false, history = history) }
            }
            .catch { e ->
                _uiState.update { it.copy(isLoading = false, error = e.message) }
            }
            .launchIn(viewModelScope)
    }

    fun selectHistory(history: RouteHistory?) {
        _uiState.update { it.copy(selectedHistory = history) }
    }

    fun deleteHistory(id: String) {
        viewModelScope.launch {
            historyRepository.deleteHistory(id)
        }
    }
}