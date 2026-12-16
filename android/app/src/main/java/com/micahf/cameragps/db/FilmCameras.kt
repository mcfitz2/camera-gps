package com.micahf.cameragps.db

import androidx.sqlite.db.SupportSQLiteDatabase

/** The camera list a new install starts with: common film bodies, brand first so EXIF can split out the make. */
object FilmCameras {
    val defaults: List<FilmCamera> = listOf(
        // 35 mm SLRs
        FilmCamera(name = "Canon AE-1 Program"),
        FilmCamera(name = "Canon A-1"),
        FilmCamera(name = "Canon EOS Elan 7"),
        FilmCamera(name = "Canon EOS-1V"),
        FilmCamera(name = "Nikon F3"),
        FilmCamera(name = "Nikon FM2"),
        FilmCamera(name = "Nikon FE2"),
        FilmCamera(name = "Nikon F100"),
        FilmCamera(name = "Pentax K1000"),
        FilmCamera(name = "Pentax MX"),
        FilmCamera(name = "Olympus OM-1"),
        FilmCamera(name = "Olympus OM-2n"),
        FilmCamera(name = "Minolta X-700"),
        // 35 mm rangefinders and compacts
        FilmCamera(name = "Leica M6"),
        FilmCamera(name = "Olympus XA"),
        FilmCamera(name = "Contax T2"),
        // Medium format
        FilmCamera(name = "Mamiya RB67"),
        FilmCamera(name = "Mamiya 7"),
        FilmCamera(name = "Hasselblad 500C/M"),
        FilmCamera(name = "Yashica Mat-124G"),
    )

    /** Adds the defaults, keeping any camera of the same name already listed. */
    fun insertDefaults(db: SupportSQLiteDatabase) {
        for (camera in defaults) {
            db.execSQL("INSERT OR IGNORE INTO camera (name) VALUES (?)", arrayOf<Any?>(camera.name))
        }
    }
}
