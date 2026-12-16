package com.micahf.cameragps.db

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34, 36])
class FilmDaoTest {
    private lateinit var db: FilmDb
    private lateinit var dao: FilmDao

    @Before
    fun open() {
        db = Room.inMemoryDatabaseBuilder(ApplicationProvider.getApplicationContext(), FilmDb::class.java)
            .allowMainThreadQueries()
            .build()
        dao = db.film()
    }

    @After
    fun close() = db.close()

    private fun shot(seq: Long, takenAt: Long, bootId: Long = 1) =
        Frame(rollId = 0, number = 0, takenAt = takenAt, deviceBootId = bootId, deviceSeq = seq)

    @Test
    fun addShotsStartsAnUntitledRollWhenNoneIsLoaded() = runBlocking {
        val (roll, added) = dao.addShots(listOf(shot(0, 2_000), shot(1, 1_000)), "Untitled", now = 10)

        assertEquals("Untitled", roll!!.name)
        assertEquals(10L, roll.loadedAt)
        assertEquals(listOf(1, 2), added.map { it.number })
        assertEquals(1_000L, added.single { it.number == 1 }.takenAt)
    }

    @Test
    fun addShotsAppendsToTheLoadedRoll() = runBlocking {
        val rollId = dao.loadRoll(Roll(name = "A", loadedAt = 1))
        dao.addShots(listOf(shot(0, 100), shot(1, 200)), "Untitled", now = 5)
        dao.addShots(listOf(shot(2, 300)), "Untitled", now = 6)

        val frames = dao.framesNow(rollId)
        assertEquals(listOf(1, 2, 3), frames.map { it.number })
        assertTrue(frames.all { it.rollId == rollId })
    }

    @Test
    fun addShotsSkipsShotsAlreadyStored() = runBlocking {
        dao.addShots(listOf(shot(0, 100), shot(1, 200)), "Untitled", now = 5)
        val (_, added) = dao.addShots(listOf(shot(1, 200), shot(2, 300)), "Untitled", now = 5)

        assertEquals(1, added.size)
        assertEquals(2L, added.single().deviceSeq)
        assertEquals(3, added.single().number)

        val (_, addedOtherBoot) = dao.addShots(listOf(shot(0, 100, bootId = 2)), "Untitled", now = 5)
        assertEquals(1, addedOtherBoot.size)
    }

    @Test
    fun duplicateBatchDoesNotStartARoll() = runBlocking {
        val (roll, _) = dao.addShots(listOf(shot(0, 100), shot(1, 200)), "Untitled", now = 5)
        dao.finish(roll!!.id, 50)

        val result = dao.addShots(listOf(shot(0, 100), shot(1, 200)), "Untitled", now = 60)

        assertEquals(null, result.first)
        assertEquals(emptyList<Frame>(), result.second)
        assertEquals(1, dao.rolls().first().size)
    }

    @Test
    fun batchWithOneNewShotStartsARoll() = runBlocking {
        val (roll, _) = dao.addShots(listOf(shot(0, 100), shot(1, 200)), "Untitled", now = 5)
        dao.finish(roll!!.id, 50)

        val (secondRoll, added) = dao.addShots(listOf(shot(1, 200), shot(2, 300)), "Untitled", now = 60)

        assertTrue(secondRoll!!.id != roll.id)
        assertEquals(1, added.size)
        assertEquals(1, added.single().number)
        assertEquals(2L, added.single().deviceSeq)
        assertEquals(2, dao.rolls().first().size)
    }

    @Test
    fun loadRollFinishesTheRollInTheCamera() = runBlocking {
        val a = dao.loadRoll(Roll(name = "A", loadedAt = 1))
        dao.loadRoll(Roll(name = "B", loadedAt = 5))

        assertEquals(5L, dao.rollNow(a)!!.finishedAt)
        assertEquals("B", dao.activeRoll()!!.name)
    }

    @Test
    fun insertBlankMovesLaterFramesUp() = runBlocking {
        val rollId = dao.loadRoll(Roll(name = "A", loadedAt = 1))
        dao.addShots(listOf(shot(0, 100), shot(1, 200), shot(2, 300)), "Untitled", now = 1)
        val oldNumberTwoId = dao.framesNow(rollId).single { it.number == 2 }.id

        dao.insertBlank(rollId, 2)

        val frames = dao.framesNow(rollId)
        assertEquals(listOf(1, 2, 3, 4), frames.map { it.number })
        assertEquals(null, frames.single { it.number == 2 }.takenAt)
        assertEquals(3, frames.single { it.id == oldNumberTwoId }.number)
    }

    @Test
    fun deleteMovesLaterFramesDown() = runBlocking {
        val rollId = dao.loadRoll(Roll(name = "A", loadedAt = 1))
        dao.addShots(listOf(shot(0, 100), shot(1, 200), shot(2, 300)), "Untitled", now = 1)
        val oldNumberThreeId = dao.framesNow(rollId).single { it.number == 3 }.id
        val toDelete = dao.framesNow(rollId).single { it.number == 2 }

        dao.delete(toDelete)

        val frames = dao.framesNow(rollId)
        assertEquals(listOf(1, 2), frames.map { it.number })
        assertEquals(2, frames.single { it.id == oldNumberThreeId }.number)
    }

    @Test
    fun noteEditKeepsPlace() = runBlocking {
        val rollId = dao.loadRoll(Roll(name = "A", loadedAt = 1))
        val (_, added) = dao.addShots(listOf(shot(0, 100)), "Untitled", now = 1)
        val id = added.single().id

        dao.setPlace(listOf(id), "Loop")
        dao.setNote(id, "hi")

        val frame = dao.framesNow(rollId).single()
        assertEquals("Loop", frame.place)
        assertEquals("hi", frame.note)
    }

    @Test
    fun deleteUsesCurrentNumber() = runBlocking {
        val rollId = dao.loadRoll(Roll(name = "A", loadedAt = 1))
        dao.addShots(listOf(shot(0, 100), shot(1, 200), shot(2, 300)), "Untitled", now = 1)
        val stale = dao.framesNow(rollId)[1]

        dao.insertBlank(rollId, 1)
        dao.delete(stale)

        assertEquals(listOf(1, 2, 3), dao.framesNow(rollId).map { it.number })
    }

    @Test
    fun editRollKeepsFinishedAt() = runBlocking {
        val id = dao.loadRoll(Roll(name = "A", loadedAt = 1))
        dao.finish(id, 5L)

        dao.editRoll(id, "New", "HP5", 400, 24, "Nikon F3")

        val roll = dao.rollNow(id)!!
        assertEquals("New", roll.name)
        assertEquals("HP5", roll.stock)
        assertEquals(400, roll.iso)
        assertEquals(24, roll.capacity)
        assertEquals("Nikon F3", roll.camera)
        assertEquals(5L, roll.finishedAt)
    }

    @Test
    fun addStockIgnoresNameInAnyCase() = runBlocking {
        val id = dao.addStock(Stock(name = "Zz Film", iso = 100))
        assertTrue(id > 0)

        val duplicateId = dao.addStock(Stock(name = "zz film", iso = 200))
        assertEquals(-1L, duplicateId)
    }

    @Test
    fun restoreDefaultStocksPutsBackDeletedDefaults() = runBlocking {
        dao.restoreDefaultStocks()
        val toDelete = dao.stocks().first().first { it.name == FilmStocks.defaults.first().name }
        dao.deleteStock(toDelete)

        dao.restoreDefaultStocks()

        assertEquals(FilmStocks.defaults.size, dao.stocks().first().size)
    }

    @Test
    fun addCameraIgnoresNameInAnyCase() = runBlocking {
        assertTrue(dao.addCamera(FilmCamera(name = "Zz Cam")) > 0)
        assertEquals(-1L, dao.addCamera(FilmCamera(name = "zz cam")))
    }

    @Test
    fun restoreDefaultCamerasPutsBackDeletedDefaults() = runBlocking {
        dao.restoreDefaultCameras()
        val toDelete = dao.cameras().first().first { it.name == FilmCameras.defaults.first().name }
        dao.deleteCamera(toDelete)

        dao.restoreDefaultCameras()

        assertEquals(FilmCameras.defaults.size, dao.cameras().first().size)
    }

    @Test
    fun camerasListTheMostRecentlyLoadedFirst() = runBlocking {
        dao.restoreDefaultCameras()
        dao.loadRoll(Roll(name = "A", camera = "Nikon F3", loadedAt = 1))
        dao.loadRoll(Roll(name = "B", camera = "Leica M6", loadedAt = 2))

        assertEquals(listOf("Leica M6", "Nikon F3"), dao.cameras().first().take(2).map { it.name })
    }
}
