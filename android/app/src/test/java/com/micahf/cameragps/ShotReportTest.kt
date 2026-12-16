package com.micahf.cameragps

import com.micahf.cameragps.db.Frame
import com.micahf.cameragps.db.Roll
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ShotReportTest {
    private val roll = Roll(id = 1, name = "Portra Chicago", capacity = 36, loadedAt = 1_000)

    private fun frame(
        number: Int,
        lat: Double? = 41.9,
        place: String? = null,
        accuracyM: Float? = null,
        approximate: Boolean = false,
    ) = Frame(
        rollId = 1, number = number, takenAt = 0, lat = lat, lon = lat?.let { -87.6 },
        accuracyM = accuracyM, place = place, approximate = approximate,
    )

    private fun report(vararg added: Frame, now: Long = 2_000) = ShotReport.of(roll, added.toList(), now)

    @Test
    fun oneFrame() {
        val r = report(frame(12, place = "Loop"))
        assertEquals("Frame 12", r.frames)
        assertEquals("Frame 12 · Portra Chicago", r.title)
        assertEquals("Loop", r.text)
    }

    @Test
    fun severalFrames() {
        assertEquals("Frames 3–5", report(frame(3), frame(4), frame(5, place = "Loop")).frames)
    }

    @Test
    fun noLocation() = assertEquals("no location", report(frame(1, lat = null)).text)

    @Test
    fun approximateNamed() = assertEquals("near Loop", report(frame(1, place = "Loop", approximate = true)).text)

    @Test
    fun approximateUnnamed() = assertEquals("approximate location", report(frame(1, approximate = true)).text)

    @Test
    fun exactUnnamedShowsAccuracy() = assertEquals("±6 m", report(frame(1, accuracyM = 6f)).text)

    @Test
    fun exactWithNothingToSayHasNoText() = assertNull(report(frame(1)).text)

    @Test
    fun placeComesFromLastFrame() = assertEquals("B", report(frame(1, place = "A"), frame(2, place = "B")).text)

    @Test
    fun newRollIsMentioned() = assertEquals(
        "Loop · new roll started, rename it in the app",
        report(frame(1, place = "Loop"), now = 1_000).text,
    )

    @Test
    fun newRollAloneStillHasText() =
        assertEquals("new roll started, rename it in the app", report(frame(1), now = 1_000).text)

    @Test
    fun notFullBelowCapacity() = assertNull(report(frame(35)).rollFull)

    @Test
    fun fullAtCapacity() = assertEquals(
        "Portra Chicago is at frame 36 of 36. Load a new roll in the app.",
        report(frame(36)).rollFull,
    )

    @Test
    fun fullPastCapacity() = assertEquals(
        "Portra Chicago is at frame 37 of 36. Load a new roll in the app.",
        report(frame(37)).rollFull,
    )
}
