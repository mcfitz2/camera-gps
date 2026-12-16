package com.micahf.cameragps.ui

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

// No screen owns this, so closing a screen can't cancel a write it started.
// Room's suspend DAO calls move to Room's own executor, so the dispatcher here
// only has to start them.
private val writes = CoroutineScope(SupervisorJob() + Dispatchers.Default)

/** Runs a database write to the end, even if the screen that asked for it closes first. */
internal fun persist(block: suspend () -> Unit) {
    writes.launch { block() }
}
