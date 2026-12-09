import csv
import io
import re
from datetime import datetime
from pathlib import Path
import ezdxf
import geopandas as gpd
from shapely.ops import unary_union

###################################################################################################
# SZABÁLYOK KONFIGURÁCIÓS ZÓNA (Bármikor bővíthető új sorokkal)
# Formátum: id;reteg_kod;nev;feltetel;cel_reteg;ovezet;ovezet_reteg;kapcsolo
# Tipp:
# - Az 'id' helyére írt '*' karakter minden olyan szolgáltatóra vonatkozik, akinek nincs egyedi sora.
# - Az 'ovezet' méterben értendő (ha üres vagy 0, nem készül övezet).
# - A 'kapcsolo' arra szolgál, hogy egy tartalom NE kerüljön a dxf-be, mert pl a szolgáltató szakágiban már odaadta. Érték ebben az esetbe: "nem_kell"
###################################################################################################
SZABALYOK_CSV = """
id;reteg_kod;nev;feltetel;cel_reteg;ovezet;ovezet_reteg;kapcsolo
*;el1;Villamos_energia;"V_SZALLMOD"=2 AND "V_ELHMOD"=2;EKOZM_ELEKTROMOS_VEZ_FOLD_KIF;;;
*;el1;Villamos_energia;"V_SZALLMOD"=1 AND "V_ELHMOD"=2;EKOZM_ELEKTROMOS_VEZ_FOLD_KOF;;;
*;el1;Villamos_energia;"V_SZALLMOD"=3 AND "V_ELHMOD"=2;EKOZM_ELEKTROMOS_VEZ_FOLD_NAF;;;
*;el1;Villamos_energia;"V_SZALLMOD"=2 AND "V_ELHMOD"=1;EKOZM_ELEKTROMOS_VEZ_LEG_KIF;;;
*;el1;Villamos_energia;"V_SZALLMOD"=1 AND "V_ELHMOD"=1;EKOZM_ELEKTROMOS_VEZ_LEG_KOF;;;
*;el1;Villamos_energia;"V_SZALLMOD"=3 AND "V_ELHMOD"=1;EKOZM_ELEKTROMOS_VEZ_LEG_NAF;;;
*;el1;Villamos_energia;"NODATA";EKOZM_ELEKTROMOS_VEZ_EGYEB;;;
*;vi1;Vizvezetek;"V_SZALLKOZ">=1;EKOZM_VIZELLATAS_VEZETEK;;;
*;vi1;Vizvezetek;"NODATA";EKOZM_VIZELLATAS_VEZETEK_EGYEB;;;
*;ve1;Vizelvezetes;"V_SZALLKOZ"=1 OR "V_SZALLKOZ"=2;EKOZM_VIZELVEZETES_SZ_VEZ;;;
*;ve1;Vizelvezetes;"V_SZALLKOZ"=3 OR "V_SZALLKOZ"=4 OR "V_SZALLKOZ"=5;EKOZM_VIZELVEZETES_CS_VEZ;;;
*;ve1;Vizelvezetes;"NODATA";EKOZM_VIZELVEZETES_VEZ_EGYEB;;;
*;sz1;Gazvezetek;"V_SZALLKOZ">=1;EKOZM_SZENHIDROGEN_VEZ;2;EKOZM_SZENHIDROGEN_BIZT_OV;
*;sz1;Gazvezetek;"NODATA";EKOZM_SZENHIDROGEN_VEZ;2;EKOZM_SZENHIDROGEN_BIZT_OV;
*;th1;Tavho;"V_ELHMOD"=1;EKOZM_TAVHO_VEZ_FF;;;
*;th1;Tavho;"V_ELHMOD"=2;EKOZM_TAVHO_VEZ_FA;;;
*;th1;Tavho;"NODATA";EKOZM_TAVHO_HIBAS_LEKERDEZES;;;
1492;el1;PannonViz;"V_SZALLMOD"=2 AND "V_ELHMOD"=2;EKOZM_ELEKTROMOS_VEZ_FOLD_KIF_PV;;;
1492;el1;PannonViz;"V_SZALLMOD"=1 AND "V_ELHMOD"=2;EKOZM_ELEKTROMOS_VEZ_FOLD_KOF_PV;;;
1492;el1;PannonViz;"V_SZALLMOD"=3 AND "V_ELHMOD"=2;EKOZM_ELEKTROMOS_VEZ_FOLD_NAF_PV;;;
1492;el1;PannonViz;"V_SZALLMOD"=2 AND "V_ELHMOD"=1;EKOZM_ELEKTROMOS_VEZ_LEG_KIF_PV;;;
1492;el1;PannonViz;"V_SZALLMOD"=1 AND "V_ELHMOD"=1;EKOZM_ELEKTROMOS_VEZ_LEG_KOF_PV;;;
1492;el1;PannonViz;"V_SZALLMOD"=3 AND "V_ELHMOD"=1;EKOZM_ELEKTROMOS_VEZ_LEG_NAF_PV;;;
1492;el1;PannonViz;"NODATA";EKOZM_ELEKTROMOS_VEZ_PV;;;
102;hi1;MagyarTelekom;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_L_MagyarTelekom;;;nem_kell
102;hi1;MagyarTelekom;"V_ELHMOD"=2;EKOZM_HIRKOZLES_VEZ_F_MagyarTelekom;;;nem_kell
102;hi1;MagyarTelekom;"V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_A_MagyarTelekom;;;nem_kell
102;hi1;MagyarTelekom;"NODATA";EKOZM_HIRKOZLES_VEZ_MagyarTelekom;;;
210;hi1;2Connect;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_2Connect;;;
210;hi1;2Connect;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_2Connect;;;
210;hi1;2Connect;"NODATA";EKOZM_HIRKOZLES_VEZ_2Connect;;;
73;hi1;Vidanet;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_Vidanet;;;
73;hi1;Vidanet;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_Vidanet;;;
73;hi1;Vidanet;"NODATA";EKOZM_HIRKOZLES_VEZ_Vidanet;;;
48;hi1;Vodafone;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_Vodafone;;;
48;hi1;Vodafone;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_Vodafone;;;
48;hi1;Vodafone;"NODATA";EKOZM_HIRKOZLES_VEZ_Vodafone;;;
160;hi1;Invitel;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_Invitel;;;
160;hi1;Invitel;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_Invitel;;;
160;hi1;Invitel;"NODATA";EKOZM_HIRKOZLES_VEZ_Invitel;;;
161;hi1;Invitech;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_Invitech;;;
161;hi1;Invitech;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_Invitech;;;
161;hi1;Invitech;"NODATA";EKOZM_HIRKOZLES_VEZ_Invitech;;;
345;hi1;HirSat;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_HirSat;;;
345;hi1;HirSat;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_HirSat;;;
345;hi1;HirSat;"NODATA";EKOZM_HIRKOZLES_VEZ_HirSat;;;
44;hi1;MVM_Net;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_MVM_Net;;;
44;hi1;MVM_Net;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_MVM_Net;;;
44;hi1;MVM_Net;"NODATA";EKOZM_HIRKOZLES_VEZ_MVM_Net;;;
212;hi1;KabelszatNet;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_KabelszatNet;;;
212;hi1;KabelszatNet;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_KabelszatNet;;;
212;hi1;KabelszatNet;"NODATA";EKOZM_HIRKOZLES_VEZ_KabelszatNet;;;
228;hi1;MicroWave;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_MicroWave;;;
228;hi1;MicroWave;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_MicroWave;;;
228;hi1;MicroWave;"NODATA";EKOZM_HIRKOZLES_VEZ_MicroWave;;;
54;hi1;MagyarHalozatepito;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_MagyarHalozatepito;;;
54;hi1;MagyarHalozatepito;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_MagyarHalozatepito;;;
54;hi1;MagyarHalozatepito;"NODATA";EKOZM_HIRKOZLES_VEZ_MagyarHalozatepito;;;
712;hi1;Sitel;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_Sitel;;;
712;hi1;Sitel;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_Sitel;;;
712;hi1;Sitel;"NODATA";EKOZM_HIRKOZLES_VEZ_Sitel;;;
412;hi1;MosonTelecom;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_MosonTelecom;;;
412;hi1;MosonTelecom;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_MosonTelecom;;;
412;hi1;MosonTelecom;"NODATA";EKOZM_HIRKOZLES_VEZ_MosonTelecom;;;
392;hi1;GergiHalo;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_GergiHalo;;;
392;hi1;GergiHalo;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_GergiHalo;;;
392;hi1;GergiHalo;"NODATA";EKOZM_HIRKOZLES_VEZ_GergiHalo;;;
263;hi1;EuroCable;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_EuroCable;;;
263;hi1;EuroCable;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_EuroCable;;;
263;hi1;EuroCable;"NODATA";EKOZM_HIRKOZLES_VEZ_EuroCable;;;
2112;hi1;Pro-M;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_Pro-M;;;
2112;hi1;Pro-M;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_Pro-M;;;
2112;hi1;Pro-M;"NODATA";EKOZM_HIRKOZLES_VEZ_Pro-M;;;
2137;hi1;MAVIR;"V_ELHMOD"=1;EKOZM_HIRKOZLES_VEZ_FF_MAVIR;;;
2137;hi1;MAVIR;"V_ELHMOD"=2 OR "V_ELHMOD"=3;EKOZM_HIRKOZLES_VEZ_FA_MAVIR;;;
2137;hi1;MAVIR;"NODATA";EKOZM_HIRKOZLES_VEZ_MAVIR;;;
"""
###################################################################################################
# KONFIGURÁCIÓS ZÓNA VÉGE
###################################################################################################

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "data"
TEMPLATE_DXF = SCRIPT_DIR / "E-kozmu_shp2dxf_sablon.dxf"
LOG_FILE = SCRIPT_DIR / "log.txt"
WARNING_FILE = SCRIPT_DIR / "warning.txt"

MONITORED_LAYER_CODES = {"hi1", "el1", "vi1", "ve1", "th1"}
POLYLINE_LTSCALE = 0.5


class Logger:
    def __init__(self, log_path: Path, warn_path: Path):
        self.log_path = log_path
        self.warn_path = warn_path
        self.warnings = []
        if self.warn_path.exists():
            self.warn_path.unlink()
        with open(self.log_path, "w", encoding="utf-8") as f:
            f.write(f"=== E-KÖZMŰ FELDOLGOZÁS INDÍTÁSA: {datetime.now():%Y-%m-%d %H:%M:%S} ===\n")
            f.write(f"Script könyvtár: {SCRIPT_DIR}\n")
            f.write(f"Adat könyvtár:   {DATA_DIR}\n\n")

    def info(self, msg: str):
        print(msg)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(f"[INFO] {msg}\n")

    def warn(self, msg: str):
        print(f"FIGYELMEZTETÉS: {msg}")
        self.warnings.append(msg)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(f"[WARNING] {msg}\n")

    def save_warnings(self):
        if self.warnings:
            with open(self.warn_path, "w", encoding="utf-8") as f:
                f.write(f"=== FIGYELMEZTETÉSEK ({datetime.now():%Y-%m-%d %H:%M:%S}) ===\n\n")
                for w in self.warnings:
                    f.write(f"- {w}\n")
            self.info(f"\n! {len(self.warnings)} figyelmeztetés rögzítve ide: {self.warn_path.name}")
        else:
            self.info("\nMinden ellenőrzés hiba és figyelmeztetés nélkül lefutott.")


def qgis_expr_to_pandas(expr: str) -> str:
    py_expr = re.sub(r'"([A-Za-z_][A-Za-z0-9_]*)"', lambda m: m.group(1).upper(), expr)
    py_expr = re.sub(r"(?<![<>!=])=(?!=)", "==", py_expr)
    py_expr = re.sub(r"\bAND\b", "and", py_expr, flags=re.IGNORECASE)
    py_expr = re.sub(r"\bOR\b", "or", py_expr, flags=re.IGNORECASE)
    return py_expr


def load_embedded_rules(csv_text: str):
    rules = []
    f = io.StringIO(csv_text.strip())
    reader = csv.DictReader(f, delimiter=";")
    for row in reader:
        if not row.get("id"):
            continue
        ovezet_raw = (row.get("ovezet") or "").strip().replace(",", ".")
        try:
            ovezet_val = float(ovezet_raw) if ovezet_raw else 0.0
        except ValueError:
            ovezet_val = 0.0

        rules.append({
            "id": row["id"].strip(),
            "reteg_kod": row["reteg_kod"].strip(),
            "nev": row["nev"].strip(),
            "feltetel": (row.get("feltetel") or "").strip(),
            "cel_reteg": (row.get("cel_reteg") or "").strip(),
            "ovezet": ovezet_val,
            "ovezet_reteg": (row.get("ovezet_reteg") or "").strip(),
            "kapcsolo": (row.get("kapcsolo") or "").strip().strip('"').lower(),
        })
    return rules


def add_geometries_to_dxf(geometries, dxf_doc, layer_name: str, logger: Logger, is_buffer: bool = False) -> int:
    if not layer_name:
        return 0
    if layer_name not in dxf_doc.layers:
        dxf_doc.layers.add(name=layer_name)

    msp = dxf_doc.modelspace()
    count = 0
    attribs = {"layer": layer_name, "ltscale": POLYLINE_LTSCALE}

    for geom in geometries:
        if geom is None or geom.is_empty:
            continue
        parts = geom.geoms if hasattr(geom, "geoms") else [geom]
        for part in parts:
            gtype = part.geom_type
            if gtype == "LineString":
                msp.add_lwpolyline([(p[0], p[1]) for p in part.coords], dxfattribs=attribs)
                count += 1
            elif gtype == "Polygon":
                msp.add_lwpolyline([(p[0], p[1]) for p in part.exterior.coords], close=True, dxfattribs=attribs)
                count += 1
                for interior in part.interiors:
                    msp.add_lwpolyline([(p[0], p[1]) for p in interior.coords], close=True, dxfattribs=attribs)
            elif gtype == "Point":
                msp.add_point((part.x, part.y), dxfattribs={"layer": layer_name})
                count += 1

    if count > 0:
        label = "Övezet" if is_buffer else "Exportálva"
        logger.info(f"    -> {label}: {layer_name} ({count} elem)")
    return count


def export_rule_result(gdf_subset, rule: dict, dxf_doc, logger: Logger) -> int:
    if gdf_subset is None or gdf_subset.empty:
        return 0

    exported = add_geometries_to_dxf(gdf_subset.geometry, dxf_doc, rule["cel_reteg"], logger, is_buffer=False)

    dist = rule["ovezet"]
    buf_layer = rule["ovezet_reteg"]
    if dist > 0 and buf_layer:
        valid_geoms = [g for g in gdf_subset.geometry if g is not None and not g.is_empty]
        if valid_geoms:
            buffered = [g.buffer(dist, cap_style="round", join_style="round", resolution=16) for g in valid_geoms]
            merged = unary_union(buffered)
            buf_parts = list(merged.geoms) if hasattr(merged, "geoms") else [merged]
            add_geometries_to_dxf(buf_parts, dxf_doc, buf_layer, logger, is_buffer=True)

    return exported


def save_dxf_safely(doc, base_path: Path, logger: Logger):
    target = base_path
    counter = 1
    while True:
        try:
            doc.saveas(target)
            logger.info(f"\nDXF fájl sikeresen mentve: {target.name}")
            return
        except PermissionError:
            logger.warn(f"A célfájl nyitva van vagy zárolt ({target.name}), mentés új néven...")
            target = base_path.with_name(f"{base_path.stem}_{counter}{base_path.suffix}")
            counter += 1


def main():
    logger = Logger(LOG_FILE, WARNING_FILE)
    rules = load_embedded_rules(SZABALYOK_CSV)
    logger.info(f"Beágyazott szabályok betöltve: {len(rules)} sor")

    if not DATA_DIR.exists():
        logger.warn(f"Nem található a 'data' mappa itt: {DATA_DIR}")
        logger.save_warnings()
        return

    shp_files = sorted(DATA_DIR.glob("*.shp"))
    logger.info(f"Talált SHP fájlok száma a 'data' mappában: {len(shp_files)}\n")

    if not shp_files:
        logger.warn("Nem található egyetlen .shp fájl sem a 'data' mappában!")
        logger.save_warnings()
        return

    if TEMPLATE_DXF.exists():
        try:
            doc = ezdxf.readfile(TEMPLATE_DXF)
            logger.info(f"Sablon DXF sikeresen betöltve: {TEMPLATE_DXF.name}")
        except Exception as e:
            logger.warn(f"Nem sikerült megnyitni a sablon DXF-et ({TEMPLATE_DXF.name}): {e}. Üres rajz készül.")
            doc = ezdxf.new("R2010")
    else:
        logger.warn(f"Nem található a sablon fájl ({TEMPLATE_DXF.name}), alapértelmezett üres DXF készül.")
        doc = ezdxf.new("R2010")

    doc.header["$LTSCALE"] = POLYLINE_LTSCALE
    ugyszam = None

    for shp_path in shp_files:
        parts = shp_path.stem.split("_")
        if len(parts) < 4:
            logger.info(f"Kihagyva (nem szabványos E-közmű fájlnév): {shp_path.name}")
            continue

        if ugyszam is None:
            ugyszam = parts[0]

        szolg_id = parts[1]
        reteg_kod = parts[3]

        matching_rules = [r for r in rules if r["id"] == szolg_id and r["reteg_kod"] == reteg_kod]
        if not matching_rules:
            matching_rules = [r for r in rules if r["id"] == "*" and r["reteg_kod"] == reteg_kod]

        if not matching_rules:
            if reteg_kod in MONITORED_LAYER_CODES:
                logger.warn(f"Hiányzó szabály kritikus réteghez! Fájl: {shp_path.name} | Szolgáltató ID: {szolg_id} | Rétegkód: {reteg_kod}")
            else:
                logger.info(f"Kihagyva (nincs szabály, nem kritikus réteg): {shp_path.name} [ID: {szolg_id}, Réteg: {reteg_kod}]")
            continue

        szolg_nev = matching_rules[0]["nev"]
        logger.info(f"Feldolgozás: {shp_path.name} -> Szolgáltató: {szolg_nev} (ID: {szolg_id}), Réteg: {reteg_kod}")

        try:
            gdf = gpd.read_file(shp_path)
            gdf.columns = [c.upper() if c.lower() != "geometry" else c for c in gdf.columns]
        except Exception as e:
            logger.warn(f"Nem sikerült beolvasni a fájlt ({shp_path.name}): {e}")
            continue

        if gdf.empty:
            logger.info("    -> Üres SHP fájl (0 feature), kihagyva.")
            continue

        normal_rules = [r for r in matching_rules if r["feltetel"].strip('"').upper() != "NODATA"]
        nodata_rules = [r for r in matching_rules if r["feltetel"].strip('"').upper() == "NODATA"]

        matched_any_normal = False
        query_failed = False

        for rule in normal_rules:
            raw_cond = rule["feltetel"]
            is_disabled = (rule["kapcsolo"] == "nem_kell")
            try:
                if raw_cond:
                    py_cond = qgis_expr_to_pandas(raw_cond)
                    filtered_gdf = gdf.query(py_cond)
                else:
                    filtered_gdf = gdf

                if not filtered_gdf.empty:
                    matched_any_normal = True
                    if is_disabled:
                        logger.info(f"    -> Kikapcsolva ('nem_kell'): {rule['cel_reteg']} ({len(filtered_gdf)} elem kihagyva)")
                    else:
                        export_rule_result(filtered_gdf, rule, doc, logger)
            except Exception as e:
                query_failed = True
                avail_cols = [c for c in gdf.columns if c.lower() != "geometry"]
                logger.warn(f"Attribútum lekérdezési hiba a(z) {shp_path.name} fájlban ({szolg_nev} | {reteg_kod}) a '{raw_cond}' feltételnél: {e} | Elérhető oszlopok: {avail_cols}")

        if (query_failed or not matched_any_normal) and nodata_rules:
            fb_rule = nodata_rules[0]
            if fb_rule["kapcsolo"] == "nem_kell":
                logger.info(f"    -> Tartalék ('NODATA') ág kikapcsolva ('nem_kell'): {fb_rule['cel_reteg']} ({len(gdf)} elem kihagyva)")
            else:
                logger.warn(f"Átállás tartalék ('NODATA') rétegre: {shp_path.name} -> {fb_rule['cel_reteg']} (értelmezhető paraméter hiánya miatt)")
                export_rule_result(gdf, fb_rule, doc, logger)
        elif (query_failed or not matched_any_normal) and not nodata_rules:
            logger.warn(f"Nincs exportált elem és nincs 'NODATA' tartalék szabály sem definiálva ehhez: {shp_path.name} ({szolg_nev} | {reteg_kod})")

    dxf_prefix = ugyszam if ugyszam else "EKOZMU"
    output_dxf = SCRIPT_DIR / f"{dxf_prefix}_export.dxf"

    save_dxf_safely(doc, output_dxf, logger)
    logger.save_warnings()


if __name__ == "__main__":
    main()
