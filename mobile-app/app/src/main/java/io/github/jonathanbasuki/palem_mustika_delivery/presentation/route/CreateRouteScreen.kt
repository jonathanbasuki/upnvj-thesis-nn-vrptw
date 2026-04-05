package io.github.jonathanbasuki.palem_mustika_delivery.presentation.route

import androidx.compose.animation.*
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.hilt.navigation.compose.hiltViewModel
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Customer
import io.github.jonathanbasuki.palem_mustika_delivery.ui.theme.Green700

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SelectCustomersScreen(
    onNavigateBack: () -> Unit,
    onRouteReady: (String) -> Unit,
    viewModel: SelectCustomersViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsState()

    // Navigate when route is ready
    LaunchedEffect(state.solvedRouteId) {
        state.solvedRouteId?.let { onRouteReady(it) }
    }

    // Full-screen pipeline progress dialog
    if (state.pipelineStage != PipelineStage.IDLE &&
        state.pipelineStage != PipelineStage.ERROR) {
        PipelineProgressDialog(stage = state.pipelineStage)
    }

    // Error dialog
    state.error?.let { err ->
        AlertDialog(
            onDismissRequest = { viewModel.dismissError() },
            icon = { Icon(Icons.Default.ErrorOutline, contentDescription = null,
                tint = MaterialTheme.colorScheme.error) },
            title = { Text("Route generation failed") },
            text  = { Text(err, style = MaterialTheme.typography.bodyMedium) },
            confirmButton = {
                Button(onClick = { viewModel.dismissError() }) { Text("OK") }
            }
        )
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("Select Destinations")
                        if (state.selectedIds.isNotEmpty()) {
                            Text(
                                "${state.selectedIds.size} selected",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.primary,
                            )
                        }
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    if (state.selectedIds.isNotEmpty()) {
                        TextButton(onClick = { viewModel.clearSelection() }) {
                            Text("Clear")
                        }
                    }
                }
            )
        },
        bottomBar = {
            AnimatedVisibility(
                visible = state.selectedIds.size >= 2,
                enter   = slideInVertically { it },
                exit    = slideOutVertically { it },
            ) {
                Surface(shadowElevation = 12.dp) {
                    Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp)) {

                        // Geocode warning (partial failure)
                        state.geocodeWarning?.let { warning ->
                            Surface(
                                shape = RoundedCornerShape(8.dp),
                                color = MaterialTheme.colorScheme.tertiaryContainer,
                                modifier = Modifier.fillMaxWidth().padding(bottom = 8.dp)
                            ) {
                                Text(
                                    warning,
                                    modifier = Modifier.padding(10.dp),
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onTertiaryContainer,
                                )
                            }
                        }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                "${state.selectedIds.size} destination(s)",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.6f),
                            )
                            TextButton(onClick = { viewModel.selectAll() }) {
                                Text("Add all visible")
                            }
                        }

                        Spacer(Modifier.height(6.dp))

                        Button(
                            onClick  = { viewModel.solveRoute() },
                            modifier = Modifier.fillMaxWidth().height(52.dp),
                            shape    = RoundedCornerShape(14.dp),
                        ) {
                            Icon(Icons.Default.Route, contentDescription = null,
                                modifier = Modifier.size(20.dp))
                            Spacer(Modifier.width(8.dp))
                            Text(
                                "Generate Optimal Route",
                                style = MaterialTheme.typography.titleSmall,
                            )
                        }
                    }
                }
            }
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
        ) {
            // Search bar
            OutlinedTextField(
                value       = state.searchQuery,
                onValueChange = { viewModel.setSearchQuery(it) },
                modifier    = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                placeholder = { Text("Search by name, address, or code...") },
                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                trailingIcon = {
                    if (state.searchQuery.isNotEmpty()) {
                        IconButton(onClick = { viewModel.setSearchQuery("") }) {
                            Icon(Icons.Default.Clear, contentDescription = "Clear")
                        }
                    }
                },
                singleLine = true,
                shape      = RoundedCornerShape(12.dp),
            )

            // Cluster filter chips
            if (state.clusters.isNotEmpty()) {
                LazyRow(
                    contentPadding        = PaddingValues(horizontal = 16.dp, vertical = 4.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    item {
                        FilterChip(
                            selected = state.activeCluster == null,
                            onClick  = { viewModel.setClusterFilter(null) },
                            label    = { Text("All") },
                            leadingIcon = if (state.activeCluster == null) {{
                                Icon(Icons.Default.Check,
                                    contentDescription = null,
                                    modifier = Modifier.size(16.dp))
                            }} else null,
                        )
                    }
                    items(state.clusters) { cluster ->
                        FilterChip(
                            selected = state.activeCluster == cluster,
                            onClick  = { viewModel.setClusterFilter(cluster) },
                            label    = { Text("Cluster $cluster") },
                            leadingIcon = if (state.activeCluster == cluster) {{
                                Icon(Icons.Default.Check,
                                    contentDescription = null,
                                    modifier = Modifier.size(16.dp))
                            }} else null,
                        )
                    }
                }
            }

            // Count row
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 4.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment     = Alignment.CenterVertically,
            ) {
                Text(
                    if (state.isLoadingList) "Loading customers..."
                    else "${state.filteredCustomers.size} customers",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.55f),
                )
            }

            // States
            when {
                state.isLoadingList -> {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            CircularProgressIndicator()
                            Spacer(Modifier.height(12.dp))
                            Text("Loading customer list...",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.5f))
                        }
                    }
                }

                state.customers.isEmpty() && state.error != null -> {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            modifier = Modifier.padding(32.dp)
                        ) {
                            Icon(Icons.Default.WifiOff, contentDescription = null,
                                modifier = Modifier.size(56.dp),
                                tint = MaterialTheme.colorScheme.error.copy(alpha = 0.6f))
                            Spacer(Modifier.height(16.dp))
                            Text(
                                state.error!!,
                                style = MaterialTheme.typography.bodyMedium,
                                textAlign = TextAlign.Center,
                                color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.7f),
                            )
                            Spacer(Modifier.height(20.dp))
                            Button(onClick = { viewModel.loadCustomers() }) {
                                Icon(Icons.Default.Refresh, contentDescription = null,
                                    modifier = Modifier.size(18.dp))
                                Spacer(Modifier.width(6.dp))
                                Text("Retry")
                            }
                        }
                    }
                }

                state.filteredCustomers.isEmpty() -> {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Text("No customers match your search.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.5f))
                    }
                }

                else -> {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(
                            start  = 16.dp,
                            end    = 16.dp,
                            top    = 4.dp,
                            bottom = if (state.selectedIds.size >= 2) 130.dp else 16.dp,
                        ),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        items(state.filteredCustomers, key = { it.id }) { customer ->
                            CustomerDestinationCard(
                                customer       = customer,
                                isSelected     = customer.id in state.selectedIds,
                                selectionOrder = if (customer.id in state.selectedIds)
                                    state.selectedIds.toList().indexOf(customer.id) + 1
                                else null,
                                onToggle = { viewModel.toggleSelection(customer.id) },
                            )
                        }
                    }
                }
            }
        }
    }
}

// Pipeline progress dialog
@Composable
fun PipelineProgressDialog(stage: PipelineStage) {
    Dialog(
        onDismissRequest = {},   // not dismissable while running
        properties = DialogProperties(
            dismissOnBackPress    = false,
            dismissOnClickOutside = false,
        )
    ) {
        Card(
            shape  = RoundedCornerShape(20.dp),
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
        ) {
            Column(
                modifier = Modifier.padding(28.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Text(
                    "Generating Route",
                    style      = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                )
                Spacer(Modifier.height(24.dp))

                val steps = listOf(
                    PipelineStage.CLEANING   to "Cleaning names & addresses",
                    PipelineStage.GEOCODING  to "Geocoding locations",
                    PipelineStage.CLUSTERING to "Clustering stops",
                    PipelineStage.SOLVING    to "Solving optimal route",
                    PipelineStage.EVALUATING to "Evaluating & exporting",
                )

                val currentIdx = steps.indexOfFirst { it.first == stage }

                steps.forEachIndexed { idx, (stepStage, label) ->
                    PipelineStepRow(
                        label     = label,
                        state     = when {
                            idx < currentIdx  -> StepState.DONE
                            idx == currentIdx -> StepState.ACTIVE
                            else              -> StepState.PENDING
                        }
                    )
                    if (idx < steps.lastIndex) Spacer(Modifier.height(14.dp))
                }

                Spacer(Modifier.height(20.dp))

                // Geocoding note — shown when on that step
                if (stage == PipelineStage.GEOCODING) {
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = MaterialTheme.colorScheme.secondaryContainer,
                    ) {
                        Row(
                            modifier = Modifier.padding(10.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Icon(Icons.Default.Info, contentDescription = null,
                                modifier = Modifier.size(16.dp),
                                tint = MaterialTheme.colorScheme.secondary)
                            Spacer(Modifier.width(6.dp))
                            Text(
                                "First-time locations take ~2s each.\n" +
                                        "Repeated selections use cache instantly.",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSecondaryContainer,
                            )
                        }
                    }
                }
            }
        }
    }
}

enum class StepState { PENDING, ACTIVE, DONE }

@Composable
fun PipelineStepRow(label: String, state: StepState) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        // Step icon
        Box(
            modifier = Modifier
                .size(28.dp)
                .clip(CircleShape)
                .background(
                    when (state) {
                        StepState.DONE    -> Green700
                        StepState.ACTIVE  -> MaterialTheme.colorScheme.primary
                        StepState.PENDING -> MaterialTheme.colorScheme.surfaceVariant
                    }
                ),
            contentAlignment = Alignment.Center,
        ) {
            when (state) {
                StepState.DONE -> Icon(
                    Icons.Default.Check, contentDescription = null,
                    tint = Color.White,
                    modifier = Modifier.size(16.dp),
                )
                StepState.ACTIVE -> CircularProgressIndicator(
                    modifier    = Modifier.size(16.dp),
                    color       = Color.White,
                    strokeWidth = 2.dp,
                )
                StepState.PENDING -> Box(
                    modifier = Modifier
                        .size(8.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.3f))
                )
            }
        }

        Spacer(Modifier.width(12.dp))

        Text(
            label,
            style  = MaterialTheme.typography.bodyMedium,
            color  = when (state) {
                StepState.DONE    -> MaterialTheme.colorScheme.onSurface
                StepState.ACTIVE  -> MaterialTheme.colorScheme.primary
                StepState.PENDING -> MaterialTheme.colorScheme.onSurface.copy(alpha = 0.4f)
            },
            fontWeight = if (state == StepState.ACTIVE) FontWeight.SemiBold else FontWeight.Normal,
        )
    }
}

// Customer card
@Composable
fun CustomerDestinationCard(
    customer: Customer,
    isSelected: Boolean,
    selectionOrder: Int?,
    onToggle: () -> Unit,
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onToggle),
        shape  = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(
            containerColor = if (isSelected)
                MaterialTheme.colorScheme.primaryContainer
            else
                MaterialTheme.colorScheme.surface,
        ),
        border = if (isSelected) androidx.compose.foundation.BorderStroke(
            2.dp, MaterialTheme.colorScheme.primary
        ) else null,
        elevation = CardDefaults.cardElevation(
            defaultElevation = if (isSelected) 3.dp else 1.dp
        ),
    ) {
        Row(
            modifier          = Modifier.padding(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            // Selection circle — shows order number when selected
            Box(
                modifier = Modifier
                    .size(36.dp)
                    .clip(CircleShape)
                    .background(
                        if (isSelected) MaterialTheme.colorScheme.primary
                        else MaterialTheme.colorScheme.surfaceVariant
                    ),
                contentAlignment = Alignment.Center,
            ) {
                if (selectionOrder != null) {
                    Text(
                        "$selectionOrder",
                        style      = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.Bold,
                        color      = Color.White,
                    )
                } else {
                    Icon(
                        Icons.Default.Add,
                        contentDescription = null,
                        tint     = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(18.dp),
                    )
                }
            }

            Spacer(Modifier.width(12.dp))

            Column(modifier = Modifier.weight(1f)) {
                Row(
                    modifier              = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment     = Alignment.Top,
                ) {
                    Text(
                        customer.customerCleaned,
                        style      = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        modifier   = Modifier.weight(1f),
                    )
                    if (customer.cluster.isNotEmpty()) {
                        Spacer(Modifier.width(6.dp))
                        Surface(
                            shape = RoundedCornerShape(4.dp),
                            color = if (isSelected)
                                MaterialTheme.colorScheme.primary.copy(alpha = 0.15f)
                            else
                                MaterialTheme.colorScheme.surfaceVariant,
                        ) {
                            Text(
                                customer.cluster,
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                                style      = MaterialTheme.typography.labelSmall,
                                color      = MaterialTheme.colorScheme.primary,
                                fontWeight = FontWeight.Bold,
                            )
                        }
                    }
                }

                Spacer(Modifier.height(3.dp))
                Text(
                    customer.address,
                    style    = MaterialTheme.typography.bodySmall,
                    color    = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.6f),
                    maxLines = 2,
                )

                Spacer(Modifier.height(4.dp))
                Text(
                    customer.customerInitial,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.35f),
                )
            }
        }
    }
}