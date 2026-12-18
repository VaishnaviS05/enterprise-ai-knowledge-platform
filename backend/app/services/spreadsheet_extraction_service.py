import csv
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook


def extract_text_from_csv(file_path: str) -> str:
    rows = []
    with Path(file_path).open("r", encoding="utf-8-sig", newline="") as source:
        for row in csv.reader(source, strict=True):
            values = [str(value).strip() for value in row]
            if any(values):
                rows.append(" | ".join(values))
    return "\n".join(rows)


def extract_text_from_xlsx(file_path: str) -> str:
    workbook = load_workbook(
        file_path,
        read_only=True,
        data_only=True,
        keep_links=False,
    )
    try:
        sections = []
        for worksheet in workbook.worksheets:
            rows = []
            for row in worksheet.iter_rows(values_only=True):
                values = [str(value).strip() if value is not None else "" for value in row]
                if any(values):
                    rows.append(" | ".join(values))
            if rows:
                sections.append(f"[Sheet: {worksheet.title}]\n" + "\n".join(rows))
        return "\n\n".join(sections)
    finally:
        workbook.close()


def validate_xlsx_archive(file_path: str) -> None:
    try:
        with ZipFile(file_path) as workbook:
            names = set(workbook.namelist())
            if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
                raise ValueError("Invalid XLSX workbook")
            expanded_size = sum(item.file_size for item in workbook.infolist())
            if expanded_size > 100 * 1024 * 1024:
                raise ValueError("XLSX workbook expands beyond the 100 MB safety limit")
            if workbook.testzip() is not None:
                raise ValueError("Corrupted XLSX workbook")
    except BadZipFile as error:
        raise ValueError("Invalid or corrupted XLSX workbook") from error
