# Open-IV 1.2.0

Programa de controle do **Keithley 2400 SourceMeter** (RS-232) para:

- **capacitores MIS com ou sem efeito memória**: I-V e laços, leitura e multinível, pulsos, sinapse, ciclos, retenção, I(t)/V fixo/V_oc;
- **células solares e diodos**: curva J-V (claro/escuro, histerese), diodo no escuro (n, J0, n local) e estabilidade/MPPT.

Substitui o **MemristorProbe 1.3**, que continua na pasta original, sem alterações.

---

## 1. O problema da largura de pulso e a correção

**No MemristorProbe 1.3**, o pulso era montado pelo PC:

```
:SOUR:VOLT v  ->  :OUTP ON  ->  time.sleep(w)  ->  :OUTP OFF
```

A largura real era de ~50–60 ms para **qualquer** valor nominal, porque somava:

- o tempo de transmissão dos comandos a 9600 baud (~1 ms por caractere);
- a pausa fixa de 15 ms depois de cada comando;
- a granularidade do `time.sleep()` no Windows (~15,6 ms);
- o chaveamento do relé de saída a cada pulso e a cada leitura (o capacitor ficava flutuando entre etapas).

Além disso, o `t_write` gravado incluía o tempo de transmissão do comando de nível, e não o tempo em que a tensão esteve de fato aplicada.

**No Open-IV, toda forma de onda é executada pelo próprio 2400** como uma varredura de lista (*custom sweep*, até 2500 pontos). O PC só envia a lista e recebe os dados no fim. Cada ponto dura:

```
T_ponto = atraso de fonte (:SOUR:DEL) + medida (NPLC/60 s; x3 com autozero; x2 se medir V) + sobrecarga (~1 ms)
```

**O que o primeiro teste no 2400 real mostrou (12/11/2026, SN 0978216, firmware C26):**

- O carimbo de tempo (TIME) do 2400 tem resolução de **1/1024 s = 0,977 ms**: todos os valores medidos eram múltiplos desse tique. Um pulso isolado só pode ser cronometrado a ±1 ms.
- Um passo **sem atraso de fonte** dura ~1 ms (T0 ≈ 0,98 ms com NPLC 0,01).
- Com atrasos pequenos (≈ 1–3 ms), o passo ficou em ~10,7 ms, sem acompanhar o atraso. Com atrasos de 47 e 97 ms, ele acompanhou (48,8 e 99,6 ms).
- Por isso a versão 1.0 errava as larguras curtas: a correção pulso a pulso amplificava a quantização do carimbo.

**Como o pulso é feito a partir da versão 1.1:**

- **Até ~60 ms:** lista `[V_base, V_pulso × k, V_base]` com atraso 0, ou seja, k passos seguidos sem atraso. A largura é **k × T0**.
- **T0** é medido automaticamente no início de cada medida, em 60 passos no **nível de base** (não aplica nada além de V_base à amostra). A resolução dele é ~0,02 ms.
- **Acima de ~60 ms:** um único passo com atraso de fonte; o desvio médio é ajustado pela média dos carimbos.
- **Gravado em cada pulso:**
  - `w_calibrada_ms`: largura pela calibração, resolução = T0. **Use esta na análise.**
  - `t_write_real_ms`: carimbos do 2400, ±0,98 ms. Serve de conferência; a média de vários pulsos converge para a largura real.
  - `passos_pulso`: o k usado.
- **Diagnóstico do atraso de fonte** (aba Instrumento): mede o período real do passo para atrasos de 0 a 100 ms, com nível constante e alternando 0/V, e grava `DIAG_atraso_fonte.csv`. Rode com um resistor e mande o arquivo para documentar o comportamento do seu 2400.
- **Leituras** = lista `[V_leitura] × N` com atraso calculado: a saída volta sozinha a V_base no fim.
- **Laços I-V** = a lista inteira (ex.: −5 → +10 → −5 V, 301 pontos), com taxa de varredura constante e sem pausas nos vértices. No 2400 real, um laço com atraso de 0,1 s deu 0,176 s por ponto, e com 1,0 s deu 1,07 s, sempre gravados em `t_s`.

**O que a comunicação serial ainda afeta:** apenas o intervalo **entre** listas, como pulso → leitura (no simulador, ~0,06–0,1 s a 57600 baud e ~0,37 s a 9600 baud). Esse intervalo é medido e gravado em `atraso_leitura_ms`. Use **57600 baud** no 2400 (MENU › COMMUNICATION › RS-232 › BAUD) e no programa.

**Largura mínima:** T0 ≈ 1 ms (NPLC 0,01); até ~60 ms as larguras são múltiplas de T0. Pulsos < 1 ms continuam exigindo gerador + resistor + osciloscópio (G10-P3).

---

## 2. Organização das abas

### Capacitor MIS / Memória

| Aba | Funções | Guias (predefinições) |
|---|---|---|
| I-V e Laços | vértices arbitrários (`0,1,0`, `-5,10,-5`, `0,10,0,-5,0`), N laços seguidos, série de atrasos sorteada; B/A em várias tensões, RR, V_set, V_reset, taxa real, fechamento do laço | G04-E1/EF/E2/E3, G06, G07-T1/T2/T6, G15, G16-L2/L3 |
| Leitura e Multinível | leitura DC (t_on, média do último trecho); séries M1 V_máx, M2 compliance, M3 V_reset com ordem sorteada | G05-M1/M2/M3 |
| Pulsos | SET, RESET, alternado, série de amplitudes, série de larguras; preparo (RESET de referência) por série; leitura após cada pulso | G10-P1/P2/P4 |
| Sinapse | LTP/LTD (N pulsos + / N pulsos −, ciclos), PPF com dt real | G11-S1/S2/S3 |
| Ciclos | DC (varreduras SET/RESET) ou pulsado; arquivos por bloco (B1, B2...); parada automática se a leitura passar de 0,9 × compliance | G08-C1/C2/C3 |
| Retenção | preparo (varredura ou trem de pulsos) + leituras em tempos log ou periódicas; entre leituras a **0 V** ou **flutuante (HIMP)**, que retém a carga do capacitor | G09-R1/R2/R3, G11-S4 |
| I(t), V fixo e V_oc | segmentos `V:duração` sem desligar, captura rápida inicial, marcação de eventos (luz ON/OFF); V_oc com I = 0; carga integrada Q e C_eff = Q/ΔV | G07-T4, G09-R1 (DC), G15, G16-L1, G17, degrau de capacitor |

### Célula Solar / Diodo

| Aba | Funções |
|---|---|
| Curva J-V | reverso, direto ou ambos; área, irradiância; Voc, Jsc, FF, PCE, Vmp/Jmp, Rs (inclinação em Voc, limite superior) e Rsh (inclinação em 0 V); índice de histerese |
| Diodo (escuro) | log\|J\|-V, ajuste de n e J0 na faixa escolhida, **n local(V)** para escolher a faixa, razão de retificação |
| Estabilidade / MPPT | MPPT (perturba e observa), V fixo, Voc(t), Isc(t), com eventos |

### Registros

- Todo o registro da sessão, com fonte ajustável (A− / A+, padrão 13 pt).
- Filtros: tudo, sem SCPI, só avisos e erros.
- **Salvar em arquivo** grava um `.txt`. O painel de registro embaixo da janela continua existindo.

### Barra de progresso e tema

- **Progresso:** cada aba de medida mostra uma barra de progresso com o indicador girando, a etapa atual, o tempo decorrido, uma estimativa do tempo restante e o horário de término.
- **Barra fina:** acompanha a lista que o 2400 está executando e fica em vai-e-vem entre as listas, para indicar que o programa não travou.
- **Estimativa:** é calculada antes da medida a partir das listas. No simulador ficou a ±5 % da duração real, mas é apenas indicativa.
- **Tema:** Escuro ou Claro, no canto superior direito. A interface é reconstruída na hora sem perder a conexão, os valores das abas nem o registro; a escolha fica salva.

### Instrumento e Arquivos

- Metadados e pasta raiz.
- Terminais frontal/traseiro, 2/4 fios, modo da saída desligada, display, autozero.
- Comunicação: sincronismo `*OPC?` ou só pausas, controle de fluxo e conferência do estado do 2400.
- **Limites da amostra:** tensão máxima e compliance máximo (ver a seção 7).
- Calibração da sobrecarga e teste de larguras.
- Console SCPI.

---

## 3. Arquivos gravados

O padrão segue `01_Gestao/Padrao_Arquivos_e_Metadados.md`.

- **Nome:** `<amostra>_<pad>_<guia-etapa>_<parâmetro>_<AAAAMMDD-HHMMSS>.csv`. Nunca sobrescreve um arquivo existente.
- **Pasta:** se a raiz for `Caracterizacao_Eletrica_Definitiva`, cada guia grava em `<pasta da técnica>/dados/<amostra>/` (G04 → `20_IV`, G10 → `32_Pulsos`, G17 → `62_Voc`...). Outras etapas (ex.: `SOL-JV`) gravam em `<raiz>/<amostra>/`.
- **Cabeçalho** (`# chave: valor`):
  - campos da campanha: amostra, pad, grupo, guia_etapa, sessão, data_hora_inicio, operador, instrumento (IDN + SN), programa_versao, luz, T_amb_C, UR_pct, parâmetros e observação;
  - acréscimos: `config_instrumento` (terminais, 4 fios, saída desligada, autozero, baud, rede, sobrecarga) e `resumo_*` (B/A, V_set, larguras reais etc.).
- **Colunas com unidade:**
  - I-V: `t_s, V_set_V, V_med_V, I_A, compliance_flag, laco, segmento`;
  - pulsos: `n, V_write_V, w_nominal_ms, w_calibrada_ms, t_write_real_ms, passos_pulso, I_write_A, atraso_leitura_ms, V_read_V, I_read_A, R_ohm, G_S, t_s`. Com leitura imediata, também `atraso_leitura_imediata_ms, janela_leitura_imediata_ms, I_read_imediata_A, I_read_imediata_std_A, I_read_imediata_1o_passo_A, R_imediata_ohm`;
  - retenção: `t_s, V_read_V, I_A, I_std_A`;
  - ciclos: `ciclo, I_LRS_read_A, I_HRS_read_A, razao, V_set_V, V_reset_V, t_s`;
  - V_oc: `t_s, V_V`.
- **compliance_flag** vem do bit 3 da palavra de status do 2400 (compliance real), ponto a ponto.
- **Cópia de segurança:** em medidas longas, `_parcial_<nome>.csv` é regravado periodicamente e apagado ao fim.
- **PNG:** um PNG do gráfico é gravado com o mesmo nome base (pode ser desligado).

---

## 4. Instalação e uso

- **Instalar ou atualizar:** execute `instalar.bat`.
  - Na primeira vez, ele cria `%LOCALAPPDATA%\Open-IV` com um ambiente Python próprio, roda o autoteste e cria o atalho `Open-IV.vbs` na Área de Trabalho.
  - Para atualizar, rode o mesmo arquivo. Ele mostra a versão antiga e a nova, avisa se o programa estiver aberto, só reinstala as dependências se elas mudaram e pergunta se deve rodar o autoteste (3 a 4 min).
  - Dados e configuração não são alterados.
- **Simulador (treinar sem o instrumento):** `python Open-IV.py --simular mis` (ou `solar`, `resistor`), ou escolha o simulador na barra de conexão. Os modelos são qualitativos e não representam nenhuma amostra.
- **Executável único:** `build.bat` roda os testes e gera `dist\Open-IV.exe` com o PyInstaller. Num terminal, chame-o como `.\build.bat`.
- **Testes no instrumento real:** `python testes\teste_serial_2400.py COM14 57600 <teste>`, sempre com um resistor nos terminais. Os testes disponíveis são `envio`, `aceite`, `alternado`, `limites` e `imediata`; os limites de segurança (1 V, 10 mA) já estão embutidos.
- **Testes do motor:** `python testes\teste_motor.py`. São 11 grupos (temporização de pulsos, laços, G06, pulsos, sinapse, multinível, ciclos, retenção, V_oc, J-V/diodo/MPPT, cabeçalho).
- **Configuração:** fica em `%APPDATA%\Open-IV\config.json` (porta, baud, metadados, valores de todas as abas, sobrecarga calibrada).

---

## 5. Roteiro de validação no instrumento real (fazer antes das amostras)

O programa foi testado contra um simulador do subconjunto SCPI usado (que agora reproduz o relógio de 1024 Hz e o patamar de atraso observados). No 2400 real, já foram verificados conexão, laços I-V e o teste de larguras da versão 1.0, que motivou o esquema de pulsos da 1.1. Faça esta sequência com um **resistor de 10 kΩ a 1 MΩ** no lugar da amostra:

1. **Conexão.** No 2400, ajuste 57600 baud e terminador `<CR+LF>` ou `<LF>`; no programa, Conectar. O log deve mostrar o `*IDN?` e "rede 60 Hz".
2. **Fila de erros.** Na aba Instrumento, clique em **Erros**: deve estar vazia. Se algum comando não for aceito pelo seu firmware, ele aparece aqui como erro −1xx/−2xx. Envie o texto para corrigirmos.
3. **T0.** Clique em **Medir T0** (200 passos a 0 V). No 2400 de 12/11/2026 deu ~0,98 ms com NPLC 0,01.
4. **Larguras.** Rode **Testar larguras de pulso** (1, 2, 5, 10, 50, 100 ms). Para cada uma:
   - `w_calibrada` deve ficar a menos de T0/2 da nominal até 60 ms e a ~1 % acima disso;
   - a média dos carimbos deve ficar a menos de ~1 ms de `w_calibrada`.
5. **Diagnóstico do atraso de fonte.** Rode e guarde o `DIAG_atraso_fonte.csv`. Ele mostra se existe o patamar de ~10 ms com atrasos pequenos.
6. **Osciloscópio (recomendado uma vez).** Use **Iniciar trem** (aba Instrumento, seção *Osciloscópio*). Ele gera pulsos contínuos com a largura e o período escolhidos (padrão 10 ms / 50 ms) pela duração pedida, e assim o osciloscópio não precisa segurar uma captura única.
   - **Ligação:** ponta de prova sobre o resistor (HI do 2400) e garra no LO.
   - **Disparo:** modo **NORMAL** (não AUTO), borda de subida, nível em ~metade de V.
   - **Base de tempo:** ~2–5 ms/div para 10 ms.
   - **Leitura:** use a medida automática **+Width**, ou "Largura positiva", com estatística ou média. O valor deve coincidir com a largura esperada que aparece no registro.
   - **Congelar:** **SINGLE** (ou Run/Stop) captura um único pulso e congela a tela até você rearmar.
   - Entre uma lista e outra (~1,6 s) aparece uma pausa extra a 0 V, que não afeta a largura.
7. **Retorno ao nível de base.** Com o osciloscópio, confirme que, ao fim de cada lista, a saída volta a V_base (0 V) e não fica no último nível. O programa depende desse comportamento do *custom sweep*.
8. **Laço.** Rode um laço −1 → +1 → −1 V nos dois modos de temporização. As curvas devem ser retas (resistor) e coincidir; `periodo_ponto_s` no cabeçalho deve bater com atraso + medida.
9. **Compliance.** Com compliance baixa (ex.: 10 µA a 1 V em 10 kΩ), confirme que `compliance_flag = 1` aparece nos pontos limitados.
10. **V_oc.** Rode o modo `I = 0 → V_oc` com a ponta levantada ou numa pilha. A leitura deve ser a esperada e o arquivo deve registrar `atraso_preparo_para_1a_leitura_s`.

---

## 6. Limites conhecidos

- **Botão Parar:** age ao fim da lista que está rodando no instrumento. Por RS-232 não há como abortar uma lista no meio. Em listas longas, use o EXIT do painel do 2400 em emergência.
- **Tamanho das listas:** cada laço tem no máximo 2500 pontos. Laços seguidos são agrupados na mesma lista quando cabem, para não haver pausa entre eles.
- **Gráfico:** no modo "Instrumento", ele atualiza no fim de cada lista. Use "Ponto a ponto" para ver ao vivo, sabendo que o período por ponto fica maior e irregular.
- **Corrente durante o pulso:** é medida numa faixa fixa (= compliance) e com NPLC baixo. É indicativa, e não substitui a leitura.
- **Medir V:** marcar "Medir V" com autozero dobra o tempo de medida por ponto (2 funções). Isso entra na taxa de varredura real, que está sempre na coluna `t_s`.
- **Análises na tela** (B/A, V_set, Rs, n etc.): servem para acompanhar a medida. A análise definitiva é feita em `90_Analise` a partir dos dados brutos.
- **Formato dos dados:** pela RS-232 o 2400 só envia texto. O formato binário é recusado com o erro `701 "ASCII only with RS-232"`, e o 2400 transmite a ~2,8 kB/s. Cada ponto de lista devolvido custa ~15 ms por elemento medido.
- **Intervalo entre pulso e leitura de precisão:** ~300 ms no 2400 testado, por causa da troca de configuração e da transmissão dos dados do pulso. Para medir logo após o pulso, use a leitura imediata.

---

## 7. Mudanças da versão 1.3.7 (17/12/2026): leitura robusta da resposta do 2400

**Problema (A5, 6P1, 17/12):** 4 vezes (M2 e G06 ×3) o `:READ?` devolveu só os ~65 primeiros bytes da resposta e parou; o programa esperava o tempo limite (de 1 a 17 min), acusava "Resposta inválida" e a varredura se perdia. O 2400 apitou nas quatro. Testes sem tensão provaram que o caminho serial entrega respostas de 8 kB e 35 kB sem falha.
- **Recuperação por `:FETC?`:** se a resposta vier incompleta, o driver registra a fila de erros do 2400 e os erros da porta, limpa o buffer e **pede os mesmos dados de novo** (`:FETC?`, até 2 vezes), sem repetir a medida nem a tensão. O 2400 guarda a última varredura. Verificado no instrumento real: `:FETC?` devolve exatamente os mesmos pontos do `:READ?`.
- **Leitura em bloco** (`_Win32Serial.readline`): em vez de 1 byte por chamada, lê o que já está no buffer da porta (`ClearCommError`); os erros da porta (overrun, framing) ficam em `erros_comm` e entram no log de falhas.
- Simulador: `truncar_proximos` reproduz a falha; `teste_1_3.py` grupo 12.

## 7.0.0.0.1 Mudanças da versão 1.3.6 (16/12/2026)

- **Sinapse (LTP/LTD):** largura própria da depressão (`w_dep`, aba Sinapse "Largura da depressão"). Uso na campanha: potenciação +7 V / 50 ms, depressão −4,5 V / 1 ms.
- **Ciclos pulsados:** RESET com largura e trem próprios (`w_reset`, `n_reset`). Uso na campanha: endurance com RESET 3 × (−6 V / 1 ms).
- **F-P v2:** atraso fixo da leitura de **0,5 s** (era 1 s) e leitura de 0,5 s (média 0,3 s). O atraso natural do motor varia de 0,2 a 0,33 s, e 0,5 s o torna constante. Entre 0,5 e 1 s a relaxação muda a corrente só ~1 %.

## 7.0.0.0 Mudanças da versão 1.3.5 (16/12/2026)

- **Modo Alternado com trens:** `n_set` e `n_reset` (aba Pulsos: "Pulsos por escrita SET/RESET"). Cada escrita aplica N pulsos iguais, e a leitura é feita só depois do último.
- **Atraso fixo da leitura:** `atraso_leitura` (s, aba Pulsos). A leitura de precisão começa um tempo fixo depois do fim do pulso, porque o estado relaxa com log(t).
- **F-P v2:** presets `G10-FP v2 1a do pad` (SET primeiro) e `G10-FP v2 seguinte` (RESET primeiro). SET +7 V / 200 ms; RESET 3 × (−6 V / 1 ms); leitura +2 V, 1 s depois do pulso. Os presets antigos da F-P continuam disponíveis.
- **F-P dos ciclos:** `fp_w_set`, `fp_w_reset`, `fp_n_set`, `fp_n_reset` e `atraso_leitura`.
- **Base:** investigação no 10P3 e no 13P5 (`90_Analise\2026-12-15_DX_PS551-0h_10P3_investigacao`). O SET é controlado pelo tempo e o RESET pela amplitude; o estado relaxa com log(t).

## 7.0.0 Mudanças da versão 1.3.4 (15/12/2026)

- Preset `G10-P7` (RESET forte e curto, −5,5 a −7 V, 1 a 10 ms).

## 7.0.0.1 Mudanças da versão 1.3.2 (14/12/2026): mapa do RESET (G10-P5)

- `analise.mapa_reset`: a **fração apagada** passa a ser medida sobre o **ganho do SET**, (I_LRS − I_fim)/(I_LRS − I_inicial). Antes era 1 − I_fim/I_LRS, sobre a corrente total, dominada pela condução de base. Na leitura a +1 V o SET acrescenta só ~5–10 %, e a fração nunca chegava a 50 % (10P1, 14-12-2026). Valores > 100 % significam que o RESET apagou abaixo do estado inicial da série.
- A sugestão exige ≥ 50 % em **todas** as repetições (a dispersão entre repetições é grande) e LRS seguinte ≥ 90 %.

## 7.0.1 Mudanças da versão 1.3.1 (14/12/2026): correção da faixa de corrente nos pulsos

**Defeito (presente desde a 1.1):** depois de uma leitura em faixa AUTO, o 2400 fica na faixa escolhida pelo autorange (ex.: 1 µA). O pulso seguinte mandava só `:SENS:CURR:RANG:AUTO OFF`, porque o cache achava que a faixa fixa (= compliance) já estava programada. O 2400 continuava na faixa de 1 µA e **limitava a corrente do pulso a 1,05 µA** ("range compliance"), reduzindo a tensão aplicada. O `compliance_flag` não acusava, porque esse limite usa o bit 16 da palavra de status, e não o bit 3.
- **Sinal nos dados:** `I_write_A` exatamente igual a ±1,05 × uma década (1,05e-6, 1,05e-5...) em pulsos de amplitudes diferentes.
- **Afetados:** pulsos precedidos de leitura em AUTO (abas Pulsos, Sinapse, Ciclos pulsados, F-P), sempre que a corrente do pulso passava do fundo da faixa deixada pelo autorange. Em 14-12-2026: FP_rec e G10-P5 do 10P1.

**Correção:**
- `keithley.config_fonte_v`/`config_fonte_i`: ao ligar o autorange, o valor da faixa sai do cache e a faixa fixa é sempre reenviada.
- O bit 16 (range compliance) passa a contar como `compliance_flag`, e o resultado ganha `range_compliance`.
- `simulador.py`: imita a faixa de medida do 2400 (autorange, faixa congelada com AUTO OFF, limite no fundo de escala com o bit 16).
- `teste_1_3.py` (grupo 7) reproduzia o defeito e agora passa.

## 7.0 Mudanças da versão 1.3.0 (11/12/2026)

Motivação: permitir que o **Autonomous-IV** (pasta `Autonomus-IV`) execute a coletânea inteira de um pad usando este mesmo pacote, sem duplicar código. O comportamento da interface não mudou (verificado: os 72 presets antigos dão parâmetros idênticos e os arquivos gravados são idênticos byte a byte).

### Especificação sem interface (`open_iv/especificacao.py`)
- Os presets e a conversão campos → dicionário do motor saíram de `gui/mis.py` para funções puras (`p_iv`, `p_pulsos`, ..., `campos_completos`, `parametros`). As abas chamam essas funções.

### Presets completos (nada herdado da tela)
- Toda predefinição agora fixa compliance, NPLC, passo, atraso, faixa, leitura etc. (padrões da PS551-0h: 10 mA, NPLC 1, passo 0,1 V, atraso 0,1 s, leitura +1 V). O que o preset já definia continua valendo (ex.: PS550-0h com 50 mA). Antes, um campo não listado ficava como o operador tinha deixado (o E1 do 10P1 saiu com 50 mA).
- Presets novos: `G04-E3 ... (HRS3)` e `(LRS3)`, `Laco DC final (Lfin)`, `G15 preparo HRS/LRS` e `G15 laco`, `Calibracao: ponta suspensa (open)`, `Trem de RESET 10 x -3,5 V`, `G08-C3` pulsado e DC com F-P antes e depois, `[T1] G09-R1 +0,5 V (SET por pulsos)`, `G09-R4 leitura unica`, `G11-S4` com trens de 10, 20 e 50 pulsos.

### Gravação fora da interface
- `arquivos.gravar_arquivo(arq, meta, k, versao)` e `arquivos.cabecalho(...)`: o mesmo código de `App.salvar_arquivo`. `meta['pasta']` (opcional) troca a pasta de destino; `meta['extra_cabecalho']` acrescenta campos ao cabeçalho.

### Motor
- `exp_ciclos`: `ciclo_inicial` e `fp_inicial` (endurance dividido em etapas que continuam a numeração dos ciclos e dos blocos B<n>); `fp_reset_primeiro` (F-P na ordem do G08: RESET antes do SET).
- Retenção e I(t): `reset_ref` (varredura ou trem de pulsos) antes do preparo, para o RESET entre os trens do G11-S4. A referência é gravada como texto no cabeçalho.

### Análise e simulador
- `analise.py`: `i_plat` e `serie_compliance` (G05-M2), `w_op` (G10-P2), `mapa_reset` (G10-P5), `saltos`, `fonte_presa`, `sig`.
- `simulador.py`: falhas injetáveis (`tr.falha = 'curto' | 'aberto' | 'fonte_presa' | 'ruptura' | 'comunicacao'`) e o modelo `resistor100k`.

### Testes
`python testes/teste_1_3.py` (presets sobre uma tela com valores absurdos, gravação, falhas, ciclos em etapas, referência antes do preparo, valores derivados). `teste_motor.py` e `teste_1_2.py` continuam passando.

### Ordem da impressão digital por pulsos (F-P), decisão de 14-12-2026
- **1ª F-P do pad:** preset `G10-FP impressao digital (3x +7/-3,5 V, 50 ms)`, SET primeiro nos 3 pares. A primeira polarização negativa já muda o comportamento do dispositivo.
- **F-P seguintes:** preset `G10-FP impressao digital seguinte (3x -3,5/+7 V, RESET primeiro)`, na ordem do G08 (RESET → leitura; SET → leitura).
- **Aba Ciclos:** `fp_reset_primeiro = True` (usado pelo Autonomous-IV) faz as F-P dos ciclos começarem pelo RESET; o padrão da aba continua SET primeiro.

## 7.1 Mudanças da versão 1.2.0 (03/12/2026)

Motivação: na PS551-0h a janela de memória cai com o número de ciclos. Um laço DC −5 → +10 → −5 V injeta ~350× mais carga que um par de pulsos de 50 ms. A 1.2.0 contabiliza a carga e a energia aplicadas a cada pad e permite trabalhar só com pulsos depois da formação.

### Dose (carga e energia) em cada arquivo e livro de dose por pad
- O motor soma Q = Σ|I|·Δt e E = Σ|V·I|·Δt de todos os passos executados no 2400: varreduras, pulsos e leituras. Cada nível conta entre a medida anterior e a sua.
- Cada arquivo ganha no cabeçalho:
  - `resumo_dose_Q_C` e `resumo_dose_E_J`: dose deste arquivo. Nos laços, é calculada laço a laço.
  - `resumo_dose_Q_medida_C` e `resumo_dose_E_medida_J`: dose da medida inteira até este arquivo.
  - `dose_acum_pad_Q_C` e `dose_acum_pad_E_J`: dose acumulada no pad, incluindo este arquivo.
- **Livro de dose:** `<raiz>/Open-IV_dose_<amostra>.csv`, com uma linha por arquivo gravado (pad, guia-etapa, arquivo, Q, E e os acumulados). O acumulado do pad soma só o que foi gravado pela 1.2.0 ou mais nova; medidas anteriores entram somadas à parte, na análise.
- Na aba Ciclos, cada ciclo grava `Q_medida_C` e `E_medida_J`, para analisar a janela em função da dose.

### Referência por trem de pulsos (abas Pulsos e Sinapse)
- O campo de referência aceita vértices de varredura (`0, -5, 0`) ou um trem de pulsos `P <V> <largura_ms> <n>`. Exemplo: `P -3.5 50 10` = 10 pulsos de −3,5 V com 50 ms.
- Os presets G10-P1, G10-P2 e G11-S3 passam a usar trens de pulsos (`P -3.5 50 10` antes das séries de SET; `P 7 50 10` antes das de RESET).

### Modo "Matriz RESET" (G10-P5, aba Pulsos)
- Para cada combinação V_reset (Amplitudes) × largura (Larguras), em ordem sorteada e com N repetições: `n_prep` pulsos de SET (V e largura de SET) e depois "Pulsos por série" pulsos de RESET. Há leitura depois de cada pulso.
- As colunas `fase` (SET_prep/RESET) e `k_fase` dão a eficiência de apagamento e a saturação. Preset: `G10-P5 mapa do RESET (V x largura, 2 rep.)`.

### Impressão digital por pulsos (F-P)
- **Preset na aba Pulsos:** `G10-FP impressao digital (3x +7/-3,5 V, 50 ms)`. Faz uma leitura inicial e depois 3 × [SET → leitura; RESET → leitura], com leituras de 1 s.
- **Na aba Ciclos:** "F-P a cada (ciclos)" faz a F-P no início e a cada N ciclos e grava `<B>-FP`. Presets `[E1]`, `[E2]` e `[E3]`.

### Outros presets novos
- **I-V:** `Etapa 0 / recuperacao: 1 laco (Lrec)`.
- **Retenção:** `[T1]`/`[T2]`, com escrita por 10 pulsos de 50 ms (LRS +7 V; HRS −3,5 V) e perturbação de leitura.
- **I(t)/V_oc:** G17 `VOC/ISC` com preparo por 10 pulsos (`[P] ...`).

### Testes
`python testes/teste_1_2.py` verifica a leitura do campo de referência, a dose por laço contra a integral dos dados, a Matriz RESET, a F-P nos ciclos e o livro de dose. `python testes/teste_motor.py` continua passando.

## 7a. Mudanças da versão 1.1.3 (19/11/2026)

### Leitura imediata após o pulso (abas Pulsos e Sinapse)

Campo "Leitura imediata: passos". Com N > 0, a lista do pulso passa a ser `[base, V_pulso × k, V_leitura × N, base]`, executada inteira pelo 2400. A corrente é medida a partir de ~T0 (≈ 0,6 ms) depois do fim do pulso.

- **Média:** usa a 2ª metade dos N passos. A corrente do 1º passo é gravada à parte, porque em capacitores mostra o transitório.
- **Leitura de precisão:** continua opcional. Com ela ligada, o arquivo tem as duas leituras; com ela desligada, `I_read_A` é a imediata.
- **Limitações:**
  - A leitura imediata usa o NPLC e a faixa fixa do pulso (= compliance), portanto é mais ruidosa e pouco sensível a correntes muito menores que o compliance.
  - Só vale para pulsos feitos com passos (até ~60 × T0). Nos pulsos mais longos, o programa avisa e faz só a de precisão.
  - Cada passo a mais aumenta a resposta do 2400 (~15 ms por passo com 3 elementos). Com N = 20, a leitura de precisão chega ~190 ms mais tarde.
- **Medido no 2400** (resistor de 100 kΩ, ±1 V, 10 ms, leitura a 0,5 V, N = 20):
  - imediata: R = 99,55 kΩ, ruído relativo de 0,09 %, janela de média de 6,8 a 13,2 ms após o pulso;
  - precisão: R = 99,58 kΩ, ~500 ms após o pulso;
  - referência sem leitura imediata: 307 ms entre o pulso e a leitura de precisão (273 ms sem a conferência de estado).

### Limites da amostra (aba Instrumento)

Campos de tensão máxima e de compliance máximo. Valores ≥ 21 V e ≥ 1,05 A significam "sem limite". A proteção tem três camadas:

1. **O programa recusa** qualquer nível, lista, limite da fonte de corrente ou compliance acima do limite, antes de enviar qualquer coisa. Isso vale para todas as abas e para o console SCPI, onde comandos como `:SOUR:VOLT 5`, `:VOLT 3` (no 2400 o `SOURce` é opcional), `:SOUR:LIST:VOLT ...`, `:SOUR:VOLT:RANG 20` e `:SENS:CURR:PROT 0.1` são bloqueados.
2. **Faixa da fonte fixa** (`:SOUR:SWE:RANG FIX`). O 2400 recusa com `-221 Settings conflict` níveis acima da faixa (0,21 / 2,1 / 21 V), mesmo que um comando escape do programa. Verificado no aparelho: com limite de 1 V, pedir 3 V direto foi recusado e o nível ficou em 0 V.
3. **`:SOUR:VOLT:PROT 20`.** É o menor valor que o 2400 aceita: pedidos de 1, 5 ou 12 V ficaram em 20 V. Sem limite, volta a 210 V.

Os limites ficam registrados no cabeçalho de cada arquivo (`limite_V_amostra`, `limite_I_amostra_A`) e são reaplicados a cada medida, com o que estiver na aba Instrumento.

### Formato binário (avaliado e descartado)

O 2400 recusa `:FORM:DATA SREAL` e `REAL,32` pela RS-232 (erro 701). O formato binário só funcionaria por GPIB.

### Instalação e build

- **`instalar.bat`:** mostra a versão, faz atualização, avisa se o programa estiver aberto, só reinstala as dependências se elas mudaram, torna o autoteste opcional na atualização e remove arquivos de versões antigas.
- **`build.bat`:** mostra a versão e confere se o PyInstaller deu certo.

### Testes

- **Simulador:** reproduz o `-221` da faixa fixa.
- **Novos grupos:** 10e (limites) e 10f (leitura imediata) em `testes/teste_motor.py`.
- **Teste no aparelho:** novos testes `limites` e `imediata` em `testes/teste_serial_2400.py`.

## 7b. Mudanças da versão 1.1.2 (19/11/2026)

Validado no 2400 real com um resistor de 100 kΩ, sem nenhum erro na fila: 100 listas de 200 pontos e 20 de 2500; T0 medido 10× (0,633 a 0,638 ms); laço de 401 pontos; 5 min de pulsos alternados. No osciloscópio, o trem de 10 ms / 50 ms saiu com os valores nominais, e o pulso de 1 ms (2 × T0) deu 1,28 ms.

- **Causa dos comandos perdidos:** o driver do adaptador CH340 recusa o `SetCommState` (erro Win32 31) ou não aplica o baud ao chip, conforme a configuração anterior da porta. O driver Win32 do Open-IV ignorava essa falha, então a porta ficava com a configuração que já estava no Windows (9600 no Gerenciador de Dispositivos) ou com uma mudança aplicada pela metade. O pyserial falhava pelo mesmo motivo.
- **Abertura da porta:** sempre a sequência alvo → 9600 → alvo, com o retorno conferido e a configuração lida de volta. Em 20 aberturas seguidas, partindo de 9600, 19200, 38400 ou 57600, o 2400 respondeu em todas. No Windows o driver próprio passou a ser o padrão; o pyserial fica como reserva (e com timeout fixo, porque alterá-lo refaz o `SetCommState`).
- **Sincronismo `*OPC?` (padrão):** depois de cada bloco de lista, e sempre que ~96 bytes estiverem em trânsito, o programa espera o `1` do `*OPC?`. O modo antigo, só com pausas, continua disponível na aba Instrumento.
- **XON/XOFF (reserva):** opção na aba Instrumento. Exige FLOW-CTRL = XON-XOFF no 2400.
- **Recuperação:** qualquer erro na fila descarta o cache, inclusive quando a fila é lida pelo botão Erros ou por Aplicar configuração; antes, esse caminho deixava o cache errado. Antes do `:READ?`, a configuração completa é reenviada e o preparo é refeito uma vez. Se o erro persistir, a medida é interrompida. Nenhum pulso é repetido, porque a recuperação ocorre antes da execução.
- **Conferência:** quando a configuração muda, o programa lê de volta `:SOUR:DEL?`, `:TRIG:COUN?`, `:SOUR:LIST:VOLT:POIN?` e `:SOUR:VOLT:MODE?`. Pode ser desligada na aba Instrumento.
- **Atrasos arredondados a 10 µs,** que é a resolução com que o 2400 guarda o `:SOUR:DEL`.
- **Simulador:** modela o buffer de entrada e reproduz o `-363` quando o `*OPC?` está desligado. Novos testes em `testes/teste_motor.py` (seções 10c e 10d).
- **`testes/teste_serial_2400.py`:** testes no instrumento real (envio de listas, aceitação e pulsos alternados), com os limites de segurança embutidos.

## 7c. Mudanças da versão 1.1.1 (19/11/2026)

Teste no 2400 real (SN 0978216) em 19/11/2026:

- **Problema:** a 57600 baud apareceram erros `-363 Input buffer overrun` e `-223 Too much data`. O 2400 aceita no máximo ~100 valores por comando de lista, e o buffer de entrada RS-232 dele é pequeno. Com comandos perdidos, o programa supunha atraso 0 quando ele não estava aplicado, e por isso o primeiro T0 saiu errado (10,5 ms).
- **Depois de reconectar:** T0 = 0,63 ms, larguras 1 → 1,26, 2 → 1,89, 5 → 5,03, 10 → 10,06, 50 → 50,0 e 100 → 99,9 ms.
- **Atraso de fonte:** 0 → 0,64 ms por passo; de 0,1 a 7 ms → ~10 ms por passo; de 10 ms em diante → atraso + ~3 ms.

Correções:

- **Envio das listas:** no máximo 50 valores por comando (`:APPend` para o resto). Comandos longos vão em blocos de 32 bytes com pausa.
- **Conferência:** depois de cada lista, `:SOUR:LIST:VOLT:POIN?` confere quantos pontos o 2400 recebeu. Na conexão, uma sonda verifica uma lista de 300 pontos.
- **Erros:** antes de cada medida, se a configuração mudou, o programa lê a fila de erros. Qualquer erro **interrompe a medida** com a mensagem do instrumento e descarta o cache.
- **Osciloscópio:** novo trem contínuo de pulsos (aba Instrumento).
- **Simulador:** agora rejeita comandos com mais de 100 valores, como o 2400.

## 7d. Mudanças da versão 1.1 (12/11/2026)

- **Pulsos:** passaram a ser k passos sem atraso (largura = k × T0, com T0 recalibrado a cada medida no nível de base). A correção pulso a pulso foi removida; a nova coluna `w_calibrada_ms` traz a largura usada na análise.
- **Instrumento:** novo diagnóstico do atraso de fonte e teste de larguras com média dos carimbos.
- **Simulador:** agora tem relógio de 1024 Hz e patamar de ~10 ms para atrasos pequenos, como observado no 2400 real.
- **Interface:** tema claro, aba **Registros** com fonte ajustável, filtro e gravação em `.txt`, e barra de progresso com indicador de atividade, tempo decorrido, restante e término.
- **Conexão:** se o pyserial não abrir a porta e o programa usar o driver Win32, o motivo aparece no registro.

## 8. Mudanças em relação ao MemristorProbe 1.3

- **Temporização:** pulsos, leituras e laços passaram a ser listas temporizadas pelo 2400. A largura real vem dos carimbos de tempo, e não do relógio do PC.
- **Saída:** a saída fica ligada no nível de base durante a medida; o relé não chaveia a cada pulso.
- **Comunicação:** foi removida a pausa fixa de 15 ms por comando; comandos repetidos não são reenviados (cache).
- **Faixas:** a faixa da fonte é fixa durante a varredura (`:SOUR:SWE:RANG BEST`), sem degraus de troca de faixa.
- **Compliance:** é detectada ponto a ponto pela palavra de status.
- **Estados:** o estado deixou de ser inferido pela polaridade ("LRS se V > 0"). As séries são nomeadas pela escrita, e as leituras "após SET" e "após RESET" são gravadas como tal.
- **Organização:** as funções foram redistribuídas em duas áreas (MIS/memória e células solares/diodos) mais a aba Instrumento. Foram incluídas as medidas dos guias da campanha que o programa antigo não fazia: multinível, sinapse/PPF, retenção agendada, flutuante, V_oc e transientes.
- **Arquivos:** nome e cabeçalho seguem o padrão da campanha, inclusive o **pad**, que as medidas Keithley de 2026 não registravam.
- **Testes:** simulador do instrumento e testes automáticos.

## 9. Estrutura

```
Open-IV.py                 ponto de entrada (--simular mis|solar|resistor)
open_iv/transporte.py      serial (pyserial; fallback Win32)
open_iv/keithley.py        driver SCPI: listas temporizadas, configuracao, parse com status
open_iv/medidas.py         motor: primitivas (varrer, ler, pulso) e experimentos por guia
open_iv/especificacao.py   presets e conversao campos -> motor (sem interface; 1.3.0)
open_iv/analise.py         B/A, V_set, RR, taxa real; parametros solares; ajuste de diodo
open_iv/arquivos.py        nomes, pastas, CSV com cabecalho, configuracao persistente
open_iv/simulador.py       simulador do 2400 (capacitor MIS, celula solar, resistor)
open_iv/gui/               interface (customtkinter): app, mis, solar, instrumento, base
testes/teste_motor.py      testes do motor com o simulador
testes/teste_1_2.py        testes da 1.2.0
testes/teste_1_3.py        testes da 1.3.0
```
