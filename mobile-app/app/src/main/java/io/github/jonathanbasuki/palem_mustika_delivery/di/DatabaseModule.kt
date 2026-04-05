package io.github.jonathanbasuki.palem_mustika_delivery.di

import android.content.Context
import androidx.room.Room
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.AppDatabase
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.dao.HistoryDao
import io.github.jonathanbasuki.palem_mustika_delivery.data.local.dao.RouteDao
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object DatabaseModule {
    @Provides
    @Singleton
    fun provideDatabase(@ApplicationContext context: Context): AppDatabase =
        Room.databaseBuilder(context, AppDatabase::class.java, "delivery_route_db")
            .fallbackToDestructiveMigration()
            .build()

    @Provides
    fun provideRouteDao(db: AppDatabase): RouteDao = db.routeDao()

    @Provides
    fun provideHistoryDao(db: AppDatabase): HistoryDao = db.historyDao()
}