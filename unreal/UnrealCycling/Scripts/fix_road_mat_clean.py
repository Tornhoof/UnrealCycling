import unreal

LANDSCAPE_MAT_PATH = "/Game/Materials/v2/M_Alpine40km_Landscape"
SDF_TEX_PATH = "/Game/Materials/v2/T_Alpine40km_RoadSDF"

def main():
    mat = unreal.EditorAssetLibrary.load_asset(LANDSCAPE_MAT_PATH)
    sdf_tex = unreal.EditorAssetLibrary.load_asset(SDF_TEX_PATH)
    mel = unreal.MaterialEditingLibrary
    exprs = mel.get_material_expressions(mat)

    c3_4 = None
    c3_5 = None
    mul_18 = None
    mul_19 = None
    to_delete = []

    for e in exprs:
        name = e.get_name()
        desc = str(e.get_editor_property("desc")) if hasattr(e, "get_editor_property") else ""
        if "RoadMacroNoise" in desc:
            to_delete.append(e)
        elif isinstance(e, unreal.MaterialExpressionTextureSample):
            t = e.get_editor_property("texture")
            if t and "RoadSDF" in t.get_name():
                e.set_editor_property("texture", sdf_tex)
        elif name == "MaterialExpressionConstant2Vector_2":
            e.set_editor_property("r", 403200.0)
            e.set_editor_property("g", 403200.0)
        elif name == "MaterialExpressionConstant_10":
            e.set_editor_property("r", 1.0 / 806400.0)
        elif name == "MaterialExpressionConstant_12":
            # Subtle edge warp (-0.012 instead of -0.055) so forest floor NEVER blotches onto gravel!
            e.set_editor_property("r", -0.012)
        elif name == "MaterialExpressionConstant_13":
            # Solid unbroken 8K gravel core (3.15m half-width)
            e.set_editor_property("r", 0.198)
        elif name == "MaterialExpressionConstant_14":
            # Clean feathered verge (4.55m half-width)
            e.set_editor_property("r", 0.285)
        elif name == "MaterialExpressionConstant3Vector_4":
            c3_4 = e
        elif name == "MaterialExpressionConstant3Vector_5":
            c3_5 = e
        elif name == "MaterialExpressionMultiply_18":
            mul_18 = e
        elif name == "MaterialExpressionMultiply_19":
            mul_19 = e

    # Reconnect pure v1 Constant3Vector_4 -> Multiply_18.B and Constant3Vector_5 -> Multiply_19.B
    if c3_4 and mul_18:
        mel.connect_material_expressions(c3_4, "", mul_18, "B")
    if c3_5 and mul_19:
        mel.connect_material_expressions(c3_5, "", mul_19, "B")

    for e in to_delete:
        try:
            mel.delete_material_expression(mat, e)
        except Exception:
            pass

    mel.recompile_material(mat)
    mat.modify()
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log(f"[CleanRoad] Edited M_Alpine40km_Landscape in-place (removed {len(to_delete)} noise nodes, edge warp -0.012, core 0.198..0.285)")

if __name__ == "__main__":
    main()
