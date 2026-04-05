package io.github.jonathanbasuki.palem_mustika_delivery.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val LightColorScheme = lightColorScheme(
    primary          = Green800,
    onPrimary        = White,
    primaryContainer = Green100,
    onPrimaryContainer = Green900,
    secondary        = Green500,
    onSecondary      = White,
    secondaryContainer = Green50,
    onSecondaryContainer = Green800,
    background       = Gray100,
    onBackground     = Gray900,
    surface          = White,
    onSurface        = Gray900,
    surfaceVariant   = Green50,
    onSurfaceVariant = Gray800,
    error            = ErrorRed,
    outline          = Gray400
)

private val DarkColorScheme = darkColorScheme(
    primary          = Green200,
    onPrimary        = Green900,
    primaryContainer = Green800,
    onPrimaryContainer = Green100,
    secondary        = Green500,
    onSecondary      = White,
    background       = Color(0xFF1A1C1A),
    onBackground     = Color(0xFFE2E3DE),
    surface          = Color(0xFF1A1C1A),
    onSurface        = Color(0xFFE2E3DE),
    error            = Color(0xFFFFB4AB)
)

@Composable
fun DeliveryRouteTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    val colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme
    MaterialTheme(
        colorScheme = colorScheme,
        typography = AppTypography,
        content = content
    )
}