# Plano: Contrato 055363/2025 (São Mateus, Cirurgia de Cabeça e Pescoço)

Status: **implementado em 26/11/2026** (branch `contrato-cabeca-pescoco-saomateus`).

## Resultado da implementação

- **Testes:** 393 do Streamlit com os 6 gabaritos e 43 do web, todos verdes.
- **Gabarito Agosto/26 (`testes/test_gabarito_cabeca_pescoco_saomateus.py`):** os 6 pacientes batem centavo a
  centavo com a planilha.
  - Glosa R$ 12.854,93, aprovado R$ 29.424,24, IMR 5% (R$ 1.471,21), a pagar R$ 27.953,03.
  - IMR 3: sistema 39/42, auditor 27/28, ambos 1%.
- **R29 no gabarito Julho/26 do HUEB Urologia:** 1 paciente (nº 30, consulta pré 13/02/2026 × autorização
  03/07/2026) ganhou o alerta, sem mudar valor.
  - Pedro (26/11/2026) manteve a R29 em todos os contratos.
  - O teste aceita o alerta, como o auditor faria (`ALERTAS_NOVOS_ACEITOS` em `testes/test_gabarito.py`). Os arquivos
    do gabarito não foram mexidos.
- **Observação:**
  - a R29 glosada vira "Consulta pré-operatória (26/01/2026) anterior à autorização do SISREG (16/07/2026): paciente
    atendido antes da regulação, gerando glosa (R$ 5.343,03).";
  - a R29 aceita vira uma linha informativa.

## Contexto

Este é o 7º contrato e o 2º de cabeça e pescoço. Vem do mesmo Edital 06/2025 do Lago Sul - Cabeça e Pescoço
(054990/2025, já no sistema), com o mesmo texto e a mesma numeração de cláusulas. Por isso os parâmetros saem do
054990-2025, com três diferenças:

- há **dois pacotes**: tireoidectomia total e **parcial**;
- o anatomopatológico custa **R$ 40,78**;
- a planilha de entrada tem um formato novo.

As conferências abaixo foram feitas só lendo os arquivos.

- **Contrato:** PDF SEI 181385349, assinado em 12/09/2025 pela contratada e em 22/09/2025 pela SES.
  - **Pacote 1, tireoidectomia total (04.02.01.004-3):** 4 consultas (R$ 400) + OCI R$ 130 + cirurgia R$ 6.800 +
    AP R$ 40,78 = **R$ 7.370,78**; 245 por ano.
    - A tabela do contrato diz "valor referência R$ 600,00" para a cirurgia, mas o total por paciente é R$ 6.800.
      Vale R$ 6.800, que fecha os R$ 7.370,78.
  - **Pacote 2, tireoidectomia parcial (04.02.01.003-5):** mesmos itens, com cirurgia de R$ 4.751,69 =
    **R$ 5.322,47**; 110 por ano.
  - **Total da cl. 5.1:** R$ 2.449.859,97 = 1.805.841,10 + 585.471,70 + contingência de R$ 58.547,17.
    - A contingência é 10% **só do pacote parcial**, embora o texto diga "sobre o valor total". O sistema guarda o
      total como está no contrato, e o teste documenta a conta.
- **Entrada:** `resumo_faturas_cabeca_e_pescoco_0820.xlsx`, Agosto/26, 6 pacientes (1 parcial, 5 totais),
  R$ 42.279,17.
- **Saída:** `Hospital São Mateus - Cir. cabeça e pescoço 2026.xlsx`. A aba **"Agosto26 "** tem os mesmos 6
  pacientes, casados pela chave.
  - Glosa R$ 12.854,93, aprovado R$ 29.424,24, IMR 5% (tempo médio 58,67 dias → 4%; itens → 1%), a pagar
    R$ 27.953,03.

## Decisões

**Do Pedro (26/11/2026):**

1. **TSH e T4 livre (cl. 4.7.1.5):** o hospital cobra R$ 7.391,34 = pacote + R$ 20,56.
   - Quando o valor passa do pacote e a OBSERVAÇÃO cita TSH, T4 ou 4.7.1.5, o importador separa a sobra como
     **exame extra**.
   - O auditor marca se o laudo veio: sem laudo, R18 glosa; com laudo, paga. É o que os auditores fazem.
2. **Consulta pré anterior à autorização do SISREG:** regra nova **R29**, **só alerta**, em todos os contratos.
   - O auditor decide glosar o total (Ap. I item 5: paciente não regulado). Caso D.G.D.S. em Agosto/26.

**Herdadas do Lago Sul - Cabeça e Pescoço (25/11):**
- APAC ausente só gera observação. Agosto/26, S.D.J.S.: os auditores também não glosaram.
- Cálculo item a item, sem compensação.
- Consultas não identificadas valem na ordem do checklist. Aqui não acontece: o São Mateus cobra o pacote cheio.
- Consulta → cirurgia: 30 dias, só alerta.
- R03 desligada (qualquer idade). IMR igual ao do Lago Sul (> 79% → 1%; ≤ 79% → 2%).

**Padrões que proponho, sem pergunta:**
- **Nome:** "São Mateus - Cabeça e Pescoço", prefixo `SaoMateus-CabecaPescoco`. Preços desde 2025-09-22
  (assinatura da SES, como no HUEB Vascular).
- **IMR 3:** os auditores tiram da conta os pacientes com glosa total (28 itens em vez de 42). O sistema conta
  todos, pela decisão de 13/11.
  - Em Agosto o desconto é o mesmo: sistema 39/42 = 92,86% e auditor 27/28 = 96,4%, ambos 1%.
  - Fica documentado como diferença esperada.

## 1. Parâmetros — `parametros/contratos/055363-2025/` (pasta nova)

Copiar os 4 YAML de `parametros/contratos/054990-2025/`.

- **`contrato.yaml`:**
  - número "055363/2025", hospital "HOSPITAL SÃO MATEUS", `hospital_curto` "São Mateus - Cabeça e Pescoço",
    `prefixo_arquivos` SaoMateus-CabecaPescoco;
  - `linha_edital` "Edital de Credenciamento nº 06/2025 - Contrato Nº 055363/2025";
  - `valor_total_cl_5_1: 2449859.97`;
  - prazos, regras desligadas, tipos de extra, cláusulas e IMR iguais ao 054990. A R29 ganha a cláusula
    "cl. 4.6.1; 4.9.1; Ap. I 5".
- **`pacotes.yaml`:**
  - pacote 1 com AP R$ 40,78 e 245 por ano;
  - **pacote 2, parcial:** mesmos itens e documentos, cirurgia 04.02.01.003-5 a R$ 4.751,69, total R$ 5.322,47,
    110 por ano. Ambos com `consulta_apos_resultado` (R12);
  - sem `itens_no_procedimento`: a planilha do São Mateus traz o valor total, e o pacote vem cheio;
  - novo `excedente_como_extra: {tipo: exame, palavras: [tsh, t4, "4.7.1.5"]}` nos dois pacotes.
- **`documentos.yaml`:** igual ao 054990, com os documentos valendo para `pacotes: [1, 2]`.
- **`frases.yaml`:** igual ao 054990.

## 2. Código

Nenhuma migração. O esquema do SQLite continua congelado na 10.

### Importação (`nucleo/importar.py`)

Cada mudança vale para todos os contratos, mas só age em formatos que hoje dão erro:

1. **Títulos em outra aba.** A aba 1 só tem o título; os dados estão na aba "Table 2".
   - `ler_planilha` procura a linha de títulos ("NOME DO PACIENTE") em todas as abas.
   - O cabeçalho (contrato e competência) é lido do texto de todas as abas antes dos títulos.
2. **Competência no meio do texto.** O cabeçalho é "CONTRATO Nº 055363/2025\nCOMPETÊNCIA :08/2026".
   - Hoje `ler_competencia_sozinha` exige a linha inteira. Passa a aceitar `COMPETENCIA\s*:?\s*mm/aaaa` em
     qualquer ponto do texto, desde que o contrato já tenha sido achado.
3. **SIGTAP só com números** (402010043, como número no Excel) passa a ser formatado como "04.02.01.004-3".
   - Formatar só quando são 9 ou 10 dígitos; códigos já formatados não mudam.
   - Hoje esse caso dá erro "SIGTAP fora do contrato".
4. **Coluna de valor.** A planilha tem "VALOR SIGTAP" (valor da AIH) antes de "VALOR TOTAL".
   - `_achar_coluna` passa a procurar as palavras por prioridade: "VALOR DO PROCEDIMENTO", "VALOR TOTAL" e só
     depois "VALOR".
   - Também passa a ignorar "VALOR SIGTAP". Hoje o leitor pegaria R$ 451,37.
5. **Duas datas na coluna de consulta pós** ("24/08;14/09/2026", "31/08;14/09/26"):
   - a 1ª data vira a consulta pós 1, com o ano da 2ª;
   - a prévia avisa "2ª data informada (14/09/2026): confira a consulta pós do AP";
   - hoje isso é erro e trava a importação.
6. **Exame extra separado** (decisão 1), dentro de `gravar`, quando o pacote tem `excedente_como_extra`, o valor
   passa do pacote e o texto declarado cita uma das palavras:
   - `valor_cobrado` do atendimento = valor do pacote;
   - um `item_extra` (tipo exame, qtd 1, valor = sobra, `tem_justificativa` 0) é gravado;
   - a R18 propõe glosar até o auditor marcar que o laudo veio;
   - o total cobrado do paciente continua o da planilha: R$ 7.391,34.

Parâmetro novo `excedente_como_extra` em `nucleo/parametros.py`, no `Pacote`, como foi feito com
`itens_no_procedimento`.

### Regra nova (`nucleo/regras.py`)

- **R29 "Consulta pré anterior à autorização do SISREG".** Alerta quando `data_consulta_pre` (já corrigida pelo
  checklist) é anterior a `data_autorizacao`.
  - Mensagem: "Consulta pré em 26/01/2026, antes da autorização do SISREG (16/07/2026): paciente atendido antes da
    regulação?"
  - Cláusula padrão "Ap. I 5"; nos outros contratos, a cláusula de regulação de cada um (R01).
  - Entra em `NOMES`, no catálogo web (`app/contratos/catalogo.py`) e nas frases (alerta aceito vira linha
    informativa).
- **`VERSAO_REGRAS` 9 → 10:** as competências abertas são revalidadas e ganham o alerta onde couber.
  - Os gabaritos antigos decidem todos os alertas pela proposta, então os valores não mudam. Se algum gabarito
    mudar de contagem, levo ao Pedro antes de ajustar.

## 3. Testes

- **Gabarito:** `testes/test_gabarito_cabeca_pescoco_saomateus.py`, entrada real × aba "Agosto26 ".
  - Arquivos copiados para `C:\Users\osrod\fiscalizacao-dados\gabarito\sao-mateus-cabeca-pescoco\agosto-2026\`;
    variável `FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS`; `testar.ps1` passa a exigir o 6º gabarito.
  - Checklist pela coluna CONFERÊNCIA:
    - "ENVIADO" ou "NÃO ENVIADO" com datas;
    - "*TSH E T4L: ENVIADO" marca o laudo do exame extra;
    - "DOCUMENTO DE IDENTIFICAÇÃO" vira doc_foto.
  - A data do SISREG vem da coluna "Data de Aprovação SISREG".
  - Decisões: todos os apontamentos pela proposta; D.G.D.S. com a R29 decidida como **glosar o total**, como o
    auditor fez.
  - Esperado por paciente, igual à planilha:

    | Paciente | Glosa | Motivo |
    |---|---|---|
    | D.G.D.S. | 5.343,03 | R29 glosada |
    | F.P.D.S. | 0 | — |
    | I.F.D.S.B. | 120,56 | 2ª pós R$ 100 + TSH e T4 sem laudo R$ 20,56 |
    | J.C.R. | 7.391,34 | sem documento de identificação, R24 |
    | S.D.J.S. | 0 | — |
    | S.S.D.R. | 0 | — |

  - Totais: glosa R$ 12.854,93, aprovado R$ 29.424,24, IMR 5% = R$ 1.471,21, a pagar R$ 27.953,03.
  - IMR 1 = 58,67 dias (sistema e planilha). IMR 3: sistema 39/42 → 1%, auditor 27/28 → 1%.
  - Saídas: cabeçalho, GACAC com os dois pacotes e relatório com "055363/2025".
- **Testes do contrato:** `testes/test_cabeca_pescoco_saomateus.py`, com dados fictícios:
  - **Pacotes:** valores dos 2 pacotes e total da cl. 5.1 com a contingência só do parcial.
  - **Regras:** iguais às do Lago Sul - Cabeça e Pescoço; parcial reconhecido pelo SIGTAP.
  - **Importação no formato do São Mateus:**
    - títulos na 2ª aba;
    - competência no texto;
    - SIGTAP numérico;
    - "VALOR SIGTAP" ignorado;
    - duas datas na pós.
  - **TSH e T4:**
    - separados como extra;
    - com laudo, sem glosa;
    - sem laudo, R$ 20,56;
    - sem citar TSH na OBSERVAÇÃO, a sobra continua na R08.
  - **R29:** alerta, nos dois sentidos (antes e depois da autorização).
  - **Casos de Julho/26:**
    - pré-anestésica ausente: R$ 100;
    - 2ª pós ausente: R$ 100.
- **Ajustes em testes existentes:**
  - `test_revisao_v3.py`: o parametrize de cláusulas ganha o 055363-2025, com "Ap. I" permitido;
  - `conftest.py`: 6ª variável de gabarito;
  - `test_cabeca_pescoco_lagosul.py`: lista de bancos próprios;
  - `testes_web/test_modelo.py`: cadastro com 2 pacotes.
- **Testes de regressão do importador:** HUEB, HC Ceilândia, HUEB Vascular, Lago Sul Vascular e Lago Sul -
  Cabeça e Pescoço continuam lendo igual. Os 5 gabaritos antigos garantem isso.

## 4. Documentação

- `docs/plano_contrato_cabeca_pescoco_saomateus.md`: este plano, com as decisões.
- README:
  - nova linha no diagrama dos bancos;
  - variável do 6º gabarito;
  - parágrafo do contrato;
  - a R29 nas decisões.

## Verificação

1. `scripts\testar.ps1` (6 gabaritos) e `py -3.12 -m pytest testes_web`, tudo verde.
2. Leitura da planilha real pelo importador, sem erro, com os avisos esperados: 2ª data na pós e exame extra
   separado.
3. Saída `SaoMateus-CabecaPescoco_08-2026_analise.xlsx` com os totais da planilha.
4. Relatório ao Pedro: sistema × planilha por paciente.
5. Branch `contrato-cabeca-pescoco-saomateus` num worktree fora do OneDrive. Commit, merge e atualização do
   `sistema-glosa-uso` só com o ok do Pedro.
