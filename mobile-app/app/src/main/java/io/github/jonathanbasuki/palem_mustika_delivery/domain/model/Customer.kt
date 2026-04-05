package io.github.jonathanbasuki.palem_mustika_delivery.domain.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class Customer(
    val id: String,                    // = customer_initial e.g. "B11"
    
    @SerialName("customer_initial")
    val customerInitial: String = "",
    
    val cluster: String = "",
    
    @SerialName("customer_cleaned")
    val customerCleaned: String = "",  // cleaned name from step1
    
    @SerialName("customer")
    val originalName: String = "",     // raw name from CSV
    
    val address: String = "",
    
    // lat/lng are filled after geocoding
    val lat: Double? = null,
    val lng: Double? = null,
    
    @SerialName("open_time")
    val openTime: String = "",
    
    @SerialName("close_time")
    val closeTime: String = "",
)

@Serializable
data class CustomerListResponse(
    val total: Int = 0,
    val clusters: List<String> = emptyList(),
    val customers: List<Customer> = emptyList(),
)

@Serializable
data class SolveSelectedRequest(
    val customer_ids: List<String>,
)
