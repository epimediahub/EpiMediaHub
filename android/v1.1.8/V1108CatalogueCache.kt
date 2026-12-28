package de.epimediahub.app.ui

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import de.epimediahub.app.model.*
import java.io.File
import java.security.MessageDigest

/** App-private metadata only; replacement is atomic and WAL permits concurrent reads. */
internal class V1108CatalogueCache(context:Context){
    private val app=context.applicationContext
    private val db:SQLiteDatabase by lazy {
        SQLiteDatabase.openDatabase(File(app.noBackupFilesDir,"epi-demand-v1.db").absolutePath,null,
            SQLiteDatabase.CREATE_IF_NECESSARY or SQLiteDatabase.ENABLE_WRITE_AHEAD_LOGGING).apply{
            execSQL("CREATE TABLE IF NOT EXISTS catalog (p TEXT NOT NULL,k TEXT NOT NULL,id TEXT NOT NULL,t TEXT NOT NULL,n TEXT NOT NULL,y TEXT NOT NULL,tm TEXT NOT NULL,cat TEXT NOT NULL,cn TEXT NOT NULL,ext TEXT NOT NULL,adult INTEGER NOT NULL,age INTEGER NOT NULL,PRIMARY KEY(p,k,id))")
            execSQL("CREATE INDEX IF NOT EXISTS catalog_title ON catalog(p,k,t)")
            execSQL("CREATE TABLE IF NOT EXISTS meta (p TEXT NOT NULL,k TEXT NOT NULL,profile TEXT NOT NULL,updated INTEGER NOT NULL,PRIMARY KEY(p,k))")
        }
    }
    companion object {
        const val DAY_MS=86_400_000L
        fun refreshDue(updated:Long,now:Long)=updated<=0L || now<updated || now-updated>=DAY_MS
        fun identity(p:PlaylistProfile):String {
            val value=listOf(p.id,p.type.name,p.server,p.username,p.password,p.originalUrl,p.output).joinToString("\u0000")
            return MessageDigest.getInstance("SHA-256").digest(value.toByteArray(Charsets.UTF_8))
                .joinToString(""){"%02x".format(it.toInt() and 255)}
        }
    }
    fun updated(p:PlaylistProfile,kind:MediaKind):Long =
        db.rawQuery("SELECT updated FROM meta WHERE p=? AND k=?",arrayOf(identity(p),kind.name)).use{
            if(it.moveToFirst())it.getLong(0) else 0L
        }
    /** null: no snapshot; empty list: no matching title. */
    fun find(p:PlaylistProfile,kind:MediaKind,title:String):List<MediaEntry>?{
        if(updated(p,kind)==0L)return null
        return db.rawQuery("SELECT id,n,y,tm,cat,cn,ext,adult,age FROM catalog WHERE p=? AND k=? AND t=?",
            arrayOf(identity(p),kind.name,title)).use{c->
            buildList{
                while(c.moveToNext()){
                    val id=c.getString(0)
                    add(MediaEntry(id,c.getString(1),kind,categoryId=c.getString(4),
                        year=c.getString(2),tmdbId=c.getString(3),categoryName=c.getString(5),
                        extension=c.getString(6),adult=c.getInt(7)!=0,ageRating=c.getInt(8),
                        seriesId=if(kind==MediaKind.SERIES)id else "",sourceProfileId=p.id))
                }
            }
        }
    }
    fun replace(p:PlaylistProfile,kind:MediaKind,entries:List<MediaEntry>,
        categories:Map<String,String>,checkActive:()->Unit):Int{
        if(entries.isEmpty())return 0
        val key=identity(p)
        val database=db
        database.beginTransactionNonExclusive()
        try{
            database.execSQL("DELETE FROM catalog WHERE p=? AND k=?",arrayOf(key,kind.name))
            var count=0
            database.compileStatement("INSERT OR REPLACE INTO catalog(p,k,id,t,n,y,tm,cat,cn,ext,adult,age) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)").use{stmt->
                for(item in entries){
                    checkActive()
                    if(item.kind!=kind || item.id.isBlank() || item.name.isBlank() ||
                        (item.sourceProfileId.isNotBlank() && item.sourceProfileId!=p.id))continue
                    val title=V1104MovieIndex.key(item.name)
                    if(title.length<2)continue
                    val values=listOf(key,kind.name,item.id,title,item.name,item.year,item.tmdbId,
                        item.categoryId,item.categoryName.ifBlank{categories[item.categoryId].orEmpty()},item.extension)
                    stmt.clearBindings()
                    values.forEachIndexed{i,v->stmt.bindString(i+1,v)}
                    stmt.bindLong(11,if(item.adult)1L else 0L)
                    stmt.bindLong(12,item.ageRating.toLong())
                    stmt.executeInsert()
                    count++
                }
            }
            if(count==0)return 0
            checkActive()
            database.execSQL("DELETE FROM catalog WHERE k=? AND p IN (SELECT p FROM meta WHERE profile=? AND k=? AND p<>?)",
                arrayOf(kind.name,p.id,kind.name,key))
            database.execSQL("DELETE FROM meta WHERE profile=? AND k=? AND p<>?",arrayOf(p.id,kind.name,key))
            database.execSQL("INSERT OR REPLACE INTO meta(p,k,profile,updated) VALUES(?,?,?,?)",
                arrayOf(key,kind.name,p.id,System.currentTimeMillis()))
            checkActive()
            database.setTransactionSuccessful()
            return count
        }finally{database.endTransaction()}
    }
}
