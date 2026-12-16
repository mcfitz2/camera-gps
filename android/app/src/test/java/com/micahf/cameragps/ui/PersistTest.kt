package com.micahf.cameragps.ui

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Test

class PersistTest {
    @Test
    fun runsTheWrite() = runBlocking {
        val done = CompletableDeferred<String>()
        persist { done.complete("written") }
        assertEquals("written", withTimeout(5_000) { done.await() })
    }
}
