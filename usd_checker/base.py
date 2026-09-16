from typing import Any, Dict, List


class ValidationResult:
    def __init__(self):
        self.criticals: List[Dict[str, Any]] = []
        self.warnings: List[Dict[str, Any]] = []

    @property
    def is_valid(self) -> bool:
        return len(self.criticals) == 0
