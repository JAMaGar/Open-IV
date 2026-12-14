"""
Testes das funcoes novas do Open-IV 1.2.0 (instrumento simulado, sem interface grafica):
dose (carga/energia) por arquivo e livro por pad, referencia por trem de pulsos,
modo Matriz RESET (G10-P5) e impressao digital por pulsos (F-P) nos ciclos.
Uso:  python testes/teste_1_2.py
"""
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from open_iv.keithley import Keithley2400
from open_iv.simulador import SimTransporte
from open_iv.medidas import Contexto, Motor, parse_ref, txt_ref
from open_iv import arquivos as fa

ARQS, FALHAS = [], []
PASTA = tempfile.mkdtemp(prefix="openiv_t12_")


def checar(cond, msg):
    print(("  OK   " if cond else "  FALHA ") + msg)
    if not cond:
        FALHAS.append(msg)


def novo_motor(modelo="mis"):
    tr = SimTransporte(modelo, baud=57600, tempo_real=False); tr.open()
    k = Keithley2400(); k.conectar(tr, 57600)
    ctx = Contexto(k, log=lambda m, t="info": None, ao_arquivo=lambda a: ARQS.append(a))
    return Motor(ctx)


print("== 1. parse_ref / txt_ref ==")
checar(parse_ref("") is None, "vazio -> None")
checar(parse_ref("0, -5, 0") == [0.0, -5.0, 0.0], "varredura '0, -5, 0'")
r = parse_ref("P -3.5 50 10")
checar(r == {"tipo": "pulsos", "V": -3.5, "w": 0.05, "n": 10}, f"trem 'P -3.5 50 10' -> {r}")
checar(parse_ref("p:-3,5:50:10") == r, "trem com ':' e virgula decimal")
checar(parse_ref(txt_ref(r)) == r, f"ida e volta: {txt_ref(r)}")
try:
    parse_ref("P -3.5 50"); checar(False, "trem incompleto deveria falhar")
except ValueError:
    checar(True, "trem incompleto recusado")

print("== 2. Dose por laco (G04-E2, 3 lacos) ==")
m = novo_motor()
ARQS.clear()
m.exp_iv(dict(vertices=[-5, 10, -5], passo=0.1, atraso=0.1, nplc=1, compliance=0.01, faixa_i="AUTO",
              medir_v=True, modo="hw", n_lacos=3, etapa="G04-E2", rotulo="L"))
q = [a.resumo["dose_Q_C"] for a in ARQS]
checar(len(q) == 3 and all(x > 0 for x in q), f"Q por laco > 0: {[f'{x*1e3:.3g} mC' for x in q]}")
tot = ARQS[-1].resumo["dose_Q_medida_C"]
checar(abs(sum(q) - tot) / tot < 0.05, f"soma dos lacos {sum(q)*1e3:.4g} mC ~ total da medida {tot*1e3:.4g} mC")
df = ARQS[0]
t = np.array([l["t_s"] for l in df.linhas]); I = np.abs([l["I_A"] for l in df.linhas])
qref = float(np.sum(I[1:] * np.diff(t)))
checar(abs(qref - q[0]) / q[0] < 0.05, f"Q do L1 confere com a integral dos dados ({qref*1e3:.4g} mC)")
checar(ARQS[0].resumo["dose_E_J"] > 0, "energia > 0")

print("== 3. Referencia por trem de pulsos + Matriz RESET (G10-P5) ==")
ARQS.clear()
pp = dict(modo="Matriz RESET", amplitudes=[-2, -4], larguras=[0.005, 0.02], n_pulsos=2, n_prep=3,
          repeticoes=1, V_set=7, w_set=0.05, aleatorio=True, reset_ref=None, V_read=1.0, t_read=0.2,
          media_read=0.1, nplc_read=1, base=0.0, nplc_pulso=0.01, compliance=0.01, periodo=0,
          etapa="G10-P5", param="MAPA")
m.exp_pulsos(pp)
a = ARQS[-1]
ser = sorted({l["serie"] for l in a.linhas})
checar(len(ser) == 4, f"4 combinacoes: {ser}")
fases = [l.get("fase") for l in a.linhas if l["n"] > 0]
checar(fases.count("SET_prep") == 12 and fases.count("RESET") == 8, f"3 SET de preparo + 2 RESET por combinacao ({fases.count('SET_prep')}/{fases.count('RESET')})")
checar(a.resumo["dose_Q_C"] > 0, f"dose do arquivo {a.resumo['dose_Q_C']*1e6:.3g} uC")
ARQS.clear()
pa = dict(pp, modo="Amplitudes", amplitudes=[5, 7], w_fixo=0.01, n_pulsos=3, reset_ref=parse_ref("P -3.5 50 4"),
          etapa="G10-P1", param="SET")
m.exp_pulsos(pa)
a = ARQS[-1]
checar(a.meta["reset_ref"] == "P -3.5 50 4", f"cabecalho guarda a referencia como texto: {a.meta['reset_ref']}")
Q_ref = m.dose_med[0]
checar(Q_ref > 0, "medida com referencia por pulsos concluida")

print("== 4. Ciclos pulsados com F-P a cada 5 ciclos ==")
ARQS.clear()
pc = dict(modo="Pulsado", N=10, Vp_set=7, Vp_reset=-3.5, w=0.005, V_read=1, t_read=0.2, media_read=0.1,
          nplc_read=1, compliance=0.01, bloco=100, parar_ruptura=True, fp_cada=5, fp_w=0.05, fp_Vset=7,
          fp_Vreset=-3.5, fp_t_read=0.3, fp_media=0.1, etapa="G08-C2")
m.exp_ciclos(pc)
nomes = [x.param for x in ARQS]
checar("B1" in nomes and "B1-FP" in nomes, f"arquivos: {nomes}")
fp = [x for x in ARQS if x.param == "B1-FP"][0]
cs = sorted({l["ciclo"] for l in fp.linhas})
checar(cs == [0, 5, 10] and len(fp.linhas) == 18, f"F-P nos ciclos {cs} ({len(fp.linhas)} leituras)")
b1 = [x for x in ARQS if x.param == "B1"][0]
Qc = [l["Q_medida_C"] for l in b1.linhas]
checar(all(np.diff(Qc) > 0), "Q acumulada cresce ciclo a ciclo")

print("== 5. Livro de dose por pad ==")
raiz = PASTA
for i, Q in enumerate([1e-3, 2e-3]):
    Q0, E0 = fa.dose_acumulada(raiz, "SIM", "1P1")
    fa.registrar_dose(raiz, "SIM", {"gravado_em": "x", "pad": "1P1", "guia_etapa": "G", "arquivo": f"a{i}",
                                    "dose_Q_C": Q, "dose_E_J": 5 * Q, "Q_acum_pad_C": Q0 + Q, "E_acum_pad_J": E0 + 5 * Q})
fa.registrar_dose(raiz, "SIM", {"pad": "2P2", "dose_Q_C": 9.0, "dose_E_J": 9.0})
Q, E = fa.dose_acumulada(raiz, "SIM", "1P1")
checar(abs(Q - 3e-3) < 1e-12 and abs(E - 15e-3) < 1e-12, f"acumulado do pad 1P1 = {Q*1e3:.3g} mC (outro pad nao entra)")

print("RESULTADO: " + ("TODOS OS TESTES PASSARAM" if not FALHAS else f"{len(FALHAS)} FALHA(S)"))
sys.exit(1 if FALHAS else 0)
