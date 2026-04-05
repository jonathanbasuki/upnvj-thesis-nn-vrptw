package io.github.jonathanbasuki.palem_mustika_delivery

import androidx.compose.runtime.Composable
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import io.github.jonathanbasuki.palem_mustika_delivery.presentation.history.HistoryScreen
import io.github.jonathanbasuki.palem_mustika_delivery.presentation.home.HomeScreen
import io.github.jonathanbasuki.palem_mustika_delivery.presentation.profile.ProfileScreen
import io.github.jonathanbasuki.palem_mustika_delivery.presentation.route.RouteDetailScreen
import io.github.jonathanbasuki.palem_mustika_delivery.presentation.route.SelectCustomersScreen

sealed class Screen(val route: String) {
    object Home            : Screen("home")
    object SelectCustomers : Screen("select_customers")
    object RouteDetail     : Screen("route_detail/{routeId}") {
        fun createRoute(routeId: String) = "route_detail/$routeId"
    }
    object History         : Screen("history")
    object Profile         : Screen("profile")
}

@Composable
fun DeliveryRouteNavGraph() {
    val navController = rememberNavController()

    NavHost(navController = navController, startDestination = Screen.Home.route) {

        composable(Screen.Home.route) {
            HomeScreen(
                onNavigateToSelectCustomers = {
                    navController.navigate(Screen.SelectCustomers.route)
                },
                onNavigateToRouteDetail = { routeId ->
                    navController.navigate(Screen.RouteDetail.createRoute(routeId))
                },
                onNavigateToHistory = { navController.navigate(Screen.History.route) },
                onNavigateToProfile = { navController.navigate(Screen.Profile.route) }
            )
        }

        composable(Screen.SelectCustomers.route) {
            SelectCustomersScreen(
                onNavigateBack = { navController.popBackStack() },
                onRouteReady   = { routeId ->
                    navController.navigate(Screen.RouteDetail.createRoute(routeId)) {
                        popUpTo(Screen.Home.route)
                    }
                }
            )
        }

        composable(Screen.RouteDetail.route) { backStack ->
            val routeId = backStack.arguments?.getString("routeId") ?: ""
            RouteDetailScreen(
                routeId        = routeId,
                onNavigateBack = { navController.popBackStack() }
            )
        }

        composable(Screen.History.route) {
            HistoryScreen(onNavigateBack = { navController.popBackStack() })
        }

        composable(Screen.Profile.route) {
            ProfileScreen(onNavigateBack = { navController.popBackStack() })
        }
    }
}