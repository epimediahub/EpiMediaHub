#!/usr/bin/env python3
"""RC11: exact, country-scoped station aliases and VIP-first routing in SmartStream."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
ui=root/'app/src/main/java/de/epimediahub/app/ui'
test=root/'app/src/test/java/de/epimediahub/app/ui'
def replace(path,old,new):
    s=path.read_text()
    assert s.count(old)==1, f'{path.name}: expected unique anchor'
    path.write_text(s.replace(old,new,1))

p=ui/'V1100StreamPolicy.kt'
replace(p,'8K|4K|UHD|FHD|FULL\\s*HD|HD|SD|','8K|4K|UHD\\+?|FHD\\+?|FULL\\s*HD\\+?|HD\\+?|SD|')
old='''    fun displayName(name: String): String {
        var result = name.trim().replace(spaces, " ")
        while (true) {
            val next = suffix.replace(prefix.replace(result, ""), "").trim()
            if (next == result || next.isBlank()) return result
            result = next
        }
    }'''
new='''    private val vipTag = Regex("""(?i)\\bVIP\\b""")
    private data class Labels(val name: String, val vip: Boolean)
    private fun labels(name: String): Labels {
        var result = name.trim().replace(spaces, " ")
        var vip = false
        while (true) {
            val front = prefix.find(result)
            val withoutPrefix = prefix.replace(result, "")
            val back = suffix.find(withoutPrefix)
            val next = suffix.replace(withoutPrefix, "").trim()
            if (next == result || next.isBlank()) return Labels(result, vip)
            if (front?.value?.let(vipTag::containsMatchIn) == true ||
                back?.value?.let(vipTag::containsMatchIn) == true) vip = true
            result = next
        }
    }
    fun displayName(name: String): String = labels(name).name
    fun isVip(name: String): Boolean = labels(name).vip

    // Only explicit aliases of the SAME service. No fuzzy matching, no blanket
    // punctuation removal for unknown station names, no country/region merging.
    private val scope = Regex("""(?i)^(?:\\[([a-z]{2,3})\\]|\\(([a-z]{2,3})\\)|\\|([a-z]{2,3})\\||([a-z]{2,3})(?:\\s*[:|]\\s*|\\s+))\\s*(.+)$""")
    private val countryCodes = mapOf("de" to "de", "deu" to "de", "ger" to "de",
        "it" to "it", "ita" to "it", "tr" to "tr", "pl" to "pl", "es" to "es",
        "pt" to "pt", "al" to "al", "xk" to "xk", "gr" to "gr", "at" to "at",
        "ch" to "ch", "uk" to "uk", "gb" to "uk", "us" to "us", "en" to "en",
        "fr" to "fr", "nl" to "nl", "be" to "be")
    private val aliasSeparators = Regex("""[\\s.\\-]+""")
    private val germanAliases = buildMap<String, String> {
        fun alias(canonical: String, vararg names: String) {
            for (name in names) put(aliasSeparators.replace(name, ""), canonical)
        }
        alias("rtl zwei", "rtl 2", "rtl zwei", "rtl ii")
        alias("prosieben", "pro 7", "pro7", "prosieben")
        alias("prosieben maxx", "pro 7 maxx", "pro7 maxx", "prosieben maxx")
        alias("prosieben fun", "pro 7 fun", "pro7 fun", "prosieben fun")
        alias("sat.1", "sat 1", "sat.1", "sat eins")
        alias("sat.1 emotions", "sat 1 emotions", "sat.1 emotions", "sat eins emotions")
        alias("sat.1 gold", "sat 1 gold", "sat.1 gold", "sat eins gold")
        alias("kabel eins", "kabel 1", "kabel eins")
        alias("kabel eins classics", "kabel 1 classics", "kabel eins classics")
        alias("kabel eins doku", "kabel 1 doku", "kabel eins doku")
        alias("tele 5", "tele 5", "tele 5 tv")
        alias("das erste", "das erste", "ard", "das erste ard")
        alias("sky cinema premiere", "sky cinema premiere", "sky cinema premieren")
    }
    internal fun identity(name: String): String {
        val label = displayName(name).lowercase(Locale.ROOT)
        val match = scope.matchEntire(label)
        val country = match?.groupValues?.subList(1,5)?.firstOrNull { it.isNotBlank() }?.let(countryCodes::get)
        val base = if (country != null) match!!.groupValues[5].trim() else label
        // Explicit time-shift, regional suffixes and actual channel numbers
        // remain distinct. "FHD+" is format metadata, "RTL +1" is not.
        val normalized = if ((country == null || country == "de") && '+' !in base)
            germanAliases[aliasSeparators.replace(base, "")] ?: base else base
        return if (country != null) "$country: $normalized" else normalized
    }'''
replace(p,old,new)
replace(p,'it.profile to displayName(it.name).lowercase(Locale.ROOT)','it.profile to identity(it.name)')
# Only the representative and initial order change. Original entries remain present.
replace(p,'displayName(variants.first().name), variants)','displayName(variants.first().name), variants.sortedByDescending { isVip(it.name) })')

p=ui/'V1100StreamHealth.kt'
replace(p,'fun rank(station: String, variants: List<String>, records: List<Record>, now: Long): List<String> {',
'''fun rank(station: String, variants: List<String>, records: List<Record>, now: Long,
        preferred: Set<String> = emptySet()): List<String> {''')
replace(p,'.thenByDescending { it.third }).map { it.first }',
'''.thenByDescending { it.first in preferred }
            .thenByDescending { it.third }).map { it.first }''')
replace(p,'Baseline playlist order breaks ties. A cooled-down variant is deferred,',
'''Explicit VIP preference wins over mere historic stability. A cooled-down
     * variant still yields to healthy alternatives; playlist order breaks ties.
     * A cooled-down variant is deferred,''')

p=ui/'V1100StreamSession.kt'
replace(p,'private val saveHealth: (String, String, Boolean, Long) -> Unit\n)',
'''private val saveHealth: (String, String, Boolean, Long) -> Unit,
    preferred: Set<String> = emptySet()
)''')
replace(p,'wallTime())\n    private val policy','wallTime(), preferred)\n    private val policy')
p=root/'app/src/main/java/de/epimediahub/app/MainViewModel.kt'
replace(p,'// Health ranking still wins. A measured 50-fps sports stream breaks equal-health ties.',
'''// VIP is the default even when the non-VIP variant previously played
            // smoothly (a correctly playing wrong feed is not a network error).
            // Failed VIP streams cool down; sport FPS still breaks equal-health ties.''')
replace(p,'v1100History::read, v1100History::record)',
'''v1100History::read, v1100History::record,
                preferred = it.streams.filter { entry -> V1100StationGrouping.isVip(entry.name) }.map { entry -> entry.id }.toSet())''')
test.mkdir(parents=True,exist_ok=True)
target=test/'V2007SmartStreamGroupingTest.kt'
assert not target.exists()
target.write_text(Path(__file__).with_name('V2007SmartStreamGroupingTest.kt').read_text())
print("RC11 exact station aliases + VIP preference applied")
