"""
Testes das funcoes novas do Open-IV 1.3.0 (instrumento simulado, sem interface grafica):
especificacao sem widgets (presets completos), gravacao fora da GUI, falhas injetaveis no
simulador, ciclos em etapas (ciclo_inicial), referencia antes do preparo e valores derivados.
Uso:  python testes/teste_1_3.py
"""
import os
import sys
import tempfile
from datetime import datetime

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from open_iv.keithley import Keithley2400, ErroInstrumento
from open_iv.simulador import SimTransporte
from open_iv.medidas import Contexto, Motor, parse_ref
from open_iv import especificacao as esp, arquivos as fa, analise as an, VERSAO_COMPLETA

ARQS, FALHAS = [], []


def checar(cond, msg):
    print(("  OK   " if cond else "  FALHA ") + msg)
    if not cond:
        FALHAS.append(msg)


def novo_motor(modelo="mis", falha=None, falha_apos_s=0.0):
    tr = SimTransporte(modelo, baud=57600, tempo_real=False); tr.open()
    k = Keithley2400(); k.conectar(tr, 57600)
    tr.falha, tr.falha_apos_s = falha, tr.t + falha_apos_s
    ctx = Contexto(k, log=lambda m, t="info": None, ao_arquivo=lambda a: ARQS.append(a))
    return Motor(ctx), tr, k


print("== 1. Presets completos: nada herdado da tela ==")
# Tela com valores absurdos: cada preset aplicado sobre ela deve dar os mesmos parametros
# criticos que aplicado sobre os valores iniciais da aba.
CRITICOS = ["compliance", "nplc", "passo", "atraso", "faixa_i", "medir_v", "V_read", "t_read", "media_read",
            "nplc_read", "base", "nplc_pulso", "n_leitura_imediata", "leitura_precisao", "w", "prep_passo",
            "prep_atraso", "t_on", "media", "entre", "V_leitura", "n_amostras", "intervalo", "nplc_leitura",
            "parar_ruptura", "guardar_curvas", "periodo", "auto_corrigir"]


def absurda(aba):
    c = {}
    for k, v in esp.PADROES[aba].items():
        if isinstance(v, bool):
            c[k] = not v
        elif k == "faixa_i":
            c[k] = "1"
        elif k == "entre":
            c[k] = "flutuante (HIMP)"
        elif isinstance(v, (int, float)):
            c[k] = 0.9 if k == "compliance" else 7.77
        else:
            c[k] = v
    return c


n_ok = n_tot = 0
for aba, presets in esp.PRESETS.items():
    for nome, pr in presets.items():
        n_tot += 1
        try:
            base = dict(esp.campos_completos(aba)); base.update(absurda(aba)); base.update(pr)
            p_abs = esp.CONVERSORES[aba](base)
            p_ref = esp.CONVERSORES[aba](esp.campos_completos(aba, nome))
        except ValueError as e:
            checar(False, f"[{aba}] {nome}: {e}")
            continue
        dif = [k for k in CRITICOS if k in p_ref and p_abs.get(k) != p_ref.get(k)]
        if dif:
            checar(False, f"[{aba}] {nome}: herda da tela {dif}")
        else:
            n_ok += 1
checar(n_ok == n_tot, f"{n_ok}/{n_tot} presets sem campo critico herdado")
c = esp.campos_completos("AbaIV", "G04-E1 pad virgem 0>+1>0 V (p1V)")
p = esp.parametros("AbaIV", c)
checar(p["compliance"] == 0.01 and p["etapa"] == "G04-E1" and p["param"] == "p1V", "E1 p1V: 10 mA, etapa e parametro")
checar(esp.aba_do_preset("G10-P2 larguras a +7 V (ref. pulsos)") == "AbaPulsos", "aba_do_preset")
c = esp.campos_completos("AbaSinapse", "G11-S1 LTP/LTD 50x(+7 V) / 50x(-3,5 V), 10 ciclos", campos={"w": 5})
checar(abs(esp.parametros("AbaSinapse", c)["w"] - 0.005) < 1e-12, "campo explicito (w = 5 ms) prevalece sobre o preset")

print("== 2. Gravacao fora da interface (arquivos.gravar_arquivo) ==")
m, tr, k = novo_motor()
ARQS.clear()
m.exp_iv(dict(vertices=[0, 1, 0], passo=0.1, atraso=0.05, nplc=0.1, compliance=0.01, n_lacos=1, etapa="G04-E1", param="p1V"))
raiz = tempfile.mkdtemp(prefix="openiv_t13_")
os.makedirs(os.path.join(raiz, "20_IV"))
meta = {"amostra": "PS551-0h", "pad": "9P9", "grupo": "A", "sessao": "S099", "inicio": datetime.now(),
        "operador": "teste", "instrumento": "sim", "luz": "escuro", "T_amb_C": "", "UR_pct": "", "observacao": "",
        "raiz": raiz, "extra_cabecalho": {"coletanea": "A", "etapa_coletanea": "E1-p1V"}}
c = fa.gravar_arquivo(ARQS[-1], meta, k, VERSAO_COMPLETA)
txt = open(c, encoding="utf-8").read()
checar(os.path.join("20_IV", "dados", "PS551-0h") in c, "pasta da tecnica")
checar("# coletanea: A" in txt and "# etapa_coletanea: E1-p1V" in txt, "campos extras no cabecalho")
checar(abs(fa.dose_acumulada(raiz, "PS551-0h", "9P9")[0] - ARQS[-1].resumo["dose_Q_C"]) < 1e-15, "livro de dose")
meta2 = dict(meta, pasta=os.path.join(raiz, "01_Gestao", "Calibracoes", "x"))
c2 = fa.gravar_arquivo(ARQS[-1], meta2, k, VERSAO_COMPLETA)
checar(os.path.dirname(c2) == meta2["pasta"], "meta['pasta'] substitui a pasta de destino")

print("== 3. Falhas injetaveis no simulador ==")
pe1 = dict(vertices=[0, 1, 0], passo=0.1, atraso=0.05, nplc=0.1, compliance=0.01, n_lacos=1, etapa="G04-E1", param="p1V")
for falha, teste in (("curto", lambda a: max(abs(l["I_A"]) for l in a.linhas) >= 0.0099),
                     ("aberto", lambda a: max(abs(l["I_A"]) for l in a.linhas) < 1e-9),
                     ("fonte_presa", lambda a: len(an.fonte_presa([l["V_set_V"] for l in a.linhas], [l["V_med_V"] for l in a.linhas],
                                                                  [l["compliance_flag"] for l in a.linhas])) > 0)):
    m, tr, k = novo_motor(falha=falha)
    ARQS.clear()
    m.exp_iv(dict(pe1))
    checar(teste(ARQS[-1]), f"falha '{falha}' aparece nos dados")
m, tr, k = novo_motor()
ARQS.clear(); m.exp_iv(dict(pe1))
a = ARQS[-1]
checar(not an.fonte_presa([l["V_set_V"] for l in a.linhas], [l["V_med_V"] for l in a.linhas],
                          [l["compliance_flag"] for l in a.linhas]), "sem falha: nenhum ponto de fonte presa")
m, tr, k = novo_motor(falha="comunicacao")
try:
    m.exp_iv(dict(pe1)); checar(False, "queda de comunicacao deveria levantar erro")
except ErroInstrumento:
    checar(True, "queda de comunicacao -> ErroInstrumento")

print("== 4. Ciclos em etapas (ciclo_inicial / fp_inicial) ==")
m, tr, k = novo_motor()
pc = dict(modo="Pulsado", N=4, Vp_set=7, Vp_reset=-3.5, w=0.005, V_read=1, t_read=0.2, media_read=0.1, nplc_read=1,
          compliance=0.01, bloco=4, parar_ruptura=True, fp_cada=4, fp_w=0.05, fp_Vset=7, fp_Vreset=-3.5,
          fp_t_read=0.3, fp_media=0.1, etapa="G08-C2")
ARQS.clear(); m.exp_ciclos(dict(pc))
ARQS2 = list(ARQS); ARQS.clear()
m.exp_ciclos(dict(pc, ciclo_inicial=4, fp_inicial=False))
checar([a.param for a in ARQS2] == ["B1", "B1-FP"] and [a.param for a in ARQS] == ["B2", "B2-FP"],
       f"blocos B1 e depois B2: {[a.param for a in ARQS2]} / {[a.param for a in ARQS]}")
checar([l["ciclo"] for l in ARQS[0].linhas] == [5, 6, 7, 8], "numeracao continua (5..8)")
checar(sorted({l["ciclo"] for l in ARQS[1].linhas}) == [8], "sem F-P inicial repetida na 2a etapa")
m, tr, k = novo_motor(falha="ruptura", falha_apos_s=0)
ARQS.clear(); m.exp_ciclos(dict(pc, N=20, bloco=100, fp_cada=0))
checar(len(ARQS[0].linhas) == 1, f"ruptura: endurance para no 1o ciclo ({len(ARQS[0].linhas)} ciclo)")

print("== 5. Referencia antes do preparo (G11-S4 com RESET entre trens) ==")
m, tr, k = novo_motor()
ARQS.clear()
m.exp_retencao(dict(preparo="pulsos", prep_V=7, prep_w=0.05, prep_n=5, V_read=1, t_on=0.2, media=0.1, nplc=1,
                    compliance=0.01, tempos=[0.5, 1], entre="0V", etapa="G11-S4", param="N5",
                    reset_ref=parse_ref("P -3.5 50 3")))
checar(ARQS[-1].meta.get("reset_ref") == "P -3.5 50 3", f"cabecalho guarda a referencia: {ARQS[-1].meta.get('reset_ref')}")
checar(len(ARQS[-1].linhas) == 2, "leituras feitas")

print("== 6. Valores derivados ==")
checar(an.serie_compliance(0.166e-3) == [1.7e-05, 3.3e-05, 5e-05, 8.3e-05, 0.00012], "serie do G05-M2 (exemplo do guia, 10P3)")
V = np.r_[np.arange(0, 10.01, 0.1), np.arange(9.9, -0.01, -0.1)]
I = 1e-4 * V
checar(abs(an.i_plat(V, I) - 8e-4) < 1e-9, "I_plat na ida a +8 V")
lin = []
for w, d in ((1, 0.1), (2, 0.3), (5, 0.6), (10, 0.8), (50, 1.0), (100, 1.1)):
    lin += [{"serie": f"w{w}ms", "n": 0, "w_nominal_ms": 0, "I_read_A": 1e-6},
            {"serie": f"w{w}ms", "n": 1, "w_nominal_ms": w, "I_read_A": 1e-6 + d * 1e-6}]
wop, rel = an.w_op(lin)
checar(wop == 5.0, f"w_op = menor largura com >= 50 % da variacao a 50 ms: {wop} ms")
m, tr, k = novo_motor()
ARQS.clear()
m.exp_pulsos(dict(modo="Matriz RESET", amplitudes=[-2, -4], larguras=[0.005, 0.02], n_pulsos=2, n_prep=3, repeticoes=1,
                  V_set=7, w_set=0.05, aleatorio=True, reset_ref=None, V_read=1.0, t_read=0.2, media_read=0.1, nplc_read=1,
                  base=0.0, nplc_pulso=0.01, compliance=0.01, periodo=0, etapa="G10-P5", param="MAPA"))
sug, tab = an.mapa_reset(ARQS[-1].linhas)
checar(len(tab) == 4 and all("apagada" in d for d in tab.values()), f"mapa do RESET: 4 combinacoes, sugestao {sug}")
checar(an.saltos([0.5, 0.6, 0.7], [1e-6, 1e-6, 5e-6]) == [(0.7, 1e-6, 5e-6)], "salto abrupto > 3x")
# 1.3.2: fracao apagada sobre o GANHO do SET (base 3 uA; SET +0,2 uA; RESET apaga 0,05 ou 0,15 uA)
lin = []
for V, apaga, reps in ((-2.0, 0.05e-6, 2), (-3.5, 0.15e-6, 2)):
    for r in range(reps):
        s = f"{V}_{r}"
        lin += [{"serie": s, "n": 0, "I_read_A": 3.0e-6},
                {"serie": s, "n": 1, "fase": "SET_prep", "V_write_V": 7, "w_nominal_ms": 50, "I_read_A": 3.2e-6},
                {"serie": s, "n": 2, "fase": "RESET", "V_write_V": V, "w_nominal_ms": 20, "I_read_A": 3.2e-6 - apaga}]
sug, tab = an.mapa_reset(lin)
checar(sug == (-3.5, 20.0) and abs(tab[(-2.0, 20.0)]["apagada"] - 0.25) < 1e-9 and abs(tab[(-3.5, 20.0)]["apagada"] - 0.75) < 1e-9,
       f"mapa do RESET: fracao do ganho do SET (25 % / 75 %), sugestao {sug}")

print("== 7. Faixa de corrente: pulso depois de leitura em AUTO (defeito de 14-12-2026) ==")
# A leitura em AUTO deixava o 2400 na faixa de 1 uA; o pulso seguinte mandava RANG:AUTO OFF mas nao
# reenviava RANG (cache): o pulso ficava limitado em 1,05 uA (range compliance), sem a tensao pedida.
tr = SimTransporte("resistor", baud=57600, tempo_real=False); tr.open()
tr.dev.R = 2e5                                    # 1 V -> 5 uA (leitura); 7 V -> 35 uA (pulso)
k = Keithley2400(); k.conectar(tr, 57600)
m = Motor(Contexto(k, log=lambda m_, t_="info": None))
m.iniciar()
Iw = []
for j in range(3):
    m.ler(0.15, 0.2, 0.1, 1, 0.01)                # leitura pequena (~0,75 uA): autorange vai para 1 uA
    P = m.pulso(7.0, 0.01, compliance=0.01)
    Iw.append(P["I_pulso"])
m.finalizar()
checar(all(abs(x - 3.5e-5) / 3.5e-5 < 0.02 for x in Iw), f"pulsos com a corrente certa (35 uA): {[f'{x:.3g}' for x in Iw]}")
k.config_fonte_v(0.01, 1, 1e-6); k.saida(True)
rr = k.executar_lista([7.0], 0.0)
checar(bool(rr["compliance"][0]), "range compliance (bit 16) conta como compliance_flag")
k.fim_medida()

print("== 8. Preset P6 (busca do RESET) ==")
pp6 = esp.parametros("AbaPulsos", esp.campos_completos("AbaPulsos", "G10-P6 busca do RESET (V x largura, leitura +2 V)"))
checar(pp6["V_read"] == 2.0 and pp6["reset_ref"]["V"] == -5.0 and pp6["n_prep"] == 10 and len(pp6["amplitudes"]) == 5 and pp6["compliance"] == 0.01,
       "P6: leitura +2 V, referencia -5 V/20 ms, 10 SET de preparo, grade 5 x 5, 10 mA")

print("== 9. Preset P7 (RESET forte e curto) ==")
pp7 = esp.parametros("AbaPulsos", esp.campos_completos("AbaPulsos", "G10-P7 RESET forte e curto (-5,5..-7 V, 1..10 ms, leitura +2 V)"))
checar(pp7["amplitudes"] == [-5.5, -6.0, -6.5, -7.0] and max(pp7["larguras"]) <= 0.01 and pp7["V_read"] == 2.0, "P7: -5,5..-7 V, larguras <= 10 ms, leitura +2 V")

print("== 10. F-P v2: trem de RESET e atraso fixo da leitura (16-12-2026) ==")
tr = SimTransporte("mis", baud=57600, tempo_real=True); tr.open()       # tempo real: a espera aparece nos carimbos
k = Keithley2400(); k.conectar(tr, 57600)
m = Motor(Contexto(k, log=lambda m_, t_="info": None, ao_arquivo=lambda a: ARQS.append(a)))
ARQS.clear()
pv2 = esp.parametros("AbaPulsos", esp.campos_completos("AbaPulsos", "G10-FP v2 1a do pad (SET +7 V/200 ms; RESET 3x -6 V/1 ms; leitura +2 V)"))
n_lista = {"n": 0}
orig = m.pulso
def conta(*a_, **k_):
    n_lista["n"] += 1
    return orig(*a_, **k_)
m.pulso = conta
m.exp_pulsos(dict(pv2, etapa="G10-FP", param="FP"))
a = ARQS[-1]
L = [l for l in a.linhas if l["n"] > 0]
checar(n_lista["n"] == 3 * 1 + 3 * 3, f"3 SET + 3 trens de 3 RESET = 12 pulsos ({n_lista['n']})")
checar(len(L) == 6 and [l["V_write_V"] for l in L][:2] == [7.0, -6.0], "6 leituras, SET primeiro")
checar(all(l["atraso_leitura_ms"] >= 490 for l in L), f"leitura >= 0,5 s apos o pulso (min {min(l['atraso_leitura_ms'] for l in L):.0f} ms)")
checar(all(l["V_read_V"] == 2.0 for l in L), "leitura a +2 V")

print("== 11. Sinapse com largura de depressao propria; ciclos com trem de RESET (1.3.6) ==")
m, tr, k = novo_motor()
ws = []
orig = m.pulso
def reg(V, w, *a_, **k_):
    ws.append((V, round(w * 1e3, 3)))
    return orig(V, w, *a_, **k_)
m.pulso = reg
ARQS.clear()
m.exp_sinapse(dict(modo="LTP/LTD", n_pot=2, V_pot=7, n_dep=2, V_dep=-4.5, ciclos=1, w=0.05, w_dep=0.001, V_read=1, t_read=0.2,
                   media_read=0.1, nplc_read=1, compliance=0.01, etapa="G11-S1", param="t"))
checar(ws == [(7, 50.0), (7, 50.0), (-4.5, 1.0), (-4.5, 1.0)], f"LTP 50 ms / LTD 1 ms: {ws}")
ws.clear()
m.exp_ciclos(dict(modo="Pulsado", N=2, Vp_set=7, Vp_reset=-6, w=0.05, w_reset=0.001, n_reset=3, V_read=2, t_read=0.2, media_read=0.1,
                  nplc_read=1, compliance=0.01, bloco=100, parar_ruptura=True, fp_cada=0, etapa="G08-C2"))
checar(ws == [(7, 50.0), (-6, 1.0), (-6, 1.0), (-6, 1.0)] * 2, f"ciclo: 1 SET 50 ms + 3 RESET -6 V/1 ms ({len(ws)} pulsos)")

print("== 12. Resposta truncada do :READ?: recuperacao por :FETC? (1.3.7) ==")
tr = SimTransporte("mis", baud=57600, tempo_real=False); tr.open()
k = Keithley2400(); msgs = []
k.log = lambda m_, t_="info": msgs.append(m_)
k.conectar(tr, 57600)
ARQS.clear()
m = Motor(Contexto(k, log=lambda m_, t_="info": None, ao_arquivo=lambda a: ARQS.append(a)))
tr.truncar_proximos = 1
m.exp_iv(dict(vertices=[0, 3, 0], passo=0.1, atraso=0.05, nplc=0.1, compliance=0.01, n_lacos=2, etapa="G04-E2", rotulo="L"))
checar(len(ARQS) == 2 and all(len(a.linhas) == 61 for a in ARQS), f"varredura completa apesar da resposta truncada ({[len(a.linhas) for a in ARQS]} pontos por laco)")
checar(any("FETC" in x for x in msgs), "aviso no log: dados pedidos de novo com :FETC?")
checar(tr.n_overrun == 0 and not [e for e in tr.erros], "sem erros residuais na fila do 2400")
ref = Motor(Contexto(k, log=lambda m_, t_="info": None, ao_arquivo=lambda a: ARQS.append(a)))
ARQS.clear(); ref.exp_iv(dict(vertices=[0, 3, 0], passo=0.1, atraso=0.05, nplc=0.1, compliance=0.01, n_lacos=2, etapa="G04-E2", rotulo="L"))
checar(len(ARQS) == 2, "a proxima medida segue normal")

print("RESULTADO: " + ("TODOS OS TESTES PASSARAM" if not FALHAS else f"{len(FALHAS)} FALHA(S)"))
sys.exit(1 if FALHAS else 0)
