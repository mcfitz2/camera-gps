package com.micahf.cameragps

import android.content.Context
import android.net.Uri
import android.provider.DocumentsContract
import android.util.Log
import com.micahf.cameragps.db.Roll
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlin.coroutines.cancellation.CancellationException

private const val TAG = "ScanJob"

/** The scan-tagging write, held process-wide so it outlives the screen that started it. */
object ScanJob {
    /** Where the write is. */
    sealed interface State {
        /** Nothing running and nothing to report. */
        data object Idle : State

        /** Writing; [done] of [total] scans so far. */
        data class Running(val done: Int, val total: Int) : State

        /** Finished writing [result]. */
        data class Saved(val result: ScanFiles.Result) : State

        /** Stopped with a [message] fit to show. */
        data class Failed(val message: String) : State
    }

    // Not tied to any activity, so recreating the activity doesn't cancel the write.
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private val state = MutableStateFlow<State>(State.Idle)
    val status: StateFlow<State> = state
    private var job: Job? = null

    /** Writes [listing]'s scans to [out] unless a write is already running. */
    fun start(context: Context, listing: ScanFiles.Listing, matches: List<ScanTags.Match>, roll: Roll, out: Uri) {
        if (job?.isActive == true) return
        val app = context.applicationContext
        val total = listing.scans.size
        state.value = State.Running(0, total)
        job = scope.launch {
            try {
                val result = ScanFiles.write(app, listing, matches, roll, out) { state.value = State.Running(it, total) }
                state.value = State.Saved(result)
            } catch (e: CancellationException) {
                discard(app, out)
                state.value = State.Idle
                throw e
            } catch (e: Exception) {
                Log.w(TAG, "tagging scans", e)
                discard(app, out)
                state.value = State.Failed(e.message ?: "Couldn't save the scans")
            }
        }
    }

    /** Stops a running write; the half-written ZIP is removed. */
    fun cancel() {
        job?.cancel()
    }

    /** Forgets a finished write's outcome. */
    fun clear() {
        if (job?.isActive != true) state.value = State.Idle
    }

    /** Removes a half-written or unused output ZIP. */
    fun discard(context: Context, uri: Uri) {
        runCatching { DocumentsContract.deleteDocument(context.contentResolver, uri) }
            .onFailure { Log.w(TAG, "discard $uri", it) }
    }
}
