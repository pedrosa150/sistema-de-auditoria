# Plano: Contrato 055157/2025 (São Mateus, Cirurgia Geral)

Status: **implementado em 26/11/2026** (branch `contrato-cirurgia-geral-saomateus`).

## Resultado da implementação

- **Testes:** 420 do Streamlit com os 7 gabaritos e 44 do web, todos verdes. Os 6 gabaritos antigos não mudaram.
- **Gabarito Julho/26** (`testes/test_gabarito_cirurgia_geral_saomateus.py`, entrada montada da análise): os 126
  pacientes batem centavo a centavo com a planilha.
  - Glosa R$ 52.989,50; aprovado R$ 796.739,70.
  - IMR 1: 18,72 dias, igual ao dos auditores.
  - IMR 3: 657/796 = 82,54% → 1%. Os auditores deram 650/779 → 1%; eles tiram da conta os pacientes sem prontuário.
    Desconto de R$ 7.967,40.
- **Erros de digitação da análise**, corrigidos e documentados no teste. São da planilha dos auditores, não do hospital:
  - 5 colecistectomias com o SIGTAP de hérnia;
  - 1 alta (J.H.C.P.) digitada como 19/06 em vez de 19/07.
- **Leitura da entrada real de Agosto/26:** 129 pacientes, sem erro. Avisos:
  - 68 pacientes com 1 tela e 1 com 2 telas;
  - 2 chaves repetidas;
  - 10 colunas de pós com texto ("NÃO COMPARECEU", "ÓBITO");
  - 2 bilaterais cobradas a R$ 5.755 (R08).

## Contexto

É o 8º contrato e o 1º de **Cirurgia Geral**, com colecistectomia e hérnias. Vem do Edital de Credenciamento
nº 08/2025, assinado em 21/08/2025 pela contratada e em 25/08/2025 pela SES. É o 2º contrato do Hospital São Mateus;
o 055363/2025, Cabeça e Pescoço, já está no sistema e usa o mesmo formato de planilha de entrada.

O Pedro mandou três arquivos:

- **Contrato:** PDF SEI 179394012.
- **Entrada de Agosto/26** (`resumo_sei_faturas_082026 (1).xlsx`): 129 pacientes, R$ 878.175,50. Ainda não foi
  auditada, então serve só para testar a leitura. Não serve para comparar valores.
- **Análise dos auditores** (`Hospital São Mateus - Contrato Nº 055157_2025.xlsx`): de Out/2025 a Jul/2026.
  - **Julho/26:** 126 pacientes; cobrado R$ 849.729,20; glosa R$ 52.989,50; aprovado R$ 796.739,70; IMR 1%
    (650/779 = 83,44%); a pagar R$ 788.772,30.

### Decisões do Pedro (26/11/2026)

1. **Gabarito = Julho/26, com a entrada montada a partir da análise**, como no HC Ceilândia. A entrada real de Agosto
   serve só para testar a leitura.
2. **Tela (OPME) das hérnias:** o importador separa a sobra como extra "OPME (tela)". O lacre é o comprovante: sem
   lacre, a R18 glosa. Telas acima do limite do contrato geram alerta. É o mesmo mecanismo do TSH/T4 do São Mateus
   Cabeça e Pescoço.
3. **Boletim anestésico ausente ou irregular:** alerta, e o auditor decide glosar o total, como nos outros contratos
   (caso D.P.D. em Julho/26).

### Herdadas dos outros contratos

- Item a item, sem compensação.
- APAC ausente só gera observação. Em Julho/26 os auditores também não glosaram.
- Consultas não identificadas valem na ordem do checklist.
- R29 (consulta pré antes da autorização), só alerta.
- Documento com foto ausente: glosa total.
- Todos os pacientes entram no IMR.

## 1. Contrato → parâmetros (`parametros/contratos/055157-2025/`)

**Cabeçalho:**
- hospital "HOSPITAL SÃO MATEUS", `hospital_curto` "São Mateus - Cirurgia Geral", prefixo `SaoMateus-CirurgiaGeral`,
  especialidade "CIRURGIA GERAL";
- `linha_edital` "Edital de Credenciamento nº 08/2025 - Contrato Nº 055157/2025";
- `valor_total_cl_5_1: 8218155.00`.

O total vem da cl. 5.1: os 4 lotes somam R$ 7.471.050,00, mais R$ 747.105,00 de contingência. A linha dos lotes está
rotulada "Valor estimado para pagamento de OPME's", o que é erro de redação; fica anotado no YAML. Preços desde
2025-08-25.

**Pacotes (cl. 4.3.5 a 4.3.8 e 5.1):**

| id | Pacote | SIGTAP | Itens | Valor | Ano |
|---|---|---|---|---|---|
| 1 | Colecistectomia videolaparoscópica | 04.07.03.003-4 | OCI 130 + 4 consultas × 100 + AP 40,78 + cirurgia 7.353,12 | 7.923,90 | 500 |
| 2 | Hernioplastia umbilical | 04.07.04.012-9 | OCI 130 + 3 consultas × 100 + cirurgia 3.900 | 4.330,00 | 300 |
| 3 | Hernioplastia inguinal bilateral | 04.07.04.009-9 | OCI 130 + 3 consultas × 100 + cirurgia 6.545 | 6.975,00 | 220 |
| 4 | Hernioplastia inguinal/crural unilateral | 04.07.04.010-2 | OCI 130 + 3 consultas × 100 + cirurgia 5.200 | 5.630,00 | 120 |

- **Colecistectomia** (cl. 4.3.5.1.4):
  - consultas: pré, pré-anestésica, pós 1 e pós 2 depois do histopatológico (R12, `consulta_apos_resultado`);
  - prazos da R13, só alerta, como no HUEB Ginecologia: pós 1 em até **10 dias** e pós 2 em até **30 dias** após a
    cirurgia.
- **Hérnias:** consultas pré, pré-anestésica e pós (cl. 4.3.6.4). Sem prazo de pós no contrato.
- **Bilateral** (decisão do auditor em Julho/26, C.M.D.O.P.): `variante_unilateral` aponta para a unilateral
  04.07.04.010-2, R$ 5.200.
  - Glosa de 6.545 − 5.200 = **R$ 1.345** (R26/R28, como no vascular), pela cl. 4.3.7 e Ap. I 6.
- **Tela** (`excedente_como_extra` estendido, nos pacotes 2, 3 e 4):
  - `{tipo: opme, valor_unitario: 125.00, max_qtd: 1 ou 2, sem_texto: true}`;
  - não depende de palavra na OBSERVAÇÃO;
  - quantidade = sobra ÷ R$ 125, o valor da tela média (07.02.05.056-3), o único visto nas análises;
  - sobra que não fecha em telas de R$ 125 vira 1 extra com o valor da sobra, e a prévia avisa "confira o modelo da
    tela (duplo/grande)";
  - quantidade acima do máximo gera alerta.
- **IMR 3** (itens previstos): colecistectomia 7, hérnias 5. A tela não conta como item.

**Prazos e regras** (cláusulas do PDF):

| Regra | Cláusula | Observação |
|---|---|---|
| R02 autorização 90 dias | 4.3.3.2 IV | |
| R15 1ª consulta 15 dias | 4.3.3.3 I | |
| R15 exames 15 dias após a 1ª consulta | 4.3.3.3 II | risco cirúrgico |
| R15 consulta → cirurgia | — | 30 dias só alerta, meta do IMR 1 (como no Cabeça e Pescoço) |
| R03 idade mínima 18 | 4.3.15.3 | pediátricos fora do objeto |
| R01 / R29 | 4.3.3.1; 4.3.16.1; 7.4.1.1 II; Ap. I 5 | |
| R04, R08 | Ap. I 6; cl. 5.1 | |
| R05 | Ap. I 1–3 | |
| R06 | 7.4.1.1 IV e VI | |
| R07 | Ap. I 4 | |
| R10 risco pela cardiologia | 4.3.9.5 II; 4.3.9.7 | laudo obrigatório |
| R12 | 4.3.5.1.4 | |
| R13 | 4.3.5.1.4 | |
| R18 extras | 4.3.5.1.5; 4.3.6.5–6; 4.3.7.4–5; 4.3.8.4–5; 4.3.9.8; 4.3.9.9 | tela, exames, UTI, complicações |
| R20 | 4.3.9.6 | UTI indicada pelo risco: devolver à regulação |
| R23 | 7.4.1.1 III | |
| R26/R28 | 4.3.7; Ap. I 6 | só no pacote bilateral |
| R27 | 7.4.1.1 I | |

- **Desligadas:** R09, R11, R16 (sem internação mínima), R19.
- **Tipos de extra:** `opme` (tela), `exame`, `complicacao`, `uti`.

**Documentos** (cl. 7.4.1.1 e 7.6 d):

- **Comprovam itens:** consulta pré, pré-anestésica, pós 1, pós 2 após o AP (só pacote 1), laudo do risco (OCI),
  descrição cirúrgica, laudo do AP (só pacote 1).
- **Gerais:**

| Documento | Efeito |
|---|---|
| SISREG | glosa total (R01) |
| AIH | glosa total (R23) |
| Documento com foto | glosa total (R24) |
| Lacre das OPMEs (VIII), só nas hérnias | comprova o extra de tela |
| TCLE com lateralidade (XI, Ap. II) | observação |
| APAC | observação |
| Relatório da internação / evolução (IX; 7.6 d II) | observação |
| Resumo de alta (X) | observação |
| Pesquisa de satisfação (11.1.39) | observação |
| Boletim anestésico | alerta |
| Declaração de óbito | alerta, padrão "não se aplica" |

- **Fora do checklist**, como no vascular: e-mail do CRDF.

**IMR** (cl. 7.1.3): ≤ 30 dias → 4%; ouvidoria ≤ 3% → 3%; itens > 79% → 1% e ≤ 79% → 2%; complicações ≤ 10% → 5%.
Mesma configuração do 054990/055363.

## 2. Código

Sem migração. A planilha de Agosto/26 já é quase toda lida pelo importador do São Mateus.

1. **`datas_da_consulta_pos`** (`nucleo/importar.py`): aceitar duas datas **sem ano** ("17/08;24/08"), com o ano da
   competência. Hoje isso dá erro e trava a importação.
2. **`excedente_extra` / `gravar`:** opção da tela.
   - `sem_texto` (não exige palavra), `valor_unitario` (quantidade de telas) e `max_qtd` (alerta na prévia).
   - O `item_extra` é gravado com `qtd` = nº de telas e `valor` = sobra.
   - O TSH/T4 do 055363 continua igual (testes existentes).
3. **Frases:** a glosa do extra sem lacre fica "OPME (tela) cobrada sem lacre, gerando glosa (R$ ...)". Hoje o texto
   genérico diz "sem justificativa"; a frase passa a vir do nome do tipo de extra no `contrato.yaml`.
4. **R13 com dois prazos:** já existe (058167). Só configurar.

## 3. Testes

- **Gabarito:** `testes/test_gabarito_cirurgia_geral_saomateus.py`, Julho/26, 126 pacientes.
  - Entrada montada a partir da aba JULHO2026: nome, AIH, chave, SIGTAP, datas e VALOR EMPRESA (já com a tela). O
    resultado passa pelo importador como uma planilha real.
  - Checklist pelas OBSERVAÇÕES dos auditores:
    - "Não apresentada" vira ausente;
    - "Anexado lacre da tela" marca o lacre;
    - "Prontuário não apresentado" deixa todos os documentos ausentes.
  - Data do SISREG pela coluna "DATA APROVAÇÃO DA CHAVE SISREG".
  - Decisões pela proposta, menos três casos em que o auditor decidiu:
    - boletim ilegível (D.P.D.): glosado o total;
    - bilateral feita unilateral (C.M.D.O.P.): lateralidade corrigida para unilateral;
    - R29 onde houver.
  - Comparação por paciente e nos totais: glosa R$ 52.989,50, aprovado R$ 796.739,70, IMR 1%.
  - Diferenças só com explicação documentada, levadas ao Pedro antes de ajustar.
  - Arquivos em `...\gabarito\sao-mateus-cirurgia-geral\julho-2026\`; variável
    `FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS`; `testar.ps1` passa a exigir o 7º gabarito.
- **Leitura de Agosto/26:** `testes/test_cirurgia_geral_saomateus.py`.
  - A entrada real importa os 129 pacientes sem erro. A planilha fica fora do repositório, na mesma pasta de gabarito,
    e o teste é pulado sem a variável.
  - Avisos esperados:
    - 2 chaves repetidas (99080, 93187);
    - "NÃO COMPARECEU" e "ÓBITO" na coluna da pós;
    - data em 2029;
    - telas separadas;
    - bilateral cobrada a R$ 5.755 (2 pacientes) cai no alerta da R08.
- **Testes do contrato** (dados fictícios):
  - **Pacotes:** valores dos 4 pacotes e total da cl. 5.1.
  - **Tela:** 1 tela; 2 telas na bilateral; 2 telas na umbilical gera alerta; sem lacre, glosa de R$ 125.
  - **Lateralidade:** bilateral feita unilateral, R$ 1.345.
  - **Consultas e OCI** (casos de Julho/26):
    - OCI ausente: R$ 130;
    - pós 1 ausente: R$ 100;
    - prazos da R13 (10 e 30 dias) só como alerta.
  - **Idade:** paciente de 15 anos, glosa total (R03).
- **Ajustes:**
  - `conftest.py` e `testar.ps1`: 7º gabarito;
  - `test_revisao_v3.py`: parametrize de cláusulas, com "Ap. I" permitido;
  - listas de bancos próprios e de `itens_no_procedimento`;
  - `testes_web/test_modelo.py`: 4 pacotes e tipo de extra `opme`.

## 4. Documentação

- `docs/plano_contrato_cirurgia_geral_saomateus.md`: este plano, com as decisões e o resultado do gabarito.
- README: diagrama dos bancos, 7ª variável e parágrafo do contrato.

## Verificação

1. `scripts\testar.ps1` com os 7 gabaritos e `py -3.12 -m pytest testes_web`, tudo verde; os 6 gabaritos antigos sem
   mudança.
2. Gabarito de Julho/26 por paciente; diferenças levadas ao Pedro.
3. A planilha real de Agosto/26 importa sem erro, com os avisos esperados.
4. Branch `contrato-cirurgia-geral-saomateus` num worktree fora do OneDrive. Commit, merge e versão de uso só com o
   ok do Pedro.
