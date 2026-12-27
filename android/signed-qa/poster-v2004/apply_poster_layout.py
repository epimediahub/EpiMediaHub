"""Preserve original 2.0.3 skin, focus and screen hosts; fix poster geometry."""
from pathlib import Path
import shutil
import sys
HERE=Path(__file__).resolve().parent

def edit(p,old,new,count=1):
    s=p.read_text()
    if s.count(old)!=count:raise RuntimeError(f"Unexpected {p.name} anchor: {old[:80]!r}")
    p.write_text(s.replace(old,new,count))

def apply(project):
    root=project/"app/src/main/java/de/epimediahub/app/ui"
    test=project/"app/src/test/java/de/epimediahub/app/ui"
    hub=root/"V060CinematicHub.kt"
    edit(hub,"import androidx.compose.ui.platform.testTag\n","import androidx.compose.ui.platform.testTag\nimport androidx.compose.ui.platform.LocalDensity\n")
    edit(hub,"""    val width = if (isTv) minOf(listOf(172.dp, 214.dp, 250.dp)[v195Size], LocalV196PosterHeight.current * 0.72f) else 126.dp
    val height = if (isTv) minOf(listOf(250.dp, 278.dp, 318.dp)[v195Size], LocalV196PosterHeight.current) else 190.dp""",
    """    val dimensions = V2004PosterLayout.dimensions(isTv, v195Size, LocalV196PosterHeight.current.value, LocalDensity.current.fontScale)
    val width = dimensions.width.dp
    val height = dimensions.totalHeight.dp""")
    # Keep the existing focus owner, graphics animation and shape. Replace only
    # the artwork/caption inside V060Poster; the decorative hero is untouched.
    s=hub.read_text()
    start=s.index("        if (item.image.isNotBlank() || LocalV128ArtworkLocked.current(item))", s.index("internal fun V060Poster("))
    end=s.index("\n    }\n}\n\n@Composable\nfun V060RecentlyWatchedScreen",start)
    assert "Modifier.align(Alignment.BottomStart)" in s[start:end] and '"OK"' in s[start:end]
    content="""        Column(Modifier.fillMaxSize()) {
            Box(Modifier.fillMaxWidth().weight(1f).testTag("poster-art-${item.resumeKey}").background(Color(0xFF111A26)),
                contentAlignment = Alignment.Center) {
                if (item.image.isNotBlank() || LocalV128ArtworkLocked.current(item))
                    V128MediaArtwork(item, Modifier.fillMaxSize(), ContentScale.Fit)
                else Icon(Icons.Default.Tv, null, tint = accent, modifier = Modifier.size(44.dp))
            }
            Column(Modifier.fillMaxWidth().height(dimensions.captionHeight.dp)
                .testTag("poster-caption-${item.resumeKey}")
                .background(if (LocalV1101SeniorSkin.current) V1100TileBg else Color(0xF5080B10))
                .padding(horizontal = 7.dp, vertical = 4.dp),
                verticalArrangement = Arrangement.Center) {
                Text(item.name, color = Color.White, fontSize = if (isTv) listOf(14.sp, 18.sp, 21.sp)[v195Size] else 12.sp,
                    lineHeight = if (isTv) listOf(17.sp, 20.sp, 23.sp)[v195Size] else 15.sp,
                    fontWeight = FontWeight.Black, maxLines = dimensions.titleLines, overflow = TextOverflow.Ellipsis)
                val metadata = infoText.ifBlank { item.rating.takeIf { it.isNotBlank() }?.let { "★ $it" }.orEmpty() }
                if (dimensions.showMetadata && metadata.isNotBlank()) {
                    Text(metadata, color = accent, fontSize = if (isTv) 12.sp else 10.sp, lineHeight = 16.sp,
                        fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.padding(top = 2.dp))
                }
            }
        }"""
    hub.write_text(s[:start]+content+s[end:])
    # All genuine portrait/still artwork is fitted; never globally change
    # V128MediaArtwork's crop behaviour (it is used for intentional backgrounds).
    edit(root/"BrowserRows.kt","V128MediaArtwork(media, Modifier.fillMaxSize())","V128MediaArtwork(media, Modifier.fillMaxSize(), ContentScale.Fit)")
    edit(root/"Screens.kt","V128MediaArtwork(media,Modifier.fillMaxWidth().weight(1f))","V128MediaArtwork(media,Modifier.fillMaxWidth().weight(1f), ContentScale.Fit)")
    preview=root/"V195LibraryPreview.kt"
    edit(preview,"import androidx.compose.ui.graphics.Color\n","import androidx.compose.ui.graphics.Color\nimport androidx.compose.ui.layout.ContentScale\n")
    edit(preview,"V128MediaArtwork(detail, Modifier.fillMaxSize())","V128MediaArtwork(detail, Modifier.fillMaxSize(), ContentScale.Fit)",2)
    series=root/"V2003SeriesBrowser.kt"
    edit(series,"import androidx.compose.ui.graphics.Color\n","import androidx.compose.ui.graphics.Color\nimport androidx.compose.ui.layout.ContentScale\n")
    edit(series,"V128MediaArtwork(series, Modifier.fillMaxSize())","V128MediaArtwork(series, Modifier.fillMaxSize(), ContentScale.Fit)")
    edit(series,"V128MediaArtwork(episode, Modifier.fillMaxSize())","V128MediaArtwork(episode, Modifier.fillMaxSize(), ContentScale.Fit)")
    for file,target in (("V2004PosterLayout.kt", root),("V2004PosterLayoutTest.kt",test),("V2004PosterUiTest.kt",test)):
        dest=target/file
        assert not dest.exists(), "Poster patch already present"
        shutil.copyfile(HERE/file,dest)
    print("Poster artwork complete, separate captions, existing skin/focus preserved.")
if __name__=="__main__":
    apply(Path(sys.argv[1]))
