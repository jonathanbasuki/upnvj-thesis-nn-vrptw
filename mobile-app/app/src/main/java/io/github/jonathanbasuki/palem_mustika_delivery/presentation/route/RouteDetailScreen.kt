package io.github.jonathanbasuki.palem_mustika_delivery.presentation.route

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.Stop
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.StopStatus
import io.github.jonathanbasuki.palem_mustika_delivery.ui.theme.*
import com.google.android.gms.maps.CameraUpdateFactory
import com.google.android.gms.maps.model.BitmapDescriptor
import com.google.android.gms.maps.model.BitmapDescriptorFactory
import com.google.android.gms.maps.model.CameraPosition
import com.google.android.gms.maps.model.JointType
import com.google.android.gms.maps.model.LatLng
import com.google.android.gms.maps.model.LatLngBounds
import com.google.android.gms.maps.model.RoundCap
import com.google.maps.android.compose.*
import kotlinx.coroutines.ExperimentalCoroutinesApi
import java.text.SimpleDateFormat
import java.util.*

@OptIn(ExperimentalMaterial3Api::class, ExperimentalCoroutinesApi::class)
@Composable
fun RouteDetailScreen(
    routeId: String,
    onNavigateBack: () -> Unit,
    viewModel: RouteViewModel = hiltViewModel()
) {
    val context = LocalContext.current
    val routeState by viewModel.routeState.collectAsState()
    val route = routeState.route
    val currentStop = route?.stops?.getOrNull(routeState.currentStopIndex)

    val cameraPositionState = rememberCameraPositionState {
        position = CameraPosition.fromLatLngZoom(LatLng(-6.2088, 106.8456), 13f)
    }

    LaunchedEffect(routeId) {
        viewModel.loadRouteById(routeId)
    }

    // Auto-navigate to home when completed
    LaunchedEffect(routeState.isCompleted) {
        if (routeState.isCompleted) {
            onNavigateBack()
        }
    }

    // Zoom and pan logic
    LaunchedEffect(route, routeState.routeSegments) {
        if (route != null) {
            val boundsBuilder = LatLngBounds.builder()
            var hasPoints = false
            
            if (route.metadata.depotLat != 0.0) {
                boundsBuilder.include(LatLng(route.metadata.depotLat, route.metadata.depotLng))
                hasPoints = true
            }
            
            route.stops.forEach { stop ->
                boundsBuilder.include(LatLng(stop.lat, stop.lng))
                hasPoints = true
            }
            
            routeState.routeSegments.forEach { segment ->
                segment.points.forEach { boundsBuilder.include(it) }
                hasPoints = true
            }

            if (hasPoints) {
                try {
                    val bounds = boundsBuilder.build()
                    cameraPositionState.animate(
                        update = CameraUpdateFactory.newLatLngBounds(bounds, 80),
                        durationMs = 1000
                    )
                } catch (e: Exception) {
                    route.stops.firstOrNull()?.let {
                        cameraPositionState.animate(
                            update = CameraUpdateFactory.newLatLngZoom(LatLng(it.lat, it.lng), 13f)
                        )
                    }
                }
            }
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Route Details") },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    if (!routeState.isRouteStarted) {
                        Button(
                            onClick = { viewModel.startRoute() },
                            modifier = Modifier.padding(end = 8.dp),
                            shape = RoundedCornerShape(8.dp)
                        ) {
                            Icon(Icons.Default.PlayArrow, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(modifier = Modifier.width(4.dp))
                            Text("Start")
                        }
                    }
                }
            )
        }
    ) { padding ->
        if (route == null) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                CircularProgressIndicator()
            }
            return@Scaffold
        }

        val isAllStopsCompleted = route.stops.all { it.status == StopStatus.COMPLETED }

        Column(modifier = Modifier.fillMaxSize().padding(padding)) {
            // Map
            Box(modifier = Modifier.fillMaxWidth().height(320.dp)) {
                GoogleMap(
                    modifier = Modifier.fillMaxSize(),
                    cameraPositionState = cameraPositionState,
                    uiSettings = MapUiSettings(zoomControlsEnabled = false)
                ) {
                    // Markers
                    route.stops.forEachIndexed { index, stop ->
                        val markerColor = when (stop.status) {
                            StopStatus.COMPLETED -> Green700
                            StopStatus.CURRENT   -> Color(0xFFF57C00)
                            StopStatus.ARRIVED   -> Color(0xFF1565C0)
                            else                 -> getSegmentColor(index)
                        }

                        Marker(
                            state   = rememberMarkerState(position = LatLng(stop.lat, stop.lng)),
                            title   = "${index + 1}. ${stop.cleanedName}",
                            snippet = stop.arrivalTime?.let { "ETA: $it" },
                            icon    = remember(stop.status, index) {
                                createNumberedMarkerIcon(context, index + 1, markerColor)
                            }
                        )
                    }

                    // Depot marker
                    if (route.metadata.depotLat != 0.0) {
                        Marker(
                            state   = rememberMarkerState(position = LatLng(route.metadata.depotLat, route.metadata.depotLng)),
                            title   = "Depot",
                            snippet = route.metadata.depotAddress,
                            icon    = BitmapDescriptorFactory.defaultMarker(BitmapDescriptorFactory.HUE_AZURE)
                        )
                    }

                    // Polylines
                    if (routeState.isRouteStarted) {
                        routeState.routeSegments.forEachIndexed { index, segment ->
                            val isCurrent = index == routeState.currentStopIndex
                            Polyline(
                                points    = segment.points,
                                color     = if (isCurrent) Green700 else getSegmentColor(index).copy(alpha = 0.25f),
                                width     = if (isCurrent) 14f else 8f,
                                jointType = JointType.ROUND,
                                startCap  = RoundCap(),
                                endCap    = RoundCap(),
                                zIndex    = if (isCurrent) 1f else 0f
                            )
                        }
                    } else {
                        routeState.routeSegments.forEachIndexed { index, segment ->
                            Polyline(
                                points    = segment.points,
                                color     = getSegmentColor(index),
                                width     = 10f,
                                jointType = JointType.ROUND,
                                startCap  = RoundCap(),
                                endCap    = RoundCap()
                            )
                        }
                    }
                }

                routeState.error?.let { err ->
                    Surface(
                        modifier = Modifier.align(Alignment.TopCenter).padding(12.dp),
                        color    = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.9f),
                        shape    = RoundedCornerShape(8.dp),
                        tonalElevation = 4.dp
                    ) {
                        Text(text = "⚠ $err", modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onErrorContainer, textAlign = TextAlign.Center)
                    }
                }
            }

            // Progress row
            Surface(
                modifier = Modifier.fillMaxWidth(),
                color = MaterialTheme.colorScheme.primaryContainer
            ) {
                Row(modifier = Modifier.padding(16.dp), horizontalArrangement = Arrangement.SpaceEvenly) {
                    val completedCount = route.stops.count { it.status == StopStatus.COMPLETED }
                    StatChip(label = "Completed", value = "$completedCount/${route.stops.size}")
                    StatChip(label = "Distance", value = "${"%.1f".format(route.metadata.totalDistance)} km")
                    StatChip(label = "Est. Time", value = "${route.metadata.estimatedDuration} min")
                }
            }

            // Stop list
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(bottom = 16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                item { 
                    Text(
                        "Stops", 
                        style = MaterialTheme.typography.titleMedium, 
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
                    ) 
                }

                // Navigate Button at the top of the list (Only for IN-PROGRESS stops)
                if (routeState.isRouteStarted && !isAllStopsCompleted && currentStop != null) {
                    item {
                        Box(modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)) {
                            Button(
                                onClick = {
                                    val intent = Intent(Intent.ACTION_VIEW, Uri.parse("google.navigation:q=${currentStop.lat},${currentStop.lng}&mode=d"))
                                    context.startActivity(intent)
                                },
                                modifier = Modifier.fillMaxWidth().height(52.dp),
                                shape = RoundedCornerShape(14.dp),
                                colors = ButtonDefaults.buttonColors(containerColor = Green700)
                            ) {
                                Icon(Icons.Default.Navigation, contentDescription = null)
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Navigate to ${currentStop.cleanedName}")
                            }
                        }
                    }
                }
                
                itemsIndexed(route.stops, key = { _, stop -> stop.id }) { _, stop ->
                    Box(modifier = Modifier.padding(horizontal = 16.dp)) {
                        StopCard(
                            stop = stop,
                            isRouteStarted = routeState.isRouteStarted,
                            onMarkArrival = { viewModel.markArrival(stop.id) },
                            onMarkDeparture = { viewModel.markDeparture(stop.id) }
                        )
                    }
                }

                // Manual completion section at the end of the list
                if (routeState.isRouteStarted && isAllStopsCompleted) {
                    item {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(16.dp),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            HorizontalDivider(modifier = Modifier.padding(bottom = 16.dp))
                            
                            // Navigate to Depot button
                            if (route.metadata.depotLat != 0.0) {
                                Button(
                                    onClick = {
                                        val intent = Intent(Intent.ACTION_VIEW, Uri.parse("google.navigation:q=${route.metadata.depotLat},${route.metadata.depotLng}&mode=d"))
                                        context.startActivity(intent)
                                    },
                                    modifier = Modifier.fillMaxWidth().height(52.dp),
                                    shape = RoundedCornerShape(14.dp),
                                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.secondary)
                                ) {
                                    Icon(Icons.Default.Home, contentDescription = null)
                                    Spacer(modifier = Modifier.width(8.dp))
                                    Text("Navigate back to Depot")
                                }
                                
                                Spacer(modifier = Modifier.height(12.dp))
                            }

                            // Final Complete Delivery Button
                            Button(
                                onClick = { viewModel.completeRoute() },
                                modifier = Modifier.fillMaxWidth().height(56.dp),
                                shape = RoundedCornerShape(14.dp),
                                colors = ButtonDefaults.buttonColors(containerColor = Green700)
                            ) {
                                Icon(Icons.Default.CheckCircle, contentDescription = null, modifier = Modifier.size(24.dp))
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Complete Delivery", style = MaterialTheme.typography.titleMedium)
                            }
                            
                            Spacer(modifier = Modifier.height(8.dp))
                            
                            Text(
                                "All stops finished. Tap to save this route to your history.",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.5f),
                                textAlign = TextAlign.Center
                            )
                        }
                    }
                }
            }
        }
    }
}

private fun getSegmentColor(index: Int): Color {
    val colors = listOf(Color(0xFFE91E63), Color(0xFF9C27B0), Color(0xFF673AB7), Color(0xFF3F51B5), Color(0xFF2196F3), Color(0xFF03A9F4), Color(0xFF00BCD4), Color(0xFF009688), Color(0xFFFFC107), Color(0xFFFF9800), Color(0xFFFF5722), Color(0xFF795548))
    return colors[index % colors.size]
}

private fun createNumberedMarkerIcon(context: Context, number: Int, color: Color): BitmapDescriptor {
    val size = 80
    val bitmap = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
    val canvas = Canvas(bitmap)
    val paint = Paint().apply { isAntiAlias = true }
    paint.color = color.toArgb()
    canvas.drawCircle(size / 2f, size / 2f, size / 2f, paint)
    paint.style = Paint.Style.STROKE
    paint.color = android.graphics.Color.WHITE
    paint.strokeWidth = 4f
    canvas.drawCircle(size / 2f, size / 2f, (size / 2f) - 2f, paint)
    paint.style = Paint.Style.FILL
    paint.color = android.graphics.Color.WHITE
    paint.textSize = 36f
    paint.textAlign = Paint.Align.CENTER
    paint.isFakeBoldText = true
    val yPos = (size / 2f) - ((paint.descent() + paint.ascent()) / 2f)
    canvas.drawText(number.toString(), size / 2f, yPos, paint)
    return BitmapDescriptorFactory.fromBitmap(bitmap)
}

@Composable
fun StopCard(
    stop: Stop,
    isRouteStarted: Boolean,
    onMarkArrival: () -> Unit,
    onMarkDeparture: () -> Unit
) {
    val statusColor = when (stop.status) {
        StopStatus.COMPLETED -> Green700
        StopStatus.CURRENT   -> Color(0xFFF57C00)
        StopStatus.ARRIVED   -> Color(0xFF1565C0)
        else                 -> MaterialTheme.colorScheme.onSurface.copy(alpha = 0.3f)
    }
    val sdf = SimpleDateFormat("HH:mm", Locale.getDefault())

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.cardColors(containerColor = if (stop.status == StopStatus.CURRENT) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = if (stop.status == StopStatus.CURRENT) 4.dp else 1.dp)
    ) {
        Row(modifier = Modifier.padding(16.dp), verticalAlignment = Alignment.Top) {
            Box(modifier = Modifier.size(36.dp).clip(CircleShape).background(statusColor), contentAlignment = Alignment.Center) {
                if (stop.status == StopStatus.COMPLETED) {
                    Icon(Icons.Default.Check, contentDescription = null, tint = Color.White, modifier = Modifier.size(18.dp))
                } else {
                    Text("${stop.sequence}", style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Bold, color = Color.White)
                }
            }
            Spacer(modifier = Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(stop.cleanedName, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                    
                    // Display estimation from previous location
                    stop.travelTimeFromPrevMin?.let { mins ->
                        Surface(
                            shape = RoundedCornerShape(4.dp),
                            color = MaterialTheme.colorScheme.tertiary.copy(alpha = 0.1f)
                        ) {
                            Text(
                                " +$mins m ",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.tertiary,
                                fontWeight = FontWeight.Bold
                            )
                        }
                    }
                }

                if (stop.address.isNotEmpty()) {
                    Text(stop.address, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.6f))
                }
                Spacer(modifier = Modifier.height(4.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    stop.arrivalTime?.let { TimeChip(label = "ETA", time = it) }
                    stop.actualArrivalTime?.let { TimeChip(label = "Arrived", time = sdf.format(Date(it)), isActual = true) }
                    stop.actualDepartureTime?.let { TimeChip(label = "Left", time = sdf.format(Date(it)), isActual = true) }
                }
                if (isRouteStarted && stop.status == StopStatus.CURRENT) {
                    Spacer(modifier = Modifier.height(8.dp))
                    OutlinedButton(onClick = onMarkArrival, shape = RoundedCornerShape(8.dp), modifier = Modifier.fillMaxWidth()) {
                        Text("Mark Arrived", style = MaterialTheme.typography.labelMedium)
                    }
                }
                if (isRouteStarted && stop.status == StopStatus.ARRIVED) {
                    Spacer(modifier = Modifier.height(8.dp))
                    Button(onClick = onMarkDeparture, shape = RoundedCornerShape(8.dp), modifier = Modifier.fillMaxWidth()) {
                        Text("Mark Departed", style = MaterialTheme.typography.labelMedium)
                    }
                }
            }
        }
    }
}

@Composable
fun TimeChip(label: String, time: String, isActual: Boolean = false) {
    Surface(shape = RoundedCornerShape(6.dp), color = if (isActual) Green50 else MaterialTheme.colorScheme.surfaceVariant) {
        Row(modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("$label: ", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.6f))
            Text(time, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.SemiBold, color = if (isActual) Green700 else MaterialTheme.colorScheme.onSurface)
        }
    }
}

@Composable
fun StatChip(label: String, value: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(value, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
        Text(label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.7f))
    }
}
