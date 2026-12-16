package com.micahf.cameragps.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.micahf.cameragps.db.FilmCamera
import com.micahf.cameragps.db.FilmDao

/** The camera list offered when loading a roll: add, delete, restore defaults. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CamerasSheet(dao: FilmDao, onDismiss: () -> Unit) {
    val cameras by dao.cameras().collectAsStateWithLifecycle(emptyList())
    var name by remember { mutableStateOf("") }
    val exists = cameras.any { it.name.equals(name.trim(), ignoreCase = true) }
    val add = {
        val camera = FilmCamera(name = name.trim())
        persist { dao.addCamera(camera) }
        name = ""
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        // The list is long enough to fill the screen; keep the handle clear of the status bar.
        modifier = Modifier.statusBarsPadding(),
    ) {
        Row(
            Modifier.fillMaxWidth().padding(start = 24.dp, end = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text("Cameras", style = MaterialTheme.typography.headlineSmall)
            TextButton(onClick = { persist { dao.restoreDefaultCameras() } }) { Text("Restore defaults") }
        }
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            OutlinedTextField(
                name,
                { name = it },
                label = { Text("New camera") },
                singleLine = true,
                isError = exists,
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { if (name.isNotBlank() && !exists) add() }),
                modifier = Modifier.weight(1f),
            )
            FilledTonalButton(onClick = { add() }, enabled = name.isNotBlank() && !exists) { Text("Add") }
        }
        LazyColumn(Modifier.navigationBarsPadding()) {
            items(cameras, key = { it.id }) { camera ->
                ListItem(
                    headlineContent = { Text(camera.name) },
                    trailingContent = {
                        IconButton(onClick = { persist { dao.deleteCamera(camera) } }) {
                            Icon(Icons.Outlined.Delete, "Delete ${camera.name}")
                        }
                    },
                    colors = ListItemDefaults.colors(containerColor = Color.Transparent),
                    modifier = Modifier.padding(horizontal = 8.dp),
                )
            }
        }
    }
}
