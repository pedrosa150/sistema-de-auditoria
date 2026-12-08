# Planejamento — Contrato 055052/2025 (Hospital das Clínicas e Pronto Socorro de Fraturas de Ceilândia, Cirurgia Vascular)

Data: 13/11/2026. Situação: planejamento, nada implementado. Respostas do cliente às 15 dúvidas incorporadas
(13/11/2026). Pendências na seção 7.

Decisão de partida (cliente, 13/11/2026): cada contrato é cadastrado por nós, como o HUEB. Não há tela de cadastro
para o auditor.

---

## 1. O contrato em resumo

| Campo | Valor | Cláusula |
|---|---|---|
| Número | 055052/2025-SES/DF | cabeçalho |
| Contratada | Hospital das Clínicas e Pronto Socorro de Fraturas de Ceilândia Ltda — CNPJ 01.273.401/0001-88 | 1.1 |
| Processo SEI | 00060-00357198/2025-43 | cabeçalho |
| Edital | Credenciamento nº 04/2025 | 2.1 |
| Objeto | Serviço de Cirurgia Vascular | 3.1 |
| Vigência | 12 meses a partir da assinatura (15/08/2025), prorrogável até 120 meses | 8.1 |
| Quantidade anual | 1.161 tratamentos | 3.1 |
| Valor total | R$ 4.396.812,65 = pacotes R$ 3.997.102,41 + 10% de contingência R$ 399.710,24 | 5.1 |

### Pacote único — Tratamento cirúrgico de varizes bilateral (R$ 3.442,81)

| SIGTAP | Item | Qtd | Valor unit. | Total | Documento que comprova |
|---|---|---|---|---|---|
| 09.02.01.001-8 | OCI avaliação de risco cirúrgico | 1 | R$ 130,00 | R$ 130,00 | laudo do risco cirúrgico (cardiologia) |
| 03.01.01.007-2 | Consulta especializada (pré-operatória, pré-anestésica, pós-operatória com cirurgião vascular) | 3 | R$ 100,00 | R$ 300,00 | anamnese pré, ficha pré-anestésica, consulta pós |
| 04.06.02.056-6 | Tratamento cirúrgico de varizes bilateral | 1 | R$ 2.781,59 | R$ 2.781,59 | descrição cirúrgica |
| 02.05.01.004-0 | Ultrassonografia Doppler colorido de vasos | 2 | R$ 115,61 | R$ 231,22 | **um laudo por Doppler; cada Doppler é de uma perna** (direita e esquerda) |

Conferências feitas: 130 + 300 + 2.781,59 + 231,22 = 3.442,81; × 1.161 = 3.997.102,41; 10% = 399.710,241 →
o contrato registra R$ 399.710,24 (arredondamento só no total do contrato, não afeta o cálculo por paciente).

### Variação unilateral (4.3.4.1.3) — decidido pelo cliente

- O procedimento principal passa a valer o código **04.06.02.057-4**, pelo valor da **tabela SIGTAP do DF** (versão:
  ver pendência A). Os demais itens mantêm os valores do pacote.
- Valor encontrado: **R$ 692,19** (SIGTAP nacional; SH R$ 260,11 + SP R$ 432,08; anexo da Portaria SAES/MS
  nº 3.245/2025). É o mesmo valor que os auditores já usam na planilha (nota da aba Agosto/26 e observações de
  Maio e Junho/26: "se unilateral, o pagamento é conforme tabela SIGTAP R$ 1.353,41"). A tabela regionalizada da
  SES-DF não está publicada na internet (pendência A).
- Regra (cliente, 13/11/2026, "faz que nem os auditores"): o valor devido é o do **pacote unilateral**
  (130 + 300 + 692,19 + 231,22 = **R$ 1.353,41**). Glosa = pacote bilateral − pacote unilateral =
  3.442,81 − 1.353,41 = **R$ 2.089,40**, já na 1ª análise.
- **Glosa total** só quando a descrição cirúrgica não comprovar nenhuma das pernas.
- O hospital **não informa** o código unilateral na planilha: cobra o pacote normal. Quem identifica é o auditor, pela
  descrição cirúrgica.
- Os **2 Doppler continuam previstos**. Como só uma perna é tratada, um Doppler fica sem realizar e **conta como item
  não executado no IMR 3**.

---

## 2. O que é igual ao HUEB (reaproveita sem mudança)

- Autorização SISREG válida por 90 dias (4.3.3.2 d) → **R02**.
- 1ª consulta até 15 dias após o encaminhamento (4.3.3.3 a) → **R15**.
- Cirurgia até 15 dias após o pré-operatório (4.3.3.3 c) → **R15** (consulta pré → cirurgia ≤ 30 dias).
- Pacientes pediátricos fora do objeto (4.3.5.3) → **R03**.
- Risco cirúrgico pelo modelo OCI, com laudo obrigatório (4.3.4.1.13) e cardiologia (4.3.4.1.11 c) → **R10**.
- UTI no pós-operatório pela diária da Deliberação 17/2022 (4.3.4.1.16); complicações pela tabela SIGTAP com
  comprovação (4.3.4.1.17) → itens extras (**R18**).
- APAC do risco cirúrgico (11.2.3) → documento geral, como no HUEB.
- Documento com foto ausente → **glosa total**, como no HUEB (cliente confirmou).
- Critérios de glosa (7.6) → idênticos.
- Planilha de entrada, saída de análise, GACAC e relatório analítico → mesmo modelo.

## 3. O que é diferente

| Ponto | Vascular | HUEB | Efeito no sistema |
|---|---|---|---|
| Pacotes | 1 (varizes bilateral) | 3 | parâmetros |
| OCI de risco | no pacote | não na vasectomia | R09 desligada |
| Exame do pacote | 2 Doppler, um por perna, cada um com laudo | anatomopatológico, espermograma | documentos novos |
| Comprovante de exames | o laudo do Doppler é o comprovante | documento "comprovante de exames" | sem documento à parte |
| Lacre das OPMEs | **o campo não aparece** (pacote sem OPME) | aparece | documento definido por pacote |
| Variação do procedimento | unilateral pelo SIGTAP DF | não tem | **regra nova R26** |
| Consulta pós | até 30 dias após a cirurgia, **só alerta** | vasectomia até 15 dias | generalizar R13 |
| Prazo do Doppler | até 15 dias após a 1ª consulta, **alerta** | não tem | ampliar R15 |
| Internação mínima | não tem | 48h em 2 pacotes | R16 desligada |
| Risco que indica internação | internação ambulatorial ou UTI → alerta | só UTI | ampliar R20 |
| IMR 3 | parcialmente conforme 85% a 99%; **abaixo de 85% totalmente inconforme** | > 79% a 99% | faixa por contrato |
| Duplo J, AP, TC, USG | não tem | tem | R11, R12, R19 desligadas |
| CEAP | **fora da análise** (cliente) | — | nada a fazer |

---

## 4. Regras do contrato vascular, uma a uma

| Regra | Situação no vascular | Efeito | Observação |
|---|---|---|---|
| R00 Paciente não conferido | igual | bloqueio | — |
| R01 SISREG ausente | igual | glosa total | cl. 7.3.1.1 b |
| R02 Autorização vencida (> 90 dias) | igual | alerta | cl. 4.3.3.2 d |
| R03 Menor de idade | igual | glosa total | cl. 4.3.5.3 |
| R04 Possível duplicidade | igual | alerta | — |
| R05 Item sem comprovação | igual; cada Doppler precisa do seu laudo | glosa do item | cobrou 2 Doppler e só há 1 laudo → glosa R$ 115,61 |
| R06 Documento irregular | igual | glosa do item | — |
| R07 Quantidade acima da prevista | igual | glosa do excedente | ex.: 3 Doppler cobrados |
| R08 Valor acima do contrato | igual | glosa da diferença | no unilateral, o valor contratual do principal vem da R26 |
| R09 OCI em pacote sem OCI | **desligada** | — | OCI faz parte do pacote |
| R10 Risco sem cardiologista | igual | glosa do item | cl. 4.3.4.1.11 c |
| R11 Retirada do duplo J | **desligada** | — | — |
| R12 Consulta antes do anatomopatológico | **desligada** | — | — |
| R13 Consulta pós fora do prazo | **generalizada**: pós até 30 dias após a cirurgia | **alerta** | cl. 4.3.3.3 f e 4.3.4.1.8 |
| R14 Consulta pré depois da cirurgia | igual (não cobrada = observação) | glosa do item | — |
| R15 Prazos de atendimento | igual + **Doppler até 15 dias após a 1ª consulta** | alerta | cl. 4.3.3.3 b |
| R16 Internação mínima | **desligada** | — | contrato não exige |
| R17 Divergência planilha × prontuário | igual | observação | — |
| R18 Item extra sem justificativa | igual (exames complementares, complicações, UTI) | glosa | exames complementares: **o auditor avalia caso a caso** (sem lista) |
| R19 Exame com exame prévio recente | **desligada** | — | só TC/USG do HUEB |
| R20 Risco indicou internação | **ampliada**: UTI **ou internação ambulatorial** | alerta, o auditor decide | cl. 4.3.4.1.14 |
| R21 Documento geral ausente | igual; o lacre de OPME não existe neste pacote | conforme o documento | — |
| R22 Datas impossíveis | igual | bloqueio | — |
| R23 Espelho da AIH ausente | igual | glosa total | — |
| R24 Documento com foto ausente | igual | glosa total | confirmado |
| ~~R25 CEAP C1~~ | **retirada** (cliente: desconsiderar da análise) | — | — |
| **R26 (nova) Unilateral** | descrição cirúrgica unilateral e cobrança do pacote bilateral | glosa da diferença: R$ 2.089,40 | cl. 4.3.4.1.3; confirmado pelo cliente |
| **R27 (nova) Cirurgia fora da competência** | **data da descrição cirúrgica** fora do mês da competência | glosa total | **vale para todos os contratos, inclusive o HUEB** (cliente); prática da planilha de Setembro/26: 9 de 26 pacientes |

### IMR do vascular

| Indicador | Meta | Desconto | Como calcula |
|---|---|---|---|
| 1 Tempo médio consulta de indicação → cirurgia | ≤ 30 dias | 4% | igual ao HUEB |
| 2 Reclamações na ouvidoria | ≤ 3% | 3% | **percentual** (× 100), como no HUEB |
| 3 Itens do pacote executados | 100% | 85% a 99,99% → 1%; **abaixo de 85% → 2%** | **7 itens** previstos por paciente (1 OCI + 3 consultas + 1 cirurgia + 2 Doppler); Doppler não feito = item não executado, inclusive no unilateral |
| 4 Complicações e infecções | ≤ 10% | 5% | **nº de pacientes com complicação** ÷ pacientes, como no HUEB |

Diferença em relação ao HUEB no IMR: só a faixa do IMR 3. Ela passa a ser um parâmetro por contrato.

**Atualização (Pedro, 08/12/2026): os pacientes com glosa total saem dos 4 indicadores do IMR**, em todos os
contratos (`servico.calcular_imr`); com isso o IMR de setembro bate com a planilha. O texto abaixo é a decisão
anterior, que deixou de valer.

~~Todos os pacientes entram no IMR, inclusive os com glosa total~~ (cliente, 13/11/2026). É o que o sistema já faz
no HUEB (`nucleo/imr.py`). A planilha de Setembro/26 tirou os 9 pacientes glosados do cálculo (IMR 1 = 363 ÷ 17;
IMR 3 = 105 ÷ 119): o cliente confirmou que **isso foi erro da planilha**. Por isso o IMR de setembro não serve de
gabarito; só os valores por paciente servem.

---

## 5. O que muda no sistema

Escopo: o sistema atual (Streamlit), que é o que está em uso. O mesmo desenho serve depois para o sistema web.

### 5.1 Aba nova "Contratos"

- Primeira tela depois do login: cartões com os contratos (HUEB — Urologia; HC Ceilândia — Vascular).
- Ao escolher um contrato, abre a tela de **competências daquele contrato**: lista as competências e permite
  importar uma nova (é a tela "Competências" atual, filtrada pelo contrato).
- O contrato escolhido aparece no topo e no menu lateral. Conferência, Validação e Fechamento trabalham só dentro
  dele. Trocar de contrato volta para a aba Contratos.
- **Acesso:** por enquanto todos os auditores veem todos os contratos (cliente). O desenho já deixa o lugar para,
  no futuro, liberar contrato por auditor sem refazer a tela.

### 5.2 Onde ficam os dados de cada contrato

O plano geral congelou o esquema do banco SQLite na migração 10 (nenhuma tabela nova no Streamlit). Para não
quebrar isso, a proposta é **um arquivo de banco por contrato**:

- `fiscalizacao-dados/055041-2025.db` (HUEB, o banco atual renomeado) e `fiscalizacao-dados/055052-2025.db` (vascular).
- Escolher o contrato = abrir o banco e os parâmetros dele. Nenhuma tabela nova, nenhuma migração.
- Backups, gabarito e fechamento continuam funcionando por arquivo.
- Usuários: os `admins`/`auditores` dos segredos valem para todos os contratos.
- Alternativa: criar a migração 11 com a coluna `contrato` na competência. Só se o cliente precisar de relatórios
  que juntem contratos.

### 5.3 Parâmetros por contrato

- `parametros/055041-2025/` (os arquivos atuais do HUEB) e `parametros/055052-2025/` (novos).
- `parametros/padrao-ses-df/`: IMR, documentos gerais, critérios e frases comuns. Cada contrato só declara o que
  difere (ex.: faixa do IMR 3 do vascular, documentos que não se aplicam como o lacre de OPME).
- Cada contrato lista, no seu `contrato.yaml`, as regras ativas e os números delas (prazos, janelas das consultas).
- Tabela SIGTAP DF do código unilateral: arquivo de parâmetro com o valor e a versão da tabela (pendência A).

### 5.4 Regras: tirar o que está preso ao HUEB

Hoje algumas regras e textos têm "pacote 1/2/3" e documentos do HUEB escritos no código. Antes de entrar o
vascular, isso passa a vir dos parâmetros:

| Onde | Hoje | Passa a ser |
|---|---|---|
| R11 (duplo J) | pacote 1 fixo | item e documento definidos por pacote no YAML |
| R12 (consulta após AP) | pacote 2 fixo | "consulta X só depois do documento Y", por pacote |
| R13 (consulta pós 15 dias) | pacote 3 fixo | "consulta X até N dias após a cirurgia", por pacote |
| R09 (OCI na vasectomia) | pacote sem OCI | continua por parâmetro (`tem_oci`) |
| R19 (TC/USG) | tipos fixos | exames extras definidos por contrato |
| Leitura da coluna OBSERVAÇÃO (`importar.py`, `cobranca.py`) | palavras "duplo", "anatomo", "esperm" | palavras-chave por item no YAML (ex.: "doppler") |
| Texto da observação (`observacao.py`) | AP, espermograma, duplo J fixos | nomes e frases por documento no YAML |
| Saída de análise (`saida_analise.py`) | 2ª consulta pós do pacote 2 | "última consulta pós" definida por pacote |
| Documentos da conferência | lista única com lacre de OPME | lista por pacote; o que não se aplica não aparece |

Requisito: o gabarito de Julho/26 do HUEB tem de continuar idêntico depois dessa troca (teste já existe).

### 5.5 Conferência do paciente no vascular

- Documentos: laudo do Doppler **perna direita** e laudo do Doppler **perna esquerda** (no lugar de "comprovante de
  exames"), com data para o alerta de 15 dias após a 1ª consulta.
- Campo **lateralidade da cirurgia** (bilateral / unilateral direita / unilateral esquerda / nenhuma perna
  comprovada), conferido na descrição cirúrgica.
- **Data da descrição cirúrgica**: o campo já existe na conferência; a R27 passa a usá-lo nos dois contratos.
- Risco cirúrgico: opção "indicou internação ambulatorial" além de "indicou UTI".
- Sem CEAP, sem lacre de OPME.

### 5.6 Regra nova R26 — unilateral

- Dispara quando o auditor marca a cirurgia como unilateral.
- O valor contratual do procedimento principal passa a ser o do 04.06.02.057-4 na tabela SIGTAP DF; a diferença para o
  valor cobrado vira glosa (pacote bilateral − pacote unilateral = R$ 2.089,40; o valor do unilateral fica em
  parâmetro). Se a descrição não comprovar nenhuma das pernas, glosa total.
- Os 2 Doppler continuam previstos: um fica como não executado no IMR 3; se o hospital cobrou os 2 e só há laudo de
  um, a R05 glosa R$ 115,61.

### 5.7 Importação da planilha

A planilha de entrada do hospital tem **o mesmo formato da do HUEB** (exemplo recebido: prestação de contas de
Agosto/26, 17 pacientes, R$ 58.527,77). As colunas (Nº, Nome paciente, Código SIGTAP, Nº da chave SISREG, Nº da AIH,
Data consulta médica pré-cirúrgica, Data de admissão, Data da alta, Data da consulta pós-operatória, Procedimento,
Valor do procedimento) são todas reconhecidas pelo importador atual (`nucleo/importar.py`, `COLUNAS`). Consulta pós
em branco já é aceita.

Correção feita na implementação (13/11/2026): o importador precisou de dois ajustes pequenos, porque o HC Ceilândia
escreve "NOME PACIENTE" (sem "DO") e o cabeçalho como "CONTRATO Nº 0550522025 - AGOSTO 2026" (número sem barra e mês
por extenso). Os dois formatos são aceitos agora; o do HUEB continua igual.

(Correção: numa versão anterior deste plano, a aba Setembro2026 foi tratada como planilha de entrada. Ela é a
análise feita pelos auditores, por isso tem colunas como "VALOR AIH" e "VALOR RECURSO EMPRESA".)

### 5.8 Gabarito do vascular

As abas da planilha de análise (Out/25 a Set/26) mostram o resultado por paciente. Para um teste de ponta a ponta
precisamos do par **planilha de entrada (Excel) + análise do mesmo mês**. Setembro/26 é o melhor mês (casos de fora
da competência, Doppler e OCI ausentes); Maio e Junho/26 servem para a R26 (unilateral).

Totais de Setembro/26 que o sistema tem de reproduzir (por paciente, sem o IMR):

| Total | Planilha |
|---|---|
| Pacientes | 26 |
| Cobrado | R$ 89.513,06 |
| Glosado | R$ 32.632,61 (9 × 3.442,81 + 5 × 231,22 + 130,00 + 361,22) |
| Aprovado antes do IMR | R$ 56.880,45 |

O IMR será recalculado com os 26 pacientes, por isso o desconto e o valor a pagar não são comparados com a planilha.

Os arquivos ficam fora do projeto e do OneDrive (dados de saúde). O teste lê o caminho de uma variável de ambiente,
como no gabarito do HUEB.

Também aparecem na prática, sem repercussão financeira (observação): APAC ausente (igual ao HUEB), sobrenome
divergente com nome da mãe e data de nascimento conferindo, evolução de outro paciente no prontuário.

### 5.9 Saídas

Mesmo modelo. Muda só o que vem dos parâmetros: cabeçalho (hospital, especialidade, linha do edital), título do
bloco da GACAC e dados do relatório analítico.

---

## 6. Ordem de implantação

| Fase | Entrega | Como saber que terminou |
|---|---|---|
| 1 | Parâmetros por contrato + regras e textos sem "pacote 1/2/3" fixo | gabarito HUEB Julho/26 idêntico; testes atuais passando |
| 2 | Um banco por contrato + aba Contratos + competências por contrato | HUEB abre como antes; dá para criar o contrato vascular vazio |
| 3 | Parâmetros do vascular (pacote, documentos, prazos, IMR, frases) | soma do pacote = R$ 3.442,81 em teste |
| 4 | Regras do vascular (R13 generalizada, R15 com Doppler, R20 ampliada, R26, R27, faixa do IMR 3) com testes | cada regra com caso que dispara e caso que não |
| 5 | Teste de ponta a ponta com a entrada e a análise de Setembro/26 | totais da seção 5.8 batem centavo a centavo |
| 6 | Conferência com um mês real do vascular auditado à mão | diferenças explicadas com o auditor |

Tudo pode começar já. Não há pendência com o cliente.

---

## 7. Pendências com o cliente

A. ~~Valor do unilateral~~ — resolvida: pacote unilateral R$ 1.353,41, como os auditores fazem.
B. ~~Glosa no unilateral~~ — resolvida: é a diferença (R$ 2.089,40).
C. ~~Doppler da mesma perna~~ — desconsiderar.
D. ~~Planilha de referência~~ — recebida (Setembro/26 e meses anteriores).
E. ~~Cirurgia fora da competência~~ — resolvida: todos os contratos; vale a data da descrição cirúrgica.
F. ~~Unilateral na 1ª análise~~ — resolvida: glosa a diferença; glosa total só sem nenhuma perna comprovada.
G. ~~Planilha de entrada~~ — resolvida: mesmo formato do HUEB.
H. ~~Arquivo para o teste~~ — o arquivo de análise não tem a planilha de entrada (todas as abas são análises ou
   controles). Solução sem depender do cliente: montar a entrada de Setembro/26 no formato do HUEB a partir das
   colunas da aba Setembro2026 (nome, SIGTAP, chave, AIH, datas, procedimento, "VALOR RECURSO EMPRESA"), gravada
   em `fiscalizacao-dados`, fora do projeto e do OneDrive.
I. ~~Data da cirurgia~~ — a conferência **já registra** a data da descrição cirúrgica (`documentos.yaml`,
   `descricao_cirurgica`, `pede_data: true`). A R27 usa essa data. Antes de ligar a R27 no HUEB, conferimos se ela
   muda algum paciente de Julho/26 (o gabarito do HUEB).

### Respostas já recebidas (13/11/2026)

| Dúvida | Resposta |
|---|---|
| 2º Doppler | só 1 feito → item não executado no IMR 3; cobrou 2 e comprovou 1 → glosa R$ 115,61; comprova com laudo; cada Doppler é de uma perna |
| Unilateral | SIGTAP DF; hospital não informa o código na planilha; os 2 Doppler continuam previstos e um desconta no IMR |
| CEAP C1 | fora da análise |
| Consulta pós > 30 dias | só alerta |
| IMR 3 entre 79% e 85% | totalmente inconforme |
| IMR 4 | nº de pacientes com complicação |
| IMR 2 | percentual |
| Lacre de OPME | o campo não aparece em pacote sem OPME |
| Documento com foto ausente | glosa total |
| Comprovante de exames | o laudo do Doppler |
| Prazo do Doppler | alerta |
| Risco indicando internação ambulatorial | igual à UTI: alerta, o auditor decide |
| Exames complementares | o auditor avalia caso a caso |
| Usuários | por enquanto todos veem tudo; no futuro, contrato por auditor |
| Tabela do unilateral | SIGTAP DF, penúltima tabela lançada |
| Glosa no unilateral | a diferença para o valor bilateral |
| Doppler da mesma perna | desconsiderar |
| Valor do unilateral | como os auditores: pacote unilateral R$ 1.353,41; glosa = bilateral − unilateral |
| IMR com pacientes glosados | entram no cálculo; a planilha de setembro errou ao tirá-los |
| Cirurgia fora da competência | glosa total em todos os contratos; vale a data da descrição cirúrgica |
| Unilateral na 1ª análise | glosa a diferença; glosa total só se nenhuma perna for comprovada |
| Planilha de entrada | mesmo formato do HUEB |
