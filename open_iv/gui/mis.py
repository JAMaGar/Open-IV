"""Abas de capacitores MIS / efeito memoria (guias G04-G11, G16, G17 da campanha)."""
import numpy as np

from .base import AbaMedida, Campo, Opcao, Marca, secao, nota, C, PALETA, log_y
from .. import especificacao as esp
# presets e conversao campos -> motor ficam em especificacao.py (compartilhados com o Autonomous-IV)
from ..especificacao import FAIXAS_I, MODOS_T, _faixa, _modo, _validar_limites  # noqa: F401 (usados em solar.py)


def _campos_dc(self, pf, compliance=0.01, nplc=1, atraso=0.1, passo=0.1, com_passo=True):
    if com_passo:
        self.add(pf, "passo", Campo(pf, "Passo de tensao", passo, "V"))
    self.add(pf, "atraso", Campo(pf, "Atraso por ponto (:SOUR:DEL)", atraso, "s",
                                 dica="Tempo entre aplicar o nivel e medir. Periodo do ponto = atraso + medida "
                                      "(NPLC/60 s, x3 com autozero, x2 se medir V)."))
    self.add(pf, "nplc", Campo(pf, "NPLC (integracao)", nplc, "", dica="1 PLC = 16,7 ms a 60 Hz."))
    self.add(pf, "compliance", Campo(pf, "Compliance", compliance, "A"))
    self.add(pf, "faixa_i", Opcao(pf, "Faixa de corrente", FAIXAS_I))


def _plot_curvas(g, pts, chave, vista, rot=lambda k: str(k)):
    g.limpar()
    ax = g.ax
    if not pts:
        ax.set_xlabel("Tensao (V)"); ax.set_ylabel("Corrente (A)")
        return
    grupos = {}
    for p in pts:
        grupos.setdefault(p.get(chave, 0), []).append(p)
    for j, (k, sub) in enumerate(grupos.items()):
        V = np.array([p["V"] for p in sub]); I = np.array([p["I"] for p in sub])
        cor = PALETA[j % len(PALETA)]
        if vista.startswith("log"):
            ax.semilogy(V, np.abs(I), "-o", ms=1.8, lw=1.0, color=cor, label=rot(k))
            ax.set_ylabel("|I| (A)")
        elif vista.startswith("R"):
            with np.errstate(divide="ignore", invalid="ignore"):
                ax.semilogy(V, np.abs(V / I), "-o", ms=1.8, lw=1.0, color=cor, label=rot(k))
            ax.set_ylabel("|V/I| (Ohm)")
        else:
            ax.plot(V, I, "-o", ms=1.8, lw=1.0, color=cor, label=rot(k))
            ax.set_ylabel("I (A)")
    ax.set_xlabel("Tensao (V)")
    if len(grupos) > 1:
        ax.legend(fontsize=8, ncol=2)


# =============================================================== I-V e lacos
class AbaIV(AbaMedida):
    NOME = "I-V e Lacos"
    ETAPA = "G04-E2"
    VISTAS = ["log|I| x V", "I x V", "R x V"]
    PRESETS = esp.PRESETS["AbaIV"]

    def construir(self, pf):
        secao(pf, "VARREDURA")
        self.add(pf, "vertices", Campo(pf, "Vertices (V)", "-5, 10, -5",
                                       dica="Caminho da varredura. Ex.: '0, 1, 0'  '-5, 10, -5'  '0, 10, 0, -5, 0'. "
                                            "Com virgula decimal, separe por ';' (ex.: '0; 0,5; 0')."))
        _campos_dc(self, pf)
        self.add(pf, "medir_v", Marca(pf, "Medir V (readback; dobra o tempo de medida)", True))
        self.add(pf, "modo", Opcao(pf, "Temporizacao", MODOS_T))
        nota(pf, "Instrumento: a lista inteira roda no 2400 (taxa constante; dados ao fim de cada lista). "
                 "Ponto a ponto: grafico ao vivo, periodo maior e irregular (comunicacao serial).")
        secao(pf, "REPETICOES")
        self.add(pf, "n_lacos", Campo(pf, "Numero de lacos seguidos", 3))
        self.add(pf, "rotulo", Campo(pf, "Rotulo do laco no nome", "L"))
        self.add(pf, "atrasos", Campo(pf, "Serie de atrasos G06 (opcional)", "",
                                      dica="Lista de atrasos por ponto (s). Para cada um, roda os lacos; "
                                           "arquivos R<atraso>_L1, _L2..."))
        self.add(pf, "aleatorio", Marca(pf, "Ordem sorteada", True))
        secao(pf, "ANALISE NA TELA")
        self.add(pf, "V_ba", Campo(pf, "Janela B/A em (V)", "0.5, 1, 2, 3, 4, -1"))

    def parametros(self):
        return esp.p_iv(self.estado())

    def executar(self, motor, p):
        motor.exp_iv(p)

    def plotar(self, g, pts):
        _plot_curvas(g, pts, "laco", self.vis.get(), rot=lambda k: f"laco {k}")
        g.ax.set_title("I-V", color=C["gold"], fontsize=10)


# =============================================================== leitura e multinivel
class AbaMultinivel(AbaMedida):
    NOME = "Leitura e Multinivel"
    ETAPA = "G05-M1"
    VISTAS = ["I_leitura", "Curvas"]
    MODOS = ["Leitura simples", "M1: serie de V_max", "M2: serie de compliance", "M3: serie de V_reset"]
    PRESETS = esp.PRESETS["AbaMultinivel"]

    def construir(self, pf):
        self.add(pf, "modo", Opcao(pf, "Modo", self.MODOS))
        secao(pf, "LEITURA (tensao constante)")
        self.add(pf, "V_leitura", Campo(pf, "Tensoes de leitura", "1, 2", "V"))
        self.add(pf, "t_on", Campo(pf, "Tempo em V_leitura", 1.0, "s"))
        self.add(pf, "media", Campo(pf, "Media do ultimo trecho", 0.5, "s"))
        self.add(pf, "nplc_l", Campo(pf, "NPLC da leitura", 1))
        self.add(pf, "n_amostras", Campo(pf, "Amostras por leitura", 10))
        self.add(pf, "repeticoes", Campo(pf, "Repeticoes", 1))
        self.add(pf, "intervalo", Campo(pf, "Intervalo (leitura simples)", 0, "s"))
        secao(pf, "SERIE (M1 / M2 / M3)")
        self.add(pf, "valores", Campo(pf, "Valores (V, A ou V)", "4, 5, 6, 7, 8, 10"))
        self.add(pf, "aleatorio", Marca(pf, "Ordem sorteada (anotada no log e no arquivo)", True))
        self.add(pf, "v_reset", Campo(pf, "RESET (vertices)", "0, -5, 0", "V"))
        self.add(pf, "v_set", Campo(pf, "SET (vertices)", "0, 10, 0", "V"))
        _campos_dc(self, pf)

    def parametros(self):
        return esp.p_multinivel(self.estado())

    def executar(self, motor, p):
        if p["tipo"] == "leitura":
            motor.exp_leitura(p)
        else:
            motor.exp_multinivel(p)

    def plotar(self, g, pts):
        g.limpar()
        ax = g.ax
        if self.vis.get() == "Curvas":
            _plot_curvas(g, [p for p in pts if "curva" in p], "curva", "log")
            return
        lei = [p for p in pts if "I_A" in p]
        if not lei:
            ax.set_xlabel("leitura #"); ax.set_ylabel("I (A)")
            return
        if "valor" in lei[0]:
            for j, (et, mk) in enumerate((("RD-pre", "o"), ("RD-pos", "s"))):
                for jj, V in enumerate(sorted({p["V_read_V"] for p in lei})):
                    sub = [p for p in lei if p["etapa"] == et and p["V_read_V"] == V]
                    if sub:
                        ax.semilogy([p["valor"] for p in sub], [abs(p["I_A"]) for p in sub], mk,
                                    color=PALETA[(2 * jj + j) % len(PALETA)], label=f"{et} {V:+g} V", ms=5)
            ax.set_xlabel("valor do parametro (V_max / compliance / V_reset)")
            ax.legend(fontsize=8)
        else:
            for jj, V in enumerate(sorted({p["V_read_V"] for p in lei})):
                sub = [p for p in lei if p["V_read_V"] == V]
                ax.semilogy([p["n"] for p in sub], [abs(p["I_A"]) for p in sub], "o-", ms=4,
                            color=PALETA[jj % len(PALETA)], label=f"{V:+g} V")
            ax.set_xlabel("leitura #")
            ax.legend(fontsize=8)
        ax.set_ylabel("|I_leitura| (A)")


# =============================================================== pulsos
def _campos_leitura_pulso(self, pf):
    secao(pf, "LEITURA APOS CADA PULSO")
    self.add(pf, "V_read", Campo(pf, "V de leitura", 1.0, "V"))
    self.add(pf, "t_read", Campo(pf, "Tempo de leitura", 0.2, "s"))
    self.add(pf, "media_read", Campo(pf, "Media do ultimo trecho", 0.1, "s"))
    self.add(pf, "nplc_read", Campo(pf, "NPLC da leitura", 1))
    self.add(pf, "faixa_i", Opcao(pf, "Faixa de corrente da leitura", FAIXAS_I))
    self.add(pf, "n_imediata", Campo(pf, "Leitura imediata: passos (0 = nao)", 0,
                                     dica="Passos a V de leitura na MESMA lista do pulso: mede ~T0 (~0,6 ms) apos o "
                                          "fim do pulso, em vez de ~110 ms. Usa o NPLC e a faixa fixa (= compliance) "
                                          "do pulso, entao e mais ruidosa. Media na 2a metade dos passos. "
                                          "So para pulsos ate ~60 x T0."))
    self.add(pf, "leitura_precisao", Marca(pf, "Fazer tambem a leitura de precisao", True))


def _campos_pulso_comuns(self, pf):
    secao(pf, "PULSO (temporizado pelo 2400)")
    self.add(pf, "base", Campo(pf, "V de base (repouso)", 0.0, "V"))
    self.add(pf, "nplc_pulso", Campo(pf, "NPLC durante o pulso", 0.01,
                                     dica="Define T0 (largura minima e resolucao das larguras ate ~60 ms): "
                                          "T0 ~ NPLC/60 s + ~0,8 ms. T0 e medido no inicio de cada medida."))
    self.add(pf, "compliance", Campo(pf, "Compliance (faixa fixa no pulso)", 0.01, "A"))
    self.add(pf, "auto_corrigir", Marca(pf, "Pulsos > 60 ms: ajustar o atraso pela media dos carimbos", True))




class AbaPulsos(AbaMedida):
    NOME = "Pulsos"
    ETAPA = "G10-P1"
    VISTAS = ["I_leitura", "R", "Largura real"]
    MODOS = ["SET", "RESET", "Alternado", "Amplitudes", "Larguras", "Matriz RESET"]
    PRESETS = esp.PRESETS["AbaPulsos"]

    def construir(self, pf):
        self.add(pf, "modo", Opcao(pf, "Modo", self.MODOS, segmentado=False))
        secao(pf, "SET / RESET / ALTERNADO")
        self.add(pf, "V_set", Campo(pf, "V do pulso SET", 7.0, "V"))
        self.add(pf, "w_set", Campo(pf, "Largura SET", 50, "ms"))
        self.add(pf, "V_reset", Campo(pf, "V do pulso RESET", -3.5, "V"))
        self.add(pf, "w_reset", Campo(pf, "Largura RESET", 50, "ms"))
        self.add(pf, "n_set", Campo(pf, "Pulsos por escrita SET (Alternado)", 1))
        self.add(pf, "n_reset", Campo(pf, "Pulsos por escrita RESET (Alternado)", 1,
                                      dica="Trem de pulsos iguais por escrita; a leitura e feita so apos o ultimo."))
        self.add(pf, "atraso_leitura", Campo(pf, "Atraso da leitura apos o pulso (0 = o menor)", 0, "s",
                                             dica="Leitura com atraso fixo apos o fim do pulso (o estado relaxa com log t)."))
        secao(pf, "SERIES (Amplitudes / Larguras)")
        self.add(pf, "amplitudes", Campo(pf, "Amplitudes", "4, 5, 6, 7, 8, 9", "V"))
        self.add(pf, "w_fixo", Campo(pf, "Largura fixa (Amplitudes)", 50, "ms"))
        self.add(pf, "larguras", Campo(pf, "Larguras", "1, 2, 5, 10, 50, 100", "ms"))
        self.add(pf, "V_fixo", Campo(pf, "V fixo (Larguras)", 7.0, "V"))
        self.add(pf, "aleatorio", Marca(pf, "Ordem sorteada", True))
        self.add(pf, "reset_ref", Campo(pf, "Referencia antes de cada serie", "P -3.5 50 10", "",
                                        dica="Vertices de uma varredura (ex.: 0, -5, 0) ou trem de pulsos "
                                             "'P <V> <largura_ms> <n>' (ex.: P -3.5 50 10). Vazio = nenhuma."))
        secao(pf, "MATRIZ RESET (G10-P5)")
        nota(pf, "Para cada V (Amplitudes) x largura (Larguras): n_prep pulsos de SET (V/largura SET) -> "
                 "'Pulsos por serie' pulsos de RESET, com leitura apos cada pulso.")
        self.add(pf, "n_prep", Campo(pf, "Pulsos de SET de preparo", 5))
        self.add(pf, "repeticoes", Campo(pf, "Repeticoes de cada combinacao", 2))
        secao(pf, "GERAL")
        self.add(pf, "n_pulsos", Campo(pf, "Pulsos por serie / nivel", 10))
        self.add(pf, "periodo", Campo(pf, "Periodo minimo entre pulsos (0 = o menor)", 0, "s",
                                      dica="G10: periodo >= 5 x largura."))
        _campos_pulso_comuns(self, pf)
        _campos_leitura_pulso(self, pf)

    def parametros(self):
        return esp.p_pulsos(self.estado())

    def executar(self, motor, p):
        motor.exp_pulsos(p)

    def plotar(self, g, pts):
        g.limpar()
        ax = g.ax
        v = self.vis.get()
        pts = [p for p in pts if "I_read_A" in p]
        if not pts:
            ax.set_xlabel("pulso #")
            return
        series = []
        for p in pts:
            if p["serie"] not in series:
                series.append(p["serie"])
        x0 = 0
        for j, s in enumerate(series):
            sub = [p for p in pts if p["serie"] == s]
            x = np.arange(x0, x0 + len(sub))
            x0 += len(sub)
            if v == "R":
                y = [p["R_ohm"] for p in sub]; ax.set_ylabel("R (Ohm)")
            elif v == "Largura real":
                y = [p["t_write_real_ms"] for p in sub]; ax.set_ylabel("largura real (ms)")
            else:
                y = [abs(p["I_read_A"]) for p in sub]; ax.set_ylabel("|I_leitura| (A)")
            ax.plot(x, y, "o-", ms=3, lw=0.8, color=PALETA[j % len(PALETA)], label=s)
        if v != "Largura real":
            log_y(ax, [1])
        ax.set_xlabel("pulso # (sequencia)")
        ax.legend(fontsize=8, ncol=3)


# =============================================================== sinapse
class AbaSinapse(AbaMedida):
    NOME = "Sinapse"
    ETAPA = "G11-S1"
    VISTAS = ["G", "PPF"]
    PRESETS = esp.PRESETS["AbaSinapse"]

    def construir(self, pf):
        self.add(pf, "modo", Opcao(pf, "Modo", ["LTP/LTD", "PPF"], segmentado=True))
        secao(pf, "LTP / LTD")
        self.add(pf, "n_pot", Campo(pf, "Pulsos de potenciacao", 50))
        self.add(pf, "V_pot", Campo(pf, "V potenciacao", 7.0, "V"))
        self.add(pf, "n_dep", Campo(pf, "Pulsos de depressao", 50))
        self.add(pf, "V_dep", Campo(pf, "V depressao", -3.5, "V"))
        self.add(pf, "ciclos", Campo(pf, "Ciclos", 10))
        secao(pf, "PPF (pares de pulsos)")
        self.add(pf, "V", Campo(pf, "V do par", 6.0, "V"))
        self.add(pf, "dts", Campo(pf, "Intervalos dt", "0.1, 0.2, 0.5, 1, 2, 5, 10", "s",
                                  dica="O dt minimo = pulso + leitura + comunicacao; o dt real vai para o arquivo."))
        self.add(pf, "reps", Campo(pf, "Repeticoes por dt", 5))
        self.add(pf, "reset_ref", Campo(pf, "RESET entre pares", "P -3.5 50 10", "",
                                        dica="Vertices (ex.: 0, -5, 0) ou trem de pulsos 'P <V> <largura_ms> <n>'."))
        self.add(pf, "aleatorio", Marca(pf, "Ordem sorteada dos dt", True))
        self.add(pf, "w", Campo(pf, "Largura dos pulsos", 50, "ms"))
        self.add(pf, "w_dep", Campo(pf, "Largura da depressao (0 = igual)", 0, "ms",
                                    dica="LTP/LTD: largura propria dos pulsos de depressao (ex.: 1 ms a -4,5 V)."))
        _campos_pulso_comuns(self, pf)
        _campos_leitura_pulso(self, pf)

    def parametros(self):
        return esp.p_sinapse(self.estado())

    def executar(self, motor, p):
        motor.exp_sinapse(p)

    def plotar(self, g, pts):
        g.limpar()
        ax = g.ax
        pts = [p for p in pts if "G_S" in p]
        if not pts:
            return
        if self.vis.get() == "PPF" and "PPF_A2_A1" in pts[-1]:
            d = [p for p in pts if p["n"] == 2 and "PPF_A2_A1" in p]
            ax.semilogx([p["dt_real_s"] for p in d], [p["PPF_A2_A1"] for p in d], "o", color=C["gold"])
            ax.set_xlabel("dt real (s)"); ax.set_ylabel("A2/A1")
            return
        cores = {"P": C["red"], "D": C["blue"]}
        x = np.arange(len(pts))
        ax.scatter(x, [p["G_S"] for p in pts], s=8, c=[cores.get(p.get("fase"), C["gold"]) for p in pts])
        ax.plot(x, [p["G_S"] for p in pts], "-", lw=0.5, color=C["faint"])
        ax.set_xlabel("pulso # (sequencia)"); ax.set_ylabel("G = I/V_leitura (S)")


# =============================================================== ciclos
class AbaCiclos(AbaMedida):
    NOME = "Ciclos"
    ETAPA = "G08-C1"
    VISTAS = ["Correntes", "Razao"]
    PRESETS = esp.PRESETS["AbaCiclos"]

    def construir(self, pf):
        self.add(pf, "modo", Opcao(pf, "Modo", ["DC", "Pulsado"], segmentado=True))
        self.add(pf, "N", Campo(pf, "Numero de ciclos", 500))
        secao(pf, "DC (varreduras)")
        self.add(pf, "v_set", Campo(pf, "SET (vertices)", "0, 10, 0", "V"))
        self.add(pf, "v_reset", Campo(pf, "RESET (vertices)", "0, -5, 0", "V"))
        self.add(pf, "guardar_curvas", Marca(pf, "Gravar as curvas (arquivo <B>-curvas)", True))
        _campos_dc(self, pf)
        secao(pf, "PULSADO")
        self.add(pf, "Vp_set", Campo(pf, "Pulso SET", 7.0, "V"))
        self.add(pf, "Vp_reset", Campo(pf, "Pulso RESET", -4.0, "V"))
        self.add(pf, "w", Campo(pf, "Largura", 50, "ms"))
        self.add(pf, "nplc_pulso", Campo(pf, "NPLC no pulso", 0.01))
        secao(pf, "LEITURA E ARQUIVOS")
        self.add(pf, "V_read", Campo(pf, "V de leitura", 1.0, "V"))
        self.add(pf, "t_read", Campo(pf, "Tempo de leitura", 0.2, "s"))
        self.add(pf, "media_read", Campo(pf, "Media do ultimo trecho", 0.1, "s"))
        self.add(pf, "nplc_read", Campo(pf, "NPLC da leitura", 1))
        self.add(pf, "bloco", Campo(pf, "Ciclos por arquivo (B1, B2...)", 100))
        self.add(pf, "parar_ruptura", Marca(pf, "Parar se leitura > 0,9 x compliance", True))
        secao(pf, "IMPRESSAO DIGITAL POR PULSOS (F-P)")
        nota(pf, "No inicio e a cada N ciclos: 3 x [SET -> leitura; RESET -> leitura] (arquivo <B>-FP). 0 = desligado.")
        self.add(pf, "fp_cada", Campo(pf, "F-P a cada (ciclos)", 0))
        self.add(pf, "fp_Vset", Campo(pf, "F-P: pulso SET", 7.0, "V"))
        self.add(pf, "fp_Vreset", Campo(pf, "F-P: pulso RESET", -3.5, "V"))
        self.add(pf, "fp_w", Campo(pf, "F-P: largura", 50, "ms"))

    def parametros(self):
        return esp.p_ciclos(self.estado())

    def executar(self, motor, p):
        motor.exp_ciclos(p)

    def plotar(self, g, pts):
        g.limpar()
        ax = g.ax
        pts = [p for p in pts if "ciclo" in p and "razao" in p]
        if not pts:
            ax.set_xlabel("ciclo")
            return
        x = [p["ciclo"] for p in pts]
        if self.vis.get() == "Razao":
            ax.plot(x, [p["razao"] for p in pts], "o-", ms=2, color=C["gold"])
            ax.set_ylabel("I_LRS / I_HRS")
        else:
            ax.semilogy(x, [abs(p["I_LRS_read_A"]) for p in pts], "o-", ms=2, color=C["red"], label="apos SET")
            ax.semilogy(x, [abs(p["I_HRS_read_A"]) for p in pts], "o-", ms=2, color=C["blue"], label="apos RESET")
            ax.set_ylabel("|I_leitura| (A)")
            ax.legend(fontsize=8)
        ax.set_xlabel("ciclo")


# =============================================================== retencao
def _campos_preparo(self, pf):
    secao(pf, "PREPARO (escrita imediatamente antes)")
    self.add(pf, "preparo", Opcao(pf, "Preparo", ["nenhum", "varredura", "pulsos"], segmentado=True))
    self.add(pf, "prep_vertices", Campo(pf, "Varredura (vertices)", "0, 10, 0", "V"))
    self.add(pf, "prep_passo", Campo(pf, "Passo da varredura", 0.1, "V"))
    self.add(pf, "prep_atraso", Campo(pf, "Atraso por ponto", 0.1, "s"))
    self.add(pf, "prep_V", Campo(pf, "Pulsos: V", 7.0, "V"))
    self.add(pf, "prep_w", Campo(pf, "Pulsos: largura", 50, "ms"))
    self.add(pf, "prep_n", Campo(pf, "Pulsos: numero (trem)", 1))




class AbaRetencao(AbaMedida):
    NOME = "Retencao"
    ETAPA = "G09-R2"
    EVENTOS = True
    VISTAS = ["log-log", "I x t"]
    T_LOG = esp.T_LOG
    PRESETS = esp.PRESETS["AbaRetencao"]

    def construir(self, pf):
        _campos_preparo(self, pf)
        secao(pf, "LEITURAS")
        self.add(pf, "V_read", Campo(pf, "V de leitura", 1.0, "V"))
        self.add(pf, "t_on", Campo(pf, "Tempo em V_leitura", 1.0, "s"))
        self.add(pf, "media", Campo(pf, "Media do ultimo trecho", 0.5, "s"))
        self.add(pf, "nplc", Campo(pf, "NPLC", 1))
        self.add(pf, "compliance", Campo(pf, "Compliance", 0.01, "A"))
        self.add(pf, "faixa_i", Opcao(pf, "Faixa de corrente", FAIXAS_I))
        self.add(pf, "agenda", Opcao(pf, "Agenda", ["Tempos (lista)", "Periodica"], segmentado=True))
        self.add(pf, "tempos", Campo(pf, "Tempos apos a escrita", self.T_LOG, "s"))
        self.add(pf, "periodo", Campo(pf, "Periodo (periodica)", 1.0, "s"))
        self.add(pf, "n_leituras", Campo(pf, "Numero de leituras (periodica)", 100))
        self.add(pf, "entre", Opcao(pf, "Entre leituras", ["0 V", "flutuante (HIMP)"], segmentado=True))
        nota(pf, "Flutuante abre o rele de saida entre as leituras (o capacitor fica em aberto e retem a carga).")

    def parametros(self):
        return esp.p_retencao(self.estado())

    def executar(self, motor, p):
        motor.exp_retencao(p)

    def plotar(self, g, pts):
        g.limpar()
        ax = g.ax
        pts = [p for p in pts if "I_A" in p and "t_s" in p]
        if not pts:
            ax.set_xlabel("t apos a escrita (s)")
            return
        t = np.array([p["t_s"] for p in pts]); I = np.abs([p["I_A"] for p in pts])
        if self.vis.get() == "log-log":
            m = t > 0
            ax.loglog(t[m], I[m], "o-", ms=3, color=C["gold"])
        else:
            ax.plot(t, I, "o-", ms=3, color=C["gold"])
            log_y(ax, I)
        for p in pts:
            if p.get("evento"):
                ax.axvline(p["t_s"], color=C["red"], lw=0.7, ls=":")
        ax.set_xlabel("t apos a escrita (s)"); ax.set_ylabel("|I_leitura| (A)")


# =============================================================== transientes / V fixo / Voc


class AbaTransiente(AbaMedida):
    NOME = "I(t), V fixo e V_oc"
    ETAPA = "G17"
    EVENTOS = True
    VISTAS = ["linear", "log|y|", "log-log"]
    PRESETS = esp.PRESETS["AbaTransiente"]

    def construir(self, pf):
        self.add(pf, "modo", Opcao(pf, "Modo", ["V fixo -> I(t)", "I = 0 -> V_oc(t)"], segmentado=False))
        self.add(pf, "segmentos", Campo(pf, "Segmentos V:duracao (V fixo)", "8:30, 0:30",
                                        dica="Ex.: '14:60, 9:30' = 14 V por 60 s e 9 V por 30 s, sem desligar."))
        self.add(pf, "dur_voc", Campo(pf, "Duracao (V_oc)", 300, "s"))
        self.add(pf, "limite_v", Campo(pf, "Limite de V (V_oc)", 5.0, "V"))
        self.add(pf, "intervalo", Campo(pf, "Intervalo entre amostras", 0.5, "s"))
        self.add(pf, "rapida_n", Campo(pf, "Captura rapida inicial: pontos", 0,
                                       dica="Rajada temporizada pelo 2400 no inicio de cada segmento (ate 2500 pontos)."))
        self.add(pf, "rapida_dt", Campo(pf, "Captura rapida: intervalo", 0.002, "s"))
        self.add(pf, "nplc", Campo(pf, "NPLC", 1))
        self.add(pf, "compliance", Campo(pf, "Compliance", 0.01, "A"))
        self.add(pf, "faixa_i", Opcao(pf, "Faixa de corrente", FAIXAS_I))
        _campos_preparo(self, pf)
        self.campos["preparo"].set("nenhum")

    def parametros(self):
        return esp.p_transiente(self.estado())

    def executar(self, motor, p):
        motor.exp_transiente(p)

    def plotar(self, g, pts):
        g.limpar()
        ax = g.ax
        if not pts:
            ax.set_xlabel("t (s)")
            return
        voc = all(p.get("I_A", 0) == 0 for p in pts[:5]) and self.campos["modo"].get().startswith("I = 0")
        t = np.array([p["t_s"] for p in pts])
        y = np.array([p["V_V"] if voc else p["I_A"] for p in pts])
        v = self.vis.get()
        if v == "log-log":
            m = (t > 0) & (np.abs(y) > 0)
            ax.loglog(t[m], np.abs(y[m]), ".", ms=3, color=C["gold"])
        elif v == "log|y|":
            ax.semilogy(t, np.abs(y), ".-", ms=3, lw=0.6, color=C["gold"])
        else:
            ax.plot(t, y, ".-", ms=3, lw=0.6, color=C["gold"])
        for p in pts:
            if p.get("evento"):
                ax.axvline(p["t_s"], color=C["red"], lw=0.8, ls=":")
                ax.text(p["t_s"], ax.get_ylim()[1], p["evento"], fontsize=7, color=C["red"], va="top", rotation=90)
        ax.set_xlabel("t (s)")
        ax.set_ylabel("V_oc (V)" if voc else "I (A)")
