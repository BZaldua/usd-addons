import os
from typing import Any, Dict

from pxr import Pcp, Usd, UsdGeom


class USDSanityChecker:
    def __init__(self, stage_path: str):
        self.stage_path = stage_path
        self.stage = None
        self.errors = {"critical": [], "warnings": []}
        self.metadata = {}

    def run_pipeline(self) -> Dict[str, Any]:
        """Run all steps in sequence."""
        # Stage 1: File and load check
        if not self._stage_1_load_file():
            return self._generate_report(success=False)

        # Stage 2: Layer validation
        self._stage_2_validate_layer_structure()

        # Stage 3: Prims (Structure and hierarchy) checks
        self._stage_3_inspect_prims()

        # Stage 4: Composition & Reference checks
        self._stage_4_check_composition()

        # Stage 5: Variants checks
        self._stage_5_validate_variants()

        success = len(self.errors["critical"]) == 0
        return self._generate_report(success=success)

    def _stage_1_load_file(self) -> bool:
        """Stage 1: Verify file existance and try Stage loading."""
        if not os.path.exists(self.stage_path):
            self.errors["critical"].append(
                {
                    "stage": "Stage 1: Load File",
                    "message": f"File does not exist in path: {self.stage_path}",
                }
            )
            return False

        try:
            self.stage = Usd.Stage.Open(self.stage_path, Usd.Stage.LoadAll)
            self.metadata["file_size_bytes"] = os.path.getsize(self.stage_path)
            return True
        except Exception as e:
            self.errors["critical"].append(
                {
                    "stage": "Stage 1: Load File",
                    "message": f"Critial error opening USD file. Error: {str(e)}",
                }
            )
            return False

    def _stage_2_validate_layer_structure(self):
        """Stage 2: Check global metrics, units, and UpAxis."""
        self.metadata["up_axis"] = UsdGeom.GetStageUpAxis(self.stage)
        self.metadata["meters_per_unit"] = UsdGeom.GetStageMetersPerUnit(self.stage)

        if self.metadata["up_axis"] != "Y":
            self.errors["warnings"].append(
                {
                    "stage": "Stage 2: Layer Structure",
                    "message": f"UpAxis set as '{self.metadata['up_axis']}'. Studio standard is 'Y'.",
                }
            )

        if self.metadata["meters_per_unit"] != 0.01:
            self.errors["warnings"].append(
                {
                    "stage": "Stage 2: Layer Structure",
                    "message": f"MetersPerUnit is {self.metadata['meters_per_unit']}. Standard is 0.01 (cm).",
                }
            )

    def _stage_3_inspect_prims(self):
        """Stage 3: Seach orphaned Prims in hierarchy with no type or no defined Kind."""
        for prim in self.stage.TraverseAll():
            prim_path = str(prim.GetPath())

            if "-" in prim.GetName():
                self.errors["warnings"].append(
                    {
                        "stage": "Stage 3: Prim Inspection",
                        "prim": prim_path,
                        "message": "Prim name contains hyphens (-). Underscored (_) recommended.",
                    }
                )

            if not prim.GetTypeName():
                self.errors["warnings"].append(
                    {
                        "stage": "Stage 3: Prim Inspection",
                        "prim": prim_path,
                        "message": "Prim typed as generic 'def'. Missing TypeName (e.g., Mesh, Xform).",
                    }
                )

            if prim.GetParent() == self.stage.GetPseudoRoot():
                model_api = Usd.ModelAPI(prim)
                prim_kind = model_api.GetKind()
                if not prim_kind:
                    self.errors["warnings"].append(
                        {
                            "stage": "Stage 3: Prim Inspection",
                            "prim": prim_path,
                            "message": "Root Prim does not have a defined 'Kind' (e.g., component, subcomponent, assembly).",
                        }
                    )

    def _stage_4_check_composition(self):
        """Stage 4: Verify reference and textures integrity."""
        for prim in self.stage.Traverse():
            prim_path = str(prim.GetPath())
            query = Usd.PrimCompositionQuery(prim)

            for arc in query.GetCompositionArcs():
                if arc.GetArcType() == Pcp.ArcTypeReference:
                    node = arc.GetTargetNode()
                    layer_stack = node.layerStack
                    if layer_stack and layer_stack.layers:
                        ref_layer = layer_stack.layers[0]
                        file_path = ref_layer.realPath
                        ref_layer_id = ref_layer.identifier
                    else:
                        file_path = None
                        ref_layer_id = "Unknown"

                    if not file_path or not os.path.exists(file_path):
                        self.errors["critical"].append(
                            {
                                "stage": "Stage 4: Composition",
                                "prim": prim_path,
                                "message": f"Broken or missing reference: {ref_layer_id}",
                            }
                        )

    def _stage_5_validate_variants(self):
        """Stage 5: Validate VariantSets integrity and default selections."""
        self.metadata["variant_set_names"] = []
        for prim in self.stage.Traverse():
            prim_path = str(prim.GetPath())
            variant_sets = prim.GetVariantSets()
            variant_set_names = variant_sets.GetNames()

            for set_name in variant_set_names:
                if set_name not in self.metadata["variant_set_names"]:
                    self.metadata["variant_set_names"].append(set_name)

                variant_set = variant_sets.GetVariantSet(set_name)
                variant_options = variant_set.GetVariantNames()

                # 1. Verify VariantSets with no options
                if not variant_options:
                    self.errors["critical"].append(
                        {
                            "stage": "Stage 5: Variants",
                            "prim": prim_path,
                            "message": f"VariantSet '{set_name}' is empty.",
                        }
                    )
                    continue

                # 2. Verify explicit selections in asset
                current_selection = variant_set.GetVariantSelection()

                if current_selection:
                    # verify if the selected variant actually exists in options list
                    if current_selection not in variant_options:
                        self.errors["critical"].append(
                            {
                                "stage": "Stage 5: Variants",
                                "prim": prim_path,
                                "message": f"Default selected variant '{current_selection}' does not exist in VariantSet '{set_name}'. Valid options: {variant_options}.",
                            }
                        )
                else:
                    self.errors["warnings"].append(
                        {
                            "stage": "Stage 5: Variants",
                            "prim": prim_path,
                            "message": f"Selected VariantSet '{set_name}' does not have a variant selected by default (implicit fallback).",
                        }
                    )

    def _generate_report(self, success: bool) -> Dict[str, Any]:
        """Serialize output content."""
        return {
            "file": self.stage_path,
            "passed": success,
            "metadata": self.metadata,
            "errors": self.errors,
        }
