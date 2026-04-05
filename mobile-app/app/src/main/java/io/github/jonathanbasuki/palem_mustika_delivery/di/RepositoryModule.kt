package io.github.jonathanbasuki.palem_mustika_delivery.di

import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import io.github.jonathanbasuki.palem_mustika_delivery.data.repository.HistoryRepositoryImpl
import io.github.jonathanbasuki.palem_mustika_delivery.data.repository.RouteRepositoryImpl
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.HistoryRepository
import io.github.jonathanbasuki.palem_mustika_delivery.domain.repository.RouteRepository
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
abstract class RepositoryModule {
    @Binds @Singleton
    abstract fun bindRouteRepository(impl: RouteRepositoryImpl): RouteRepository

    @Binds @Singleton
    abstract fun bindHistoryRepository(impl: HistoryRepositoryImpl): HistoryRepository
}