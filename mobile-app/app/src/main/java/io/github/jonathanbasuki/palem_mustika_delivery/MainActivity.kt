package io.github.jonathanbasuki.palem_mustika_delivery


import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.ui.Modifier
import dagger.hilt.android.AndroidEntryPoint
import io.github.jonathanbasuki.palem_mustika_delivery.ui.theme.DeliveryRouteTheme

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            DeliveryRouteTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    DeliveryRouteNavGraph()
                }
            }
        }
    }
}