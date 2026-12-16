"""
Especificacao das medidas MIS sem interface grafica (1.3.0).

Cada aba do Open-IV guarda os seus campos como valores de tela (texto, larguras em ms,
referencia 'P -3.5 50 10'). Este modulo concentra, em funcoes puras:
    PADROES[aba]   valores iniciais dos campos (os mesmos da construcao da aba)
    PRESETS[aba]   predefinicoes dos guias da campanha
    p_<aba>(c)     conversao campos -> dicionario do motor (listas, larguras em s, parse_ref,
                   validacao de limites do 2400)
A GUI (gui/mis.py) e o Autonomous-IV usam as mesmas funcoes; nada e duplicado.
"""
from .medidas import parse_lista, parse_ref

FAIXAS_I = ["AUTO", "1e-6", "1e-5", "1e-4", "1e-3", "1e-2", "1e-1", "1"]
MODOS_T = ["Instrumento (lista)", "Ponto a ponto (ao vivo)"]
T_LOG = "1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000"


# ============================================================ leitura de campos (valores de tela)
def _val(x):
    t = str(x).strip().replace(",", ".")
    try:
        return float(t)
    except ValueError:
        raise ValueError(f"Valor invalido: '{x}'")


def _txt(x):
    return str(x if x is not None else "").strip()


def _lista(x):
    if isinstance(x, (list, tuple)):
        return [float(v) for v in x]
    return parse_lista(str(x if x is not None else ""))


def _b(x):
    if isinstance(x, str):
        return x in ("1", "True", "true")
    return bool(x)


def _faixa(txt):
    return "AUTO" if txt == "AUTO" else float(txt)


def _modo(txt):
    return "hw" if txt.startswith("Instrumento") else "pp"


def _vertices(x, nome="Vertices"):
    v = _lista(x)
    if len(v) < 2:
        raise ValueError(f"{nome}: informe ao menos dois valores (ex.: -5, 10, -5).")
    return v


def _validar_limites(vmax, compliance):
    if vmax > 210:
        raise ValueError("O Keithley 2400 fonte no maximo 210 V.")
    if vmax > 21 and compliance > 0.105:
        raise ValueError("Acima de 21 V a compliance maxima do 2400 e 105 mA.")
    if compliance > 1.05:
        raise ValueError("Compliance maxima do 2400: 1,05 A.")


def _segmentos(txt):
    txt = (txt or "").strip()
    if not txt:
        raise ValueError("Informe os segmentos 'V:duracao' (ex.: 8:30, 0:30).")
    sep = ";" if ";" in txt else ","
    out = []
    for item in txt.split(sep):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError(f"Segmento '{item}' sem ':' (formato V:duracao).")
        a, b = item.split(":", 1)
        out.append((float(a.replace(",", ".")), float(b.replace(",", "."))))
    return out


# ============================================================ valores iniciais dos campos
_DC = dict(passo=0.1, atraso=0.1, nplc=1, compliance=0.01, faixa_i="AUTO")
_PULSO = dict(base=0.0, nplc_pulso=0.01, compliance=0.01, auto_corrigir=True)
_LEITURA_PULSO = dict(V_read=1.0, t_read=0.2, media_read=0.1, nplc_read=1, faixa_i="AUTO",
                      n_imediata=0, leitura_precisao=True)
_PREPARO = dict(preparo="nenhum", prep_vertices="0, 10, 0", prep_passo=0.1, prep_atraso=0.1,
                prep_V=7.0, prep_w=50, prep_n=1)

ETAPAS = {"AbaIV": "G04-E2", "AbaMultinivel": "G05-M1", "AbaPulsos": "G10-P1", "AbaSinapse": "G11-S1",
          "AbaCiclos": "G08-C1", "AbaRetencao": "G09-R2", "AbaTransiente": "G17"}

PADROES = {
    "AbaIV": dict(vertices="-5, 10, -5", **_DC, medir_v=True, modo=MODOS_T[0], n_lacos=3, rotulo="L",
                  atrasos="", aleatorio=True, V_ba="0.5, 1, 2, 3, 4, -1"),
    "AbaMultinivel": dict(modo="Leitura simples", V_leitura="1, 2", t_on=1.0, media=0.5, nplc_l=1, n_amostras=10,
                          repeticoes=1, intervalo=0, valores="4, 5, 6, 7, 8, 10", aleatorio=True,
                          v_reset="0, -5, 0", v_set="0, 10, 0", **_DC),
    "AbaPulsos": dict(modo="SET", V_set=7.0, w_set=50, V_reset=-3.5, w_reset=50, n_set=1, n_reset=1, atraso_leitura=0, amplitudes="4, 5, 6, 7, 8, 9",
                      w_fixo=50, larguras="1, 2, 5, 10, 50, 100", V_fixo=7.0, aleatorio=True,
                      reset_ref="P -3.5 50 10", n_prep=5, repeticoes=2, n_pulsos=10, periodo=0,
                      **_PULSO, **_LEITURA_PULSO),
    "AbaSinapse": dict(modo="LTP/LTD", n_pot=50, V_pot=7.0, n_dep=50, V_dep=-3.5, ciclos=10, V=6.0,
                       dts="0.1, 0.2, 0.5, 1, 2, 5, 10", reps=5, reset_ref="P -3.5 50 10", aleatorio=True,
                       w=50, w_dep=0, **_PULSO, **_LEITURA_PULSO),
    "AbaCiclos": dict(modo="DC", N=500, v_set="0, 10, 0", v_reset="0, -5, 0", guardar_curvas=True, **_DC,
                      Vp_set=7.0, Vp_reset=-4.0, w=50, nplc_pulso=0.01, V_read=1.0, t_read=0.2, media_read=0.1,
                      nplc_read=1, bloco=100, parar_ruptura=True, fp_cada=0, fp_Vset=7.0, fp_Vreset=-3.5, fp_w=50),
    "AbaRetencao": dict(**_PREPARO, V_read=1.0, t_on=1.0, media=0.5, nplc=1, compliance=0.01, faixa_i="AUTO",
                        agenda="Tempos (lista)", tempos=T_LOG, periodo=1.0, n_leituras=100, entre="0 V"),
    "AbaTransiente": dict(modo="V fixo -> I(t)", segmentos="8:30, 0:30", dur_voc=300, limite_v=5.0, intervalo=0.5,
                          rapida_n=0, rapida_dt=0.002, nplc=1, compliance=0.01, faixa_i="AUTO", **_PREPARO),
}

# ============================================================ predefinicoes (guias da campanha)
PRESETS = {
    "AbaIV": {
        "G04-E1 pad virgem 0>+1>0 V (p1V)": dict(vertices="0, 1, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E1", param="p1V", atrasos=""),
        "G04-E1 pad virgem 0>-1>0 V (m1V)": dict(vertices="0, -1, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E1", param="m1V", atrasos=""),
        "G04-E1 repeticao 0>+1>0 V (p1V_rep)": dict(vertices="0, 1, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E1", param="p1V_rep", atrasos=""),
        "G04-EF formacao SET 0>+10>0 V (FSET)": dict(vertices="0, 10, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-EF", param="FSET", atrasos=""),
        "G04-EF formacao RESET 0>-5>0 V (FRESET)": dict(vertices="0, -5, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-EF", param="FRESET", atrasos=""),
        "G04-E2 PS551-0h  -5>+10>-5 V (5 lacos)": dict(vertices="-5, 10, -5", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=5, rotulo="L", etapa="G04-E2", param="", atrasos=""),
        "Etapa 0 / recuperacao: 1 laco -5>+10>-5 V (Lrec)": dict(vertices="-5, 10, -5", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, rotulo="L", etapa="G04-E2", param="Lrec", atrasos=""),
        "G04-E2 PS550-0h  -10>+10>-10 V, 50 mA": dict(rotulo="L", vertices="-10, 10, -10", passo=0.1, atraso=0.1, compliance=0.05, n_lacos=3, etapa="G04-E2", param="", atrasos=""),
        "G04-E2 10 h  -5>+5>-5 V, 50 mA": dict(rotulo="L", vertices="-5, 5, -5", passo=0.1, atraso=0.1, compliance=0.05, n_lacos=3, etapa="G04-E2", param="", atrasos=""),
        "G04-E3 RESET 0>-5>0 V": dict(vertices="0, -5, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="RESET", atrasos=""),
        "G04-E3 leitura HRS 0>+3>0 V (HRS1)": dict(vertices="0, 3, 0", passo=0.05, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="HRS1", atrasos=""),
        "G04-E3 leitura HRS 0>+3>0 V (HRS2)": dict(vertices="0, 3, 0", passo=0.05, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="HRS2", atrasos=""),
        "G04-E3 leitura HRS 0>-1>0 V (HRSneg)": dict(vertices="0, -1, 0", passo=0.05, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="HRSneg", atrasos=""),
        "G04-E3 SET 0>+10>0 V": dict(vertices="0, 10, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="SET", atrasos=""),
        "G04-E3 leitura LRS 0>+3>0 V (LRS1)": dict(vertices="0, 3, 0", passo=0.05, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="LRS1", atrasos=""),
        "G04-E3 leitura LRS 0>+3>0 V (LRS2)": dict(vertices="0, 3, 0", passo=0.05, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="LRS2", atrasos=""),
        "G04-E3 leitura LRS 0>-1>0 V (LRSneg)": dict(vertices="0, -1, 0", passo=0.05, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="LRSneg", atrasos=""),
        "G06 taxa: 5 atrasos sorteados x 2 lacos": dict(vertices="-5, 10, -5", passo=0.1, n_lacos=2, rotulo="L", etapa="G06", param="", atrasos="0.01, 0.03, 0.1, 0.3, 1", aleatorio=True),
        "G06 repeticao final 0,1 s (Lfim)": dict(vertices="-5, 10, -5", passo=0.1, atraso=0.1, n_lacos=2, rotulo="Lfim", etapa="G06", param="", atrasos="0.1", aleatorio=False),
        "G06 PS550-0h: +10>+20>+10 V": dict(vertices="10, 20, 10", passo=0.1, n_lacos=2, compliance=0.05, etapa="G06", param="", atrasos="0.03, 0.1, 0.3", aleatorio=True),
        "G07-T1 formacao 0>+25>0 V, 50 mA": dict(vertices="0, 25, 0", passo=0.1, atraso=0.1, compliance=0.05, n_lacos=1, etapa="G07-T1", param="", atrasos=""),
        "G07-T2 limiar +10>+20>+10 V (5 lacos)": dict(vertices="10, 20, 10", passo=0.1, atraso=0.1, compliance=0.05, n_lacos=5, etapa="G07-T2", param="", atrasos=""),
        "G07-T6 lado negativo 0>-20>0 V": dict(vertices="0, -20, 0", passo=0.1, atraso=0.1, compliance=0.05, n_lacos=1, etapa="G07-T6", param="", atrasos=""),
        "G15 HRS/LRS leitura lenta 0>+3>0 V": dict(vertices="0, 3, 0", passo=0.05, atraso=0.1, n_lacos=1, etapa="G15", param="HRS_T300", atrasos=""),
        "G16-L2 I-V 0>+10>0 V (escuro/luz)": dict(vertices="0, 10, 0", passo=0.1, atraso=0.1, n_lacos=1, etapa="G16-L2", param="escuro", atrasos=""),
        "G16-L3 ramo -V 0>-5>0 V": dict(vertices="0, -5, 0", passo=0.1, atraso=0.1, n_lacos=1, etapa="G16-L3", param="escuro", atrasos=""),
    },
    "AbaMultinivel": {
        "Leitura +1 V e +2 V (1 s, media 0,5 s)": dict(modo="Leitura simples", V_leitura="1, 2", t_on=1, media=0.5, repeticoes=1, etapa="G05", param="RD"),
        "G05-M1 V_max 4,5,6,7,8,10 V (2 rep.)": dict(modo="M1: serie de V_max", valores="4, 5, 6, 7, 8, 10", repeticoes=2, aleatorio=True, v_reset="0, -5, 0", etapa="G05-M1"),
        "G05-M1 reduzido (6 e 10 V)": dict(modo="M1: serie de V_max", valores="6, 10", repeticoes=2, aleatorio=True, etapa="G05-M1"),
        "G05-M2 compliance 0,2..5 mA": dict(modo="M2: serie de compliance", valores="0.0002, 0.0005, 0.001, 0.002, 0.005", repeticoes=1, aleatorio=True, v_set="0, 10, 0", v_reset="0, -5, 0", etapa="G05-M2"),
        "G05-M3 V_reset -1..-5 V": dict(modo="M3: serie de V_reset", valores="-1, -2, -3, -4, -5", repeticoes=1, aleatorio=True, v_set="0, 10, 0", etapa="G05-M3"),
    },
    "AbaPulsos": {
        "G10-FP impressao digital (3x +7/-3,5 V, 50 ms)": dict(modo="Alternado", V_set=7, V_reset=-3.5, w_set=50, w_reset=50, n_pulsos=6, reset_ref="", V_read=1, t_read=1, media_read=0.5, aleatorio=False, etapa="G10-FP", param="FP"),
        "G10-P5 mapa do RESET (V x largura, 2 rep.)": dict(modo="Matriz RESET", amplitudes="-2, -2.5, -3, -3.5, -4, -5", larguras="5, 20, 100, 500", n_pulsos=3, n_prep=5, repeticoes=2, V_set=7, w_set=50, aleatorio=True, reset_ref="", V_read=1, etapa="G10-P5", param="MAPA-RESET"),
        "G10-P1 SET +4..+9 V (ref. 10 pulsos -3,5 V)": dict(modo="Amplitudes", amplitudes="4, 5, 6, 7, 8, 9", w_fixo=50, n_pulsos=10, aleatorio=True, reset_ref="P -3.5 50 10", V_read=1, etapa="G10-P1", param="SET"),
        "G10-P1 RESET -1..-5 V (ref. 10 pulsos +7 V)": dict(modo="Amplitudes", amplitudes="-1, -2, -3, -4, -5", w_fixo=50, n_pulsos=10, aleatorio=True, reset_ref="P 7 50 10", V_read=1, etapa="G10-P1", param="RESET"),
        "G10-P2 larguras a +7 V (ref. pulsos)": dict(modo="Larguras", V_fixo=7, larguras="1, 2, 5, 10, 50, 100", n_pulsos=10, aleatorio=True, reset_ref="P -3.5 50 10", etapa="G10-P2", param="Vp7p0"),
        "G10-P2 larguras a -3,5 V (ref. pulsos)": dict(modo="Larguras", V_fixo=-3.5, larguras="1, 2, 5, 10, 50, 100", n_pulsos=10, aleatorio=True, reset_ref="P 7 50 10", etapa="G10-P2", param="Vm3p5"),
        "G10-P4 comparacao 13/05/2026 (+7/-3,5 V, leitura +4 V)": dict(modo="Amplitudes", amplitudes="7, -3.5", w_fixo=50, n_pulsos=100, aleatorio=False, reset_ref="", V_read=4, etapa="G10-P4", param=""),
        "Alternado SET/RESET": dict(modo="Alternado", V_set=7, V_reset=-3.5, w_set=50, w_reset=50, n_pulsos=20, reset_ref="", etapa="G10", param="ALT"),
    },
    "AbaSinapse": {
        "G11-S1 LTP/LTD 50x(+7 V) / 50x(-3,5 V), 10 ciclos": dict(modo="LTP/LTD", n_pot=50, V_pot=7, n_dep=50, V_dep=-3.5, ciclos=10, V_read=1, etapa="G11-S1", param="LTP-LTD"),
        "G11-S1 ciclo extra com leitura +4 V": dict(modo="LTP/LTD", n_pot=50, V_pot=7, n_dep=50, V_dep=-3.5, ciclos=1, V_read=4, etapa="G11-S1", param="RD4V"),
        "G11-S2 amplitude (3 ciclos)": dict(modo="LTP/LTD", n_pot=50, V_pot=6, n_dep=50, V_dep=-2.5, ciclos=3, etapa="G11-S2", param="Vp6p0"),
        "G11-S3 PPF +6 V, dt 0,1..10 s (5 rep.)": dict(modo="PPF", V=6, dts="0.1, 0.2, 0.5, 1, 2, 5, 10", reps=5, reset_ref="P -3.5 50 10", etapa="G11-S3", param="PPF"),
    },
    "AbaCiclos": {
        "G08-C1 DC 500 ciclos (+10 / -5 V, leitura +1 V)": dict(modo="DC", N=500, v_set="0, 10, 0", v_reset="0, -5, 0", V_read=1, t_read=0.2, bloco=100, etapa="G08-C1"),
        "G08-C2 pulsado 1000 ciclos (+7 / -4 V)": dict(modo="Pulsado", N=1000, Vp_set=7, Vp_reset=-4, w=50, V_read=1, t_read=0.2, bloco=100, etapa="G08-C2"),
        "G08-C3 recuperacao: 50 ciclos DC": dict(modo="DC", N=50, v_set="0, 10, 0", v_reset="0, -5, 0", bloco=100, etapa="G08-C3"),
        "[E1] G08-C1 DC 500 ciclos + F-P a cada 100": dict(modo="DC", N=500, v_set="0, 10, 0", v_reset="0, -5, 0", V_read=1, t_read=0.2, bloco=100, fp_cada=100, fp_w=50, fp_Vset=7, fp_Vreset=-3.5, etapa="G08-C1"),
        "[E2] G08-C2 pulsos 50 ms (+7/-3,5 V), 10^4 + F-P a cada 1000": dict(modo="Pulsado", N=10000, Vp_set=7, Vp_reset=-3.5, w=50, V_read=1, t_read=0.2, bloco=1000, fp_cada=1000, fp_w=50, fp_Vset=7, fp_Vreset=-3.5, etapa="G08-C2"),
        "[E3] G08-C2 pulsos curtos w_op (+7/-3,5 V), 10^4 + F-P a cada 1000": dict(modo="Pulsado", N=10000, Vp_set=7, Vp_reset=-3.5, w=5, V_read=1, t_read=0.2, bloco=1000, fp_cada=1000, fp_w=50, fp_Vset=7, fp_Vreset=-3.5, etapa="G08-C2"),
    },
    "AbaRetencao": {
        "G09-R1 perturbacao +1 V (1000 x 0,1 s, 0,9 s a 0 V)": dict(preparo="varredura", prep_vertices="0, 10, 0", V_read=1, t_on=0.1, media=0.05, agenda="Periodica", periodo=1.0, n_leituras=1000, entre="0 V", etapa="G09-R1", param="RD1V"),
        "G09-R1 perturbacao +0,5 V": dict(preparo="varredura", prep_vertices="0, 10, 0", V_read=0.5, t_on=0.1, media=0.05, agenda="Periodica", periodo=1.0, n_leituras=1000, entre="0 V", etapa="G09-R1", param="RD0p5V"),
        "G09-R2 retencao LRS (SET, ate 10^4 s)": dict(preparo="varredura", prep_vertices="0, 10, 0", V_read=1, t_on=1, media=0.5, agenda="Tempos (lista)", tempos=T_LOG, entre="0 V", etapa="G09-R2", param="LRS"),
        "G09-R2 retencao HRS (RESET, ate 10^4 s)": dict(preparo="varredura", prep_vertices="0, -5, 0", V_read=1, t_on=1, media=0.5, agenda="Tempos (lista)", tempos=T_LOG, entre="0 V", etapa="G09-R2", param="HRS"),
        "[T1] G09-R2 retencao LRS (SET por 10 pulsos +7 V/50 ms)": dict(preparo="pulsos", prep_V=7, prep_w=50, prep_n=10, V_read=1, t_on=1, media=0.5, agenda="Tempos (lista)", tempos=T_LOG, entre="0 V", etapa="G09-R2", param="LRS"),
        "[T2] G09-R2 retencao HRS (RESET por 10 pulsos -3,5 V/50 ms)": dict(preparo="pulsos", prep_V=-3.5, prep_w=50, prep_n=10, V_read=1, t_on=1, media=0.5, agenda="Tempos (lista)", tempos=T_LOG, entre="0 V", etapa="G09-R2", param="HRS"),
        "[T1] G09-R1 perturbacao +1 V (SET por pulsos)": dict(preparo="pulsos", prep_V=7, prep_w=50, prep_n=10, V_read=1, t_on=0.1, media=0.05, agenda="Periodica", periodo=1.0, n_leituras=1000, entre="0 V", etapa="G09-R1", param="RD1V"),
        "G09-R3 pad de referencia (sem escrita)": dict(preparo="nenhum", V_read=1, t_on=1, media=0.5, agenda="Tempos (lista)", tempos=T_LOG, entre="0 V", etapa="G09-R3", param="REF"),
        "G11-S4 trem de 5 pulsos +7 V, leituras 1..1000 s": dict(preparo="pulsos", prep_V=7, prep_w=50, prep_n=5, V_read=1, t_on=0.2, media=0.1, agenda="Tempos (lista)", tempos="1, 3, 10, 30, 100, 300, 1000", entre="0 V", etapa="G11-S4", param="N5"),
    },
    "AbaTransiente": {
        "G07-T4 manutencao 14 V/60 s -> 9 V/30 s": dict(modo="V fixo -> I(t)", segmentos="14:60, 9:30", intervalo=0.2, compliance=0.05, preparo="nenhum", etapa="G07-T4", param="IT"),
        "G09-R1 DC +1 V por 600 s": dict(modo="V fixo -> I(t)", segmentos="1:600", intervalo=1.0, preparo="varredura", prep_vertices="0, 10, 0", etapa="G09-R1", param="DC1V"),
        "G16-L1 +8 V por 150 s (marque luz ON/OFF)": dict(modo="V fixo -> I(t)", segmentos="8:150", intervalo=0.2, preparo="nenhum", etapa="G16-L1", param="Vp8p0"),
        "G16-L5 / patamar +8 V por 10 s": dict(modo="V fixo -> I(t)", segmentos="8:10", intervalo=0.1, preparo="nenhum", etapa="G15", param="PLAT"),
        "G17 VOC_LRS (SET -> I = 0, 300 s)": dict(modo="I = 0 -> V_oc(t)", dur_voc=300, intervalo=0.5, rapida_n=100, rapida_dt=0.01, preparo="varredura", prep_vertices="0, 10, 0", etapa="G17", param="VOC_LRS"),
        "G17 VOC_HRS (RESET -> I = 0, 300 s)": dict(modo="I = 0 -> V_oc(t)", dur_voc=300, intervalo=0.5, rapida_n=100, rapida_dt=0.01, preparo="varredura", prep_vertices="0, -5, 0", etapa="G17", param="VOC_HRS"),
        "G17 ISC_LRS (SET -> 0 V, 120 s)": dict(modo="V fixo -> I(t)", segmentos="0:120", intervalo=0.5, rapida_n=100, rapida_dt=0.01, preparo="varredura", prep_vertices="0, 10, 0", etapa="G17", param="ISC_LRS"),
        "G17 ISC_HRS (RESET -> 0 V, 120 s)": dict(modo="V fixo -> I(t)", segmentos="0:120", intervalo=0.5, rapida_n=100, rapida_dt=0.01, preparo="varredura", prep_vertices="0, -5, 0", etapa="G17", param="ISC_HRS"),
        "[P] G17 VOC_LRS (10 pulsos +7 V -> I = 0, 300 s)": dict(modo="I = 0 -> V_oc(t)", dur_voc=300, intervalo=0.5, rapida_n=100, rapida_dt=0.01, preparo="pulsos", prep_V=7, prep_w=50, prep_n=10, etapa="G17", param="VOC_LRS"),
        "[P] G17 VOC_HRS (10 pulsos -3,5 V -> I = 0, 300 s)": dict(modo="I = 0 -> V_oc(t)", dur_voc=300, intervalo=0.5, rapida_n=100, rapida_dt=0.01, preparo="pulsos", prep_V=-3.5, prep_w=50, prep_n=10, etapa="G17", param="VOC_HRS"),
        "[P] G17 ISC_LRS (10 pulsos +7 V -> 0 V, 120 s)": dict(modo="V fixo -> I(t)", segmentos="0:120", intervalo=0.5, rapida_n=100, rapida_dt=0.01, preparo="pulsos", prep_V=7, prep_w=50, prep_n=10, etapa="G17", param="ISC_LRS"),
        "[P] G17 ISC_HRS (10 pulsos -3,5 V -> 0 V, 120 s)": dict(modo="V fixo -> I(t)", segmentos="0:120", intervalo=0.5, rapida_n=100, rapida_dt=0.01, preparo="pulsos", prep_V=-3.5, prep_w=50, prep_n=10, etapa="G17", param="ISC_HRS"),
        "G17 VOC_virgem (120 s)": dict(modo="I = 0 -> V_oc(t)", dur_voc=120, intervalo=0.5, preparo="nenhum", etapa="G17", param="VOC_virgem"),
        "Capacitor: degrau 0 -> +1 V -> 0 (carga e absorcao)": dict(modo="V fixo -> I(t)", segmentos="1:60, 0:60", intervalo=0.5, rapida_n=500, rapida_dt=0.002, nplc=0.01, preparo="nenhum", etapa="CAP", param="degrau1V"),
    },
}


# Presets novos da 1.3.0 (etapas das coletaneas que nao tinham predefinicao)
PRESETS["AbaIV"].update({
    "G04-E3 leitura HRS 0>+3>0 V (HRS3)": dict(vertices="0, 3, 0", passo=0.05, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="HRS3", atrasos=""),
    "G04-E3 leitura LRS 0>+3>0 V (LRS3)": dict(vertices="0, 3, 0", passo=0.05, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G04-E3", param="LRS3", atrasos=""),
    "Laco DC final -5>+10>-5 V (Lfin)": dict(vertices="-5, 10, -5", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, rotulo="L", etapa="G04-E2", param="Lfin", atrasos=""),
    "G15 preparo HRS 0>-5>0 V": dict(vertices="0, -5, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G15", param="prepHRS_T300", atrasos=""),
    "G15 preparo LRS 0>+10>0 V": dict(vertices="0, 10, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="G15", param="prepLRS_T300", atrasos=""),
    "G15 laco -5>+10>-5 V": dict(vertices="-5, 10, -5", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, rotulo="L", etapa="G15", param="L_T300", atrasos=""),
    "Calibracao: ponta suspensa 0>+1>0 V (open)": dict(vertices="0, 1, 0", passo=0.1, atraso=0.1, nplc=1, compliance=0.01, n_lacos=1, etapa="open", param="p1V", atrasos=""),
})
PRESETS["AbaPulsos"].update({
    # F-P v2 (16-12-2026, investigacao 10P3/13P5): SET +7 V/200 ms; RESET em trem 3 x -6 V/1 ms; leitura +2 V (0,5 s), 0,5 s apos o pulso
    "G10-FP v2 1a do pad (SET +7 V/200 ms; RESET 3x -6 V/1 ms; leitura +2 V)": dict(modo="Alternado", V_set=7, w_set=200, n_set=1, V_reset=-6, w_reset=1, n_reset=3, n_pulsos=6, reset_ref="", V_read=2, t_read=0.5, media_read=0.3, atraso_leitura=0.5, aleatorio=False, etapa="G10-FP", param="FP"),
    "G10-FP v2 seguinte (RESET 3x -6 V/1 ms primeiro; SET +7 V/200 ms)": dict(modo="Alternado", V_set=-6, w_set=1, n_set=3, V_reset=7, w_reset=200, n_reset=1, n_pulsos=6, reset_ref="", V_read=2, t_read=0.5, media_read=0.3, atraso_leitura=0.5, aleatorio=False, etapa="G10-FP", param="FP"),
    # P7 (15-12-2026): RESET acima de |5 V| com pulsos curtos (<20 ms) para limitar a dose. Mesma estrutura do P6.
    "G10-P7 RESET forte e curto (-5,5..-7 V, 1..10 ms, leitura +2 V)": dict(modo="Matriz RESET", amplitudes="-5.5, -6, -6.5, -7", larguras="1, 2, 5, 10", n_pulsos=3, n_prep=10, repeticoes=2, V_set=7, w_set=50, aleatorio=True, reset_ref="P -5 20 1", V_read=2, t_read=1, media_read=0.5, etapa="G10-P7", param="RESET-FORTE"),
    # P6 (15-12-2026): busca do RESET otimo. Referencia HRS por serie (1 pulso -5 V/20 ms), preparo de 10 SET
    # +7 V/50 ms, leitura a +2 V (janela maior; nao altera o estado), grade V x largura.
    "G10-P6 busca do RESET (V x largura, leitura +2 V)": dict(modo="Matriz RESET", amplitudes="-3, -3.5, -4, -4.5, -5", larguras="2, 5, 10, 20, 50", n_pulsos=3, n_prep=10, repeticoes=2, V_set=7, w_set=50, aleatorio=True, reset_ref="P -5 20 1", V_read=2, t_read=1, media_read=0.5, etapa="G10-P6", param="BUSCA-RESET"),
    # F-P (decisao de 14-12-2026): a 1a F-P do pad usa o preset 'G10-FP impressao digital' (SET primeiro nos 3 pares,
    # porque a 1a polarizacao negativa ja muda o dispositivo); as F-P seguintes, este (RESET primeiro, como no G08).
    "G10-FP impressao digital seguinte (3x -3,5/+7 V, RESET primeiro)": dict(modo="Alternado", V_set=-3.5, V_reset=7, w_set=50, w_reset=50, n_pulsos=6, reset_ref="", V_read=1, t_read=1, media_read=0.5, aleatorio=False, etapa="G10-FP", param="FP"),
    "Trem de RESET 10 x -3,5 V / 50 ms (sem leituras extras)": dict(modo="RESET", V_reset=-3.5, w_reset=50, n_pulsos=10, reset_ref="", V_read=1, t_read=0.2, media_read=0.1, aleatorio=False, etapa="G10", param="RESET10"),
})
PRESETS["AbaCiclos"].update({
    "G08-C3 recuperacao: 50 ciclos pulsados 50 ms + F-P antes e depois": dict(modo="Pulsado", N=50, Vp_set=7, Vp_reset=-3.5, w=50, V_read=1, t_read=0.2, bloco=100, fp_cada=50, fp_w=50, fp_Vset=7, fp_Vreset=-3.5, etapa="G08-C3"),
    "G08-C3 recuperacao: 50 ciclos DC + F-P antes e depois": dict(modo="DC", N=50, v_set="0, 10, 0", v_reset="0, -5, 0", V_read=1, t_read=0.2, bloco=100, fp_cada=50, fp_w=50, fp_Vset=7, fp_Vreset=-3.5, etapa="G08-C3"),
})
PRESETS["AbaRetencao"].update({
    "[T1] G09-R1 perturbacao +0,5 V (SET por pulsos)": dict(preparo="pulsos", prep_V=7, prep_w=50, prep_n=10, V_read=0.5, t_on=0.1, media=0.05, agenda="Periodica", periodo=1.0, n_leituras=1000, entre="0 V", etapa="G09-R1", param="RD0p5V"),
    "G09-R4 leitura unica +1 V (ponta recolocada)": dict(preparo="nenhum", V_read=1, t_on=1, media=0.5, agenda="Tempos (lista)", tempos="0", entre="0 V", etapa="G09-R4", param="d1"),
    "G11-S4 trem de 10 pulsos +7 V, leituras 1..1000 s": dict(preparo="pulsos", prep_V=7, prep_w=50, prep_n=10, V_read=1, t_on=0.2, media=0.1, agenda="Tempos (lista)", tempos="1, 3, 10, 30, 100, 300, 1000", entre="0 V", etapa="G11-S4", param="N10"),
    "G11-S4 trem de 20 pulsos +7 V, leituras 1..1000 s": dict(preparo="pulsos", prep_V=7, prep_w=50, prep_n=20, V_read=1, t_on=0.2, media=0.1, agenda="Tempos (lista)", tempos="1, 3, 10, 30, 100, 300, 1000", entre="0 V", etapa="G11-S4", param="N20"),
    "G11-S4 trem de 50 pulsos +7 V, leituras 1..1000 s": dict(preparo="pulsos", prep_V=7, prep_w=50, prep_n=50, V_read=1, t_on=0.2, media=0.1, agenda="Tempos (lista)", tempos="1, 3, 10, 30, 100, 300, 1000", entre="0 V", etapa="G11-S4", param="N50"),
})

# Campos que toda predefinicao fixa (1.3.0). Antes, um preset so preenchia os campos que listava e o
# resto ficava como o operador tinha deixado (assim um E1 saiu com 50 mA no 10P1). Os valores abaixo sao
# os padroes da PS551-0h (10 mA, NPLC 1, passo 0,1 V, atraso 0,1 s, leitura +1 V); o que o preset ja define
# continua valendo (ex.: os presets da PS550-0h com 50 mA).
_COMPLETAR = {
    "AbaIV": dict(_DC, medir_v=True, modo=MODOS_T[0], n_lacos=1, rotulo="L", atrasos="", aleatorio=True,
                  V_ba="0.5, 1, 2, 3, 4, -1"),
    "AbaMultinivel": dict(_DC, V_leitura="1, 2", t_on=1.0, media=0.5, nplc_l=1, n_amostras=10, repeticoes=1,
                          intervalo=0, aleatorio=True, v_reset="0, -5, 0", v_set="0, 10, 0"),
    "AbaPulsos": dict(_PULSO, **_LEITURA_PULSO, V_set=7.0, w_set=50, V_reset=-3.5, w_reset=50, w_fixo=50,
                      V_fixo=7.0, aleatorio=True, n_prep=5, repeticoes=1, n_pulsos=10, periodo=0, n_set=1, n_reset=1,
                      atraso_leitura=0),
    "AbaSinapse": dict(_PULSO, **_LEITURA_PULSO, w=50, w_dep=0, reset_ref="P -3.5 50 10", aleatorio=True, ciclos=10,
                       reps=5, n_pot=50, n_dep=50),
    "AbaCiclos": dict(_DC, guardar_curvas=True, Vp_set=7.0, Vp_reset=-3.5, w=50, nplc_pulso=0.01, V_read=1.0,
                      t_read=0.2, media_read=0.1, nplc_read=1, parar_ruptura=True, fp_cada=0, fp_Vset=7.0,
                      fp_Vreset=-3.5, fp_w=50),
    "AbaRetencao": dict(_PREPARO, nplc=1, compliance=0.01, faixa_i="AUTO", entre="0 V", periodo=1.0,
                        n_leituras=100, tempos=T_LOG),
    "AbaTransiente": dict(_PREPARO, nplc=1, compliance=0.01, faixa_i="AUTO", rapida_n=0, rapida_dt=0.002,
                          limite_v=5.0, intervalo=0.5),
}
for _aba, _d in PRESETS.items():
    for _pr in _d.values():
        for _k, _v in _COMPLETAR[_aba].items():
            _pr.setdefault(_k, _v)


# ============================================================ campos -> dicionario do motor
def p_iv(c):
    vert = _vertices(c["vertices"])
    comp = _val(c["compliance"])
    _validar_limites(max(abs(v) for v in vert), comp)
    return dict(vertices=vert, passo=_val(c["passo"]), atraso=_val(c["atraso"]), nplc=_val(c["nplc"]),
                compliance=comp, faixa_i=_faixa(c["faixa_i"]), medir_v=_b(c["medir_v"]),
                modo=_modo(c["modo"]), n_lacos=int(_val(c["n_lacos"])), rotulo=_txt(c["rotulo"]) or "L",
                atrasos=_lista(c["atrasos"]), aleatorio=_b(c["aleatorio"]), V_ba=_lista(c["V_ba"]))


def p_multinivel(c):
    p = dict(V_leitura=_lista(c["V_leitura"]), t_on=_val(c["t_on"]), media=_val(c["media"]),
             nplc=_val(c["nplc_l"]), compliance=_val(c["compliance"]), n_amostras=int(_val(c["n_amostras"])),
             repeticoes=int(_val(c["repeticoes"])), intervalo=_val(c["intervalo"]), faixa_i=_faixa(c["faixa_i"]))
    m = c["modo"]
    if m.startswith("Leitura"):
        p["tipo"] = "leitura"
    else:
        modo = {"M1": "Vmax", "M2": "compliance", "M3": "Vreset"}[m[:2]]
        p.update(tipo="serie", modo=modo, valores=_lista(c["valores"]), aleatorio=_b(c["aleatorio"]),
                 v_reset=_vertices(c["v_reset"], "RESET"), v_set=_vertices(c["v_set"], "SET"),
                 passo=_val(c["passo"]), atraso=_val(c["atraso"]), nplc_leitura=p["nplc"], nplc=_val(c["nplc"]))
        if not p["valores"]:
            raise ValueError("Informe os valores da serie.")
        vs = p["v_set"] + p["v_reset"] + (p["valores"] if modo != "compliance" else [])
        comp = max(p["valores"]) if modo == "compliance" else p["compliance"]
        _validar_limites(max(abs(x) for x in vs), comp)
    return p


def _p_leitura(c):
    return dict(V_read=_val(c["V_read"]), t_read=_val(c["t_read"]), media_read=_val(c["media_read"]),
                nplc_read=_val(c["nplc_read"]), faixa_i=_faixa(c["faixa_i"]),
                base=_val(c["base"]), nplc_pulso=_val(c["nplc_pulso"]), compliance=_val(c["compliance"]),
                auto_corrigir=_b(c["auto_corrigir"]), n_leitura_imediata=max(0, int(_val(c["n_imediata"]))),
                leitura_precisao=_b(c["leitura_precisao"]))


def _v_ref(ref):
    if isinstance(ref, dict):
        return [ref["V"]]
    return list(ref or [])


def p_pulsos(c):
    p = _p_leitura(c)
    p.update(modo=c["modo"], V_set=_val(c["V_set"]), w_set=_val(c["w_set"]) / 1e3,
             V_reset=_val(c["V_reset"]), w_reset=_val(c["w_reset"]) / 1e3,
             amplitudes=_lista(c["amplitudes"]), w_fixo=_val(c["w_fixo"]) / 1e3,
             larguras=[x / 1e3 for x in _lista(c["larguras"])], V_fixo=_val(c["V_fixo"]),
             aleatorio=_b(c["aleatorio"]), n_pulsos=int(_val(c["n_pulsos"])), periodo=_val(c["periodo"]),
             reset_ref=parse_ref(_txt(c["reset_ref"])), n_prep=int(_val(c["n_prep"])),
             repeticoes=int(_val(c["repeticoes"])), n_set=int(_val(c.get("n_set", 1))),
             n_reset=int(_val(c.get("n_reset", 1))), atraso_leitura=_val(c.get("atraso_leitura", 0)))
    vs = [p["V_set"], p["V_reset"], p["V_fixo"]] + p["amplitudes"] + _v_ref(p["reset_ref"])
    _validar_limites(max(abs(v) for v in vs), p["compliance"])
    return p


def p_sinapse(c):
    p = _p_leitura(c)
    p.update(modo=c["modo"], n_pot=int(_val(c["n_pot"])), V_pot=_val(c["V_pot"]), n_dep=int(_val(c["n_dep"])),
             V_dep=_val(c["V_dep"]), ciclos=int(_val(c["ciclos"])), V=_val(c["V"]), dts=_lista(c["dts"]),
             reps=int(_val(c["reps"])), reset_ref=parse_ref(_txt(c["reset_ref"])), aleatorio=_b(c["aleatorio"]),
             w=_val(c["w"]) / 1e3, w_dep=_val(c.get("w_dep", 0)) / 1e3)
    _validar_limites(max(abs(p["V_pot"]), abs(p["V_dep"]), abs(p["V"])), p["compliance"])
    return p


def p_ciclos(c):
    p = dict(modo=c["modo"], N=int(_val(c["N"])), v_set=_vertices(c["v_set"]), v_reset=_vertices(c["v_reset"]),
             guardar_curvas=_b(c["guardar_curvas"]), passo=_val(c["passo"]), atraso=_val(c["atraso"]),
             nplc=_val(c["nplc"]), compliance=_val(c["compliance"]), faixa_i=_faixa(c["faixa_i"]),
             Vp_set=_val(c["Vp_set"]), Vp_reset=_val(c["Vp_reset"]), w=_val(c["w"]) / 1e3,
             nplc_pulso=_val(c["nplc_pulso"]), V_read=_val(c["V_read"]), t_read=_val(c["t_read"]),
             media_read=_val(c["media_read"]), nplc_read=_val(c["nplc_read"]), bloco=int(_val(c["bloco"])),
             parar_ruptura=_b(c["parar_ruptura"]), fp_cada=int(_val(c["fp_cada"])),
             fp_Vset=_val(c["fp_Vset"]), fp_Vreset=_val(c["fp_Vreset"]), fp_w=_val(c["fp_w"]) / 1e3)
    _validar_limites(max(map(abs, p["v_set"] + p["v_reset"] + [p["Vp_set"], p["Vp_reset"], p["fp_Vset"], p["fp_Vreset"]])),
                     p["compliance"])
    return p


def _p_preparo(c):
    p = dict(preparo=c["preparo"], prep_passo=_val(c["prep_passo"]), prep_atraso=_val(c["prep_atraso"]),
             prep_V=_val(c["prep_V"]), prep_w=_val(c["prep_w"]) / 1e3, prep_n=int(_val(c["prep_n"])))
    if p["preparo"] == "varredura":
        p["prep_vertices"] = _vertices(c["prep_vertices"], "Preparo")
    return p


def p_retencao(c):
    p = _p_preparo(c)
    p.update(V_read=_val(c["V_read"]), t_on=_val(c["t_on"]), media=_val(c["media"]), nplc=_val(c["nplc"]),
             compliance=_val(c["compliance"]), faixa_i=_faixa(c["faixa_i"]),
             entre="flutuante" if c["entre"].startswith("flut") else "0V")
    if c["agenda"].startswith("Tempos"):
        p["tempos"] = _lista(c["tempos"])
    else:
        p["tempos"] = None
        p["periodo"] = _val(c["periodo"])
        p["n_leituras"] = int(_val(c["n_leituras"]))
        if p["periodo"] < p["t_on"] + 0.05:
            raise ValueError("O periodo deve ser maior que o tempo de leitura (+ ~50 ms de comunicacao).")
    return p


def p_transiente(c):
    p = _p_preparo(c)
    modo = "Voc" if c["modo"].startswith("I = 0") else "V"
    p.update(modo=modo, dur_voc=_val(c["dur_voc"]), limite_v=_val(c["limite_v"]), intervalo=_val(c["intervalo"]),
             rapida_n=int(_val(c["rapida_n"])), rapida_dt=_val(c["rapida_dt"]), nplc=_val(c["nplc"]),
             compliance=_val(c["compliance"]), faixa_i=_faixa(c["faixa_i"]))
    if modo == "V":
        p["segmentos"] = _segmentos(_txt(c["segmentos"]))
        _validar_limites(max(abs(v) for v, _ in p["segmentos"]), p["compliance"])
    return p


CONVERSORES = {"AbaIV": p_iv, "AbaMultinivel": p_multinivel, "AbaPulsos": p_pulsos, "AbaSinapse": p_sinapse,
               "AbaCiclos": p_ciclos, "AbaRetencao": p_retencao, "AbaTransiente": p_transiente}


def metodo_motor(aba, p):
    """Nome do exp_* do Motor que executa a aba (a de multinivel depende do tipo)."""
    if aba == "AbaMultinivel":
        return "exp_leitura" if p.get("tipo") == "leitura" else "exp_multinivel"
    return {"AbaIV": "exp_iv", "AbaPulsos": "exp_pulsos", "AbaSinapse": "exp_sinapse", "AbaCiclos": "exp_ciclos",
            "AbaRetencao": "exp_retencao", "AbaTransiente": "exp_transiente"}[aba]


# ============================================================ uso sem interface (Autonomous-IV)
def aba_do_preset(nome):
    """Aba que contem a predefinicao 'nome' (nomes sao unicos entre as abas)."""
    achadas = [a for a, d in PRESETS.items() if nome in d]
    if not achadas:
        raise KeyError(f"predefinicao inexistente: {nome!r}")
    return achadas[0]


def campos_completos(aba, preset=None, padrao=None, campos=None):
    """
    Todos os campos da aba, sem nada herdado de uma tela: valores iniciais da aba, depois o bloco
    'padrao' (so as chaves que a aba tem), depois a predefinicao e por fim os campos explicitos.
    """
    c = dict(PADROES[aba])
    c["etapa"], c["param"] = ETAPAS[aba], ""
    for k, v in (padrao or {}).items():
        if k in c:
            c[k] = v
    if preset:
        c.update(PRESETS[aba][preset])
    c.update(campos or {})
    return c


def parametros(aba, c):
    """Campos completos -> dicionario do motor, com etapa e param como em AbaMedida.iniciar."""
    p = CONVERSORES[aba](c)
    p["etapa"] = _txt(c.get("etapa")) or ETAPAS[aba]
    if _txt(c.get("param")):
        p["param"] = _txt(c.get("param"))
    return p
