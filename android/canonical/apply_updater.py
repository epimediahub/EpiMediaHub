#!/usr/bin/env python3
"""Harden both updater entry points on the direct 2.0 candidate."""
from pathlib import Path
import shutil
import sys
project=Path(sys.argv[1])
root=project/"app/src/main/java/de/epimediahub/app"
here=Path(__file__).resolve().parent
def once(s,a,b):
    if s.count(a)!=1: raise SystemExit(f"Updater anchor {a[:90]!r}: {s.count(a)}")
    return s.replace(a,b,1)
p=root/"data/UpdateManager.kt"
s=p.read_text()
s=once(s,"import kotlinx.coroutines.withContext","""import kotlinx.coroutines.withContext
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import android.content.pm.PackageInfo
import android.content.pm.PackageManager""")
a=s.index("    private const val RELEASE_API_URL")
b=s.index("    private const val PREFS",a)
s=s[:a]+"""    private val checkLock = Mutex()
    private val downloadLock = Mutex()
"""+s[b:]
s=once(s,"return if (isNewer(info.version, BuildConfig.VERSION_NAME)) info","return if (runCatching { eligible(info) }.getOrDefault(false)) info")
s=once(s,"        pending(context)?.let { return it }","        if (!force) pending(context)?.let { return it }")
s=once(s,"        if (!force && now - last < CHECK_INTERVAL_MS) return null","        if (!force && now >= last && now - last < CHECK_INTERVAL_MS) return null")
a=s.index("    suspend fun checkNow(")
b=s.index("    /**\n     * Starts the Android package installer",a)
s=s[:a]+'''    private fun eligible(info: AppUpdateInfo) =
        V2000UpdatePolicy.eligible(info.version, info.versionCode, BuildConfig.VERSION_NAME, BuildConfig.VERSION_CODE)

    private fun validate(info: AppUpdateInfo) {
        require(V2000UpdatePolicy.validHash(info.sha256)) { "Update-Prüfsumme fehlt oder ist ungültig." }
        require(V2000UpdatePolicy.allowedDownload(info.url)) { "Ungültige Update-Downloadadresse." }
        require(eligible(info)) { "Keine neuere installierbare Version." }
    }

    suspend fun checkNow(context: Context): AppUpdateInfo? = withContext(Dispatchers.IO) {
        checkLock.withLock {
            try {
                val info = parseManifest(JSONObject(fetchJson(MANIFEST_URL)))
                val newer = eligible(info)
                if (newer) validate(info)
                currentCoroutineContext().ensureActive()
                context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                    .putLong(KEY_LAST_CHECK, System.currentTimeMillis()).apply()
                android.util.Log.i("EpiUpdater", "manifest build="+info.versionCode+" installed="+BuildConfig.VERSION_CODE+" newer="+newer)
                if (newer) { savePending(context, info); info }
                else { clearPending(context); null }
            } catch (c: kotlinx.coroutines.CancellationException) { throw c }
              catch (e: Exception) {
                android.util.Log.w("EpiUpdater", "manifest check failed: "+e.javaClass.simpleName)
                throw e
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun versionCodeOf(p: PackageInfo): Long =
        if (Build.VERSION.SDK_INT >= 28) p.longVersionCode else p.versionCode.toLong()

    @Suppress("DEPRECATION")
    private fun signersOf(p: PackageInfo): Set<String> {
        val signatures = if (Build.VERSION.SDK_INT >= 28)
            p.signingInfo?.apkContentsSigners else p.signatures
        return signatures.orEmpty().map { signature ->
            MessageDigest.getInstance("SHA-256").digest(signature.toByteArray()).joinToString("") { "%02x".format(it) }
        }.toSet()
    }

    @Suppress("DEPRECATION")
    private fun verifyApk(context: Context, info: AppUpdateInfo, file: File) {
        validate(info)
        require(file.isFile && file.length() >= 1024 * 1024) { "Update-APK fehlt oder ist unvollständig." }
        require(sha256(file).equals(info.sha256, ignoreCase = true)) { "Sicherheitsprüfung fehlgeschlagen: SHA-256 stimmt nicht." }
        val pm = context.packageManager
        val flags = if (Build.VERSION.SDK_INT >= 28) PackageManager.GET_SIGNING_CERTIFICATES else PackageManager.GET_SIGNATURES
        val installed = pm.getPackageInfo(context.packageName, flags)
        val archive = pm.getPackageArchiveInfo(file.absolutePath, flags)
            ?: error("APK kann nicht gelesen werden. Bitte erneut herunterladen.")
        V2000UpdatePolicy.verifyArchive(context.packageName,info.version,info.versionCode.toLong(),
            archive.packageName,archive.versionName,versionCodeOf(archive),versionCodeOf(installed),
            signersOf(installed),signersOf(archive))
    }

    private fun privateDirectory(context: Context): File = File(context.filesDir, "verified_updates").also {
        if (!it.isDirectory && !it.mkdirs()) error("Update-Verzeichnis konnte nicht erstellt werden.")
    }

    suspend fun downloadApk(context: Context, info: AppUpdateInfo): File = withContext(Dispatchers.IO) {
        downloadLock.withLock {
            validate(info)
            val dir = privateDirectory(context)
            val target = File(dir, "EpiMediaHub-"+info.version+".apk")
            val partial = File(dir, target.name+".part")
            V133UpdateStorage.cleanupDirectory(dir,BuildConfig.VERSION_NAME,setOf(target.name,partial.name))
            if (target.isFile) {
                try { verifyApk(context,info,target); return@withLock target }
                catch (e: Exception) { target.delete() }
            }
            partial.delete()
            try {
                val conn = openGet(info.url,"application/vnd.android.package-archive",60_000)
                try {
                    require(conn.responseCode == 200) { "Update-Download fehlgeschlagen (HTTP "+conn.responseCode+")." }
                    val declared = conn.getHeaderField("Content-Length")?.toLongOrNull() ?: -1L
                    val max = 1024L * 1024L * 1024L
                    require(declared <= max) { "Update-Datei ist zu groß." }
                    require(declared < 0 || dir.usableSpace > declared + 16L*1024L*1024L) { "Nicht genügend Speicherplatz für das Update." }
                    val ctx = currentCoroutineContext()
                    var total = 0L
                    conn.inputStream.use { input ->
                        partial.outputStream().buffered(128*1024).use { output ->
                            val buffer = ByteArray(128*1024)
                            while (true) {
                                ctx.ensureActive()
                                val count = input.read(buffer)
                                if (count < 0) break
                                if (count == 0) continue
                                total += count
                                require(total <= max) { "Update-Datei ist zu groß." }
                                output.write(buffer,0,count)
                            }
                        }
                    }
                    ctx.ensureActive()
                    require(declared < 0 || total == declared) { "Update-Download ist unvollständig." }
                    require(sha256(partial).equals(info.sha256, ignoreCase = true)) { "Sicherheitsprüfung fehlgeschlagen: SHA-256 stimmt nicht." }
                    ctx.ensureActive()
                    require(partial.renameTo(target)) { "Update-Datei konnte nicht gespeichert werden." }
                    // Older Android archive parsers may reject a non-.apk suffix.
                    // A final filename is not a trust marker: every cache hit revalidates.
                    try {
                        verifyApk(context,info,target)
                        ctx.ensureActive()
                    } catch (e: Exception) {
                        target.delete()
                        throw e
                    }
                    android.util.Log.i("EpiUpdater","verified download build="+info.versionCode+" bytes="+total)
                    target
                } finally { conn.disconnect() }
            } finally { partial.delete() }
        }
    }

'''+s[b:]
s=once(s,"    fun installApk(context: Context, apk: File) {\n        require(apk.isFile && apk.length() >= 1024 * 1024) { \"Update-APK fehlt oder ist unvollständig.\" }",
"""    suspend fun installApk(context: Context, info: AppUpdateInfo, apk: File,
        beforeInstall: () -> Unit = {}): Boolean {
        withContext(Dispatchers.IO) {
            require(apk.canonicalFile.parentFile == privateDirectory(context).canonicalFile) { "Ungültiger APK-Speicherort." }
            verifyApk(context,info,apk)
        }""")
s=once(s,"            return\n        }\n\n        val uri = FileProvider","            return false\n        }\n\n        val uri = FileProvider")
s=once(s,'''        if (intent.resolveActivity(context.packageManager) == null) {
            error("Auf diesem Gerät wurde kein Android-Paketinstaller gefunden.")
        }
        context.startActivity(intent)''','''        try {
            beforeInstall()
            context.startActivity(intent)
            return true
        } catch (_: android.content.ActivityNotFoundException) {
            error("Auf diesem Gerät wurde kein Android-Paketinstaller gefunden.")
        }''')
s=once(s,'url = json.optString("url").ifBlank { STABLE_APK_URL },','url = json.getString("url"),')
s=once(s,'''        require(normalizeVersion(it.version).isNotEmpty()) { "Update-Version fehlt." }
        require(it.url.startsWith("https://")) { "Ungültige Update-URL." }''','''        validate(it)''')
s=once(s,'versionCode = json.optInt("versionCode", semanticVersionCode(version)),','versionCode = json.getInt("versionCode"),')
s=once(s,'require(url.startsWith("https://download.epimediahub.com/"))','require(V2000UpdatePolicy.allowedDownload(url))')
a=s.index("    private fun parseRelease(")
b=s.index("    private fun sha256(",a)
s=s[:a]+s[b:]
s=once(s,'''                val detail = runCatching { conn.errorStream?.bufferedReader()?.use { it.readText() } }.getOrNull().orEmpty()
                error("HTTP $code\${if (detail.isBlank()) "" else ": \${detail.take(120)}"}")'''.replace("\\$","$"),'''                error("Update-Manifest nicht erreichbar (HTTP $code).")''') if False else s
# Do not show response bodies or signed redirect URLs to users.
a=s.index("                val detail = runCatching")
b=s.index("\n            }",a)
s=s[:a]+'''                error("Update-Manifest nicht erreichbar (HTTP $code).")'''+s[b:]
s=once(s,"return conn.inputStream.bufferedReader().use { it.readText() }",'''return conn.inputStream.bufferedReader().use { reader ->
                val data = StringBuilder()
                val chars = CharArray(4096)
                while (true) {
                    val n = reader.read(chars)
                    if(n < 0) break
                    require(data.length + n <= 256 * 1024) { "Update-Manifest ist zu groß." }
                    data.append(chars,0,n)
                }
                data.toString()
            }''')
s=once(s,'require(current.startsWith("https://")) { "Unsichere Weiterleitung blockiert." }','''val destination = URL(current)
            require(destination.protocol == "https" && destination.userInfo == null &&
                (destination.port == -1 || destination.port == 443)) { "Unsichere Weiterleitung blockiert." }''')
s=once(s,'''        return runCatching {
            AppUpdateManager.checkNow(applicationContext)
            Result.success()
        }.getOrElse { Result.retry() }''','''        return try {
            AppUpdateManager.checkNow(applicationContext)
            Result.success()
        } catch(c: kotlinx.coroutines.CancellationException) { throw c }
          catch(_: Exception) { Result.retry() }''')
p.write_text(s)
# Clean obsolete private verified APKs at the same startup maintenance point.
p=root/"data/V133UpdateStorage.kt"
s=p.read_text()
s=once(s,"        cleanupDirectory(context.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS), BuildConfig.VERSION_NAME)",'''        val old = cleanupDirectory(context.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS), BuildConfig.VERSION_NAME)
        val privateFiles = cleanupDirectory(File(context.filesDir, "verified_updates"), BuildConfig.VERSION_NAME)
        V133CleanupResult(old.files+privateFiles.files, old.bytes+privateFiles.bytes, old.failures+privateFiles.failures)''')
p.write_text(s)
# Restrict FileProvider to the new private directory, keep existing external mapping for legacy compatibility.
p=project/"app/src/main/res/xml/epimediahub_file_paths.xml"
p.write_text(once(p.read_text(),"</paths>",'    <files-path name="verified_updates" path="verified_updates/" />\n</paths>'))
# Stop the active/covered player only after APK verification and installer permission.
p=root/"MainViewModel.kt"
s=p.read_text()
s=once(s,"    fun back() {",'''    fun stopPlaybackForUpdate() {
        if (_ui.value.screen is Screen.Player || _ui.value.liveBackgroundPlayer != null) {
            v1100Stop()
            contentAccessJob?.cancel()
            back.removeAll { it is Screen.Player }
            set { it.copy(screen = Screen.Home, liveBackgroundPlayer = null, loading = false) }
        }
    }

    fun back() {''')
p.write_text(s)
p=root/"EpiMediaHubApp.kt"
s=p.read_text()
s=once(s,"AppUpdateManager.installApk(context.applicationContext, apk)",'''val launched = AppUpdateManager.installApk(context.applicationContext, update, apk, vm::stopPlaybackForUpdate)
                                    if (!launched) updateError = "Installation erlauben, zurückkehren und erneut Herunterladen wählen."
                                    else updateInfo = null''')
p.write_text(s)
p=root/"ui/UpdateScreen.kt"
s=p.read_text()
s=once(s,"AppUpdateManager.installApk(context.applicationContext, apk)",'''val launched = AppUpdateManager.installApk(context.applicationContext, info, apk, vm::stopPlaybackForUpdate)
                                                message = if (launched) "APK geprüft. Bitte Installation im System bestätigen."
                                                    else "Installation erlauben und danach erneut auf Installieren drücken."''')
p.write_text(s)
shutil.copy2(here/"V2000UpdatePolicy.kt", root/"data")
shutil.copy2(here/"V2000UpdatePolicyTest.kt", project/"app/src/test/java/de/epimediahub/app/data")
print("2.0 updater: strict manifest, version/hash/signature, private verified APK and installer handoff.")
