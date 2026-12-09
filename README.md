# E-közmű SHP --> DXF konverzió

Az [E-közmű](https://e-epites.hu) adatszolgáltatás SHP állományait formázott, rétegekre bontott és jelkulcsosított DXF állományba konvertálja **önálló Python szkripttel (QGIS telepítése nélkül)**.

## Főbb funkciók
* **QGIS-mentes működés:** Közvetlenül a nyers E-közmű `.shp` fájlokból dolgozik, nem igényel előzetes átnevezést vagy külső térinformatikai szoftvert.
* **Sablon alapú DXF generálás:** A mellékelt `E-kozmu_shp2dxf_sablon.dxf` rajzsablonra építve automatikusan átveszi a rétegszíneket, vonaltípusokat és vonalvastagságokat (M=1:500-as léptékhez igazított `0.5`-ös vonaltípus-léptékkel).
* **Beágyazott CSV szabályrendszer:** A szkript fejlécében található `SZABALYOK_CSV` táblázatban egyszerűen bővíthetők a szolgáltatók, az attribútum-szűrések, és egyetlen kulcsszóval (`nem_kell`) kikapcsolhatók azok a rétegek, amelyeket szakági adatszolgáltatásból már megkaptál.
* **Automatikus védőövezet-generálás:** Képes a vezetékek köré megadott méter sugarú, ívesen lekerekített és összefüggő poligonokká egyesített biztonsági övezetet (pl. szénhidrogén vezetékeknél 2,0 m) rajzolni.
* **Részletes naplózás (`log.txt` és `warning.txt`):** Külön figyelmeztető fájlba gyűjti, ha új, még nem definiált szolgáltató bukkan fel, vagy ha hiányos attribútumok miatt tartalék (`NODATA`) rétegre kellett menteni az adatokat.

---

## Követelmények és telepítés

A futtatáshoz **Python 3** és az alábbi külső könyvtárak telepítése szükséges:

```bash
pip install geopandas shapely ezdxf
```

---

## Könyvtárszerkezet

```text
shp2dxf/
├── E-kozmu_shp2dxf-v9.py          # A fő konvertáló szkript
├── E-kozmu_shp2dxf_sablon.dxf     # Előre formázott CAD sablonfájl
├── data/                          # Ide kell kicsomagolni a nyers E-közmű adatokat
├── log.txt                        # Részletes futási napló (automatikusan jön létre)
├── warning.txt                    # Figyelmeztetések listája (csak hiba/hiány esetén jön létre)
└── <ugyszam>_export.dxf           # A kész, formázott kimeneti DXF fájl
```

---

## Használati utasítás

1. **Adatok előkészítése:** Csomagold ki az E-közműtől kapott ZIP állomány tartalmát (`.shp`, `.shx`, `.dbf`, `.prj`, `.cpg`) a szkript mappája alatti **`data`** almappába.
2. **Szabályok ellenőrzése (opcionális):** Ha egy adott szolgáltató adatait nem szeretnéd a kimeneti DXF-be (mert például tervezői/szakági adatszolgáltatásként külön megkaptad), nyisd meg a `.py` fájlt, és a fejlécben lévő `SZABALYOK_CSV` táblázatban írd a sor végére a `nem_kell` kapcsolót.
3. **Futtatás:** Indítsd el a szkriptet a főkönyvtárból parancssorból vagy dupla kattintással:
   ```bash
   python E-kozmu_shp2dxf-v9.py
   ```
4. **Eredmény ellenőrzése:**
   * A kész rajz `<adatszolgáltatás_száma>_export.dxf` néven jön létre a főkönyvtárban.
   * Ha a mappában megjelent a `warning.txt`, érdemes belenézni: jelzi, ha új távközlési szolgáltató (új ID) szerepelt a csomagban, vagy ha valamelyik réteg attribútumhiány miatt tartalék rétegre került.
5. **Takarítás:** A következő munka előtt egyszerűen töröld a `data` mappa tartalmát.

---

## A `SZABALYOK_CSV` felépítése

A szkript elején található konfigurációs zóna pontosvesszővel (`;`) tagolt oszlopai:

| Oszlop | Leírás | Példa |
| :--- | :--- | :--- |
| `id` | A szolgáltató E-közmű azonosítója a fájlnévből (`*` = minden szolgáltató) | `102` vagy `*` |
| `reteg_kod` | Az E-közmű rétegtípus kódja a fájlnévből | `hi1`, `el1`, `sz1` |
| `nev` | A szolgáltató vagy szakág olvasható neve (a naplózáshoz) | `MagyarTelekom` |
| `feltetel` | QGIS/SQL jellegű szűrési feltétel, vagy `"NODATA"` tartalék ág | `"V_ELHMOD"=1` |
| `cel_reteg` | A cél DXF réteg neve a sablonban | `EKOZM_HIRKOZLES_VEZ_L_MagyarTelekom` |
| `ovezet` | Védőövezet sugara méterben (üresen hagyva nem készül) | `2` |
| `ovezet_reteg` | A generált védőövezet cél DXF rétege | `EKOZM_SZENHIDROGEN_BIZT_OV` |
| `kapcsolo` | `nem_kell` esetén az adott sor tartalma kimarad az exportból | `nem_kell` |

---

## Licenc
A projekt a [GPL-3.0](LICENSE) licenc feltételei szerint szabadon használható és módosítható.
