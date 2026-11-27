# Plano: Contrato 055147/2025 (HC Ceilândia, Cirurgia Geral)

Status: **implementado em 27/11/2026** (branch `contrato-cirurgia-geral-hc`).

## Resultado da implementação

- **Testes:** 521 do Streamlit com os 9 gabaritos e 51 do web, todos verdes. Os 8 gabaritos antigos não mudaram: a
  junção da linha de OPME não afeta as outras planilhas.
- **Gabarito Julho/26** (`testes/test_gabarito_cirurgia_geral_hc.py`, entrada real transcrita do PDF): os 20 pacientes
  batem centavo a centavo com a aba "Julho2026".
  - Cobrado R$ 146.906,40; glosa R$ 5.132,48; aprovado R$ 141.773,92.
  - IMR 1: 24,45 dias (conforme). IMR 3 ≤ 79% → 2% = R$ 2.835,48; a pagar R$ 138.938,44.
  - As 2 telas de R$ 102 viram extra "OPME (tela)", pagas com lacre (GACAC: 2 × R$ 102 = R$ 204, sem glosa).
- **Transcrição:** o Excel foi conferido contra o texto do PDF, a imagem da página e a análise. Bate em tudo, menos
  numa diferença que os auditores já anotaram: no nº 3, a pós é de 01/08 na planilha e de 19/08 no prontuário. Os nº 15
  e 16 (duas linhas cada) vêm embaralhados no texto do PDF e foram tirados da imagem.
- **Prévia:** sem erro. Os únicos alertas são os 2 de tela separada como OPME e os 2 de tela 057-1 fora da lista.
- **Alertas de prazo da pós (R13):** os 7 que os auditores anotaram e mais 1. A nº 20 (V.M.F.S.) não apresentou as
  pós, mas a planilha tem data. A R13 usa a data da planilha mesmo com a consulta marcada como não apresentada. É só
  alerta, sem efeito em valor; fica como ponto para o Pedro.

## Contexto

É o 10º contrato e o 2º do Hospital das Clínicas e Pronto Socorro de Fraturas de Ceilândia (o 1º é o vascular,
055052/2025). Vem do **mesmo Edital 08/2025** do São Mateus - Cirurgia Geral (055157/2025), com o **mesmo texto e a
mesma numeração de cláusulas** (4.3.9.x, 4.3.15.3, 4.3.16.1). Tem também os **mesmos 4 pacotes e preços**. Por isso os
parâmetros saem do 055157-2025. Não há regra nova.

**Comparação** (PDF SEI 179283841 × 055157/2025):

| | HC 055147/2025 | São Mateus 055157/2025 |
|---|---|---|
| Colecistectomia R$ 7.923,90 | 184/ano | 500 |
| Umbilical R$ 4.330,00 | 60 | 300 |
| Inguinal bilateral R$ 6.975,00 | 37 | 220 |
| Inguinal/crural unilateral R$ 5.630,00 | 26 | 120 |
| Total da cl. 5.1 | R$ 2.122.252,60 + 10% = **R$ 2.334.477,86** | R$ 8.218.155,00 |
| Assinatura da SES | **21/08/2025** | 25/08/2025 |
| Cláusulas, IMR, Ap. I e II, 7.4.1.1 e 7.6 d | iguais | — |

Como nos outros dois, a linha dos lotes da cl. 5.1 está rotulada "Valor estimado para pagamento de OPME's".

### Entrada de Julho/26 (PDF) e análise dos auditores

- **Entrada:** 20 pacientes, total R$ 146.906,40.
  - 15 colecistectomias, 2 umbilicais e 2 unilaterais.
  - O cabeçalho é "CIRURGIA GERAL CONTRATO Nº 0551472025 - JULHO 2026"; o importador já lê esse formato e devolve
    ('055147/2025', 7, 2026).
  - **A tela vem numa linha própria:** linha 1 com o pacote (R$ 5.630,00) e linha 2 com
    "07.02.05.057-1 TELA … PEQUENA" (R$ 102,00). Nome, chave, AIH e datas estão mesclados nas duas linhas.
  - Uma só coluna de consulta pós; sem a data de autorização do SISREG.
- **Análise** (`Downloads\Hospital das Clínicas - Contrato Nº  055147_2025.xlsx`, aba "Julho2026"): cobrado
  R$ 146.906,40; glosa R$ 5.132,48; aprovado R$ 141.773,92; **IMR 2%** (R$ 2.835,48); a pagar R$ 138.938,44.
  - As observações são frases livres:
    - "Não apresentou APAC" só observação;
    - "não encaminhou Risco cirurgico realizado por cardiologista" glosa a OCI (R$ 130);
    - risco por teleconsulta é aceito;
    - "não apresentou laudo do anatomopatologico" glosa R$ 40,78;
    - cada consulta pós ausente glosa R$ 100;
    - "ultrapassou o prazo de 10 dias" não gera glosa (R13 é só alerta).
  - Pelas glosas, o IMR 3 fica em cerca de 55% dos itens, ou seja, ≤ 79% → 2%, como os auditores aplicaram.
  - A tela de R$ 102 foi paga ("VALOR SIGTAP OPME" 102).

## Decisões do Pedro (27/11/2026)

1. **Tela 07.02.05.057-1 (pequena, R$ 102), fora da lista do contrato:** aceita como no São Mateus (teto R$ 125 por
   tela, com o lacre como comprovante). A prévia avisa que o SIGTAP não está na lista do contrato.
2. **Nome:** "HC Ceilândia - Cirurgia Geral", prefixo `HCCeilandia-CirurgiaGeral`.
3. **Gabarito:** a análise original (aba "Julho2026"). O recurso de glosa fica fora.
4. **Entrada:** eu monto o Excel a partir do PDF, com as células mescladas como no original. O importador passa a
   juntar a linha da tela ao paciente.

**Herdadas** (São Mateus Cirurgia Geral, revisão v6):
- item a item, sem compensação;
- APAC ausente só gera observação;
- R13 com dois prazos (só alerta);
- R26 com glosa de R$ 1.345 na bilateral feita de um lado só;
- R30 (teto do extra), R29, boletim ilegível como alerta e pediátricos fora.

## 1. Parâmetros — `parametros/contratos/055147-2025/` (pasta nova)

Os 4 YAML do `055157-2025`, com estas diferenças:

- **`contrato.yaml`:**
  - número "055147/2025";
  - hospital "HOSPITAL DAS CLINICAS E PRONTO SOCORRO DE FRATURAS DE CEILANDIA LTDA" (como no vascular);
  - `hospital_curto` "HC Ceilândia - Cirurgia Geral", prefixo `HCCeilandia-CirurgiaGeral`;
  - `linha_edital` "Edital de Credenciamento nº 08/2025 - Contrato Nº 055147/2025";
  - `valor_total_cl_5_1: 2334477.86`;
  - comentário com o PDF (SEI 179283841);
  - cláusulas, prazos, IMR, tipos de extra (com `opme`) e `extras_sem_comprovante` iguais.
- **`pacotes.yaml`:** os 4 pacotes iguais, com estas diferenças:
  - `qtd_anual` 184 / 60 / 37 / 26;
  - preços desde **2025-08-21**;
  - em `excedente_como_extra` de cada hérnia, a lista **`sigtaps`** das telas do contrato
    (["07.02.05.054-7", "07.02.05.055-5", "07.02.05.056-3"]), usada só no aviso da prévia.
- **`documentos.yaml` / `frases.yaml`:** iguais aos do São Mateus, mudando só o cabeçalho.

## 2. Código (importador; sem regra nova, `VERSAO_REGRAS` igual)

- **`nucleo/importar.py`, `ler_planilha`: linha de OPME do paciente de cima.** Hoje uma linha sem nome com valor é
  lida como "total" e a tela some (a soma das linhas fica R$ 204 abaixo do total declarado).
  - **Quando juntar:** linha **sem nome (ou com o mesmo nome do paciente anterior)**, com **SIGTAP do grupo 07
    (OPME)** e valor numérico.
  - **Como juntar:**
    - o valor é somado ao do paciente anterior;
    - o texto do PROCEDIMENTO é acrescentado ("… + 01 - TELA …");
    - a linha guarda `opme_planilha`, uma lista de (SIGTAP, valor);
    - um aviso na leitura diz o que foi juntado.
  - **Depois:** o `excedente_como_extra` (`sem_texto`, R$ 125, `max_qtd`), que já existe, separa a sobra como extra
    "OPME (tela)". Nenhuma lógica nova de gravação.
  - **Fora da regra:** linha sem nome e sem SIGTAP continua sendo lida como total. SIGTAP de outro grupo continua como
    antes, o que mantém os outros contratos sem mudança.
- **`validar_linhas`:** se algum SIGTAP de `opme_planilha` não estiver em `excedente_como_extra.sigtaps`, alerta:
  "Tela 07.02.05.057-1 não está na lista do contrato (cl. 4.3.8.4): confira".
- **`paginas/competencias.py`:** nada. A prévia já mostra os avisos da leitura e os alertas por linha.

## 3. Entrada de Julho/26 em Excel

- Transcrever o PDF para
  `C:\Users\osrod\fiscalizacao-dados\gabarito\hc-cirurgia-geral\julho-2026\entrada_07-2026.xlsx`.
  - Mesmo cabeçalho de 3 linhas e mesmos títulos.
  - Os pacientes 15 e 16 em duas linhas, com nome, chave, AIH e datas mesclados.
  - Linha "TOTAL GERAL: R$ 146.906,40".
- Conferir por script contra o texto do PDF (`pdftotext -raw`) e a imagem da página: nomes, SIGTAP, chaves, AIH,
  4 datas e valores.
- Copiar a análise para `...\hc-cirurgia-geral\julho-2026\analise_auditores_055147.xlsx`, fora do OneDrive e do repo.

## 4. Testes

- **`testes/test_cirurgia_geral_hc.py`:**
  - **Cadastro:** 4 pacotes e valores, quantidades anuais, cl. 5.1 R$ 2.334.477,86, preços desde 21/08/2025, banco
    próprio e diferente do vascular do mesmo hospital, nome e prefixo.
  - **Igualdade com o São Mateus:** pacotes, prazos, IMR, documentos, cláusulas e `variante_unilateral`.
  - **Linha da tela:** planilha de exemplo com as células mescladas.
    - O paciente fica com R$ 5.732, gravado como pacote R$ 5.630 + extra opme qtd 1 R$ 102.
    - A soma das linhas bate com o total declarado.
    - Aparece o alerta da tela fora da lista.
    - Com o nome repetido na 2ª linha, o resultado é o mesmo.
    - Linha sem nome e sem SIGTAP continua total.
  - **Casos de cálculo:**
    - risco sem cardiologista glosa R$ 130;
    - teleconsulta aceita;
    - AP ausente R$ 40,78;
    - pós ausente R$ 100;
    - R13 só alerta;
    - tela de R$ 102 com lacre paga, sem lacre glosa (R18).
- **`testes/test_gabarito_cirurgia_geral_hc.py`** (variável nova `FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC`):
  - importa a entrada real transcrita: 20 pacientes, R$ 146.906,40, sem erro, avisos esperados;
  - confere cada paciente pelas frases da análise:
    - APAC → `apac_risco` ausente;
    - "não encaminhou risco … cardiologista" → `risco_cardiologista` 0 (R10);
    - teleconsulta → ok;
    - laudo do AP → ausente;
    - "2º consulta" → `consulta_pos_2` ausente;
    - "nenhuma das / as consultas pós" → as duas pós ausentes;
    - em hérnia, "a consulta pós" ou "2ª consulta pós" → `consulta_pos_1` ausente;
    - nº 3: a 1ª pós com a data do prontuário (19/08/2026; na planilha, 01/08), documentada no teste;
    - lacre das 2 telas presente;
  - decide pela proposta e compara **glosa e aprovado de cada paciente, centavo a centavo**;
  - confere os totais (R$ 5.132,48 / R$ 141.773,92), **IMR 2% = R$ 2.835,48** e as saídas (cabeçalho do HC,
    GACAC com os pacotes do mês, relatório com 055147/2025).
- **Ajustes:**
  - `conftest.py` e `testar.ps1` passam a ter 9 gabaritos;
  - `test_revisao_v3` (parametrize, com "Ap. I" permitido);
  - teste web do cadastro (4 pacotes, opme);
  - README e `docs/plano_contrato_cirurgia_geral_hc.md`.
- **Regressão:** os 8 gabaritos atuais sem mudança, o que prova que a junção da linha de OPME não afeta as outras
  planilhas.

## Verificação

1. `scripts\testar.ps1` com os 9 gabaritos e `py -3.12 -m pytest testes_web`, tudo verde.
2. Julho/26 do HC: os 20 pacientes iguais à análise, com IMR 2% e a pagar R$ 138.938,44.
3. Na prévia, o Excel transcrito importa sem erro, mostrando as telas separadas como OPME e o aviso da 057-1.
4. Worktree `C:\Users\osrod\sistema-glosa-cirurgiageral-hc`, branch `contrato-cirurgia-geral-hc`, a partir da main
   4fcade6.
   - Commit, merge, push e liberação de versão só com o ok do Pedro.
