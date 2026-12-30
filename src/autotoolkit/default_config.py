"""Default file-extension -> folder-name mapping for the file organizer.

Users can override this entirely by pointing --config at their own JSON file
with the same shape: {"FolderName": [".ext1", ".ext2", ...], ...}
"""

DEFAULT_EXTENSION_MAP = {
    "Images": [".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".bmp", ".webp", ".svg"],
    "Videos": [".mp4", ".mov", ".wmv", ".flv", ".mkv", ".avi", ".webm"],
    "Documents": [
        ".pdf", ".doc", ".docx", ".html", ".htm", ".odt",
        ".xls", ".xlsx", ".ods", ".ppt", ".pptx", ".txt", ".md",
    ],
    "Archives": [".zip", ".rar", ".tar", ".7z", ".gz"],
    "Code": [".py", ".js", ".ts", ".c", ".h", ".cpp", ".java", ".go", ".rs", ".sh"],
    "Music": [".mp3", ".wav", ".flac", ".ogg", ".m4a"],
    "Spreadsheets": [".csv", ".tsv"],
    "Applications": [".exe", ".msi", ".dmg", ".apk"],
}

# Extensions the organizer never moves without asking (--interactive),
# regardless of which config is loaded.
SENSITIVE_EXTENSIONS = [".key", ".pem", ".env", ".pfx", ".p12"]
