package com.micahf.cameragps.db

import androidx.room.Dao
import androidx.room.Delete
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
abstract class FilmDao {
    @Query(
        """SELECT roll.*, (SELECT COUNT(*) FROM frame WHERE frame.rollId = roll.id) AS frames
           FROM roll ORDER BY loadedAt DESC, id DESC""",
    )
    abstract fun rolls(): Flow<List<RollSummary>>

    @Query("SELECT * FROM roll WHERE id = :id")
    abstract fun roll(id: Long): Flow<Roll?>

    @Query("SELECT * FROM frame WHERE rollId = :rollId ORDER BY number")
    abstract fun frames(rollId: Long): Flow<List<Frame>>

    /** The stock list, most recently loaded first, then alphabetically. */
    @Query(
        """SELECT stock.* FROM stock LEFT JOIN roll ON roll.stock = stock.name
           GROUP BY stock.id
           ORDER BY MAX(roll.loadedAt) IS NULL, MAX(roll.loadedAt) DESC, stock.name""",
    )
    abstract fun stocks(): Flow<List<Stock>>

    /** Adds [stock] to the list unless one with that name is already there. */
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    abstract suspend fun addStock(stock: Stock): Long

    @Delete
    abstract suspend fun deleteStock(stock: Stock)

    /** Puts back any default stocks that were deleted. */
    @Transaction
    open suspend fun restoreDefaultStocks() {
        FilmStocks.defaults.forEach { addStock(it) }
    }

    /** The camera list, most recently loaded first, then alphabetically. */
    @Query(
        """SELECT camera.* FROM camera LEFT JOIN roll ON roll.camera = camera.name
           GROUP BY camera.id
           ORDER BY MAX(roll.loadedAt) IS NULL, MAX(roll.loadedAt) DESC, camera.name""",
    )
    abstract fun cameras(): Flow<List<FilmCamera>>

    /** Adds [camera] to the list unless one with that name is already there. */
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    abstract suspend fun addCamera(camera: FilmCamera): Long

    @Delete
    abstract suspend fun deleteCamera(camera: FilmCamera)

    /** Puts back any default cameras that were deleted. */
    @Transaction
    open suspend fun restoreDefaultCameras() {
        FilmCameras.defaults.forEach { addCamera(it) }
    }

    @Query("UPDATE frame SET place = :place WHERE id IN (:ids)")
    abstract suspend fun setPlace(ids: List<Long>, place: String)

    @Query("UPDATE frame SET note = :note WHERE id = :id")
    abstract suspend fun setNote(id: Long, note: String?)

    /** Changes what the user edits on a roll, leaving when it was loaded and finished alone. */
    @Query(
        "UPDATE roll SET name = :name, stock = :stock, iso = :iso, capacity = :capacity, camera = :camera WHERE id = :id",
    )
    abstract suspend fun editRoll(id: Long, name: String, stock: String?, iso: Int?, capacity: Int, camera: String?)

    @Query("SELECT * FROM frame WHERE id = :id")
    protected abstract suspend fun frameNow(id: Long): Frame?

    @Query("SELECT * FROM frame WHERE rollId = :rollId ORDER BY number")
    abstract suspend fun framesNow(rollId: Long): List<Frame>

    @Query("SELECT * FROM roll WHERE id = :id")
    abstract suspend fun rollNow(id: Long): Roll?

    /** The roll in the camera: the newest one not yet finished. */
    @Query("SELECT * FROM roll WHERE finishedAt IS NULL ORDER BY loadedAt DESC, id DESC LIMIT 1")
    abstract suspend fun activeRoll(): Roll?

    @Insert
    abstract suspend fun insert(roll: Roll): Long

    @Update
    abstract suspend fun update(roll: Roll)

    /** Deletes the roll and its frames. */
    @Delete
    abstract suspend fun delete(roll: Roll)

    @Insert
    abstract suspend fun insert(frame: Frame): Long

    @Update
    abstract suspend fun update(frame: Frame)

    @Delete
    protected abstract suspend fun deleteRow(frame: Frame)

    @Query("SELECT COUNT(*) FROM frame WHERE rollId = :rollId")
    abstract suspend fun frameCount(rollId: Long): Int

    @Query("SELECT EXISTS(SELECT 1 FROM frame WHERE deviceBootId = :bootId AND deviceSeq = :seq)")
    protected abstract suspend fun hasShot(bootId: Long, seq: Long): Boolean

    @Query("SELECT COALESCE(MAX(number), 0) FROM frame WHERE rollId = :rollId")
    protected abstract suspend fun lastNumber(rollId: Long): Int

    @Query("UPDATE frame SET number = number + :by WHERE rollId = :rollId AND number >= :from")
    protected abstract suspend fun shift(rollId: Long, from: Int, by: Int)

    /** Takes the roll out of the camera; new shots start an untitled roll. */
    @Query("UPDATE roll SET finishedAt = :at WHERE id = :id")
    abstract suspend fun finish(id: Long, at: Long)

    @Query("UPDATE roll SET finishedAt = :at WHERE finishedAt IS NULL")
    protected abstract suspend fun finishAll(at: Long)

    /**
     * Stores shots from the device as the next frames of the roll in the
     * camera, skipping ones already stored. Starts a roll if none is loaded
     * and at least one shot is new.
     *
     * @return the roll (null if nothing was new and no roll is loaded) and the frames added.
     */
    @Transaction
    open suspend fun addShots(shots: List<Frame>, untitledName: String, now: Long): Pair<Roll?, List<Frame>> {
        val fresh = shots.filter { hasShot(it.deviceBootId!!, it.deviceSeq!!).not() }
        if (fresh.isEmpty()) return activeRoll() to emptyList()
        val roll = activeRoll() ?: Roll(name = untitledName, loadedAt = now).let { it.copy(id = insert(it)) }
        var number = lastNumber(roll.id)
        val added = fresh
            .sortedBy { it.takenAt }
            .map { shot ->
                val frame = shot.copy(rollId = roll.id, number = ++number)
                frame.copy(id = insert(frame))
            }
        return roll to added
    }

    /** Finishes the loaded roll (if any) and loads [roll]. */
    @Transaction
    open suspend fun loadRoll(roll: Roll): Long {
        finishAll(roll.loadedAt)
        return insert(roll)
    }

    /** Inserts an empty frame at [number], moving later frames up one. */
    @Transaction
    open suspend fun insertBlank(rollId: Long, number: Int) {
        shift(rollId, number, 1)
        insert(Frame(rollId = rollId, number = number, takenAt = null))
    }

    /** Deletes a frame, moving later frames down one. Uses its number now, not when [frame] was read. */
    @Transaction
    open suspend fun delete(frame: Frame) {
        val current = frameNow(frame.id) ?: return
        deleteRow(current)
        shift(current.rollId, current.number + 1, -1)
    }
}
