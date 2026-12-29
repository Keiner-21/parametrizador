"""Pruebas unitarias y de integración para los módulos del Parametrizador."""
import sys
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import openpyxl  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402
from core import anexo as AX  # noqa: E402
from core import diagnostico as D  # noqa: E402
from core import ham as H  # noqa: E402
from core import motor as M  # noqa: E402
from core import utils as U  # noqa: E402


def test_utils_normalizacion():
    assert U.norm_codigo("12345") == "012345"
    assert U.norm_codigo("89.0.2.08") == "890208"
    assert U.norm_codigo("890201.0") == "890201"
    assert U.parse_pesos("$ 35.400,50") == 35400.5
    assert U.redondear(35400.5) == 35401
    assert U.limpiar_nit("900.358.922-1") == "900358922"
    assert U.contratos_en_texto("CONTRATO No. 20001S50060873-24") == ["20001S50060873-24"]


def test_anexo_saneamiento_encabezados_y_stream():
    enc, reps = AX.sanitizar_columnas([1001, None, "TARIFA", "TARIFA"])
    assert enc == ["COL_1", "COL_2", "TARIFA", "TARIFA_2"]
    assert len(reps) == 3

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([None, None, None])
    ws.append(["", "", ""])
    ws.append(["CODIGO", "DESCRIPCION", "TARIFA_ACUERDO"])
    ws.append(["890201", "CONSULTA DE PRIMERA VEZ MEDICINA GENERAL", 35000.4])
    ws.append(["937300", "TERAPIA OCUPACIONAL INTEGRAL", 42000])
    buf = BytesIO()
    wb.save(buf)
    buf.name = "anexo_prueba.xlsx"

    desc = AX.abrir_anexo(buf)
    info = AX.inspeccionar(desc["archivo"], desc["tipo"], desc["hojas"][0], fila_enc=0)
    assert info["sugerencias"]["codigo"] == "CODIGO"
    assert info["sugerencias"]["descripcion"] == "DESCRIPCION"
    assert info["sugerencias"]["tarifa"] == "TARIFA_ACUERDO"
    items = pd.concat(
        list(AX.iterar_items(desc["archivo"], desc["tipo"], desc["hojas"][0], 0,
                             info["columnas"], "CODIGO", "DESCRIPCION", "TARIFA_ACUERDO")),
        ignore_index=True,
    )
    assert len(items) == 2
    assert items["TARIFA_ANEXO"].tolist() == [35000.4, 42000.0]


def test_reparacion_csv_disfrazado_de_xlsx():
    buf = BytesIO(b"CODIGO;DESCRIPCION;TARIFA\n890201;CONSULTA GENERAL;35000\n")
    buf.name = "mal_formato.xlsx"
    hojas_rep, rep = D.reparar_archivo_anexo(buf)
    assert "CSV" in hojas_rep
    crudo = pd.concat(list(hojas_rep.values()), ignore_index=True)
    buf_rep = BytesIO(crudo.to_csv(index=False, header=False).encode("utf-8-sig"))
    desc = AX.abrir_anexo(buf_rep, nombre="mal_formato.csv")
    assert desc["tipo"] == "csv"
    info = AX.inspeccionar(desc["archivo"], desc["tipo"], desc["hojas"][0])
    assert info["sugerencias"]["codigo"] == "CODIGO"


def test_motor_modificados_y_exporte_excel():
    orig = pd.DataFrame([
        {
            "FILA": 1, "CODIGO_ANEXO": "890201", "DESCRIPCION_ANEXO": "CONSULTA",
            "TARIFA_ANEXO": 35000.4, "TARIFA_REDONDEADA": 35000, "TIPO": "CUPS",
            "CODIGO_FINAL": "890201", "DESCRIPCION_HAM": "CONSULTA", "ESTADO_CODIGO": "VIGENTE",
            "CAMBIO_CODIGO": "NO", "SIMILITUD_DESC": 100, "REVISAR": "NO",
            "OBSERVACION": "", "ALTERNATIVAS": "", "FUENTE": "CUPS",
        },
        {
            "FILA": 2, "CODIGO_ANEXO": "937300", "DESCRIPCION_ANEXO": "TERAPIA",
            "TARIFA_ANEXO": 40000, "TARIFA_REDONDEADA": 40000, "TIPO": "CUPS",
            "CODIGO_FINAL": "937301", "DESCRIPCION_HAM": "TERAPIA", "ESTADO_CODIGO": "HOMOLOGADO",
            "CAMBIO_CODIGO": "SI", "SIMILITUD_DESC": 95, "REVISAR": "NO",
            "OBSERVACION": "Homologado", "ALTERNATIVAS": "", "FUENTE": "Traza",
        },
    ], columns=M.COLS_ANALISIS)

    mod = M.extraer_modificados(orig, orig)
    assert list(mod["ORIGEN_CAMBIO"]) == ["Tarifa redondeada", "Código homologado"]

    tec = M.armar_17anex(orig, "900123", "CLINICA TEST", ["C1"])
    cmp_df = pd.DataFrame([{
        "FILA_ANALISIS": 0, "CONTRATO": "C1", "CODIGO": "890201", "DESCRIPCION": "CONSULTA",
        "TARIFA_ANEXO": 35000, "TARIFA_HAM": 35000, "CODIGO_HAM_SUGERIDO": None,
        "ACCION": "OK", "RESULTADO": "OK",
    }], columns=H.COLUMNAS_CMP)
    res = M.resumen(orig, tec, "900123", "CLINICA TEST", ["C1"], cmp_df)

    xlsx = M.exportar_excel(tec, orig, res, cmp_df, None)
    wb = openpyxl.load_workbook(BytesIO(xlsx))
    assert {"Tecnologías_", "Hoja1", "ANALISIS", "RESUMEN", "CRUCE_HAM"}.issubset(wb.sheetnames)

    xlsx_vacio = M.exportar_excel(tec.iloc[0:0], orig.iloc[0:0], res, None, None)
    wb_v = openpyxl.load_workbook(BytesIO(xlsx_vacio))
    assert {"Tecnologías_", "Hoja1", "ANALISIS", "RESUMEN"}.issubset(wb_v.sheetnames)

    mod_xlsx = M.exportar_modificados_excel(mod, "900123", "CLINICA TEST", cmp_df)
    wb_m = openpyxl.load_workbook(BytesIO(mod_xlsx))
    assert {"MODIFICADOS", "RESUMEN_CAMBIOS"}.issubset(wb_m.sheetnames)


def test_volumen_bloques_y_cruce_ham(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VOLUMEN_DIR", tmp_path)
    base_fake = SimpleNamespace(
        traza=pd.DataFrame(), traza_min=pd.DataFrame(),
        idx_2025={}, idx_antes={}, idx_min={},
        servicios={"890201": {"desc": "CONSULTA GENERAL", "tipo": "CUPS"}},
        subcodigos={}, subs_por_base={}, medicamentos={}, insumos={}, paquetes={}, apoyos={},
        desc_codigos=[], desc_textos=[], desc_orig=[], desc_tipos=[],
    )
    buf = BytesIO(b"CODIGO,DESCRIPCION,TARIFA\n890201,CONSULTA GENERAL,35000\n890202,OTRO,0\n")
    buf.name = "volumen.csv"
    desc = AX.abrir_anexo(buf)
    info = AX.inspeccionar(desc["archivo"], desc["tipo"], desc["hojas"][0], base=base_fake)
    meta = M.procesar_volumen(base_fake, desc["archivo"], desc["tipo"], desc["hojas"][0],
                              info["fila_enc"], info["columnas"], "CODIGO", "DESCRIPCION", "TARIFA",
                              clave="test_vol")
    assert meta["filas"] == 2
    th = pd.DataFrame([{"CONTRATO": "C1", "CODIGO": "890201", "TARIFA_HAM": 35000,
                        "DESCRIPCION_HAM": "CONSULTA GENERAL", "TIPO_HAM": "CUPS",
                        "N_REGISTROS": 1, "TARIFAS_DISTINTAS": 1}])
    cnt, archivos = M.resumir_comparativo_iter(
        H.iterar_comparacion_ham(M.iterar_analisis_volumen(meta), th, ["C1"], base_fake),
        meta["carpeta"],
    )
    assert cnt["OK"] == 1
    assert len(archivos) >= 1


def test_diagnostico_registro_y_autoreparacion(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "_ARCHIVO", tmp_path / "diag.jsonl")
    monkeypatch.setattr(D, "_TEXTO", tmp_path / "diag.log")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-secreto-largo-12345")
    D.registrar("Prueba", RuntimeError("fallo con sk-or-v1-secreto-largo-12345"))
    regs = D.cargar()
    assert len(regs) == 1
    assert "sk-or-v1-secreto-largo-12345" not in regs[0]["mensaje"]
    assert "***" in regs[0]["mensaje"]
    acciones = D.auto_reparar()
    assert all(a["estado"] == "OK" for a in acciones)
