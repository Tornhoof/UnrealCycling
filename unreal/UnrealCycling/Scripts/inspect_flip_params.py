import unreal

# Inspect exposed user parameters of Grid3D_Flip_Hose & FountainLightweight by spawning temporary NiagaraActor in memory or checking NiagaraComponent
p = "/NiagaraFluids/Templates/Liquid/3D/Systems/Grid3D_Flip_Hose"
sys_a = unreal.EditorAssetLibrary.load_asset(p)
unreal.log(f"[FlipInsp] Loaded {sys_a}")
for name in dir(sys_a):
    if any(k in name.lower() for k in ("param", "user", "emit", "bound", "warm", "script", "var")):
        unreal.log(f"[FlipInsp]   sys.{name}")

# Check NiagaraComponent methods
for name in dir(unreal.NiagaraComponent):
    if any(k in name.lower() for k in ("var", "param", "asset", "set_", "get_", "bound")):
        if not name.startswith("_"):
            unreal.log(f"[FlipInsp]   nc.{name}")

# Parse human-readable User.* parameter strings straight from the binary uasset on disk!
import re
uasset_path = r"D:\Epic Games\UE_5.9\Engine\Plugins\FX\NiagaraFluids\Content\Templates\Liquid\3D\Systems\Grid3D_Flip_Hose.uasset"
with open(uasset_path, "rb") as f:
    data = f.read()
user_vars = sorted(set(m.decode("ascii", errors="ignore") for m in re.findall(rb"User\.[A-Za-z0-9_\.]+", data)))
unreal.log(f"[FlipInsp] Grid3D_Flip_Hose User.* vars ({len(user_vars)}): {user_vars}")
