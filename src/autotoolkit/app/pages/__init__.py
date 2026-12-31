"""One page per tool. The real work is done by autotoolkit.commands."""

from __future__ import annotations

from typing import Dict, List, Tuple, Type

from .advanced import PortsPage, WebPage
from .base import Page
from .documents import AudioPage, PdfPage, TablesPage
from .files import BackupPage, DiskPage, DuplicatesPage, FindPage, OrganizePage, RenamePage, TidyPage
from .images import ConvertPage, ImagesPage, TextPage, WatermarkPage

# The side menu, in order.
GROUPS: List[Tuple[str, List[Type[Page]]]] = [
    ("group_files", [OrganizePage, TidyPage, RenamePage, DuplicatesPage, DiskPage, BackupPage, FindPage]),
    ("group_images", [ConvertPage, ImagesPage, WatermarkPage, TextPage]),
    ("group_documents", [PdfPage, TablesPage, AudioPage]),
    ("group_advanced", [PortsPage, WebPage]),
]

PAGES: Dict[str, Type[Page]] = {page.key: page for _, pages in GROUPS for page in pages}
