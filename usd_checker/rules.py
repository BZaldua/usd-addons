from abc import ABC, abstractmethod
from typing import Dict

from pxr import Ar, Pcp, Usd, UsdGeom

from .base import ValidationResult


class BaseValidationRule(ABC):
    @abstractmethod
    def validate(self, stage: Usd.Stage, result: ValidationResult) -> None:
        pass


class ValidateStageMetadata(BaseValidationRule):
    def __init__(
        self,
        target_up_axis: str = "Y",
        target_meters: float = 0.01,
        metadata: Dict = {},
    ):
        self.target_up_axis = target_up_axis
        self.target_meters = target_meters
        self.metadata = metadata

    def validate(self, stage: Usd.Stage, result: ValidationResult) -> None:
        up_axis = UsdGeom.GetStageUpAxis(stage)
        meters = UsdGeom.GetStageMetersPerUnit(stage)

        if up_axis != self.target_up_axis:
            result.warnings.append(
                {
                    "rule": self.__class__.__name__,
                    "message": f"UpAxis is '{up_axis}, expected '{self.target_up_axis}'",
                }
            )
        if not round(meters, 4) == round(self.target_meters, 4):
            result.warnings.append(
                {
                    "rule": self.__class__.__name__,
                    "message": f"MetersPerUnit is {meters}, expected {self.target_meters}",
                }
            )

        self.metadata["up_axis"] = up_axis
        self.metadata["meters_per_unit"] = meters


class ValidatePrimsHierarchy(BaseValidationRule):
    def validate(self, stage: Usd.Stage, result: ValidationResult) -> None:
        for prim in stage.TraverseAll():
            prim_path = str(prim.GetPath())
            if "-" in prim.GetName():
                result.warnings.append(
                    {
                        "rule": self.__class__.__name__,
                        "prim": prim_path,
                        "message": "Use '_'",
                    }
                )
            if not prim.GetTypeName():
                result.warnings.append(
                    {
                        "rule": self.__class__.__name__,
                        "prim": prim_path,
                        "message": "'TypeName' is missing",
                    }
                )
            if prim.GetParent() == stage.GetPseudoRoot():
                if not Usd.ModelAPI(prim).GetKind():
                    result.warnings.append(
                        {
                            "rule": self.__class__.__name__,
                            "prim": prim_path,
                            "message": "'Kind' is missing",
                        }
                    )


class ValidateCompositionArcs(BaseValidationRule):
    def validate(self, stage: Usd.Stage, result: ValidationResult) -> None:
        resolver = Ar.GetResolver()
        for prim in stage.Traverse():
            query = Usd.PrimCompositionQuery(prim)
            for arc in query.GetCompositionArcs():
                if arc.GetArcType() == Pcp.ArcTypeReference:
                    node = arc.GetTargetNode()
                    if node.layerStack and node.layerStack.layers:
                        layer_identifier = node.layerStack.layers.identifier
                        if not resolver.Resolve(layer_identifier):
                            result.criticals.append(
                                {
                                    "rule": self.__class__.__name__,
                                    "prim": str(prim.GetPath()),
                                    "message": f"Broken 'Ref': {layer_identifier}",
                                }
                            )


class ValidateVariants(BaseValidationRule):
    def validate(self, stage: Usd.Stage, result: ValidationResult) -> None:
        for prim in stage.Traverse():
            variant_sets = prim.GetVariantSets()
            for set_name in variant_sets.GetNames():
                variant_set = variant_sets.GetVariantSet(set_name)
                variant_options = variant_set.GetVariantNames()
                if not variant_options:
                    result.criticals.append(
                        {
                            "rule": self.__class__.__name__,
                            "prim": str(prim.GetPath()),
                            "message": f"Set '{set_name}' empty.",
                        }
                    )
                    continue
                current_selection = variant_set.GetVariantSelection()
                if current_selection and current_selection not in variant_options:
                    result.criticals.append(
                        {
                            "rule": self.__class__.__name__,
                            "prim": str(prim.GetPath()),
                            "message": f"Broken selection in '{set_name}'",
                        }
                    )
