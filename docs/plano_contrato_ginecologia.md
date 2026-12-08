# Planejamento — Contrato 058167/2026 (Hospital HUEB / Hospital Jardim Botânico, Cirurgia Ginecológica)

Data: 24/11/2026. Situação: **fases 1 a 5 implementadas** (24/11/2026), com testes (`testes/test_ginecologia.py`
e `testes_web/test_modelo.py`). Falta a fase 6 (gabarito real, quando houver um mês auditado à mão).

Decisões finais do Pedro (24/11/2026), que prevalecem sobre o texto abaixo: **sobrestado cancelado** (o
comprovante de fechamento da chave ausente é só observação); dias úteis descontam **todos os feriados**
(`parametros/feriados.yaml`, inclusive Carnaval e Corpus Christi); R12 glosa como no HUEB; código da vaginal
04.09.06.010-0, com aviso na importação quando vier o da abdominal.

Mesmo caminho do vascular (`docs/plano_contrato_vascular.md`): o contrato é cadastrado por nós (parâmetros na pasta
`parametros/contratos/058167-2026/`), ganha um banco próprio como os outros dois, e a planilha de entrada, as saídas
(análise e GACAC) e o relatório analítico seguem o mesmo modelo.

---

## 1. O contrato em resumo

| Campo | Valor | Cláusula |
|---|---|---|
| Número | 058167/2026-SES/DF | cabeçalho |
| Contratada | Hospital HUEB Ltda (Hospital Jardim Botânico), CNPJ 31.612.634/0001-29 | 1.1 |
| Processo SEI | 00060-00308010/2026-14 | 1.1 |
| Edital | Credenciamento nº 05/2026-SES/DF | 2.1 |
| Objeto | Serviços cirúrgicos ginecológicos eletivos (histerectomias) | 3.1 |
| Assinatura / vigência | 17/09/2026 (contratada) e 18/09/2026 (SES); 12 meses, prorrogável até 120 | 8.1 |
| Pacientes | adultas | 4.5.35.1 |
| Valor total | R$ 7.363.121,29 = pacotes R$ 6.693.746,63 + 10% de contingência R$ 669.374,66 | 5.1 |

**Atenção:** é a **mesma empresa** do contrato de urologia (055041/2025). No sistema os dois ficam separados (banco,
parâmetros, saídas e duplicidade R04 só dentro do contrato). Nome na tela e nos arquivos: **HUEB - Ginecologia**
(Pedro, 24/11/2026).

### Os 4 pacotes (cl. 4.5.6 a 4.5.10 e 5.1)

Itens comuns aos quatro pacotes:

| SIGTAP | Item | Qtd | Valor unit. | Total | Documento que comprova |
|---|---|---|---|---|---|
| 09.02.01.001-8 | OCI avaliação de risco cirúrgico | 1 | R$ 130,00 | R$ 130,00 | laudo do risco cirúrgico (cardiologia), obrigatório (4.5.15) |
| 03.01.01.007-2 | Consulta especializada (pré-operatória, pré-anestésica, 1ª e 2ª pós) | 4 | R$ 100,00 | R$ 400,00 | anamnese pré, ficha pré-anestésica, consulta pós 1, consulta pós 2 |
| 02.05.02.018-6 | Ultrassonografia transvaginal | 1 | R$ 83,77 | R$ 83,77 | laudo da USG |
| 02.03.02.003-0 | Exame anatomopatológico (por peça) | 1 | R$ 40,78 | R$ 40,78 | laudo do AP |

Procedimento principal de cada pacote:

| Pacote | SIGTAP principal | Valor | Total do pacote | Qtd anual | Conferência |
|---|---|---|---|---|---|
| 1 Histerectomia abdominal total | 04.09.06.013-5 | R$ 5.526,71 | **R$ 6.181,26** | 821 | 654,55 + 5.526,71 ✔; × 821 = 5.074.814,46 ✔ |
| 2 Histerectomia por via vaginal | 04.09.06.010-0 (ver pergunta 1) | R$ 5.581,67 | **R$ 6.236,22** | 159 | ✔; × 159 = 991.558,98 ✔ |
| 3 Histerectomia subtotal | 04.09.06.012-7 | R$ 6.354,00 | **R$ 7.008,55** | 8 | ✔; × 8 = 56.068,40 ✔ |
| 4 Histerectomia videolaparoscópica | 04.09.06.015-1 | R$ 8.413,78 | **R$ 9.068,33** | 63 | ✔; × 63 = 571.304,79 ✔ |

Soma dos pacotes R$ 6.693.746,63 ✔; 10% = 669.374,663 → R$ 669.374,66 ✔; total R$ 7.363.121,29 ✔.

Preços valem a partir da assinatura (18/09/2026). Reajuste por apostilamento (5.2), com a vigência de preço que o
sistema já tem.

---

## 2. O que é igual aos contratos atuais (reaproveita sem mudança)

- Demanda só pelo SISREG; paciente não regulado = glosa total (4.5.26.3, 4.5.36.1, 7.2.2 V, 7.3.1 a/b) → **R01**.
- 1ª consulta até 15 dias corridos após o encaminhamento (4.5.27.2.1) → **R15**, alerta.
- Pacientes adultas (4.5.35.1) → **R03** (idade mínima 18).
- Risco cirúrgico pelo modelo OCI, cardiologia, laudo obrigatório (4.5.11.2, 4.5.15) → **R05/R10**.
- Risco indicou UTI → devolve à regulação, paga só o realizado (4.5.13) → **R20**, alerta (texto do HUEB).
- UTI no pós-operatório imediato pela Deliberação 17/2022 (4.5.16), complicações e exames complementares pelo
  SIGTAP com comprovação (4.5.11.6, 4.5.17, 4.5.20) → itens extras, **R18**.
- Retorno por intercorrência não gera consulta extra (4.5.18, 4.5.28.2) → consulta além das 4 = **R07**.
- 2ª consulta pós para avaliar o anatomopatológico (4.5.11.5, 4.5.27.2.6) → **R12**, igual à próstata do HUEB.
- Critérios de glosa (7.2.2 I a VII) → os mesmos do vascular.
- Pagamento por competência (7.4.2) → **R27** (cirurgia fora da competência), como nos outros dois.
- Documento com foto (7.4.3.4 III) → glosa total, **R24**.
- APAC da OCI (11.2.4 a 11.2.6) → documento geral, observação, como nos outros dois.
- IMR 1, 2 e 4 → iguais aos do HUEB (mesmas metas e descontos).
- Planilha de entrada, saída de análise, GACAC e relatório analítico → mesmo modelo (Pedro, 24/11/2026).

## 3. O que é diferente

| Ponto | Ginecologia | HUEB / vascular | Efeito no sistema |
|---|---|---|---|
| Pacotes | 4, todos com os mesmos itens; só muda o procedimento principal | 3 / 1 | parâmetros |
| Consultas | **4** (pré, pré-anestésica, **2 pós**) | 3 ou 4 / 3 | parâmetros |
| Exames do pacote | USG transvaginal ("se necessário", 4.5.3.1.1) + anatomopatológico | AP, espermograma / Doppler | documentos novos |
| Prazo da cirurgia | **até 15 dias úteis após a liberação do risco cirúrgico** (4.5.27.2.4) | 30 dias corridos após a consulta pré | **R15 ampliada** (dias úteis, a partir do laudo do risco) |
| Prazos das consultas pós | 1ª e 2ª com prazo próprio (cl. contraditórias, perguntas 2 e 3) | só uma consulta com prazo | **R13 generalizada** para mais de um prazo |
| Internação | 48h **incluídas**; diária a mais pelo SIGTAP 08.02.01.034-2 com relatório médico (4.5.12) | HUEB: mínimo de 48h | R16 desligada; **extra "diária adicional"** na R18 |
| Fechamento da chave no SISREG | obrigatório, "sob pena de sobrestamento do pagamento" (4.5.30, 7.4.3.4 I) | não existe | **documento geral novo** (efeito: pergunta 6) |
| Validade da autorização (90 dias) | **o contrato não fala** | 90 dias | R02 (pergunta 5) |
| IMR 3 | **% de consultas pós realizadas** ÷ previstas (2 por paciente); não comparecimento justificado não conta | % de itens do pacote executados | **IMR 3 com outra base** |
| Duplo J, unilateral, TC/USG prévia | não tem | tem | R11, R19, R26, R28 desligadas |

---

## 4. Regras do contrato, uma a uma

| Regra | Situação | Efeito | Cláusula |
|---|---|---|---|
| R00 Paciente não conferido | igual | bloqueio | — |
| R01 SISREG ausente / não regulado | igual | glosa total | 4.5.26.3; 4.5.36.1; 7.2.2 V; 7.3.1 a |
| R02 Autorização vencida (> 90 dias) | **mantida** (Pedro, 24/11/2026) | alerta | prática (o contrato não tem a cláusula) |
| R03 Menor de idade | igual | glosa total | 4.5.35.1 |
| R04 Possível duplicidade | igual (só dentro do contrato) | alerta | 7.2.2 VI |
| R05 Item sem comprovação | igual; USG precisa do laudo | glosa do item | 7.2.2 I a III; 4.5.15 |
| R06 Documento irregular | igual | glosa do item | 7.2.2 I a III; 4.5.29.2 |
| R07 Quantidade acima da prevista | igual; 5ª consulta = retorno sem pagamento | glosa do excedente | 7.2.2 IV; 4.5.18; 4.5.28.2 |
| R08 Valor acima do contrato | igual | glosa da diferença | 5.1; 7.2.2 VI |
| R09 OCI em pacote sem OCI | **desligada** (OCI em todos os pacotes) | — | — |
| R10 Risco sem cardiologista | igual | glosa do item | 4.5.11.2; 4.5.15 |
| R11 Retirada do duplo J | **desligada** | — | — |
| R12 2ª consulta pós antes do AP | **ligada nos 4 pacotes** (proposta, seção 7) | glosa do item | 4.5.11.5; 4.5.27.2.6 |
| R13 Consulta pós fora do prazo | 1ª pós até **15 dias úteis**; 2ª pós até **40 dias** (Pedro, 24/11/2026) | alerta | 4.5.27.2.5 e 4.5.27.2.6 |
| R14 Consulta pré depois da cirurgia | igual | glosa do item | 4.5.27.2 |
| R15 Prazos de atendimento | 1ª consulta ≤ 15 dias corridos; **cirurgia ≤ 15 dias úteis após o laudo do risco** (pergunta 7) | alerta | 4.5.27.2.1 e 4.5.27.2.4 |
| R16 Internação mínima | **desligada** (48h é o que está incluído, não um mínimo) | — | 4.5.12 |
| R17 Divergência planilha × prontuário | igual | observação | 7.4.3.2 |
| R18 Item extra sem justificativa | exame complementar (deve constar na descrição cirúrgica), complicação, UTI, **diária além de 48h (exige relatório médico)** | glosa | 4.5.11.6; 4.5.12; 4.5.16; 4.5.17; 4.5.20 |
| R19 Exame com exame prévio recente | **desligada** | — | — |
| R20 Risco indicou UTI | igual | alerta | 4.5.13 |
| R21 Documento geral ausente | igual (lista na seção 5.3) | conforme o documento | 7.4.3.4; 16.10.7.1 |
| R22 Datas impossíveis | igual | bloqueio | — |
| R23 Espelho da AIH ausente | igual ao HUEB (Pedro, 24/11/2026) | glosa total | 11.2.3 (SIH) + prática |
| **Fechamento da chave ausente** | volta o **sobrestado** (Pedro, 24/11/2026; desenho na seção 5.7) | sobrestado | 4.5.30; 7.4.3.4 I |
| R24 Documento com foto ausente | igual | glosa total | 7.4.3.4 III |
| R26 / R28 Unilateral | **desligadas** | — | — |
| R27 Cirurgia fora da competência | igual | glosa total | 7.4.2 |

### IMR (cl. 7.1.3)

| Indicador | Meta | Desconto | Como calcula |
|---|---|---|---|
| 1 Tempo médio consulta de indicação → cirurgia | ≤ 30 dias | 4% | igual ao HUEB (consulta de indicação = consulta pré do cirurgião) |
| 2 Reclamações na ouvidoria | ≤ 3% | 3% | igual ao HUEB (× 100) |
| 3 **Consultas pós-operatórias realizadas** | 100% | acima de 79% e abaixo de 100% → 1%; 79% ou menos → 2% (como no HUEB; Pedro, 24/11/2026) | consultas pós realizadas ÷ (2 × pacientes) × 100; não comparecimento ou recusa **justificados e comprovados** saem da conta (Pedro, 24/11/2026) |
| 4 Complicações e infecções | ≤ 10% | 5% | igual ao HUEB (pacientes com complicação ÷ pacientes) |

Os pacientes com glosa total saem dos 4 indicadores do IMR (Pedro, 08/12/2026, para todos os contratos; substitui a
decisão de 13/11/2026, em que todos entravam).

---

## 5. O que muda no sistema

Escopo: o sistema em uso (Streamlit) e o espelho no sistema web, como foi com o vascular. Requisito de todas as fases:
**os gabaritos do HUEB (Julho/26 v2) e do vascular continuam idênticos.**

### 5.1 Parâmetros novos (`parametros/contratos/058167-2026/`)

- `contrato.yaml`: cabeçalho (hospital, especialidade "CIRURGIA GINECOLÓGICA", linha do edital 05/2026), prazos,
  regras desligadas (R02?, R09, R11, R16, R19), tipos de extras, cláusulas da tabela da seção 4, IMR.
- `pacotes.yaml`: os 4 pacotes da seção 1, com `consulta_apos_resultado` (R12) e os prazos das consultas pós (R13) em
  cada um; palavras da coluna OBSERVAÇÃO: USG ("transvaginal", "ultrassom", "usg", "ecografia") e AP ("anatomo").
- `documentos.yaml`: seção 5.3.
- `frases.yaml`: textos da observação para USG, AP e as duas consultas pós (base: frases do HUEB).

### 5.2 Mudanças no código (todas por parâmetro, sem nada fixo do contrato novo)

| Onde | Hoje | Passa a ser |
|---|---|---|
| R13 | um prazo de consulta pós por pacote | uma **lista** de prazos (consulta pós 1, consulta pós 2); o formato atual continua aceito |
| R15 (cirurgia) | dias corridos a partir da consulta pré | parâmetro: **contar a partir do laudo do risco cirúrgico** e em **dias úteis**; sem o parâmetro, igual a hoje |
| Dias úteis | não existe | segunda a sexta, menos os feriados de `parametros/feriados.yaml` (nacionais + DF), se a resposta da pergunta 7 for essa |
| IMR 3 | itens do pacote executados | parâmetro `base: consultas_pos` (documentos `consulta_pos_1` e `consulta_pos_2`); sem o parâmetro, igual a hoje |
| Conferência | — | marca "não compareceu / recusou, com justificativa comprovada" em cada consulta pós (só para o IMR 3) |
| R18 | tipos de extra por contrato | novo tipo "diária além de 48h" (SIGTAP 08.02.01.034-2), que exige relatório médico como justificativa |
| Documento "fechamento da chave" | — | só parâmetro, se o efeito for um dos que já existem (pergunta 6) |

`VERSAO_REGRAS` sobe (as regras dos outros contratos não mudam de resultado; os gabaritos provam isso).

### 5.3 Checklist de documentos (proposta)

Comprovam itens: anamnese / consulta pré, ficha pré-anestésica, consulta pós (1ª), consulta pós (2ª, após o AP), laudo
do risco cirúrgico (cardiologia), descrição cirúrgica, **laudo da USG transvaginal**, laudo do anatomopatológico. Todos
com data.

Gerais:

| Documento | Efeito proposto | Base |
|---|---|---|
| Folha de rosto SISREG com chave | glosa total (R01) | 4.5.26.3; 7.3.1 a |
| **Comprovante de fechamento da chave no SISREG** | **sobrestado** (seção 5.7) | 4.5.30; 7.4.3.4 I |
| Espelho da AIH | glosa total (R23) | 11.2.3 + prática |
| Documento com foto legível | glosa total (R24) | 7.4.3.4 III |
| TCLE | observação | prática |
| APAC do risco cirúrgico | observação | 11.2.4 a 11.2.6 |
| Evolução, prescrição de alta e orientação por escrito sobre o retorno | observação | 4.5.19; 4.5.28.1; 4.5.29.1 |
| Boletim anestésico | alerta | prática |
| Declaração de óbito (se houver) | alerta | prática |

Mesmo checklist do HUEB, **sem o lacre de OPME** (Pedro, 24/11/2026), com o comprovante de fechamento da chave a mais.

### 5.4 Banco e telas

- Banco próprio, como os outros dois: na organização antiga `fiscalizacao_058167-2026.db` ao lado do banco do HUEB;
  na nova, `contratos\058167-2026\fiscalizacao.db`. Criado vazio na primeira abertura, já marcado com o contrato.
- O cartão do contrato aparece sozinho na aba Contratos (basta a pasta de parâmetros existir).
- Web: cadastrar o contrato no PostgreSQL (mesmo script usado no vascular) com a pasta de parâmetros e os tipos de
  extras; sem migração nova, salvo se o IMR 3 precisar de campo novo no atendimento web.

### 5.5 Importação

Mesmo formato de planilha. O pacote é identificado pelo SIGTAP principal da linha; a palavra do procedimento
("ABDOMINAL", "VAGINAL", "SUBTOTAL", "VIDEO") só confere. Ponto de atenção: o item 2 (vaginal) aparece no contrato
com o código da abdominal (pergunta 1). Se o hospital cobrar a vaginal com o código 04.09.06.013-5, o sistema
classificaria como abdominal.

### 5.7 Sobrestado (volta só para o fechamento da chave)

O sobrestado saiu do sistema em 11/11/2026 (dúvida 23). Volta agora por causa da cl. 4.5.30 deste contrato
(Pedro, 24/11/2026). Desenho proposto:

- **Quando:** o comprovante de fechamento da chave no SISREG está ausente ou irregular.
- **O quê:** o valor aprovado do paciente fica **retido** (não pago nesta competência), mas **não é glosa**: não
  entra no "glosado" e a contratada não perde o valor.
- **Saídas:** coluna/linha "Sobrestado" na saída de análise, na GACAC e no relatório analítico (valor a pagar =
  aprovado − desconto do IMR − sobrestado). Pergunta S2 sobre o IMR.
- **Liberação:** quando o hospital apresentar o comprovante (pergunta S3).
- **Banco:** o SQLite ainda aceita o valor "sobrestar" (o gatilho ficou, esquema congelado na migração 10): **sem
  migração** no Streamlit. No web, o valor volta à lista de decisões (migração pequena no PostgreSQL).
- Os outros dois contratos não usam (pergunta S1).

### 5.6 Saídas

Mesmo modelo. Muda o que vem dos parâmetros: cabeçalho, títulos da GACAC dos 4 pacotes, tabela do IMR no relatório
analítico (nome do IMR 3: "Percentual de consultas pós-operatórias efetivamente realizadas em relação às previstas").

---

## 6. Ordem de implantação

| Fase | Entrega | Como saber que terminou |
|---|---|---|
| 1 | Parâmetros do contrato (pacotes, documentos, prazos, cláusulas, IMR, frases) | soma de cada pacote igual à da cl. 5.1 em teste; contrato aparece na aba Contratos |
| 2 | R13 com dois prazos, R15 em dias úteis a partir do risco, IMR 3 por consultas pós, extra "diária além de 48h" | cada regra com um caso que dispara e um que não; gabaritos HUEB e vascular idênticos |
| 3 | Conferência: documentos novos e marca de não comparecimento justificado | teste de fluxo de um paciente de cada pacote |
| 4 | Planilha de exemplo sintética (4 pacotes, sem dados reais) e teste de ponta a ponta | totais por paciente batem com o cálculo à mão |
| 5 | Web: contrato no PostgreSQL e espelho calculando o contrato novo | testes do web passando |
| 6 | Gabarito real quando houver um mês auditado à mão | diferenças explicadas com o auditor |

Fases 1 a 5 só dependem das respostas da seção 7. A fase 6 depende de um mês auditado.

---

## 7. Perguntas e respostas

### Respostas do Pedro (24/11/2026)

| Assunto | Resposta |
|---|---|
| Prazo da 1ª consulta pós (10 dias × 15 dias úteis) | 15 dias úteis, só alerta |
| Prazo da 2ª consulta pós (30 × 40 dias) | 40 dias, só alerta |
| Validade de 90 dias da autorização | mantém o alerta (R02) |
| Sem comprovante de fechamento da chave | volta o campo de sobrestado (seção 5.7) |
| Documentos gerais | mesmo checklist do HUEB, sem OPME |
| IMR 3 com exatamente 79% | como no HUEB: 79% ou menos = 2% |
| Consulta pós não realizada com justificativa | sai da conta do IMR 3 |
| Nome | "HUEB - Ginecologia" (tela e arquivos: `HUEB-Ginecologia_10-2026_analise.xlsx`) |
| USG transvaginal "se necessário" | não feita e não cobrada: nada; cobrada sem laudo: glosa R$ 83,77 |
| Gabarito | não há mês auditado; se aparecer, conferimos. Começa com planilha sintética |

### O que o contrato diz da 2ª consulta pós e do anatomopatológico (pedido do Pedro)

- 4.5.11.5: "a segunda consulta, em até 30 dias após o procedimento cirúrgico, **para avaliação clínica e do exame
  anátomo-patológico**".
- 4.5.27.2.6: "Realizar a segunda consulta pós-operatória em até 40 dias após a cirurgia, **para avaliação do
  resultado do exame anátomo-patológico e fechamento do caso**".
- 7.2.2: glosa por "ausência de comprovante de realização de consultas" (I) e "outros casos congêneres" (VII).

O contrato não diz "glosar se a consulta for antes do AP". Mas ele define a finalidade da 2ª consulta: avaliar o
resultado do AP. Uma 2ª consulta feita antes de existir o resultado não cumpre essa finalidade. Foi a mesma leitura
usada na próstata do HUEB, em que a R12 glosa a consulta. **Proposta:** R12 igual ao HUEB (glosa de R$ 100,00 da
consulta; se a consulta não foi cobrada, só observação). Alternativa mais branda: só alerta, o auditor decide.

### Ainda em aberto

1. **Código da histerectomia vaginal.** Explicação na resposta ao Pedro; proposta: o código certo é 04.09.06.010-0;
   se a planilha trouxer 04.09.06.013-5 com "VAGINAL" no nome do procedimento, o sistema avisa na importação.
2. **R12** (acima): glosa como no HUEB ou só alerta?
3. **Prazo da cirurgia em dias úteis** (15 dias úteis após a liberação do risco, 4.5.27.2.4): contar a partir da data
   do laudo do risco cirúrgico? Dias úteis = segunda a sexta menos feriados nacionais e do DF, ou só segunda a sexta?
   O mesmo vale para a 1ª consulta pós (15 dias úteis).
4. **Sobrestado:**
   - S1. Só neste contrato, ou também nos outros dois (que não têm a cláusula)?
   - S2. O paciente sobrestado entra no IMR? Proposta: entra (só o pagamento fica retido).
   - S3. Quando o hospital apresentar o comprovante depois: se a competência ainda estiver aberta, o auditor marca o
     documento como presente e o valor é liberado. Se já estiver fechada, o valor é pago em qual competência? Proposta:
     reabrir não; o valor liberado aparece como "sobrestado liberado" na competência em que o comprovante chegar.
