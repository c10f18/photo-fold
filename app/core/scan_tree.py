from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

GAUGE_CELLS = 20


@dataclass
class FolderLine:
    # 스캔 화면에 한 줄로 보이는 폴더 (하위 폴더의 파일까지 합친 진행 수)
    path: Path
    prefix: str   # 트리 선 (├─ └─ │)
    name: str
    total: int
    done: int = 0

    @property
    def finished(self) -> bool:
        return self.done >= self.total


class ScanTree:
    # 소스 폴더 구조(루트는 폴더 이름만, 시스템 경로는 표시하지 않음. 대상 파일이 있는 폴더만)와 폴더별 진행 수. 파일을 하나 읽을 때마다 상위 폴더 전체가 함께 올라감
    def __init__(self, source_dir: Path, files: Iterable[Path]) -> None:
        counts: dict[Path, int] = {}
        children: dict[Path, set[Path]] = {}
        for file in files:
            folder = file.parent
            while True:
                counts[folder] = counts.get(folder, 0) + 1
                if folder == source_dir or folder.parent == folder:
                    break
                children.setdefault(folder.parent, set()).add(folder)
                folder = folder.parent
        self.lines: list[FolderLine] = []
        self._index: dict[Path, int] = {}
        if source_dir in counts:
            self._add(source_dir, "", "", True, counts, children, source_dir.name or str(source_dir))

    def _add(self, folder: Path, prefix: str, indent: str, last: bool, counts: dict[Path, int], children: dict[Path, set[Path]], name: str | None = None) -> None:
        root = name is not None
        self._index[folder] = len(self.lines)
        self.lines.append(FolderLine(folder, "" if root else prefix + ("└─ " if last else "├─ "), name or folder.name, counts[folder]))
        kids = sorted(children.get(folder, ()), key=lambda p: p.name.casefold())
        child_indent = "" if root else indent + ("   " if last else "│  ")
        for i, kid in enumerate(kids):
            self._add(kid, child_indent, child_indent, i == len(kids) - 1, counts, children)

    def advance(self, file: Path) -> list[int]:
        # 파일 하나를 읽었음을 반영하고 값이 바뀐 줄 번호를 돌려줌 (파일이 있는 폴더부터 루트까지)
        changed: list[int] = []
        folder = file.parent
        while folder in self._index:
            idx = self._index[folder]
            self.lines[idx].done += 1
            changed.append(idx)
            if idx == 0:
                break
            folder = folder.parent
        return changed

    def line_of(self, file: Path) -> int | None:
        return self._index.get(file.parent)


def gauge(done: int, total: int, cells: int = GAUGE_CELLS) -> str:
    # 끝나기 전에는 가득 찬 막대가 보이지 않게 내림으로 계산함
    filled = cells if total <= 0 or done >= total else cells * done // total
    return "[" + "#" * filled + "-" * (cells - filled) + "]"


def label_of(line: FolderLine) -> str:
    return line.prefix + line.name


def format_line(line: FolderLine, wrap: bool = False) -> str:
    # 폴더 이름과 진행 막대 사이는 탭으로 나눔 (한글 등 글자 폭이 달라도 막대 열이 맞도록 화면에서 탭 위치를 지정함).
    # 이름이 길면(wrap) 이름 한 줄 + 막대 한 줄로 나누고 막대는 같은 탭 열에 맞춤
    digits = len(f"{line.total:,}")
    mark = "✓" if line.finished else " "
    progress = f"{gauge(line.done, line.total)}  {line.done:>{digits},}/{line.total:,} {mark}"
    return f"{label_of(line)}\n\t{progress}" if wrap else f"{label_of(line)}\t{progress}"
