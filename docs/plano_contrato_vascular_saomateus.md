# Contrato 055176/2025 — São Mateus - Vascular (Hospital São Mateus; Cirurgia Vascular)

Data: 07/12/2026. Situação: **implementado** (parâmetros, importador, testes e gabarito de julho e agosto/2026).

## 1. O contrato em resumo

| Campo | Valor | Cláusula |
|---|---|---|
| Número | 055176/2025-SES/DF (+ 1º Termo Aditivo, prorrogação) | cabeçalho |
| Contratada | Hospital São Mateus, CNPJ 10.793.027/0001-32 | 1.1 |
| Processo SEI | 00060-00362386/2025-93 (contrato: doc. SEI 179531034) | cabeçalho |
| Edital | Credenciamento nº 04/2025 (o mesmo do HC Ceilândia, do HUEB e do Lago Sul Vascular) | 2.1 |
| Assinatura | 21/08/2025 (contratada) e 25/08/2025 (SES); preços desde 25/08/2025 (última assinatura) | 8.1 |
| Pacote | Tratamento cirúrgico de varizes bilateral, R$ 3.442,81 por paciente | 4.3.4.1 e 5.1 |
| Quantidade anual | 500 → R$ 1.721.405,00 + 10% de contingência R$ 172.140,50 = **R$ 1.893.545,50** | 5.1 |

O 1º Termo Aditivo aparece no cabeçalho da análise dos auditores ("+ 1º TERMO ADITIVO"). O contrato original vale
até 25/08/2026, e agosto e setembro continuam a R$ 3.442,81. Tratado como prorrogação, sem mudar preço nem quantidade.
A linha do edital diz "- 1º Termo Aditivo", sem a data da vigência. Quando o aditivo chegar, basta acrescentar
"(vigência dd/mm/aaaa)" ao `linha_edital`; o relatório analítico já lê a data dali.

## 2. Regras

O texto e a numeração são os mesmos do Lago Sul (055050) e do HC Ceilândia (055052). Os 4 YAML foram copiados do
Lago Sul, trocando só a identificação:
- nome "**São Mateus - Vascular**", prefixo `SaoMateus-Vascular`;
- quantidade, valor e data dos preços.

Nenhuma regra nova. Valem as decisões do vascular:
- IMR 3 abaixo de 85% → 2%;
- unilateral glosa R$ 2.089,40;
- CEAP fora;
- sem lacre de OPME e sem e-mail do CRDF;
- prazos só como alerta;
- um laudo de Doppler por perna;
- AIH só na observação (SEI 206112288).

## 3. Importador

A planilha de setembro/2026 vem no formato "Table 1 / Table 2", que o importador já lia (São Mateus C&P e CG). O único
ajuste é genérico: o SIGTAP só com o hífen ("040602056-6") vira "04.06.02.056-6". "NÃO COMPARECEU" no lugar da data
da consulta pós já era só alerta, com a data gravada vazia.

## 4. Gabarito — Julho/26 e Agosto/26

A análise dos auditores não tem setembro. Como no HC Ceilândia e no São Mateus - Cirurgia Geral, **a entrada é
montada a partir da análise** e a competência é refeita do zero.

**Arquivos e teste:**
- Pasta, fora do repositório e do OneDrive: `C:\Users\osrod\fiscalizacao-dados\gabarito\sao-mateus-vascular\`
  - `analise_auditores_055176.xlsx`: abas "Julho2026" e "Agosto2026";
  - `setembro-2026\entrada_09-2026.xlsx`: a entrada real, só leitura (`testes/test_vascular_saomateus.py`).
- Variável: `FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS`.
- Teste: `testes/test_gabarito_vascular_saomateus.py`.

**Como o checklist é montado:**
- **Julho:** sai da coluna CONFERÊNCIA, que é um checklist ("Consulta Pré Anestesica: NÃO ENVIADA", "USG Doppler:
  NÃO ENVIADO", "Documento de identificação: ILEGÍVEL", "Cirurgia: … UNILATERAL – À Direita", "OCI: … não foi emitido
  o laudo do risco cirúrgico").
- **Agosto:** sai da OBSERVAÇÃO em texto ("não encaminhou o laudo do Doppler").

| | Julho/26 | Agosto/26 |
|---|---|---|
| Pacientes | 41 | 16 |
| Cobrado | R$ 141.155,21 | R$ 55.084,96 |
| Glosado (planilha = sistema) | R$ 22.881,64 | R$ 462,44 |
| Aprovado (planilha = sistema) | R$ 118.273,57 | R$ 54.622,52 |

Todos os 57 pacientes batem centavo a centavo:
- Doppler R$ 231,22;
- pré-anestésica R$ 100;
- risco cirúrgico não emitido R$ 130;
- unilateral R$ 2.089,40 (com a pré-anestésica, R$ 2.189,40);
- glosa total por documento de identificação ilegível (4 pacientes);
- TCLE, APAC, resumo de alta e chave vencida só na observação.

**Erros da análise corrigidos ao montar a entrada:**
- Julho nº 33: alta 24/04/2026, antes da admissão (24/07) → vale a admissão.
- Agosto nº 13: SIGTAP 04.06.02.057-4 (unilateral) na análise, mas pago cheio, e a OBSERVAÇÃO não fala de unilateral.
  Vale a OBSERVAÇÃO (bilateral, glosa 0), como decidido no Lago Sul.

**IMR, conferido pelas regras do contrato e não pela planilha:**

| | IMR 1 | IMR 3 | Desconto do sistema | Desconto da planilha |
|---|---|---|---|---|
| Julho/26 | 29,51 dias, sem desconto | 261/287 = 90,9% → 1% | 1% | 1% |
| Agosto/26 | 23,75 dias, sem desconto | 108/112 = 96,4% → 1% | 1% | **4%** |

Os 4% de agosto parecem 1 − 108/112 = 3,6% arredondado; a cláusula dá 1% para a faixa de 85% a 99%.

**Doppler "relatado na consulta":** os auditores aceitam quando a consulta descreve que o exame foi feito ali, e
recusam quando ela só copia o resultado. É julgamento do auditor no checklist e não muda código.
