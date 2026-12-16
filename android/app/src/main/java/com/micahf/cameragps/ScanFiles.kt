package com.micahf.cameragps

import android.content.ContentResolver
import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import android.util.Log
import androidx.exifinterface.media.ExifInterface
import com.micahf.cameragps.db.Frame
import com.micahf.cameragps.db.Roll
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.Closeable
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.time.ZoneId
import java.util.zip.Deflater
import java.util.zip.ZipEntry
import java.util.zip.ZipException
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

private const val TAG = "ScanFiles"

/** Reads film scans the user picked and saves EXIF-tagged copies as a ZIP. */
object ScanFiles {
    /** Where the scans come from. */
    sealed interface Source {
        /** Loose JPEGs, by display name. */
        data class Files(val uris: Map<String, Uri>) : Source

        /** One ZIP, whose scans are named by their path inside it. */
        data class Zip(val uri: Uri) : Source
    }

    /** The scans in [source], and how many other files were left out. */
    data class Listing(val source: Source, val scans: List<String>, val others: Int)

    /** How a save went; [failed] names scans copied untagged because their EXIF couldn't be written. */
    data class Result(val tagged: Int, val unmatched: Int, val failed: List<String> = emptyList())

    /**
     * Finds the scans among [uris]: either one ZIP, or any number of JPEGs.
     * @throws ScanException for any other mix.
     */
    suspend fun list(context: Context, uris: List<Uri>): Listing = withContext(Dispatchers.IO) {
        val resolver = context.contentResolver
        val named = uris.map { displayName(resolver, it) to it }
        val zips = named.filter { (name, uri) ->
            name.endsWith(".zip", ignoreCase = true) || resolver.getType(uri)?.contains("zip") == true
        }
        when {
            zips.isEmpty() -> {
                val taken = mutableSetOf<String>()
                val jpegs = named.filter { ScanTags.isJpeg(it.first) }
                    .associate { (name, uri) -> ScanTags.unique(name, taken) to uri }
                Listing(Source.Files(jpegs), jpegs.keys.toList(), named.size - jpegs.size)
            }
            named.size == 1 -> {
                val uri = zips.single().second
                val (scans, others) = open(resolver, uri).use(::zipScans)
                Listing(Source.Zip(uri), scans, others)
            }
            else -> throw ScanException("Pick one ZIP, or any number of JPEGs")
        }
    }

    /**
     * Writes every scan in [listing] into a new ZIP at [out], tagging those
     * [matches] pairs with a frame. Calls [progress] with the number done.
     */
    suspend fun write(
        context: Context,
        listing: Listing,
        matches: List<ScanTags.Match>,
        roll: Roll,
        out: Uri,
        progress: (Int) -> Unit,
    ): Result = withContext(Dispatchers.IO) {
        val resolver = context.contentResolver
        val byName = matches.associateBy { it.name }
        val stream = resolver.openOutputStream(out) ?: throw ScanException("Couldn't create the ZIP")
        val writer = ScanZipWriter(stream, roll, context.cacheDir)
        writer.use {
            val afterEach = {
                ensureActive()
                progress(writer.tagged + writer.unmatched + writer.failed.size)
            }
            when (val source = listing.source) {
                is Source.Files -> source.uris.forEach { (name, uri) ->
                    val match = byName[name] ?: return@forEach
                    open(resolver, uri).use { writer.add(name, match.frame, it) }
                    afterEach()
                }
                is Source.Zip -> open(resolver, source.uri).use { copyZip(it, writer, byName, afterEach) }
            }
        }
        Result(writer.tagged, writer.unmatched, writer.failed.toList())
    }

    /** The JPEGs in a ZIP, and how many other files it holds; folders and macOS metadata don't count. */
    internal fun zipScans(input: InputStream): Pair<List<String>, Int> = readingZip {
        val zip = ZipInputStream(input)
        val names = generateSequence { zip.nextEntry?.name }.filterNot(ScanTags::skip).distinct().toList()
        val scans = names.filter(ScanTags::isJpeg)
        scans to names.size - scans.size
    }

    /** Copies each entry of the ZIP [input] named in [matches] into [writer], calling [afterEach] after each. */
    internal fun copyZip(
        input: InputStream,
        writer: ScanZipWriter,
        matches: Map<String, ScanTags.Match>,
        afterEach: () -> Unit,
    ) = readingZip {
        // A name repeated in the ZIP is only copied once, as it was only listed once.
        val remaining = matches.toMutableMap()
        val zip = ZipInputStream(input)
        generateSequence { zip.nextEntry }.forEach { entry ->
            val match = remaining.remove(entry.name) ?: return@forEach
            writer.add(match.name, match.frame, zip)
            afterEach()
        }
    }

    private fun open(resolver: ContentResolver, uri: Uri): InputStream =
        resolver.openInputStream(uri) ?: throw ScanException("Couldn't open $uri")

    private fun displayName(resolver: ContentResolver, uri: Uri): String =
        resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
            ?.use { if (it.moveToFirst()) it.getString(0) else null }
            ?: uri.lastPathSegment.orEmpty()

    private inline fun <T> readingZip(block: () -> T): T =
        try {
            block()
        } catch (e: ZipException) {
            throw ScanException("That ZIP can't be read (${e.message})", e)
        } catch (e: IllegalArgumentException) {
            // ZipInputStream throws this for entry names that aren't UTF-8,
            // which is how Windows Explorer stores non-ASCII names.
            throw ScanException("That ZIP has file names this app can't read. Re-zip it on a Mac or with 7-Zip.", e)
        }
}

/** Scans couldn't be read or written; the message is fit to show. */
class ScanException(message: String, cause: Throwable? = null) : IOException(message, cause)

/** Writes scans into a ZIP, tagging each with its frame's EXIF on the way, or copying it untagged if that fails. */
class ScanZipWriter(
    out: OutputStream,
    private val roll: Roll,
    private val tempDir: File,
    private val zone: ZoneId = ZoneId.systemDefault(),
) : Closeable {
    // JPEGs don't compress; storing them keeps saving fast.
    private val zip = ZipOutputStream(out).apply { setLevel(Deflater.NO_COMPRESSION) }
    private val taken = mutableSetOf<String>()
    var tagged = 0
        private set
    var unmatched = 0
        private set
    private val failedNames = mutableListOf<String>()

    /** File names of scans that had a frame but couldn't be tagged, so went in untagged. */
    val failed: List<String> get() = failedNames

    /** Adds the scan [name] read from [data], tagged if it has a [frame], under its file name made unique. */
    fun add(name: String, frame: Frame?, data: InputStream) {
        // ExifInterface rewrites a file, so work on a copy. The copy's name is
        // ours, never the entry's, so no ZIP path can reach outside the cache.
        val original = File.createTempFile("scan", ".jpg", tempDir)
        val copy = if (frame != null) File.createTempFile("tagged", ".jpg", tempDir) else null
        try {
            original.outputStream().use { data.copyTo(it) }
            var source = original
            if (frame != null && copy != null) {
                // Tag a second copy: a failed save can leave its file half-rewritten,
                // and the original then still goes in untouched.
                original.copyTo(copy, overwrite = true)
                try {
                    val exif = ExifInterface(copy.absolutePath)
                    ScanTags.tags(roll, frame, zone).forEach { (tag, value) -> exif.setAttribute(tag, value) }
                    exif.saveAttributes()
                    source = copy
                    tagged++
                } catch (e: IOException) {
                    Log.w(TAG, "couldn't tag ${baseName(name)}", e)
                    failedNames += baseName(name)
                }
            } else {
                unmatched++
            }
            zip.putNextEntry(ZipEntry(ScanTags.unique(baseName(name), taken)))
            source.inputStream().use { it.copyTo(zip) }
            zip.closeEntry()
        } finally {
            original.delete()
            copy?.delete()
        }
    }

    override fun close() = zip.close()
}

/** The file name at the end of a ZIP entry path; Windows-made ZIPs may use backslashes. */
private fun baseName(entry: String): String = entry.substringAfterLast('/').substringAfterLast('\\')
