package com.micahf.cameragps.ui

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.micahf.cameragps.ScanFiles
import com.micahf.cameragps.ScanJob
import com.micahf.cameragps.ScanTags
import com.micahf.cameragps.db.Frame
import com.micahf.cameragps.db.Roll
import java.io.IOException

/**
 * Tags film scans with [roll]'s frames: the user picks JPEGs or a ZIP, says
 * which frame the first scan is, and gets EXIF-tagged copies as a new ZIP.
 * The originals are left alone.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TagScans(roll: Roll, frames: List<Frame>, onDone: () -> Unit) {
    val context = LocalContext.current
    // Saveable, so the flow picks up where it was after the activity is recreated.
    var asked by rememberSaveable { mutableStateOf(false) }
    var picked by rememberSaveable { mutableStateOf("") } // URIs, one per line; Uri itself can't be saved
    var first by rememberSaveable { mutableStateOf("1") }
    var pendingOut by rememberSaveable { mutableStateOf<String?>(null) }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    // Re-read from `picked` after recreation rather than saved.
    var listing by remember { mutableStateOf<ScanFiles.Listing?>(null) }
    var reading by remember { mutableStateOf(false) }
    val writing by ScanJob.status.collectAsStateWithLifecycle()
    val found = listing
    val matches = remember(found, first, frames) {
        found?.let { ScanTags.match(it.scans, frames, first.toIntOrNull() ?: 1) }.orEmpty()
    }
    val finish = {
        ScanJob.clear()
        onDone()
    }

    val pick = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (uris.isEmpty()) finish() else picked = uris.joinToString("\n")
    }
    val save = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/zip")) { out ->
        // Held until the scans are read and the frames are loaded, which after recreation can be a moment later.
        if (out != null) pendingOut = out.toString()
    }
    LaunchedEffect(Unit) {
        if (!asked) {
            asked = true
            ScanJob.clear()
            pick.launch(arrayOf("image/jpeg", "application/zip", "application/x-zip-compressed"))
        }
    }
    LaunchedEffect(picked) {
        if (picked.isEmpty() || listing != null || error != null) return@LaunchedEffect
        reading = true
        try {
            val scans = ScanFiles.list(context, picked.lines().map(Uri::parse))
            if (scans.scans.isEmpty()) error = "No JPEG scans there. Only JPEGs can be tagged." else listing = scans
        } catch (e: IOException) {
            error = e.message ?: "Couldn't read the scans"
        } catch (e: SecurityException) {
            error = e.message ?: "Couldn't read the scans"
        } finally {
            reading = false
        }
    }
    LaunchedEffect(found, pendingOut, frames, error) {
        val out = pendingOut ?: return@LaunchedEffect
        if (error != null) {
            // The scans couldn't be read, so the file the save dialog made will stay empty.
            ScanJob.discard(context, Uri.parse(out))
            pendingOut = null
            return@LaunchedEffect
        }
        if (found == null || frames.isEmpty()) return@LaunchedEffect
        pendingOut = null
        ScanJob.start(context, found, matches, roll, Uri.parse(out))
    }

    val failed = error
    val state = writing
    when {
        reading -> AlertDialog(
            onDismissRequest = {},
            title = { Text("Reading scans") },
            text = { LinearProgressIndicator(Modifier.fillMaxWidth()) },
            confirmButton = {},
        )
        failed != null -> AlertDialog(
            onDismissRequest = finish,
            title = { Text("Couldn't tag scans") },
            text = { Text(failed) },
            confirmButton = { TextButton(onClick = finish) { Text("OK") } },
        )
        state is ScanJob.State.Failed -> AlertDialog(
            onDismissRequest = finish,
            title = { Text("Couldn't tag scans") },
            text = { Text(state.message) },
            confirmButton = { TextButton(onClick = finish) { Text("OK") } },
        )
        state is ScanJob.State.Saved -> AlertDialog(
            onDismissRequest = finish,
            title = { Text("Scans tagged") },
            text = {
                Text(
                    listOfNotNull(
                        "${count(state.result.tagged, "scan")} tagged.",
                        if (state.result.unmatched > 0) "${count(state.result.unmatched, "scan")} copied without tags." else null,
                        state.result.failed.takeIf { it.isNotEmpty() }?.let { names ->
                            val shown = names.take(5).joinToString(", ")
                            val more = if (names.size > 5) " and ${names.size - 5} more" else ""
                            "Couldn't tag $shown$more, so ${if (names.size == 1) "it was" else "they were"} copied as they are."
                        },
                    ).joinToString(" "),
                )
            },
            confirmButton = { TextButton(onClick = finish) { Text("Done") } },
        )
        state is ScanJob.State.Running -> AlertDialog(
            onDismissRequest = {},
            title = { Text("Tagging scans") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    LinearProgressIndicator(
                        progress = { state.done.toFloat() / state.total.coerceAtLeast(1) },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Text("${state.done} of ${state.total}")
                }
            },
            confirmButton = {},
            dismissButton = { TextButton(onClick = ScanJob::cancel) { Text("Cancel") } },
        )
        found != null -> ModalBottomSheet(
            onDismissRequest = finish,
            sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        ) {
            Column(
                Modifier.navigationBarsPadding().padding(horizontal = 24.dp).padding(bottom = 16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text("Tag scans", style = MaterialTheme.typography.headlineSmall)
                Text(
                    listOfNotNull(
                        count(found.scans.size, "JPEG scan"),
                        if (found.others > 0) "${count(found.others, "other file")} skipped" else null,
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                OutlinedTextField(
                    first,
                    { first = it.filter(Char::isDigit).take(3) },
                    label = { Text("First scan is frame") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    modifier = Modifier.fillMaxWidth(),
                )
                Text(lineUp(matches), style = MaterialTheme.typography.bodyMedium)
                Text(
                    "Your originals aren't changed: tagged copies are saved as a new ZIP.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Button(
                    onClick = { save.launch("${roll.name} scans.zip") },
                    enabled = matches.any { it.frame != null },
                    modifier = Modifier.align(Alignment.End),
                ) { Text("Tag and save") }
            }
        }
    }
}

/** How scans line up with frames, e.g. "scan1.jpg is frame 1, through scan36.jpg as frame 36." */
private fun lineUp(matches: List<ScanTags.Match>): String {
    val framed = matches.filter { it.frame != null }
    if (framed.isEmpty()) return "No scan lines up with a frame. Check the first frame number."
    val first = framed.first()
    val last = framed.last()
    val untagged = matches.size - framed.size
    return listOfNotNull(
        if (first == last) {
            "${first.name.substringAfterLast('/')} is frame ${first.frame!!.number}."
        } else {
            "${first.name.substringAfterLast('/')} is frame ${first.frame!!.number}, " +
                "through ${last.name.substringAfterLast('/')} as frame ${last.frame!!.number}."
        },
        if (untagged > 0) "${count(untagged, "scan")} with no frame will be copied without tags." else null,
    ).joinToString(" ")
}

private fun count(n: Int, noun: String) = if (n == 1) "1 $noun" else "$n ${noun}s"
