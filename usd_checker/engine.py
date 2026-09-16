import logging
import os
from typing import Any, Dict, List

from pxr import Usd

logger = logging.getLogger("USDValidator")

from .base import ValidationResult
from .rules import (
    BaseValidationRule,
    ValidateCompositionArcs,
    ValidatePrimsHierarchy,
    ValidateStageMetadata,
    ValidateVariants,
)


class USDSanityChecker:
    def __init__(self, stage_path: str, load_defaults: bool = True):
        self.stage_path = stage_path
        self._rules: List[BaseValidationRule] = []
        self._metadata = {}

        if load_defaults:
            self.register_rule(ValidateStageMetadata(metadata=self._metadata))
            self.register_rule(ValidatePrimsHierarchy())
            self.register_rule(ValidateCompositionArcs())
            self.register_rule(ValidateVariants())

    def register_rule(self, rule: BaseValidationRule) -> None:
        self._rules.append(rule)

    def run(self) -> Dict[str, Any]:
        result = ValidationResult()
        try:
            stage = Usd.Stage.Open(self.stage_path, Usd.Stage.LoadAll)
            if not stage:
                raise RuntimeError("Stage retornado nulo.")
        except Exception as e:
            result.criticals.append({"rule": "StageLoader", "message": str(e)})
            return self._format_report(result, None)

        self._metadata["file_size_bytes"] = os.path.getsize(self.stage_path)
        for rule in self._rules:
            try:
                rule.validate(stage, result)
            except Exception as rule_error:
                logger.error(f"Fallo en {rule.__class__.__name__}: {rule_error}")
                result.criticals.append(
                    {"rule": rule.__class__.__name__, "message": str(rule_error)}
                )

        return self._format_report(result, stage)

    def _format_report(
        self, result: ValidationResult, stage: Usd.Stage | None
    ) -> Dict[str, Any]:
        self._metadata["rules_evaluated"] = len(self._rules)
        return {
            "file": self.stage_path,
            "passed": result.is_valid,
            "errors": {"critical": result.criticals, "warnings": result.warnings},
            "metadata": self._metadata,
        }
