package io.github.jonathanbasuki.palem_mustika_delivery.data.remote

import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.CustomerListResponse
import io.github.jonathanbasuki.palem_mustika_delivery.domain.model.SolveSelectedRequest
import kotlinx.serialization.json.JsonObject
import okhttp3.MultipartBody
import retrofit2.http.*

interface VrpApiService {
    @GET("health")
    suspend fun health(): Map<String, String>

    @GET("customers")
    suspend fun getCustomers(
        @Query("cluster") cluster: String? = null,
        @Query("search")  search: String?  = null,
        @Query("limit")   limit: Int       = 1000,
    ): CustomerListResponse

    @POST("route/solve-selected")
    suspend fun solveSelected(
        @Body request: SolveSelectedRequest
    ): JsonObject

    @GET("route/latest")
    suspend fun getLatestRoute(): JsonObject

    @Multipart
    @POST("route/solve-csv")
    suspend fun solveFromCsv(
        @Part file: MultipartBody.Part
    ): JsonObject

    @POST("route/solve-json")
    suspend fun solveFromJson(
        @Body body: List<Map<String, String>>
    ): JsonObject
}