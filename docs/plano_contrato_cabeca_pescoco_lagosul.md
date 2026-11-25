# Plano: Contrato 054990/2025, Lago Sul (Daher), Cirurgia de Cabeça e Pescoço (tireoidectomia total)

Status: **implementado em 25/11/2026** (branch `contrato-cabeca-pescoco-lagosul`). Primeiro contrato de cabeça e
pescoço do sistema.

## Resultado da implementação

- **Testes:** 367 do Streamlit com os 5 gabaritos e 42 do web, todos verdes. Os 4 gabaritos antigos não mudaram.
- **Gabarito Agosto/26 (`testes/test_gabarito_cabeca_pescoco_lagosul.py`):**
  - glosa de R$ 180,00 (S.F.V. R$ 40, V.D.S.S.X. R$ 140), aprovado R$ 14.360,00;
  - IMR 3 = 11/14 = 78,57% → 2% (R$ 287,20), repasse R$ 14.072,80;
  - com o auditor marcando na tela as consultas cobradas de V.D.S.S.X., a glosa é R$ 80,00, igual à "glosa técnica"
    da planilha.
- **Correção feita durante a implementação:** a revisão do plano dizia que uma regra desligada não roda. Na verdade
  ela roda e só depois é filtrada. Sem `idade_minima`, um paciente com data de nascimento derrubaria a validação.
  A R03 (`nucleo/regras.py`) passou a não avaliar quando o contrato não tem idade mínima, o que vale para qualquer
  contrato. Testado em `test_qualquer_idade`.
- **Casos de Mar a Jul/26** em `testes/test_cabeca_pescoco_lagosul.py`: 27 testes.

## Fontes conferidas (só leitura)

- **Contrato:** PDF SEI 178232182.
  - Partes: Hospital Lago Sul S/A (Daher); Edital de Credenciamento nº 06/2025.
  - Assinado em 07/08/2025; 1º Termo Aditivo vigente até 07/08/2027, segundo a planilha dos auditores.
- **Entrada:** `valor__tireoide_08.2026_contrato__05.xlsx`.
  - Cabeçalho "CONTRATO: Nº 054990/2025 – TIREOIDECTOMIA" e "08/2026".
  - 2 pacientes, R$ 7.270,00 cada, total R$ 14.540,00.
- **Saída:** `DAHER TIREOIDE 2025_2026.xlsx`.
  - Abas mensais de Set/2025 a Ago/2026, abas de cálculo e abas de recurso.
  - A aba **Agosto2026** tem os mesmos 2 pacientes da entrada, com chaves, AIH e valores iguais.
- **Descartada:** `resumo_faturas_cabeca_e_pescoco_0820.xlsx` é do Hospital São Mateus, contrato 055363/2025 (outro contrato).

## 1. O que o contrato diz e como vira parâmetro

### Pacote (cl. 4.7.1 e 5.1): R$ 7.370,00 por paciente; 150/ano; total R$ 1.105.500,00, que confere

| SIGTAP | Item | Qtd | Valor | Documento que comprova |
|---|---|---|---|---|
| 09.02.01.001-8 | OCI avaliação de risco cirúrgico | 1 | 130,00 | risco_cirurgico |
| 03.01.01.007-2 | Consulta (pré, pré-anestésica, pós e pós após o AP) | 4 | 100,00 | anamnese_pre, pre_anestesica, consulta_pos_1, consulta_pos_2 |
| 04.02.01.004-3 | Tireoidectomia total | 1 | 6.800,00 | descricao_cirurgica |
| 02.03.02.003-0 | Anatomopatológico (por peça) | 1 | 40,00 | anatomopatologico |

- **Mesma forma do pacote de próstata do HUEB Urologia.** São 4 consultas, a última após o resultado do AP
  (cl. 4.7.1.4 e 4.7.2.2), e há o anatomopatológico. Por isso reaproveito `consulta_apos_resultado` (R12) e
  `palavras_itens` (anatomo).
- **Preços** desde 2025-08-07, data da assinatura. Os valores não mudaram até Agosto/26: o bloco continua R$ 7.370.
- **Tireoidectomia parcial (04.02.01.003-5)** não está neste contrato. Ela aparece no São Mateus. Aqui, se vier,
  a prévia dá erro "SIGTAP fora do contrato".

### Prazos

- **R02** — autorização válida por 90 dias (cl. 4.6.2 IV).
- **R15** — só alerta:
  - 1ª consulta até 15 dias após o encaminhamento (cl. 4.6.3 I);
  - exames do risco até 15 dias após a 1ª consulta (cl. 4.6.3 II, `exames_pre_documentos: [risco_cirurgico]`).
- **Consulta → cirurgia:** o contrato não dá prazo próprio; quem mede é o IMR 1 (≤ 30 dias).
  - O código da R15 exige `consulta_cirurgia_dias` (`nucleo/regras.py`, `prazo_cirurgia`).
  - Uso **30**, a meta do IMR 1, só como alerta: "Cirurgia N dias após a consulta pré (limite 30)".
  - Nunca gera glosa.
- **R03 desligada:** o contrato aceita qualquer faixa etária (cl. 4.8.1, CID D34 benigno).
  - O `contrato.yaml` fica sem `idade_minima`.
  - A R03 deixou de exigir o parâmetro: sem idade mínima, não avalia (correção acima).
  - O cadastro web só copia os parâmetros que existem (`app/contratos/servico.py`, `if k in prazos`).
- **Consulta pós:** o contrato não dá prazo. Sem `prazo_consulta_pos`, portanto sem R13.

### Regras

| Situação | Regras |
|---|---|
| Desligadas (não se aplicam) | R03 (idade), R09 (OCI vasectomia), R11 (duplo J), R16 (internação mínima: não há), R19 (TC/USG prévia), R26 e R28 (lateralidade) |
| Ligadas como nos outros contratos | R01, R02, R04, R05, R06, R07, R08, R10, R14, R15, R17, R18, R20, R21–R24, R27 |
| Ligada pelo pacote | R12: 2ª consulta pós antes do laudo do AP (consulta não cobrada só vira observação, decisão de 11/11) |

Cláusulas tiradas deste PDF:

- **Regulação e cobrança:**
  - R01: cl. 4.6.1; 4.9.1; 7.4.1.1 II; Ap. I 5.
  - R02: cl. 4.6.2 IV.
  - R04: Ap. I 6.
  - R08: cl. 5.1; Ap. I 6. Cobra o que passar de R$ 7.370; os auditores glosaram R$ 20 em Jun e Jul/26.
  - R27: cl. 7.4.1.1 I. Julho/26, paciente S.M.D.M., operada em 30/06: glosa total.
- **Comprovação e documentos:**
  - R05: Ap. I 1–3.
  - R06: cl. 7.4.1.1 IV e VI. OCI sem carimbo ou assinatura gera glosa de R$ 130 (Abril e Maio/26).
  - R07: Ap. I 4.
  - R14 e R15: cl. 4.6.3 I e II.
  - R23: cl. 7.4.1.1 III. Abril/26: AIH de colecistectomia gerou glosa total.
- **Risco cirúrgico:**
  - R10: cl. 4.7.2.4 V (cardiologia).
  - R20: cl. 4.7.2.5. Risco indicou UTI: devolver à regulação e pagar só o realizado.
- **Itens extras (R18):** cl. 4.7.1.5–4.7.1.7, 4.7.2.6 e 4.7.2.8. Tipos de extra:
  - `exame`: TSH e T4 livre (suspeita de hipertireoidismo), videolaringoscopia, PTH e outros exames pela
    tabela SIGTAP. Em Julho/26, paciente F.R.C.D.N., o PTH foi pago pelo SIGTAP;
  - `complicacao`: complicações pela tabela SIGTAP;
  - `uti`: diária de UTI pela Deliberação 17/2022.

### Documentos (cl. 7.4.1.1, 7.6 d; checklist que os auditores usam em Agosto/26)

- **Itens:** os 7 documentos da tabela acima.
- **Gerais:**

| Documento | Efeito |
|---|---|
| SISREG (folha de rosto) | glosa total (R01) |
| Espelho da AIH | glosa total (R23) |
| Documento com foto | glosa total (R24, igual aos outros contratos) |
| TCLE | observação |
| APAC do risco cirúrgico | observação. Não está no contrato. Em Abril/26 a falta glosou a OCI; de Maio/26 em diante só foi anotada. **Pergunta 1** |
| Boletim anestésico | alerta |
| Relatório de internação / resumo clínico (VIII) | observação (os auditores conferem) |
| Resumo de alta (IX) | observação |
| Pesquisa de satisfação (cl. 11.1.38) | observação (os auditores conferem desde Junho/26) |
| Declaração de óbito | alerta, padrão "não se aplica" |

- **Fora do checklist**, como no vascular: e-mail do CRDF (cl. 7.6 d I) e lacre de OPME.

### IMR (cl. 7.1.3): mesmo texto do HUEB Urologia, incluindo a faixa do IMR 3

| Indicador | Meta | Desconto |
|---|---|---|
| 1. Média de dias entre a consulta pré e a cirurgia | ≤ 30 dias | 4% |
| 2. Reclamações na ouvidoria | ≤ 3% | 3% |
| 3. Itens do pacote executados | 100% | > 79% a 99% → 1%; ≤ 79% → 2% |
| 4. Complicações | ≤ 10% | 5% |

Conferido contra os meses auditados:

| Mês | Cálculo dos auditores | Desconto |
|---|---|---|
| Abril/26 | itens 67,85% (2%) + tempo médio 31,6 dias (4%) + complicações 12,5% (5%) | 11% |
| Maio/26 | itens 83,8% (1%) + tempo médio 32,06 dias (4%) | 5% |
| Junho/26 | itens 79,59% | 1% |
| Agosto/26 | itens 11/14 = 78,57% | 2% |

O IMR 3 conta os itens comprovados, cobrados ou não: em Agosto/26, S.F.V. tem 6 de 7 e V.D.S.S.X. tem 5 de 7.
É o que o sistema já faz (`realizada`).

## 2. Mudanças de código (importação), que não mudam os outros contratos

1. **Valor numa segunda aba.** O PDF convertido pôs "VALOR DO PROCEDIMENTO" na aba "Table 2", na mesma linha do
   Excel de cada paciente.
   - Se a aba principal não tiver coluna de valor, o leitor procura nas outras abas um título com "VALOR" na linha
     dos títulos e lê pela mesma linha. A linha "TOTAL" vira o total declarado.
   - Se as linhas não fecharem (valor sem paciente ou paciente sem valor), a prévia avisa.
2. **Itens cobrados lidos do PROCEDIMENTO** quando a planilha não tem coluna de OBSERVAÇÃO.
   - Texto: "TIREOIDECTOMIA TOTAL +3 Consultas + OCI + Exame Anatomo Patologico".
   - Hoje `inferir_cobrados` usa uma lista parcial quando a soma não bate (`decl or cheio`). Por isso os **quatro**
     itens precisam ser reconhecidos:
     - **consultas:** "N consultas" sem dizer quais. A forma atual "N consultas pós" continua tendo prioridade;
     - **OCI:** a palavra "OCI" isolada (`\boci\b`), além de "risco", que já existia;
     - **cirurgia:** "tireoidectomia" em `palavras_itens`. A regra atual só reconhece as palavras "procedimento" e
       "cirurgia";
     - **anatomopatológico:** "anatomo" em `palavras_itens`.
   - Resultado: 3 × 100 + 130 + 6.800 + 40 = 7.270, igual ao valor cobrado.
   - **As consultas cobradas** não são identificadas, então valem na ordem do checklist (decisão 2).
   - **Atenção:** a palavra "OCI" passa a ser lida no código comum. Os 4 gabaritos antigos dizem se isso mudou
     algum paciente; se mudar, a leitura da OCI fica só para este contrato.
   - **Cobrança acima do pacote** (R$ 7.390 em Jun e Jul/26): `inferir_cobrados` considera o pacote cheio, e o
     aprovado fica limitado a R$ 7.370. A R08 aponta os R$ 20. Já é assim hoje; o teste confirma.
3. **Qual consulta foi a não cobrada.** Fica a ordem do checklist: pré, pré-anestésica e pós 1. É o padrão atual;
   o auditor corrige na tela quando souber qual não foi cobrada (Pedro, 25/11/2026). Nenhuma mudança de código.
4. **Compensação entre itens:** não entra. O cálculo continua item a item, como nos outros contratos (Pedro, 25/11/2026).

Sem migração de banco e sem mudar `VERSAO_REGRAS`: as mudanças são só de leitura da planilha. Rodo os 4 gabaritos
antigos para confirmar que nada muda.

## 3. Arquivos (mesma organização dos outros contratos)

- **Parâmetros** — `parametros/contratos/054990-2025/`:
  - `contrato.yaml`:
    - `hospital: HOSPITAL LAGO SUL S/A`, `hospital_curto: Lago Sul - Cabeça e Pescoço`;
    - `prefixo_arquivos: LagoSul-CabecaPescoco`;
    - `especialidade: CIRURGIA DE CABEÇA E PESCOÇO`;
    - `linha_edital: "Edital de Credenciamento nº 06/2025 - Contrato Nº 054990/2025 - 1º Termo Aditivo (vigência 07/08/2027)"`;
    - `valor_total_cl_5_1: 1105500.00`.
  - `pacotes.yaml`, `documentos.yaml`, `frases.yaml`: frases das glosas e observações no texto dos auditores
    ("Não enviado resultado/laudo do Anatomopatológico", "Não enviada APAC").
- **Banco:** `dados\contratos\054990-2025\fiscalizacao.db`, criado na 1ª abertura, separado do Lago Sul - Vascular.
- **Código:** só `nucleo/importar.py` (itens 2.1 e 2.2), com teste de que HUEB, HC Ceilândia, HUEB Vascular e
  Lago Sul Vascular continuam lendo igual.
- **Gabarito:** `testes/test_gabarito_cabeca_pescoco_lagosul.py`.
  - Arquivos: entrada real de Agosto/26 × aba Agosto2026, copiados para
    `C:\Users\osrod\fiscalizacao-dados\gabarito\lago-sul-cabeca-pescoco\agosto-2026\`.
  - Variável `FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL`; `testar.ps1` passa a exigir o 5º gabarito.
  - Checklist montado pela coluna CONFERÊNCIA da análise ("ENVIADO" / "NÃO ENVIADO" e datas).
  - Totais esperados, com as decisões do Pedro (item a item e consultas na ordem do checklist):

    | | Sistema | Planilha "glosa técnica" | Planilha "descontado" |
    |---|---|---|---|
    | Glosa S.F.V. (AP sem laudo) | 40,00 | 40,00 | 0,00 |
    | Glosa V.D.S.S.X. (pré cobrada pelo padrão e não enviada + AP) | 140,00 | 40,00 | 40,00 |
    | Glosa total | 180,00 | 80,00 | 40,00 |
    | Aprovado | 14.360,00 | 14.460,00 | 14.500,00 |
    | IMR (2%) | 287,20 | 289,20 | 290,00 |
    | Repasse | 14.072,80 | 14.170,80 | 14.210,00 |

  - Cobrado: R$ 14.540,00 nos três casos.
  - **Duas diferenças esperadas por decisão, documentadas no teste:**
    - S.F.V.: R$ 40 a mais que o "descontado", porque não há compensação;
    - V.D.S.S.X.: R$ 100 a mais, porque a consulta cobrada pelo padrão é a pré e ela não foi enviada.
  - No uso real, o auditor desmarca a pré como cobrada na tela e a glosa volta a R$ 40.
  - O teste também cobre esse caminho: com a marcação do auditor, a glosa total fica R$ 80,00, igual à "glosa técnica".
  - **Outras diferenças esperadas, sem efeito em dinheiro:**
    - **IMR 1:** o sistema calcula 13,00 dias, (11 + 15) ÷ 2, com a data pré que a planilha informa. O auditor dá
      11, porque considerou a pré de V.D.S.S.X. não enviada. As duas médias ficam ≤ 30, sem desconto.
    - **Data SISREG:** a planilha de entrada não traz a data da autorização. No gabarito ela vem da análise
      (30/07/2026) e, no uso, o auditor preenche. Sem ela, a R02 e a 1ª parte da R15 não avaliam.
    - **R17:** a 1ª pós de S.F.V. é 14/09 na planilha e 24/09 no prontuário. Gera alerta de divergência, sem glosa.
  - IMR 3 = 11/14 = 78,57%, portanto 2%. IMR 1: só S.F.V. tem consulta pré (11 dias), ≤ 30.
  - O gabarito de agosto tem só 2 pacientes. Por isso entram os testes do contrato abaixo.
- **Testes do contrato** — `testes/test_cabeca_pescoco_lagosul.py`, com casos tirados das abas de Mar a Jul/26:
  - **Pacote e cadastro:** soma R$ 7.370 e total de R$ 1.105.500; nome e banco próprio.
  - **Importação:** leitura da planilha do Daher (valor na 2ª aba, itens no PROCEDIMENTO).
  - **Glosas por item:**
    - APAC ausente sem glosa;
    - OCI irregular (sem carimbo): R$ 130;
    - AP sem laudo: R$ 40;
    - consulta pós após o AP ausente: R$ 100.
  - **Glosas totais e excedente:**
    - cobrança de R$ 7.390: R$ 20 (R08);
    - AIH de outro procedimento, marcada como ausente ou irregular: glosa total (R23);
    - cirurgia em junho cobrada em julho: glosa total (R27).
  - **Extra:** PTH pelo SIGTAP (R18).
  - **IMR:** Abril 11%, Maio 5%, Junho 79,59% → 1%.
- **Web:** `testes_web/test_modelo.py` carrega o 054990-2025 com `tipos_extras` `[exame, complicacao, uti]`.
- **Documentação:** `docs/plano_contrato_cabeca_pescoco_lagosul.md` (este plano, com as decisões) e o README.

## 4. Verificação

1. `scripts\testar.ps1` com os 5 gabaritos, todos verdes e sem mexer nos antigos; e `py -3.12 -m pytest testes_web`.
2. Streamlit de desenvolvimento com banco temporário (nunca o real):
   - cartão "Lago Sul - Cabeça e Pescoço";
   - importação da planilha real de agosto sem erro;
   - saída `LagoSul-CabecaPescoco_08-2026_analise.xlsx`.
3. Relatório ao Pedro: sistema × planilha por paciente.
4. Commit, merge e atualização do `sistema-glosa-uso` só com o ok do Pedro.

## Decisões do Pedro (25/11/2026)

1. **APAC:** só observação, sem glosa (prática desde Maio/26).
2. **Consultas cobradas sem dizer quais:** ordem do checklist (pré, pré-anestésica, pós 1); o auditor corrige na tela.
3. **Compensação entre itens:** não; item a item, como nos outros contratos.
4. **Nome:** "Lago Sul - Cabeça e Pescoço", prefixo LagoSul-CabecaPescoco.
