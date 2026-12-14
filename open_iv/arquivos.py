"""
Nomes de arquivo, pastas de destino e gravacao CSV no padrao da campanha
(01_Gestao/Padrao_Arquivos_e_Metadados.md):

    <amostra>_<pad>_<guia>-<etapa>_<parametro>_<AAAAMMDD-HHMMSS>.csv

Cabecalho com linhas '# chave: valor', separador ',', decimal '.', UTF-8.
Nunca sobrescreve: se o nome ja existir, acrescenta _2, _3...
"""
import csv
import json
import math
import os
import re
from datetime import datetime

PASTAS_GUIA = {
    "G03": "12_Substrato_Rserie", "G04": "20_IV", "G05": "21_Multinivel",
    "G06": "22_Taxa_Varredura", "G07": "23_Limiar_Volatil", "G08": "30_Ciclos",
    "G09": "31_Retencao", "G10": "32_Pulsos", "G11": "33_Sinapse",
    "G15": "60_Temperatura", "G16": "61_Luz", "G17": "62_Voc",
    "G18": "70_Estruturas_Teste",
}

CAMPOS_CABECALHO = ["amostra", "pad", "grupo", "guia_etapa", "sessao", "data_hora_inicio",
                    "operador", "instrumento", "programa_versao", "luz", "T_amb_C",
                    "UR_pct", "parametros", "observacao"]


def tag_v(v, prefixo="V"):
    """+8.0 -> 'Vp8p0'; -1.0 -> 'Vm1p0' (sinal p/m e virgula como p)."""
    s = "m" if v < 0 else "p"
    txt = f"{abs(v):.2f}".rstrip("0")
    if txt.endswith("."):
        txt += "0"
    return f"{prefixo}{s}{txt.replace('.', 'p')}"


def tag_num(x, sufixo=""):
    """0.5 -> '0p5' (sem sinal)."""
    txt = f"{x:g}".replace(".", "p").replace("-", "m")
    return txt + sufixo


def limpar(s):
    s = (s or "").strip()
    s = re.sub(r"[\\/:*?\"<>|\s]+", "-", s)
    return s.strip("-_")


def nome_arquivo(amostra, pad, guia_etapa, parametro, quando=None, ext=".csv"):
    quando = quando or datetime.now()
    partes = [limpar(amostra) or "AMOSTRA", limpar(pad) or "PAD", limpar(guia_etapa) or "G00-X"]
    if limpar(parametro):
        partes.append(limpar(parametro))
    partes.append(quando.strftime("%Y%m%d-%H%M%S"))
    return "_".join(partes) + ext


def pasta_destino(raiz, guia_etapa, amostra):
    """
    Se a raiz for a pasta da campanha (Caracterizacao_Eletrica_Definitiva) e a guia
    tiver pasta propria, grava em <raiz>/<pasta da tecnica>/dados/<amostra>/.
    Caso contrario, grava em <raiz>/<amostra>/.
    """
    raiz = raiz or os.path.join(os.path.expanduser("~"), "Documents", "Open-IV_dados")
    cod = (guia_etapa or "").split("-")[0].upper()
    am = limpar(amostra) or "AMOSTRA"
    if cod in PASTAS_GUIA and os.path.isdir(os.path.join(raiz, PASTAS_GUIA[cod])):
        return os.path.join(raiz, PASTAS_GUIA[cod], "dados", am)
    return os.path.join(raiz, am)


def caminho_livre(caminho):
    if not os.path.exists(caminho):
        return caminho
    base, ext = os.path.splitext(caminho)
    k = 2
    while os.path.exists(f"{base}_{k}{ext}"):
        k += 1
    return f"{base}_{k}{ext}"


def _fmt_val(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int,)):
        return str(v)
    if isinstance(v, float):
        if math.isnan(v):
            return "nan"
        return f"{v:.9g}"
    try:
        import numpy as np
        if isinstance(v, np.generic):
            return _fmt_val(v.item())
    except Exception:
        pass
    return str(v)


def _fmt_cab(v):
    if isinstance(v, dict):
        return "; ".join(f"{k}={_fmt_cab(x)}" for k, x in v.items())
    if isinstance(v, float):
        return f"{v:.6g}"
    if isinstance(v, (list, tuple)):
        return ", ".join(_fmt_cab(x) for x in v)
    return str(v).replace("\n", " ")


def escrever_csv(caminho, cabecalho, colunas, linhas):
    """Grava o CSV; retorna o caminho efetivo (nunca sobrescreve)."""
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    caminho = caminho_livre(caminho)
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        for k in CAMPOS_CABECALHO:
            if k in cabecalho:
                f.write(f"# {k}: {_fmt_cab(cabecalho[k])}\n")
        for k, v in cabecalho.items():
            if k not in CAMPOS_CABECALHO:
                f.write(f"# {k}: {_fmt_cab(v)}\n")
        f.write(",".join(colunas) + "\n")
        for ln in linhas:
            f.write(",".join(_fmt_val(ln.get(c)) for c in colunas) + "\n")
    return caminho


# ============================================================ gravacao de um Arquivo do motor (1.3.0)
def cabecalho(arq, meta, k, versao):
    """
    Cabecalho completo de um arquivo de medida. meta: amostra, pad, grupo, sessao, inicio (datetime),
    operador, instrumento, luz, T_amb_C, UR_pct, observacao; opcional extra_cabecalho (dict).
    k: Keithley2400 (configuracao e limites). versao: texto 'Open-IV x.y.z'.
    """
    cab = {"amostra": meta["amostra"], "pad": meta["pad"], "grupo": meta["grupo"],
           "guia_etapa": arq.etapa, "sessao": meta["sessao"],
           "data_hora_inicio": meta["inicio"].isoformat(timespec="seconds"),
           "operador": meta["operador"], "instrumento": meta["instrumento"],
           "programa_versao": versao, "luz": meta["luz"], "T_amb_C": meta["T_amb_C"],
           "UR_pct": meta["UR_pct"], "parametros": arq.meta, "observacao": meta["observacao"],
           "config_instrumento": {"terminais": k.cfg["terminais"], "quatro_fios": k.cfg["quatro_fios"],
                                  "saida_off": k.cfg["modo_off"], "autozero_DC": k.cfg["autozero"],
                                  "display_off": k.cfg["display_off"], "baud": k.baud, "rede_Hz": k.lfr,
                                  "sobrecarga_SDM_ms": round(k.sobrecarga_s * 1e3, 4),
                                  "limite_V_amostra": k.v_max, "limite_I_amostra_A": k.i_max},
           "temporizacao": "listas executadas pelo 2400 (custom sweep); t_s = carimbo de tempo do 2400"}
    cab.update(meta.get("extra_cabecalho") or {})
    cab["arquivo_gravado_em"] = datetime.now().isoformat(timespec="seconds")
    for kk, v in (arq.resumo or {}).items():
        cab[f"resumo_{kk}"] = v
    return cab


def gravar_arquivo(arq, meta, k, versao, log=None):
    """
    Grava o Arquivo (nome, pasta, cabecalho) e registra a dose no livro do pad.
    meta['pasta'] (opcional) substitui a pasta de destino (ex.: calibracao de sessao).
    Retorna o caminho gravado ou None.
    """
    log = log or (lambda m, t="info": None)
    if not meta.get("autosalvar", True) or not arq.linhas:
        if arq.linhas:
            log(f"(nao gravado: autosalvar desligado) {arq.etapa} {arq.param}", "warn")
        return None
    pasta = meta.get("pasta") or pasta_destino(meta["raiz"], arq.etapa, meta["amostra"])
    nome = nome_arquivo(meta["amostra"], meta["pad"], arq.etapa, arq.param)
    try:
        cab = cabecalho(arq, meta, k, versao)
        Q, E = (arq.resumo or {}).get("dose_Q_C"), (arq.resumo or {}).get("dose_E_J")
        Q0 = E0 = None
        if Q is not None:
            try:
                Q0, E0 = dose_acumulada(meta["raiz"], meta["amostra"], meta["pad"])
                cab["dose_acum_pad_Q_C"], cab["dose_acum_pad_E_J"] = Q0 + Q, E0 + (E or 0.0)
                cab["dose_livro"] = caminho_dose(meta["raiz"], meta["amostra"])
            except Exception as e:
                log(f"(livro de dose ilegivel: {e})", "warn")
        c = escrever_csv(os.path.join(pasta, nome), cab, arq.colunas, arq.linhas)
        log(f"Gravado: {c}", "info")
        if Q0 is not None:
            try:
                registrar_dose(meta["raiz"], meta["amostra"], {
                    "gravado_em": datetime.now().isoformat(timespec="seconds"), "pad": meta["pad"],
                    "guia_etapa": arq.etapa, "arquivo": os.path.basename(c), "dose_Q_C": float(Q),
                    "dose_E_J": float(E or 0.0), "Q_acum_pad_C": Q0 + Q, "E_acum_pad_J": E0 + (E or 0.0)})
                log(f"Dose: {Q*1e3:.3g} mC neste arquivo; acumulada no pad {meta['pad']}: {(Q0+Q)*1e3:.4g} mC", "info")
            except Exception as e:
                log(f"(livro de dose nao gravado: {e})", "warn")
        return c
    except Exception as e:
        log(f"ERRO ao gravar {nome}: {e}", "error")
        return None


# ============================================================ dose acumulada por pad
COLS_DOSE = ["gravado_em", "pad", "guia_etapa", "arquivo", "dose_Q_C", "dose_E_J", "Q_acum_pad_C", "E_acum_pad_J"]


def caminho_dose(raiz, amostra):
    """Livro de dose da amostra: <raiz>/Open-IV_dose_<amostra>.csv (uma linha por arquivo gravado)."""
    raiz = raiz or os.path.join(os.path.expanduser("~"), "Documents", "Open-IV_dados")
    return os.path.join(raiz, f"Open-IV_dose_{limpar(amostra) or 'AMOSTRA'}.csv")


def dose_acumulada(raiz, amostra, pad):
    """Soma (Q em C, E em J) ja registrada para o pad no livro de dose."""
    c = caminho_dose(raiz, amostra)
    Q = E = 0.0
    if os.path.exists(c):
        with open(c, encoding="utf-8", newline="") as f:
            for ln in csv.DictReader(f):
                if (ln.get("pad") or "") == (pad or ""):
                    try:
                        Q += float(ln.get("dose_Q_C") or 0); E += float(ln.get("dose_E_J") or 0)
                    except ValueError:
                        pass
    return Q, E


def registrar_dose(raiz, amostra, linha):
    c = caminho_dose(raiz, amostra)
    os.makedirs(os.path.dirname(c), exist_ok=True)
    novo = not os.path.exists(c)
    with open(c, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS_DOSE, extrasaction="ignore")
        if novo:
            w.writeheader()
        w.writerow({k: (_fmt_val(v) if isinstance(v, float) else v) for k, v in linha.items()})
    return c


# ============================================================ configuracao persistente
def pasta_config():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    p = os.path.join(base, "Open-IV")
    os.makedirs(p, exist_ok=True)
    return p


def carregar_config():
    try:
        with open(os.path.join(pasta_config(), "config.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def salvar_config(d):
    try:
        with open(os.path.join(pasta_config(), "config.json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
