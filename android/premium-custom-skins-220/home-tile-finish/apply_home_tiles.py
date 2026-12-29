#!/usr/bin/env python3
"""Add the 2.2.0 home tile finish after the previously verified combined.patch.
Only two home tile functions plus the QA fixture are edited. Strict, unique anchors.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
source=Path(__file__).resolve().parent
ui=root/'app/src/main/java/de/epimediahub/app/ui'
tests=root/'app/src/test/java/de/epimediahub/app/ui'

def replace(text, old, new):
    assert text.count(old)==1, f'Expected unique home tile anchor: {old[:120]!r}, got {text.count(old)}'
    return text.replace(old,new,1)

def normal(text):
    start=text.index('internal fun V083TileCard(')
    prefix, cards=text[:start],text[start:]
    cards=replace(cards,'    val standard=LocalV2150StandardSkin.current\n','    val standard=LocalV2150StandardSkin.current\n    val iconFilter=remember(standard?.accent){standard?.let{v2201HomeIconFilter(it.accent)}}\n    val iconShape=RoundedCornerShape(if (isTv) 17.dp else 13.dp)\n')
    cards=replace(cards,'''            .background(
                Brush.linearGradient(
                    if (standard!=null) {
                        if(focused)listOf(v2200FocusFill(standard,accent),standard.tileEnd.copy(alpha=1f)) else listOf(standard.tileStart,standard.tileEnd)
                    } else if (focused) {
                        listOf(Color(0xBE151A20), Color(0xAC0B1118))
                    } else {
                        listOf(Color(0x9710161D), Color(0x8B0B1016))
                    }
                )
            )''','''            .then(if(standard!=null) Modifier.v2201HomeTileSurface(standard,focused) else Modifier.background(
                Brush.linearGradient(if(focused) listOf(Color(0xBE151A20),Color(0xAC0B1118))
                    else listOf(Color(0x9710161D),Color(0x8B0B1016)))))''')
    cards=replace(cards,'if (focused && standard!=null) v2200FocusInk(standard,accent) else if (focused) Color.White else Color.White.copy(.25f)',
        'if (standard!=null) v2201HomeBorder(standard,focused) else if (focused) Color.White else Color.White.copy(.25f)')
    cards=replace(cards,'''                .fillMaxHeight()
                .width(if (focused) 7.dp else 3.dp)
                .background(if (focused) accent else accent.copy(.52f))''','''                .then(if(standard!=null) Modifier.height(if(compact) 24.dp else 36.dp) else Modifier.fillMaxHeight())
                .width(if (focused) 7.dp else if(standard!=null) 4.dp else 3.dp)
                .background(if (focused) accent else accent.copy(if(standard!=null) .85f else .52f),
                    if(standard!=null) RoundedCornerShape(topEnd=4.dp,bottomEnd=4.dp) else RoundedCornerShape(0.dp))''')
    cards=replace(cards,'''                .background(
                    Color.White.copy(if (focused) .08f else .045f),
                    RoundedCornerShape(if (isTv) 17.dp else 13.dp)
                ),''','''                .then(if(standard!=null) Modifier.v2201HomeIconPlate(standard,focused,iconShape)
                    else Modifier.background(Color.White.copy(if (focused) .08f else .045f),iconShape)),''')
    cards=replace(cards,'''                contentScale = ContentScale.Fit
            )''','''                contentScale = ContentScale.Fit,
                colorFilter = iconFilter
            )''')
    return prefix+cards

def senior(text):
    start=text.index('private fun V1103HomeTile('); end=text.index('\nprivate fun v1103ExpiryColor',start)
    before,card,after=text[:start],text[start:end],text[end:]
    card=replace(card,'private fun V1103HomeTile(','internal fun V1103HomeTile(')
    card=replace(card,'''    Row(modifier.clip(shape).background(androidx.compose.ui.graphics.Brush.linearGradient(
        if(standard!=null) { if(focused)listOf(v2200FocusFill(standard,standard.accent),standard.tileEnd.copy(alpha=1f)) else listOf(standard.tileStart,standard.tileEnd) }
        else if(focused) listOf(Color(0xFF25547C),Color(0xFF1D344E))
        else if(active) listOf(Color(0xFF173C55),Color(0xFF17283D))
        else listOf(Color(0xFF203047),Color(0xFF142133))))
        .border(if(focused)3.dp else 1.dp,if(focused && standard!=null)v2200FocusInk(standard,standard.accent) else if(focused)Color(0xFF88E0FF) else Color(0xFF35465A),shape)''','''    val iconFilter=remember(standard?.accent){standard?.let{v2201HomeIconFilter(it.accent)}}
    Row(modifier.clip(shape).then(if(standard!=null) Modifier.v2201HomeTileSurface(standard,focused)
        else Modifier.background(androidx.compose.ui.graphics.Brush.linearGradient(
            if(focused) listOf(Color(0xFF25547C),Color(0xFF1D344E))
            else if(active) listOf(Color(0xFF173C55),Color(0xFF17283D))
            else listOf(Color(0xFF203047),Color(0xFF142133)))))
        .border(if(focused)3.dp else 1.dp,if(standard!=null)v2201HomeBorder(standard,focused) else if(focused)Color(0xFF88E0FF) else Color(0xFF35465A),shape)''')
    card=replace(card,'''        if(icon!=null) Image(painterResource(icon),null,Modifier.size(if(compact)35.dp else 54.dp),contentScale=ContentScale.Fit)
        else Text(glyph,color=Color(0xFF91DDF9),fontSize=if(compact)30.sp else 44.sp)''','''        if(icon!=null) Image(painterResource(icon),null,Modifier.size(if(compact)35.dp else 54.dp),contentScale=ContentScale.Fit,colorFilter=iconFilter)
        else Text(glyph,color=standard?.accent?:Color(0xFF91DDF9),fontSize=if(compact)30.sp else 44.sp)''')
    return before+card+after

def custom_test(text):
    text=replace(text,'import androidx.compose.ui.Modifier\n','import androidx.compose.ui.Modifier\nimport androidx.compose.ui.focus.FocusRequester\nimport androidx.compose.ui.focus.focusRequester\n')
    text=replace(text,'    private val icons=listOf','    private val subtitles=listOf("Sender · EPG · schneller Wechsel","Kategorien · Details · Resume","Staffeln · Episoden · Resume","Sender · Sendungen · Details","YouTube · integriert · TV optimiert","Sender weltweit · Favoriten · Suche")\n    private val icons=listOf')
    text=replace(text,'        compose.setContent {','        val focus=FocusRequester()\n        compose.setContent {')
    text=replace(text,'''                                        V083TileCard(titles[index],"",icons[index],style.skin.accent,true,false,
                                            Modifier.weight(1f).fillMaxHeight().testTag("customer-tile-$index"),{})''','''                                        V083TileCard(titles[index],subtitles[index],icons[index],style.skin.accent,true,false,
                                            Modifier.weight(1f).fillMaxHeight().testTag("customer-tile-$index")
                                                .then(if(index==1)Modifier.focusRequester(focus) else Modifier),{})''')
    text=replace(text,'        val activity=compose.activity','        compose.runOnIdle { focus.requestFocus() }\n        compose.waitForIdle()\n        compose.onNodeWithTag("customer-tile-1").assertIsFocused()\n        val activity=compose.activity')
    return text

files={ui/'V083Home.kt':normal,ui/'V1100SimpleUi.kt':senior,tests/'V2200CustomSkinUiTest.kt':custom_test}
changes={path:fn(path.read_text()) for path,fn in files.items()}
for dest,name in [(ui/'V2201HomeTileFinish.kt','V2201HomeTileFinish.kt'),(tests/'V2201HomeTileUiTest.kt','V2201HomeTileUiTest.kt')]:
    assert not dest.exists(), f'Unexpected existing file {dest}'
    changes[dest]=(source/name).read_text()
for dest,code in changes.items():
    dest.write_text(code)
print('Premium Home tile overlay applied: 2 production home tile classes + renderer and 2 QA test files; settings unchanged')
