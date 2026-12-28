package de.epimediahub.app

import android.app.ActivityManager
import android.app.Application
import android.content.Context
import coil.ImageLoader
import coil.ImageLoaderFactory
import coil.disk.DiskCache
import coil.memory.MemoryCache
import de.epimediahub.app.data.V2000ResourcePolicy

/** One lazily initialized default loader for posters, channels and ordinary artwork.
 * Coil handles memory-pressure callbacks; no bitmap preloading at process startup. */
class EpiApplication : Application(), ImageLoaderFactory {
    override fun newImageLoader(): ImageLoader {
        val budget = resourceBudget(this)
        return ImageLoader.Builder(this)
            .memoryCache { MemoryCache.Builder(this).maxSizeBytes(budget.memoryBytes).build() }
            .diskCache {
                DiskCache.Builder().directory(cacheDir.resolve("image_cache"))
                    .maxSizeBytes(budget.diskBytes).build()
            }
            .crossfade(false)
            .build()
    }
    companion object {
        internal fun resourceBudget(context: Context): V2000ResourcePolicy.Budget {
            val am = context.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager
            return V2000ResourcePolicy.budget(am?.memoryClass ?: 128, am?.isLowRamDevice ?: true)
        }
    }
}
