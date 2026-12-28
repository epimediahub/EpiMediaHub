package de.epimediahub.app.data

import java.net.URI

/** No stale test release, fabricated versionCode, or unverified download. */
internal object V2000UpdatePolicy {
    private val versionPattern = Regex("[0-9]{1,6}(\\.[0-9]{1,6}){2,3}")
    private val hashPattern = Regex("[a-fA-F0-9]{64}")
    fun version(s: String): List<Int>? = if (versionPattern.matches(s)) s.split('.').map { it.toInt() } else null
    fun compare(a: String, b: String): Int {
        val x = version(a) ?: error("Ungültige Update-Version.")
        val y = version(b) ?: error("Ungültige installierte Version.")
        for (i in 0 until maxOf(x.size,y.size)) {
            val c = x.getOrElse(i){0}.compareTo(y.getOrElse(i){0})
            if(c != 0) return c
        }
        return 0
    }
    fun validHash(s: String) = hashPattern.matches(s)
    fun allowedDownload(s: String): Boolean = try {
        val u = URI(s)
        u.scheme == "https" && u.host.equals("download.epimediahub.com", true) &&
            u.userInfo == null && (u.port == -1 || u.port == 443) &&
            u.fragment == null && u.path.startsWith("/android/") && u.path.endsWith(".apk", true)
    } catch (_: Exception) { false }
    fun eligible(remote: String, remoteCode: Int, installed: String, installedCode: Int): Boolean {
        require(remoteCode > 0) { "Update-Buildnummer fehlt." }
        val cmp = compare(remote, installed)
        require(cmp <= 0 || remoteCode > installedCode) { "Update-Version und Buildnummer widersprechen sich." }
        return cmp > 0 && remoteCode > installedCode
    }
    fun verifyArchive(expectedPackage: String, expectedVersion: String, expectedCode: Long,
        actualPackage: String, actualVersion: String?, actualCode: Long,
        installedCode: Long, installedSigners: Set<String>, archiveSigners: Set<String>) {
        require(actualPackage == expectedPackage) { "APK gehört nicht zu EpiMediaHub." }
        require(actualVersion == expectedVersion && actualCode == expectedCode && actualCode > installedCode) {
            "APK-Version oder Buildnummer stimmt nicht."
        }
        require(installedSigners.isNotEmpty() && installedSigners == archiveSigners) {
            "APK-Signatur stimmt nicht mit der installierten App überein."
        }
    }
}
