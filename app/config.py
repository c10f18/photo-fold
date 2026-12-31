from dataclasses import dataclass, field
from app.core.ext_groups import ALL_EXTS, DEFAULT_EXTS


@dataclass
class FolderEntry:
    start_date: str
    end_date: str
    folder_name: str


@dataclass
class AppConfig:
    source_dir: str = ""
    target_dir: str = ""
    delete_source: bool = False
    overwrite_duplicates: bool = True
    sep_block: str = "_"
    sep_range: str = "-"
    sep_text: str = "_"
    folder_level: int = 1
    date_fmt_l1: str = "yymmdd"
    date_fmt_l2: str = ""
    date_fmt_l3: str = ""
    keep_empty_folders: bool = False
    selected_exts: list[str] = field(default_factory=lambda: [e for e in ALL_EXTS if e in DEFAULT_EXTS])
    date_basis: str = "shot"
    language: str = "ko"
    folder_entries: list[FolderEntry] = field(default_factory=list)
