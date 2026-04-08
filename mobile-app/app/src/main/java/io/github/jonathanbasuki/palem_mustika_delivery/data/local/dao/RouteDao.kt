package io.github.jonathanbasuki.palem_mustika_delivery.data.local.dao

import androidx.room.*
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.entity.RouteEntity
import kotlinx.coroutines.flow.Flow

@Dao
interface RouteDao {
    @Query("SELECT * FROM routes WHERE status = 'ACTIVE' OR status = 'IN_PROGRESS' LIMIT 1")
    fun getActiveRoute(): Flow<RouteEntity?>

    @Query("SELECT * FROM routes ORDER BY createdAt DESC")
    fun getAllRoutes(): Flow<List<RouteEntity>>

    @Query("SELECT * FROM routes WHERE id = :id")
    suspend fun getRouteById(id: String): RouteEntity?

    @Query("SELECT * FROM routes WHERE id = :id")
    fun getRouteByIdFlow(id: String): Flow<RouteEntity?>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertRoute(route: RouteEntity)

    @Update
    suspend fun updateRoute(route: RouteEntity)

    @Delete
    suspend fun deleteRoute(route: RouteEntity)

    @Query("DELETE FROM routes WHERE id = :id")
    suspend fun deleteById(id: String)
}