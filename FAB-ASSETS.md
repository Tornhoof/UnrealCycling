# Required Fab, Quixel & Plugin Assets

To comply with the [Fab Standard License](https://www.fab.com/eula) and keep this repository lightweight, third-party Fab/Quixel asset packs and GPU plugins are **not** committed to git (see `.gitignore` and [`THIRD-PARTY-LICENSES.txt`](THIRD-PARTY-LICENSES.txt)).

Install the packs below into `unreal/UnrealCycling/Content/` (via the Fab plugin inside Unreal Engine 5.9) before opening `/Game/Maps/AlpineForest40km`.

---

## 1. Engine Plugins

| Plugin | License / Cost | Where to Get |
| --- | --- | --- |
| **NVIDIA DLSS / Streamline (UE 5.9)** (`DLSS`, `StreamlineDLSSG`, `StreamlineReflex`, `NIS`) | Free (NVIDIA SDK License) | [NVIDIA DLSS for Unreal Engine](https://developer.nvidia.com/rtx/dlss/get-started) / [Fab](https://www.fab.com/search?q=NVIDIA+DLSS) |
| **Procedural Vegetation Editor (`ProceduralVegetationEditor`)** | Built into UE 5.9 | Enabled via `UnrealCycling.uproject` |
| **Water (`Water`) & Niagara Fluids (`NiagaraFluids`)** | Built into UE 5.9 | Enabled via `UnrealCycling.uproject` |
| **DLSS5ForUE5** *(Optional)* | Optional local plugin | Disable `"DLSS5ForUE5"` in `UnrealCycling.uproject` if not installed |

---

## 2. Third-Party Fab Asset Packs

| Pack | Target Folder | Cost | Fab Link |
| --- | --- | --- | --- |
| **Ultra Dynamic Sky** (Everett Gunther) | `Content/UltraDynamicSky/` | Paid | [Ultra Dynamic Sky on Fab](https://www.fab.com/listings/84fda27a-c79f-49c9-8458-82401fb37cfb) — also supplies the forest wind, birds, creek and rain audio loops used by `CyclingAudioComponent` |
| **Water Materials** | `Content/WaterMaterials/` | Free / Fab | [Water Materials on Fab](https://www.fab.com/listings/063155ea-d9d2-4f29-b09f-33270b0bc861) or https://www.fab.com/search?q=Water+Materials+Unreal |
| **Wooden House ("House in the Woods")** | `Content/Fab/Wooden_House/` | Fab | [Wooden House on Fab](https://www.fab.com/listings/2a0dd0d8-933d-4b3b-be36-073149b0b3d6) or https://www.fab.com/search?q=Wooden+House+House+in+the+Woods | 

---

## 3. Quixel Megaplants (Free on Fab — PVE Nanite Foliage)

Install into `Content/Megaplant_Library/`. All Megaplants are free on Fab under the Fab Standard License.

### Trees & Conifers
| Asset Folder | Used In `AlpineForest40km` | Fab Search Link |
| --- | --- | --- |
| `Tree_Norway_Spruce` | Core conifer + PVE source for `SunEdge` variants* | [Quixel Megaplants Norway Spruce](https://www.fab.com/search?q=Quixel+Norway+Spruce) |
| `Tree_Baltic_Pine` (+ `Tree_Baltic_Pine_Saplings_01`) | Interior pine + saplings | [Quixel Megaplants Baltic Pine](https://www.fab.com/search?q=Quixel+Baltic+Pine) |
| `Tree_European_Beech` | Forest & mantle broadleaf | [Quixel Megaplants European Beech](https://www.fab.com/search?q=Quixel+European+Beech) |
| `Tree_Silver_Birch` | Birch Meadow & Lakeside | [Quixel Megaplants Silver Birch](https://www.fab.com/search?q=Quixel+Silver+Birch) |
| `Tree_Common_Hazel` | Sunlit *Waldmantel* forest edge | [Quixel Megaplants Common Hazel](https://www.fab.com/search?q=Quixel+Common+Hazel) |
| `Tree_Hornbeam` | Forest & Lakeside mantle | [Quixel Megaplants Hornbeam](https://www.fab.com/search?q=Quixel+Hornbeam) |
| `Tree_Rowan` | Forest edge, Lakeside & Birch | [Quixel Megaplants Rowan](https://www.fab.com/search?q=Quixel+Rowan) |
| `Tree_European_Aspen` | Birch Meadow | [Quixel Megaplants European Aspen](https://www.fab.com/search?q=Quixel+European+Aspen) |
| `Tree_Norway_Maple` | Optional / v1 & palette | [Quixel Megaplants Norway Maple](https://www.fab.com/search?q=Quixel+Norway+Maple) |
| `Tree_English_Oak` | Optional / v1 | [Quixel Megaplants English Oak](https://www.fab.com/search?q=Quixel+English+Oak) |
| `Tree_Dead_Pine` | Optional deadwood accents | [Quixel Megaplants Dead Pine](https://www.fab.com/search?q=Quixel+Dead+Pine) |
| `Tree_Black_Alder`, `Tree_Black_Poplar`, `Tree_Elder`, `Tree_Goat_Willow` | Installed, referenced only by the v1 map / older PCG graphs (no longer used by the v2 graphs) | [Black Alder](https://www.fab.com/search?q=Quixel+Black+Alder), [Black Poplar](https://www.fab.com/search?q=Quixel+Black+Poplar), [Elder](https://www.fab.com/search?q=Quixel+Elder), [Goat Willow](https://www.fab.com/search?q=Quixel+Goat+Willow) |
| `Tree_Aleppo_Pine` | **Dependency:** the Baltic Pine bark material references Aleppo Pine bark textures, so install it too to avoid missing-texture errors | [Quixel Megaplants Aleppo Pine](https://www.fab.com/search?q=Quixel+Aleppo+Pine) |

*\*After installing `Tree_Norway_Spruce`, run `unreal/UnrealCycling/Scripts/build_sunedge_spruces.py` inside UE 5.9 to generate the full-skirted sunlit-edge `Tree_Norway_Spruce_SunEdge_A/B/C` meshes locally from Quixel's `PVE_Norway_Spruce_01` graph.*

### Shrubs & Ground Understory
| Asset Folder | Used In `AlpineForest40km` | Fab Search Link |
| --- | --- | --- |
| `Plant_Bilberry` | Forest floor understory | [Quixel Megaplants Bilberry](https://www.fab.com/search?q=Quixel+Bilberry) |
| `Plant_Bracken_Fern` | Forest & meadow ferns | [Quixel Megaplants Bracken Fern](https://www.fab.com/search?q=Quixel+Bracken+Fern) |
| `Plant_Dandelion` | Meadow accents | [Quixel Megaplants Dandelion](https://www.fab.com/search?q=Quixel+Dandelion) |
| `Plant_Bulrush` | Optional wetland | [Quixel Megaplants Bulrush](https://www.fab.com/search?q=Quixel+Common+Bulrush) |
| `Plant_Lingonberry` | Optional groundcover | [Quixel Megaplants Lingonberry](https://www.fab.com/search?q=Quixel+Lingonberry) |
| `Plant_Small_Balsam` | Optional groundcover | [Quixel Megaplants Small Balsam](https://www.fab.com/search?q=Quixel+Small+Balsam) |
| `Plant_Wood_Anemone` | Optional groundcover | [Quixel Megaplants Wood Anemone](https://www.fab.com/search?q=Quixel+Wood+Anemone) |
| `Shrub_Huckleberry_Oak` | Optional low shrub | [Quixel Megaplants Huckleberry Oak](https://www.fab.com/search?q=Quixel+Huckleberry+Oak) |
| `Shrub_Heather` | Optional alpine heath | [Quixel Megaplants Heather](https://www.fab.com/search?q=Quixel+Heather) |
| `Shrub_European_Spindle` | Optional edge shrub | [Quixel Megaplants European Spindle](https://www.fab.com/search?q=Quixel+European+Spindle) |
| `Plant_Dry_Common_Reeds` | Installed, referenced only by older graphs | [Quixel Megaplants Dry Common Reed](https://www.fab.com/search?q=Quixel+Dry+Common+Reed) |
| `Shrub_Beach_Rose` | Optional shrub | [Quixel Megaplants Beach Rose](https://www.fab.com/search?q=Quixel+Beach+Rose) |

---

## 4. Quixel Megascans (Free on Fab — 3D Props, Plants & Surfaces)

Install into `Content/Fab/Megascans/`. Each row includes the exact Quixel Asset ID so you can locate the identical asset directly on Fab.

### 3D Assets (`Content/Fab/Megascans/3D/`)
| Asset Name | Quixel ID | Fab Link |
| --- | --- | --- |
| Beach Sand With Pebbles | `weosabwga` | [Search `weosabwga` on Fab](https://www.fab.com/search?q=weosabwga) |
| Bolete Mushrooms | `pdvcB` | [Search `pdvcB` on Fab](https://www.fab.com/search?q=pdvcB) |
| Broken Stump | `rkswd` | [Search `rkswd` on Fab](https://www.fab.com/search?q=rkswd) |
| Fallen Log | `rjjw2` | [Search `rjjw2` on Fab](https://www.fab.com/search?q=rjjw2) |
| Granite Cliff | `rivav` | [Search `rivav` on Fab](https://www.fab.com/search?q=rivav) |
| Japanese Arched Wooden Bridge | `veqhdjt` | [Search `veqhdjt` on Fab](https://www.fab.com/search?q=veqhdjt) |
| Japanese Stone Bridge | `ve1hfee` | [Search `ve1hfee` on Fab](https://www.fab.com/search?q=ve1hfee) |
| Military Trenches Bridge Wood | `ydzjbgv` | [Search `ydzjbgv` on Fab](https://www.fab.com/search?q=ydzjbgv) |
| Military Trenches Duckboard Wood | `ydxqcasga` | [Search `ydxqcasga` on Fab](https://www.fab.com/search?q=ydxqcasga) |
| Modular Wooden Fence | `xfrobaziy` | [Search `xfrobaziy` on Fab](https://www.fab.com/search?q=xfrobaziy) |
| Mossy Forest Boulder | `wfstcdnaw` | [Search `wfstcdnaw` on Fab](https://www.fab.com/search?q=wfstcdnaw) |
| Mossy Log | `tjrtcibda` | [Search `tjrtcibda` on Fab](https://www.fab.com/search?q=tjrtcibda) |
| Mossy Mounds | `tkwwacofa` | [Search `tkwwacofa` on Fab](https://www.fab.com/search?q=tkwwacofa) |
| Mossy Rock Formation | `wjwqfcy` | [Search `wjwqfcy` on Fab](https://www.fab.com/search?q=wjwqfcy) |
| Mossy Tree Stump | `qdyf7` | [Search `qdyf7` on Fab](https://www.fab.com/search?q=qdyf7) |
| Nordic Forest Cliff Large | `xibsff1` | [Search `xibsff1` on Fab](https://www.fab.com/search?q=xibsff1) |
| Nordic Forest Cluster Rock Small | `xjijdiz` | [Search `xjijdiz` on Fab](https://www.fab.com/search?q=xjijdiz) |
| Nordic Forest Tree Stump Birch Medium | `th5hcjjfa` | [Search `th5hcjjfa` on Fab](https://www.fab.com/search?q=th5hcjjfa) |
| Old Wooden Beam | `wggnehx` | [Search `wggnehx` on Fab](https://www.fab.com/search?q=wggnehx) |
| Wooden Bench | `wjfjahl` | [Search `wjfjahl` on Fab](https://www.fab.com/search?q=wjfjahl) |
| Wooden Boat | `vemgdcmbw` | [Search `vemgdcmbw` on Fab](https://www.fab.com/search?q=vemgdcmbw) |
| Wooden Crate | `udribbjqx` | [Search `udribbjqx` on Fab](https://www.fab.com/search?q=udribbjqx) |
| Wooden Table | `ulzrcgoaw` | [Search `ulzrcgoaw` on Fab](https://www.fab.com/search?q=ulzrcgoaw) |

### 3D Plants (`Content/Fab/Megascans/Plants/`)
| Asset Name | Quixel ID | Fab Link |
| --- | --- | --- |
| Carolana Water Lily | `uc2jdibia` | [Search `uc2jdibia` on Fab](https://www.fab.com/search?q=uc2jdibia) |
| Clover Varieties | `rbpof` | [Search `rbpof` on Fab](https://www.fab.com/search?q=rbpof) |
| Grass Clumps | `rbdoo` | [Search `rbdoo` on Fab](https://www.fab.com/search?q=rbdoo) |
| Tall Grass | `rbEkI` | [Search `rbEkI` on Fab](https://www.fab.com/search?q=rbEkI) |
| Tundra Grass | `wk2oaeyqx` | [Search `wk2oaeyqx` on Fab](https://www.fab.com/search?q=wk2oaeyqx) |
| Wild Grass | `vlkhcbxia` | [Search `vlkhcbxia` on Fab](https://www.fab.com/search?q=vlkhcbxia) |

### Surfaces (`Content/Fab/Megascans/Surfaces/`)
| Asset Name | Quixel ID | Fab Link |
| --- | --- | --- |
| Fine Gravel | `pjwu60` | [Search `pjwu60` on Fab](https://www.fab.com/search?q=pjwu60) |
| Forest Path | `vl4lccvn` | [Search `vl4lccvn` on Fab](https://www.fab.com/search?q=vl4lccvn) |
| Gravel Dirt Road | `ukgjeadew` | [Search `ukgjeadew` on Fab](https://www.fab.com/search?q=ukgjeadew) |
| Littered Dirt Road | `vgxidii` | [Search `vgxidii` on Fab](https://www.fab.com/search?q=vgxidii) |
| Mossy Ground | `te4efhel` | [Search `te4efhel` on Fab](https://www.fab.com/search?q=te4efhel) |
| Pine Forest Floor | `wjxsbax` | [Search `wjxsbax` on Fab](https://www.fab.com/search?q=wjxsbax) |

### Quixel support content
Installing any Megascans/Megaplants via Fab also pulls in shared Quixel material functions (`Content/Fab/MaterialFunctions/QMF_*`), `QMPC_GlobalFoliageActor` and Fab texture folders. These are part of the Quixel packs and covered by the same Fab Standard License.

> **Note on links:** Fab does not offer stable per-asset URLs without logging in, so links above are Fab *search* links (Megascans: search by the Quixel ID shown). Verify the exact listing before relying on it.

---

## 5. Rebuilding World Partition PCG Caches Locally

After installing the Fab assets above into `unreal/UnrealCycling/Content/`:

1. Generate the full-skirted sunlit-edge spruce variants:
   `unreal/UnrealCycling/Scripts/build_sunedge_spruces.py`
2. Regenerate the 54 World Partition trail-corridor PCG tiles on `/Game/Maps/AlpineForest40km`:
   `unreal/UnrealCycling/Scripts/regen_waldmantel_all.py`
3. *(Optional)* Pre-warm the local `WindowsEditor` DerivedDataCache for stutter-free `-game` launches:
   `UnrealEditor-Cmd.exe UnrealCycling.uproject -run=DerivedDataCache -fill -Map=/Game/Maps/AlpineForest40km -TargetPlatform=WindowsEditor`
