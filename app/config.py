from dataclasses import dataclass, field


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
    group_duplicates: bool = True
    dup_date_tolerance: int = 7
    keep_empty_folders: bool = False
    selected_exts: list[str] = field(default_factory=lambda: [".jpg", ".jpeg", ".png", ".mp4"])
    language: str = "ko"
    folder_entries: list[FolderEntry] = field(default_factory=list)
