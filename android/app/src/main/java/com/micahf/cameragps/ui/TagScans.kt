package com.micahf.cameragps.ui

import android.content.Context
import android.net.Uri
import android.provider.DocumentsContract
import android.util.Log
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
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.micahf.cameragps.ScanFiles
import com.micahf.cameragps.ScanTags
import com.micahf.cameragps.db.Frame
import com.micahf.cameragps.db.Roll
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import java.io.IOException
import kotlin.coroutines.cancellation.CancellationException

private const val TAG = "TagScans"

/**
 * Tags film scans with [roll]'s frames: the user picks JPEGs or a ZIP, says
 * which frame the first scan is, and gets EXIF-tagged copies as a new ZIP.
 * The originals are left alone.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TagScans(roll: Roll, frames: List<Frame>, onDone: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var reading by remember { mutableStateOf(false) }
    var listing by remember { mutableStateOf<ScanFiles.Listing?>(null) }
    var first by remember { mutableStateOf("1") }
    var job by remember { mutableStateOf<Job?>(null) }
    var done by remember { mutableIntStateOf(0) }
    var result by remember { mutableStateOf<ScanFiles.Result?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    val found = listing
    val matches = remember(found, first, frames) {
        found?.let { ScanTags.match(it.scans, frames, first.toIntOrNull() ?: 1) }.orEmpty()
    }

    val pick = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (uris.isEmpty()) {
            onDone()
        } else {
            reading = true
            scope.launch {
                try {
                    val scans = ScanFiles.list(context, uris)
                    if (scans.scans.isEmpty()) error = "No JPEG scans there. Only JPEGs can be tagged." else listing = scans
                } catch (e: IOException) {
                    error = e.message ?: "Couldn't read the scans"
                } catch (e: SecurityException) {
                    error = e.message ?: "Couldn't read the scans"
                } finally {
                    reading = false
                }
            }
        }
    }
    val save = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/zip")) { out ->
        if (out != null && found != null) {
            done = 0
            job = scope.launch {
                try {
                    result = ScanFiles.write(context, found, matches, roll, out) { done = it }
                } catch (e: CancellationException) {
                    discard(context, out)
                    throw e
                } catch (e: Exception) {
                    Log.w(TAG, "tagging scans", e)
                    discard(context, out)
                    error = e.message ?: "Couldn't save the scans"
                } finally {
                    job = null
                }
            }
        }
    }
    LaunchedEffect(Unit) { pick.launch(arrayOf("image/jpeg", "application/zip", "application/x-zip-compressed")) }

    val failed = error
    val saved = result
    when {
        reading -> AlertDialog(
            onDismissRequest = {},
            title = { Text("Reading scans") },
            text = { LinearProgressIndicator(Modifier.fillMaxWidth()) },
            confirmButton = {},
        )
        failed != null -> AlertDialog(
            onDismissRequest = onDone,
            title = { Text("Couldn't tag scans") },
            text = { Text(failed) },
            confirmButton = { TextButton(onClick = onDone) { Text("OK") } },
        )
        saved != null -> AlertDialog(
            onDismissRequest = onDone,
            title = { Text("Scans tagged") },
            text = {
                Text(
                    listOfNotNull(
                        "${count(saved.tagged, "scan")} tagged.",
                        if (saved.unmatched > 0) "${count(saved.unmatched, "scan")} copied without tags." else null,
                    ).joinToString(" "),
                )
            },
            confirmButton = { TextButton(onClick = onDone) { Text("Done") } },
        )
        job != null -> {
            val total = found?.scans?.size ?: 1
            AlertDialog(
                onDismissRequest = {},
                title = { Text("Tagging scans") },
                text = {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        LinearProgressIndicator(progress = { done.toFloat() / total }, modifier = Modifier.fillMaxWidth())
                        Text("$done of $total")
                    }
                },
                confirmButton = {},
                dismissButton = { TextButton(onClick = { job?.cancel() }) { Text("Cancel") } },
            )
        }
        found != null -> ModalBottomSheet(
            onDismissRequest = onDone,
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

/** Removes a half-written ZIP. */
private fun discard(context: Context, uri: Uri) {
    runCatching { DocumentsContract.deleteDocument(context.contentResolver, uri) }
        .onFailure { Log.w(TAG, "discard $uri", it) }
}
