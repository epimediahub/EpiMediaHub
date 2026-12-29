package de.epimediahub.app.data

import de.epimediahub.app.model.EpgItem
import java.util.PriorityQueue
import kotlin.math.abs

/** Retain a bounded near-now window per exact provider ID. A very large
 * channel must never make the entire feed disappear. Read the complete XML
 * document, but only keep useful events, independently of feed order. */
internal class V2140EpgWindow(private val wanted:Set<String>,private val now:Long) {
    init { require(wanted.size <= 50_000) }
    private val perId=(50_000/wanted.size.coerceAtLeast(1)).coerceIn(1,128)
    private fun distance(e:EpgItem):Long = when {
        e.start<=now && now<e.end -> 0
        e.start>now -> e.start-now
        else -> now-e.end
    }
    private val worstFirst=compareByDescending<EpgItem>{distance(it)}.thenByDescending{it.start}.thenByDescending{it.end}.thenByDescending{it.title}
    private val queues=HashMap<String,PriorityQueue<EpgItem>>()
    fun accepts(id:String,start:Long?,end:Long?):Boolean = id in wanted && start!=null && end!=null && end>start &&
        end-start<=7*86400L && end>=now-24*3600 && start<=now+24*3600
    fun offer(id:String,e:EpgItem) {
        if(!accepts(id,e.start,e.end)||e.title.isBlank())return
        val q=queues.getOrPut(id){PriorityQueue(perId,worstFirst)}
        if(q.any{it.start==e.start&&it.end==e.end&&it.title.equals(e.title,true)})return
        if(q.size<perId)q.add(e) else if(worstFirst.compare(e,q.peek())>0){q.poll();q.add(e)}
    }
    fun rows():Map<String,List<EpgItem>> = queues.mapValues{(_,q)->V2113EpgPolicy.distinct(q.toList())}
}
