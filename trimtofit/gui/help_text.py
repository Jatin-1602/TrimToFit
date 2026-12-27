"""All help wording in one place: screen guides, hover tips, shortcuts, troubleshooting."""

SCREENS = {
    "trim": {
        "title": "Trim",
        "summary": "Cut parts out of a song or recording, add effects, then save.",
        "steps": [
            "Click Select Audio / Video and pick a file. Its waveform appears.",
            "Drag across the waveform to select a part. Drag a selection's edges to adjust it, "
            "or drag its middle to move it. Right-click a selection to delete it.",
            "Choose what happens to the selections: Remove selections cuts them out, "
            "Keep only selections keeps just them.",
            "Optional: open the Effects tab for volume, fades, noise reduction and more.",
            "Click Preview Result to hear the result, then Save As to save it.",
        ],
        "tips": [
            "Find silence selects pauses for you. Remove them to tighten a talk or podcast.",
            "Split evenly plus Export parts saves equal pieces as separate files.",
            "Type exact times such as 1:02.250 in the boxes below the waveform.",
            "Without any selections, Save As applies only the effects to the whole file.",
            "Ctrl+Z undoes any change to the selections.",
        ],
    },
    "speed": {
        "title": "Speed",
        "summary": "Make audio faster or slower without changing its pitch.",
        "steps": ["Select a file.", "Move the slider (0.5x is half speed, 2x is double).",
                  "Choose the format and quality, then Process & Save As."],
        "tips": ["Speed is also in the Trim screen's Effects tab, together with cuts and other effects."],
    },
    "convert": {
        "title": "Convert",
        "summary": "Change the file format, or pull the sound out of a video.",
        "steps": ["Select an audio or video file.", "Pick the format you need.",
                  "Click Convert & Save As."],
        "tips": ["MP3 plays everywhere. M4A suits iPhones. FLAC and WAV keep full quality but are "
                 "large.", "Quality 'Match source' avoids making files bigger without a benefit."],
    },
    "merge": {
        "title": "Merge",
        "summary": "Join several files into one, in the order you choose.",
        "steps": ["Click Add Files (pick several at once with Ctrl).",
                  "Use the up and down arrows to set the order.",
                  "Choose how to join: back to back, with a silent gap, or with a crossfade.",
                  "Click Merge & Save As."],
        "tips": ["A crossfade of 2 to 4 seconds suits a music mix.",
                 "Files with different sample rates are matched automatically."],
    },
    "batch": {
        "title": "Batch",
        "summary": "Apply the same effects and format to many files at once.",
        "steps": ["Click Add Files.", "Set the effects in the Effects tab.",
                  "Choose an output folder (or save next to each original) and a name ending.",
                  "Click Process all. Each file shows Done or the reason it failed."],
        "tips": ["Normalise to -14 LUFS in Batch to make a whole playlist equally loud.",
                 "Cancel stops after the current file. Finished files are kept."],
    },
    "tags": {
        "title": "Tags & cover",
        "summary": "Edit song details and the cover picture that music players show.",
        "steps": ["Select an MP3, FLAC, M4A or OGG file.", "Edit the fields.",
                  "Click Save tags. Change cover saves the new picture straight away."],
        "tips": ["Only the details change. The sound is not re-encoded.",
                 "Use a square JPEG or PNG picture of 500 to 1000 pixels for covers."],
    },
    "record": {
        "title": "Record",
        "summary": "Record from a microphone, then save it or edit it.",
        "steps": ["Pick your microphone.", "Click Record and speak. Watch the level meter: "
                  "keep it mostly in the middle, away from the right end.",
                  "Click Stop.", "Save As, or Open in Trim editor to cut and add effects."],
        "tips": ["In the Trim editor, Find silence plus Noise reduction cleans up voice notes fast.",
                 "If recording does not start, allow microphone access in Windows Settings > "
                 "Privacy & security > Microphone."],
    },
    "youtube": {
        "title": "YouTube",
        "summary": "Save one YouTube video as audio, or as video with sound.",
        "steps": ["Paste the video's link.", "Pick an audio format, or Video + audio.",
                  "Click Download & Save and choose a folder."],
        "tips": ["Use only videos you have permission to download.",
                 "If a download is refused, try again later, or use Help > Check and repair tools."],
    },
}

EFFECTS = [
    ("Volume", "Makes everything louder or quieter, in decibels (dB). +6 dB is about twice as "
               "loud; -6 dB about half."),
    ("Normalise", "Sets the overall loudness to a standard level, so files sound equally loud. "
                  "-14 LUFS suits streaming and music, -16 podcasts, -23 broadcast."),
    ("Noise reduction", "Removes steady background hiss or hum. Start with Light; Strong can make "
                        "voices sound slightly thin."),
    ("Pitch", "Raises or lowers the notes in semitones (12 = one octave) without changing speed."),
    ("Speed", "Plays faster or slower without changing the pitch."),
    ("EQ", "Tone presets: Bass boost, Treble boost, Voice clarity (clearer speech) and Low cut "
           "(removes rumble and handling noise)."),
    ("Echo", "Adds a short echo, like a large room."),
    ("Reverse", "Plays the audio backwards."),
    ("Fade in / out", "Starts from silence or ends in silence over the seconds you set."),
    ("Smooth cuts", "Adds a tiny fade at each join so cuts do not click."),
    ("Channels", "Mono mixes left and right into one channel (smaller files for speech). "
                 "Swap left/right exchanges the sides."),
    ("Sample rate", "Changes the samples per second. Keep it unless a device asks for 44100 or "
                    "48000 Hz."),
]

SHORTCUTS = [
    ("Space", "Play or pause (Trim)"),
    ("I / O", "Set the start / end of a selection at the playhead"),
    ("Left / Right", "Move the playhead 1 second (hold Shift for 5)"),
    ("Home / End", "Go to the start / end"),
    ("Delete", "Remove the selected range"),
    ("Esc", "Deselect"),
    ("Ctrl+Z", "Undo a change to the selections"),
    ("Ctrl+Y or Ctrl+Shift+Z", "Redo"),
    ("Ctrl + mouse wheel", "Zoom the waveform"),
    ("Mouse wheel", "Scroll the waveform; in a time box, nudge by 0.1 s (Shift: 1 s)"),
    ("F1", "Help for the current screen"),
]

TROUBLESHOOTING = [
    ("'Windows protected your PC' when installing",
     "The installer is not code-signed. Click More info, then Run anyway."),
    ("A message says FFmpeg is missing",
     "Click Install now, or use Help > Check and repair tools. It downloads FFmpeg from its "
     "official source and checks it."),
    ("YouTube download fails",
     "Check the link opens in a browser. YouTube sometimes refuses downloads; try again later. "
     "Update TrimToFit to get a newer downloader."),
    ("No sound when playing",
     "Check the Windows volume and output device, then press Play again."),
    ("Recording does not start",
     "Allow microphone access: Windows Settings > Privacy & security > Microphone > let desktop "
     "apps use your microphone. Then click Refresh on the Record screen."),
    ("The saved file is bigger than the original",
     "Set Quality to Match source, or choose MP3 or M4A instead of WAV or FLAC."),
]

TOUR = [
    # (screen, target attribute path or None, title, text)
    (None, None, "Welcome to TrimToFit",
     "A quick tour of the main parts takes about a minute. You can replay it any time from "
     "Help > Quick tour."),
    ("trim", "sidebar_frame", "Tools",
     "Each tool has its own screen. Trim is the main editor; the others convert, join, batch "
     "process, edit tags, record and download."),
    ("trim", "trim_view.select_btn", "Open a file",
     "Start by choosing a song, recording or video. Its waveform appears below."),
    ("trim", "trim_view.waveform", "Select on the waveform",
     "Drag to select a part, drag edges to adjust, right-click to delete. Ctrl+wheel zooms; "
     "Space plays."),
    ("trim", "trim_view.tabs", "Selections and Effects",
     "Selections lists exact times and tools like Find silence. Effects adds volume, fades, "
     "noise reduction, pitch and more."),
    ("trim", "trim_view.remove_radio", "Remove or keep",
     "Choose whether the selected parts are cut out or are the only parts kept."),
    ("trim", "trim_view.action_frame", "Preview and save",
     "Preview Result plays the finished sound. Save As lets you pick the name, folder, format "
     "and quality."),
    ("trim", "help_btn", "Help is always here",
     "Hover over any button for a tip. Help has guides for every screen, shortcuts and fixes "
     "for common problems. F1 opens help for the current screen."),
]

TIPS = {
    # sidebar
    "nav.trim": "Cut, select and add effects on a waveform",
    "nav.speed": "Faster or slower without changing pitch",
    "nav.convert": "Change format or extract a video's sound",
    "nav.merge": "Join files with gaps or crossfades",
    "nav.batch": "Process many files the same way",
    "nav.tags": "Edit title, artist and cover picture",
    "nav.record": "Record from a microphone",
    "nav.youtube": "Save a YouTube video's audio",
    "help": "Tour, guides, shortcuts, repair and About (F1)",
    # common
    "select_file": "Choose the audio or video file to work on",
    "format": "File type to save. 'Same as source' keeps the original type",
    "quality": "Bitrate for MP3/M4A/AAC. 'Match source' keeps the original quality",
    "cancel": "Stop the running job. Nothing half-finished is saved",
    "info": "What this screen does and how to use it",
    # trim
    "play": "Play or pause from the playhead (Space)",
    "zoom_in": "Zoom in (Ctrl + mouse wheel)",
    "zoom_out": "Zoom out",
    "zoom_fit": "Show the whole file",
    "add_range": "Add a 5-second selection at the playhead",
    "find_silence": "Select quiet parts automatically",
    "split_evenly": "Divide the whole file into equal parts",
    "export_parts": "Save each selection as its own file",
    "clear_all": "Remove all selections (Undo brings them back)",
    "undo": "Undo the last change to the selections (Ctrl+Z)",
    "redo": "Redo (Ctrl+Y)",
    "mode_remove": "Cut the selected parts out of the result",
    "mode_keep": "Keep only the selected parts, joined together",
    "preview": "Render the result and play it here",
    "save": "Choose where to save the result",
    "time_field": "Type a time like 1:02.250. Mouse wheel nudges 0.1 s (Shift: 1 s)",
    "to_playhead": "Set this time to the playhead position",
    "play_range": "Play just this selection",
    "remove_range": "Delete this selection",
    # effects
    "fx.gain": "Louder or quieter. Double-click the value to reset",
    "fx.pitch": "Higher or lower notes, same speed. Double-click the value to reset",
    "fx.tempo": "Faster or slower, same pitch. Double-click the value to reset",
    "fx.fade_in": "Seconds to fade up from silence at the start",
    "fx.fade_out": "Seconds to fade down to silence at the end",
    "fx.smooth": "Tiny fades at every cut so joins don't click",
    "fx.normalize": "Make the loudness match a standard level",
    "fx.noise": "Remove steady background hiss or hum",
    "fx.eq": "Tone presets for bass, treble or clearer voices",
    "fx.channels": "Mix to mono or swap left and right",
    "fx.rate": "Samples per second. Keep unless a device needs a specific rate",
    "fx.echo": "Add a short echo",
    "fx.reverse": "Play the audio backwards",
    "fx.reset": "Turn all effects off",
    # other screens
    "speed.slider": "0.5x = half speed, 2x = double speed",
    "speed.process": "Choose where to save the faster or slower copy",
    "convert.process": "Choose where to save the converted file",
    "merge.add": "Add files to the end of the list",
    "merge.clear": "Remove all files from the list",
    "merge.join": "Back to back, with silence between, or overlapping with a crossfade",
    "merge.seconds": "Length of the gap or crossfade",
    "merge.up": "Move earlier",
    "merge.down": "Move later",
    "merge.run": "Join the files and choose where to save",
    "batch.add": "Add files to process",
    "batch.clear": "Remove all files from the list",
    "batch.folder": "Save every result in one folder (otherwise next to each original)",
    "batch.suffix": "Added to each file name so originals are not replaced",
    "batch.run": "Process every file with these settings",
    "tags.change_cover": "Pick a JPEG or PNG picture. Saved straight away",
    "tags.remove_cover": "Remove the cover picture from the file",
    "tags.save": "Write these details into the file",
    "record.device": "The microphone to record from",
    "record.refresh": "Look again for connected microphones",
    "record.stereo": "Record two channels (most built-in microphones are mono)",
    "record.button": "Start or stop recording",
    "record.editor": "Open this recording in the Trim editor",
    "record.discard": "Delete this recording",
    "record.save": "Save the recording in the chosen format",
    "youtube.url": "Paste one video or Shorts link",
    "youtube.download": "Choose a folder, then download",
}
