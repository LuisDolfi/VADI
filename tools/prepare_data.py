import geopandas as gpd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW  = ROOT / "data" / "raw"
PROD = ROOT / "data" / "prod"
OUT  = PROD / "posadas_layers.gpkg"

def pick_latest(pattern: str):
    files = sorted(RAW.glob(pattern))
    return files[-1] if files else None

layers = {
    "calles":    pick_latest("calles_posadas*_raw.json"),
    "avenidas":  pick_latest("avenidas_posadas*_raw.json"),
    "chacras":   pick_latest("chacras_posadas*_raw.json"),   # soporta fecha
    "edificios": pick_latest("edificios_posadas*_raw.json"),
    "manzanas": pick_latest("manzanas_posadas*_raw.json") or pick_latest("manzanero_posadas*_raw.json"),
}

# recreamos limpio (evita que quede 'manzanero')
if OUT.exists():
    OUT.unlink()

mode = "w"
for name, path in layers.items():
    if not path:
        print(f"[WARN] No hay archivo para {name}")
        continue
    gdf = gpd.read_file(path)
    if gdf.crs:
        gdf = gdf.to_crs(4326)
    # normaliza nombres de columnas a lower
    gdf = gdf.rename(columns={c: c.lower() for c in gdf.columns})
    gdf.to_file(OUT, layer=name, driver="GPKG", mode=mode)
    mode = "a"
    print(f"[OK] {name}: {len(gdf)} features")

print(f"Listo → {OUT}")