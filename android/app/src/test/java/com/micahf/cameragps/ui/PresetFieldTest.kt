package com.micahf.cameragps.ui

import org.junit.Assert.assertEquals
import org.junit.Test

class PresetFieldTest {
    private val iso = listOf(100, 200, 400, 800, 1600, 3200)
    private val exposures = listOf(12, 24, 36)

    @Test
    fun keepsAPrefixThatEqualsAPreset() {
        // On the way to ISO 1000.
        assertEquals("100", otherText("100", 100, iso))
    }

    @Test
    fun keepsANonPresetValueBeingTyped() {
        assertEquals("1000", otherText("1000", 1000, iso))
    }

    @Test
    fun aPresetSetElsewhereClearsTheField() {
        // A stock with ISO 400 was picked while "1000" was typed.
        assertEquals("", otherText("1000", 400, iso))
    }

    @Test
    fun aNonPresetSetElsewhereShows() {
        // Editing a roll of Portra 160, before anything is typed.
        assertEquals("160", otherText("", 160, iso))
    }

    @Test
    fun emptyStaysEmpty() {
        assertEquals("", otherText("", null, iso))
    }

    @Test
    fun aRejectedZeroClears() {
        // "0" was typed, but RollSheet keeps exposures at 36.
        assertEquals("", otherText("0", 36, exposures))
    }
}
