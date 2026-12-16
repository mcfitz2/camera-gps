package com.micahf.cameragps

import com.micahf.cameragps.db.Frame
import com.micahf.cameragps.db.Roll

/**
 * What to tell the user about frames just collected from the shutter logger.
 *
 * @property frames "Frame 12" or "Frames 3–5"
 * @property title the notification title, e.g. "Frame 12 · Portra Chicago"
 * @property text the notification text, or null when there's nothing to add
 * @property rollFull the "Roll full" problem text, or null while the roll has room
 */
data class ShotReport(val frames: String, val title: String, val text: String?, val rollFull: String?) {
    companion object {
        /** The report for [added] frames on [roll], stored at [now]; [added] must not be empty. */
        fun of(roll: Roll, added: List<Frame>, now: Long): ShotReport {
            val first = added.first().number
            val last = added.last().number
            val frames = if (first == last) "Frame $last" else "Frames $first–$last"
            val place = added.last().let {
                when {
                    it.lat == null -> "no location"
                    it.approximate -> it.place?.let { p -> "near $p" } ?: "approximate location"
                    else -> it.place ?: it.accuracyM?.let { m -> "±%.0f m".format(m) }
                }
            }
            // addShots stamps a roll it creates with the same time it was given.
            val newRoll = roll.loadedAt == now
            val text = listOfNotNull(place, if (newRoll) "new roll started, rename it in the app" else null)
            val rollFull = if (last >= roll.capacity) {
                "${roll.name} is at frame $last of ${roll.capacity}. Load a new roll in the app."
            } else {
                null
            }
            return ShotReport(frames, "$frames · ${roll.name}", text.joinToString(" · ").ifEmpty { null }, rollFull)
        }
    }
}
