"""Кастомные исключения"""


class LogAnalyzerError(Exception):
    """Для ошибок анализатора."""
    pass


class InvalidCSVFormatError(LogAnalyzerError):
    """Проверка обязательных колонок."""

    def __init__(self, missing_columns: list[str]):
        self.missing_columns = sorted(missing_columns)

        super().__init__(f"Отсутствуют обязательные колонки: {', '.join(self.missing_columns)}")


class EmptyFileError(LogAnalyzerError):
    """Если файл пуст - EmptyFileError"""
    pass