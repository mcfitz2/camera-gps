package com.micahf.cameragps

import androidx.exifinterface.media.ExifInterface
import com.micahf.cameragps.db.Frame
import com.micahf.cameragps.db.Roll
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.ByteArrayOutputStream
import java.io.File
import java.nio.charset.Charset
import java.time.ZoneId
import java.util.Base64
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34, 36])
class ScanFilesTest {
    @get:Rule
    val temp = TemporaryFolder()

    private val zone = ZoneId.of("America/Chicago")
    private val roll = Roll(id = 1, name = "Portra, Chicago", stock = "Portra 400", iso = 400, loadedAt = 0)
    private val frames = listOf(
        Frame(
            rollId = 1, number = 1, takenAt = 1_790_209_346_000, lat = 41.8781, lon = -87.6298,
            accuracyM = 6f, altM = 181.04, place = "Loop",
        ),
        Frame(rollId = 1, number = 2, takenAt = null),
    )

    /** A ZIP holding [names]: JPEG names get the test JPEG, others their own name as text. */
    private fun zip(vararg names: String): ByteArray = ByteArrayOutputStream().also { out ->
        ZipOutputStream(out).use { zip ->
            names.forEach { name ->
                zip.putNextEntry(ZipEntry(name))
                if (!name.endsWith("/")) zip.write(if (ScanTags.isJpeg(name)) JPEG else name.toByteArray())
                zip.closeEntry()
            }
        }
    }.toByteArray()

    /** Each entry of a ZIP, in order, extracted to a file. */
    private fun unzip(bytes: ByteArray): Map<String, File> {
        val dir = temp.newFolder()
        val files = linkedMapOf<String, File>()
        ZipInputStream(bytes.inputStream()).use { zip ->
            generateSequence { zip.nextEntry }.forEach { entry ->
                files[entry.name] = File(dir, "${files.size}.jpg").apply { writeBytes(zip.readBytes()) }
            }
        }
        return files
    }

    /** Runs [input] through the writer as the app does, returning the output ZIP's files. */
    private fun tag(input: ByteArray, firstFrame: Int = 1): Map<String, File> {
        val (scans, _) = ScanFiles.zipScans(input.inputStream())
        val matches = ScanTags.match(scans, frames, firstFrame).associateBy { it.name }
        val out = ByteArrayOutputStream()
        ScanZipWriter(out, roll, temp.newFolder(), zone).use { ScanFiles.copyZip(input.inputStream(), it, matches) {} }
        return unzip(out.toByteArray())
    }

    @Test
    fun listsTheJpegsInAZip() {
        val (scans, others) = ScanFiles.zipScans(
            zip("roll/", "roll/b.jpg", "roll/a.jpg", "__MACOSX/roll/._a.jpg", "notes.txt").inputStream(),
        )
        assertEquals(listOf("roll/b.jpg", "roll/a.jpg"), scans)
        assertEquals(1, others)
    }

    @Test
    fun somethingElseHasNoScans() {
        assertEquals(emptyList<String>() to 0, ScanFiles.zipScans("not a zip".byteInputStream()))
    }

    @Test
    fun tagsScansByFrame() {
        val input = zip("roll/b.jpg", "roll/a.jpg", "roll/c.jpg", "notes.txt")
        val (scans, _) = ScanFiles.zipScans(input.inputStream())
        val matches = ScanTags.match(scans, frames, 1).associateBy { it.name }
        val out = ByteArrayOutputStream()
        var steps = 0
        val writer = ScanZipWriter(out, roll, temp.newFolder(), zone)
        writer.use { ScanFiles.copyZip(input.inputStream(), it, matches) { steps++ } }
        assertEquals(2, writer.tagged)
        assertEquals(1, writer.unmatched)
        assertEquals(3, steps)

        val files = unzip(out.toByteArray())
        // Output keeps the ZIP's order and drops the folder.
        assertEquals(listOf("b.jpg", "a.jpg", "c.jpg"), files.keys.toList())
        val a = ExifInterface(files.getValue("a.jpg").absolutePath)
        assertEquals("41/1,52/1,411600/10000", a.getAttribute(ExifInterface.TAG_GPS_LATITUDE))
        assertEquals("W", a.getAttribute(ExifInterface.TAG_GPS_LONGITUDE_REF))
        assertEquals("2026:09:23 19:22:26", a.getAttribute(ExifInterface.TAG_DATETIME_ORIGINAL))
        assertEquals("-05:00", a.getAttribute(ExifInterface.TAG_OFFSET_TIME_ORIGINAL))
        val b = ExifInterface(files.getValue("b.jpg").absolutePath)
        assertEquals("Portra, Chicago / frame 2 / Portra 400", b.getAttribute(ExifInterface.TAG_IMAGE_DESCRIPTION))
        assertNull(b.getAttribute(ExifInterface.TAG_GPS_LATITUDE))
        // Past the last frame: copied, untouched.
        val c = ExifInterface(files.getValue("c.jpg").absolutePath)
        assertNull(c.getAttribute(ExifInterface.TAG_IMAGE_DESCRIPTION))
    }

    @Test
    fun sameNameInTwoFoldersIsKeptTwice() {
        val files = tag(zip("r1/a.jpg", "r2/a.jpg"))
        assertEquals(listOf("a.jpg", "a (2).jpg"), files.keys.toList())
    }

    @Test
    fun backslashesCountAsFolders() {
        val files = tag(zip("roll\\a.jpg", "..\\..\\b.jpg"))
        assertEquals(listOf("a.jpg", "b.jpg"), files.keys.toList())
    }

    @Test
    fun scanThatCantBeTaggedIsCopiedUntagged() {
        val out = ByteArrayOutputStream()
        val writer = ScanZipWriter(out, roll, temp.newFolder(), zone)
        writer.use {
            it.add("roll/x.jpg", frames[0], "not a jpeg".byteInputStream())
            it.add("roll/a.jpg", frames[0], JPEG.inputStream())
        }
        assertEquals(1, writer.tagged)
        assertEquals(listOf("x.jpg"), writer.failed)
        val files = unzip(out.toByteArray())
        assertEquals(listOf("x.jpg", "a.jpg"), files.keys.toList())
        // The bad scan is copied byte for byte.
        assertEquals("not a jpeg", files.getValue("x.jpg").readText())
    }

    @Test
    fun zipWithNamesThatArentUtf8Fails() {
        // Windows Explorer writes non-ASCII names in CP437 without the UTF-8 flag.
        val input = ByteArrayOutputStream().also { out ->
            ZipOutputStream(out, Charset.forName("IBM437")).use { zip ->
                zip.putNextEntry(ZipEntry("café.jpg"))
                zip.write(JPEG)
                zip.closeEntry()
            }
        }.toByteArray()
        assertThrows(ScanException::class.java) { ScanFiles.zipScans(input.inputStream()) }
    }

    private companion object {
        /** An 8×8 JPEG with a small Exif block, made with macOS `sips`. */
        val JPEG: ByteArray = Base64.getMimeDecoder().decode(
            """
            /9j/4AAQSkZJRgABAQAASABIAAD/4QBMRXhpZgAATU0AKgAAAAgAAYdpAAQAAAABAAAAGgAAAAAA
            A6ABAAMAAAABAAEAAKACAAQAAAABAAAACKADAAQAAAABAAAACAAAAAD/7QA4UGhvdG9zaG9wIDMu
            MAA4QklNBAQAAAAAAAA4QklNBCUAAAAAABDUHYzZjwCyBOmACZjs+EJ+/8AAEQgACAAIAwEiAAIR
            AQMRAf/EAB8AAAEFAQEBAQEBAAAAAAAAAAABAgMEBQYHCAkKC//EALUQAAIBAwMCBAMFBQQEAAAB
            fQECAwAEEQUSITFBBhNRYQcicRQygZGhCCNCscEVUtHwJDNicoIJChYXGBkaJSYnKCkqNDU2Nzg5
            OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6g4SFhoeIiYqSk5SVlpeYmZqio6Slpqeo
            qaqys7S1tre4ubrCw8TFxsfIycrS09TV1tfY2drh4uPk5ebn6Onq8fLz9PX29/j5+v/EAB8BAAMB
            AQEBAQEBAQEAAAAAAAABAgMEBQYHCAkKC//EALURAAIBAgQEAwQHBQQEAAECdwABAgMRBAUhMQYS
            QVEHYXETIjKBCBRCkaGxwQkjM1LwFWJy0QoWJDThJfEXGBkaJicoKSo1Njc4OTpDREVGR0hJSlNU
            VVZXWFlaY2RlZmdoaWpzdHV2d3h5eoKDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5
            usLDxMXGx8jJytLT1NXW19jZ2uLj5OXm5+jp6vLz9PX29/j5+v/bAEMAGxsbGxsbLxsbL0IvLy9C
            WUJCQkJZcFlZWVlZcIhwcHBwcHCIiIiIiIiIiKOjo6Ojo76+vr6+1dXV1dXV1dXV1f/bAEMBISMj
            NjI2XTIyXd+XfJff39/f39/f39/f39/f39/f39/f39/f39/f39/f39/f39/f39/f39/f39/f39/f
            39/f3//dAAQAAf/aAAwDAQACEQMRAD8AKKKKAP/Z
            """,
        )
    }
}
