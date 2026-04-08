package io.github.jonathanbasuki.palem_mustika_delivery.di

import android.content.Context
import android.util.Log
import com.google.firebase.firestore.FirebaseFirestore
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import io.github.jonathanbasuki.palem_mustika_delivery.data.remote.DirectionsApiService
import io.github.jonathanbasuki.palem_mustika_delivery.data.remote.VrpApiService
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import javax.inject.Named
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object AppModule {
    @Provides
    @Singleton
    @Named("vrp_server_url")
    fun provideVrpBaseUrl(): String = "http://192.168.103.131:8000/"

    @Provides
    @Singleton
    fun provideVrpApiService(
        client: OkHttpClient,
        @Named("vrp_server_url") baseUrl: String
    ): VrpApiService =
        Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(client)
            .addConverterFactory(
                kotlinx.serialization.json.Json { ignoreUnknownKeys = true }
                    .asConverterFactory("application/json".toMediaType())
            )
            .build()
            .create(VrpApiService::class.java)

    @Provides
    @Singleton
    fun provideJson(): Json = Json {
        ignoreUnknownKeys = true
        coerceInputValues = true
        encodeDefaults = true
    }

    @Provides
    @Singleton
    fun provideFirestore(): FirebaseFirestore = FirebaseFirestore.getInstance()

    @Provides
    @Singleton
    fun provideOkHttpClient(): OkHttpClient =
        OkHttpClient.Builder()
            .connectTimeout(30, java.util.concurrent.TimeUnit.SECONDS)
            .readTimeout(120, java.util.concurrent.TimeUnit.SECONDS)
            .writeTimeout(30, java.util.concurrent.TimeUnit.SECONDS)
            .addInterceptor(HttpLoggingInterceptor { message ->
                Log.d("OkHttp", message)
            }.apply {
                level = HttpLoggingInterceptor.Level.BODY
            })
            .build()

    @Provides
    @Singleton
    fun provideDirectionsApiService(client: OkHttpClient): DirectionsApiService =
        Retrofit.Builder()
            .baseUrl("https://maps.googleapis.com/")
            .client(client)
            .addConverterFactory(
                Json { 
                    ignoreUnknownKeys = true 
                    coerceInputValues = true
                }.asConverterFactory("application/json".toMediaType())
            )
            .build()
            .create(DirectionsApiService::class.java)

    @Provides
    @Named("maps_api_key")
    fun provideMapsApiKey(@ApplicationContext context: Context): String {
        val key = try {
            context.packageManager
                .getApplicationInfo(context.packageName, android.content.pm.PackageManager.GET_META_DATA)
                .metaData.getString("com.google.android.geo.API_KEY") ?: ""
        } catch (e: Exception) {
            ""
        }
        Log.d("AppModule", "Maps API Key loaded: ${if (key.isNotBlank()) "YES" else "EMPTY"}")
        return key
    }
}
