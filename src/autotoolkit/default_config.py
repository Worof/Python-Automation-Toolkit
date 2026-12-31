"""Default file-extension -> folder-name mapping for the file organizer.

Users can override this entirely by pointing --config at their own JSON file
with the same shape: {"FolderName": [".ext1", ".ext2", ...], ...}

Left out on purpose, because moving them breaks something:
shortcuts (.lnk, .url), parts of installed programs (.dll, .sys, .ini) and
live mailboxes (.pst, .ost).
"""


def _types(text: str) -> list:
    """Turn "png jpg" into [".png", ".jpg"]."""
    return [f".{name}" for name in text.split()]


DEFAULT_EXTENSION_MAP = {
    "Images": _types(
        "png jpg jpeg jfif gif tif tiff bmp webp svg heic heif avif ico jp2 jxl tga "
        "raw cr2 cr3 nef arw dng orf rw2 raf"
    ),
    "Videos": _types("mp4 mov wmv flv mkv avi webm m4v mpg mpeg 3gp mts m2ts vob ogv srt vtt ass"),
    "Music": _types("mp3 wav flac ogg m4a aac wma opus aiff aif amr mid midi m4b m3u m3u8"),
    "Documents": _types("pdf doc docx docm dot dotx html htm mhtml odt rtf txt md pages tex xps djvu wpd eml msg"),
    "Spreadsheets": _types("xls xlsx xlsm xlsb xltx ods csv tsv numbers"),
    "Presentations": _types("ppt pptx pptm pps ppsx potx odp"),
    "Ebooks": _types("epub mobi azw azw3 fb2 cbz cbr"),
    "Design": _types("psd psb ai eps indd idml xd fig sketch xcf afdesign afphoto afpub cdr kra prproj aep drp mogrt"),
    "3D and CAD": _types("stl obj fbx 3mf gltf glb blend dae step stp iges igs dwg dxf skp f3d sldprt sldasm ipt iam rvt ifc"),
    "Fonts": _types("ttf otf ttc woff woff2"),
    "Archives": _types("zip rar tar 7z gz tgz bz2 tbz2 xz txz zst cab iso img vhd vhdx"),
    "Code": _types(
        "py pyw ipynb js mjs cjs jsx ts tsx css scss sass less vue svelte php c h cpp cc cxx hpp cs vb "
        "java kt kts scala groovy go rs rb pl lua r jl swift m dart ex exs erl hs clj asm sol "
        "sh bash zsh bat cmd ps1 vbs ahk"
    ),
    "Data": _types("json jsonl xml yaml yml toml sql db sqlite sqlite3 mdb accdb parquet log geojson kml kmz gpx"),
    "Contacts and Calendar": _types("vcf ics"),
    "Applications": _types("exe msi msix appx dmg pkg deb rpm appimage apk xapk ipa jar"),
}

# Extensions the organizer never moves without asking (--interactive),
# regardless of which config is loaded.
SENSITIVE_EXTENSIONS = _types("key pem env pfx p12 ppk gpg pgp jks keystore kdbx ovpn")

# Folder names when the app is in Arabic.
ARABIC_FOLDERS = {
    "Images": "صور",
    "Videos": "فيديوهات",
    "Documents": "مستندات",
    "Archives": "ملفات مضغوطة",
    "Code": "أكواد",
    "Music": "موسيقى",
    "Spreadsheets": "جداول بيانات",
    "Applications": "برامج",
    "Presentations": "عروض تقديمية",
    "Ebooks": "كتب إلكترونية",
    "Design": "تصميم",
    "3D and CAD": "ملفات ثلاثية الأبعاد وهندسية",
    "Fonts": "خطوط",
    "Data": "بيانات",
    "Contacts and Calendar": "جهات اتصال وتقويم",
}


def config_for(language: str) -> dict:
    """The default rules, with folder names in the given language."""
    if language != "ar":
        return dict(DEFAULT_EXTENSION_MAP)
    return {ARABIC_FOLDERS[name]: extensions for name, extensions in DEFAULT_EXTENSION_MAP.items()}
