#!/usr/bin/env python3
"""TV shelf actual viewport and focus regression overlay on the tested 2.0.4 source."""
from pathlib import Path
import shutil
import sys
HERE = Path(__file__).resolve().parent

def edit(p, old, new):
    s = p.read_text()
    assert s.count(old) == 1, f"Unexpected {p.name} anchor: {old[:90]}"
    p.write_text(s.replace(old, new, 1))

def apply(project):
    root = project / "app/src/main/java/de/epimediahub/app/ui"
    test = project / "app/src/test/java/de/epimediahub/app/ui"
    hub = root / "V060CinematicHub.kt"
    edit(hub, "import androidx.compose.foundation.BorderStroke\n",
         "import androidx.compose.foundation.BorderStroke\nimport androidx.compose.foundation.ExperimentalFoundationApi\nimport androidx.compose.foundation.focusGroup\nimport androidx.compose.foundation.relocation.BringIntoViewRequester\nimport androidx.compose.foundation.relocation.bringIntoViewRequester\n")
    edit(hub, """                val v197PreviewHeight = if (isTv) V197Layout.previewHeight(v197Height).dp else 0.dp
                val v196PosterBudget = V197Layout.posterHeight(v197Height).dp""",
         """                val v197PreviewHeight = if (isTv) V2005ShelfLayout.previewHeight(
                    maxHeight.value, V197Layout.previewHeight(v197Height).toFloat(),
                    LocalDensity.current.fontScale).dp else 0.dp""")
    edit(hub, """                CompositionLocalProvider(LocalV196PosterHeight provides v196PosterBudget) {
                LazyColumn(
                    modifier = Modifier.weight(1f).fillMaxWidth().then(
                        if (isTv) Modifier.background(if (LocalV1101SeniorSkin.current) V1100Bg else Color(0xE6080B10)) else Modifier
                    ),
                    state = contentState,
                    contentPadding = PaddingValues(bottom = 34.dp),
                    verticalArrangement = Arrangement.spacedBy(if (isTv) 21.dp else 15.dp)
                ) {""",
         """                V2005ShelfViewport(
                    isTv = isTv,
                    state = contentState,
                    modifier = Modifier.weight(1f).fillMaxWidth().then(
                        if (isTv) Modifier.background(if (LocalV1101SeniorSkin.current) V1100Bg else Color(0xE6080B10)) else Modifier
                    )
                ) {""")
    edit(hub, """                }
                }
                }
                }
            }
        }
    }
    if (v195OptionsOpen)""",
         """                }
                }
                }
            }
        }
    }
    if (v195OptionsOpen)""")
    edit(hub, "@Composable\nprivate fun V060PosterRow(", "@OptIn(ExperimentalFoundationApi::class)\n@Composable\ninternal fun V060PosterRow(")
    edit(hub, """    val rowState = v111RememberLazyListState(rowKey)
    Column(Modifier.fillMaxWidth()) {""",
         """    val rowState = v111RememberLazyListState(rowKey)
    val bringRow = remember(rowKey) { BringIntoViewRequester() }
    var rowFocused by remember(rowKey) { mutableStateOf(false) }
    LaunchedEffect(isTv, rowFocused) {
        if (isTv && rowFocused) {
            // Let the LazyRow's focused card finish placement first; then
            // scroll the whole shelf, including the heading and rating.
            withFrameNanos { }
            bringRow.bringIntoView()
        }
    }
    Column(Modifier.fillMaxWidth().testTag("v2005-shelf-row-$title").then(
        if (isTv) Modifier.bringIntoViewRequester(bringRow)
            .onFocusChanged { rowFocused = it.hasFocus }.focusGroup() else Modifier
    )) {""")
    edit(hub, "vertical = if (isTv) 5.dp else 9.dp),", "vertical = if (isTv) V2005ShelfLayout.rowPadding.dp else 9.dp),")
    edit(hub, "scaleX = 1f + .025f * progress; scaleY = scaleX",
         "scaleX = if (isTv) 1f else 1f + .025f * progress; scaleY = scaleX")
    for file,target in (("V2005ShelfLayout.kt", root), ("V2005ShelfLayoutTest.kt", test), ("V2005ShelfUiTest.kt", test)):
        dest = target / file
        assert not dest.exists(), f"Already patched: {dest}"
        shutil.copyfile(HERE / file, dest)
    print("TV shelf measured inside weighted viewport, complete focused row, overscan inset; mobile layout preserved.")

if __name__ == "__main__":
    apply(Path(sys.argv[1]))
