# Plano: Contrato 057933/2026 (HUEB, Otorrinolaringologia)

Status: **implementado em 14/12/2026** (branch `contrato-otorrino-hueb`).

## Contexto

É o 13º contrato e o 5º do Hospital HUEB. Dados do contrato:
- SEI 212650779, Edital de Credenciamento nº 03/2026 (204432972);
- vigência até 01/09/2027;
- um pacote só, a septoplastia.

A entrada e a saída seguem o padrão dos outros contratos:
- a entrada é a planilha HUEB;
- as saídas são a planilha de análise, a GACAC e o RA padrão.

O RA de Outubro/26 (SEI 221013405) trouxe tópicos a mais no início do item 5 (5.1 a 5.5). Para eles existe o campo
"Pontos para esclarecimento", só neste contrato. Vazio, o relatório sai no padrão.

| Item do pacote (cl. 5.1) | SIGTAP | Qtd | Unit. (R$) | Documento |
|---|---|---|---|---|
| Consulta (pré, pré-anestésica, 1ª e 2ª pós) | 03.01.01.007-2 | 4 | 100,00 | um por consulta |
| Septoplastia | 04.04.01.052-0 | 1 | 5.273,50 | descrição cirúrgica |
| Turbinectomia | 04.04.01.041-5 | 2 | 804,91 | descrição cirúrgica (uma para as duas) |
| Anatomopatológico | 02.03.02.003-0 | 2 | 40,78 | resultado do AP (um para os dois) |
| **Pacote** | | | **7.364,88** | |

O valor da cl. 5.1 é de 842 pacotes/ano mais 10%: R$ 6.821.351,86.

Fora do pacote, pela tabela SIGTAP, sempre com laudo (R18):
- OCI de risco, 09.02.01.001-8: R$ 130,00;
- videoendoscopia nasal, 02.09.04.004-1: R$ 45,50;
- complicação, UTI e diária.

Prazos e idade:
- 1ª consulta em até 15 dias do encaminhamento (4.5.8.1.1);
- cirurgia em até 15 dias úteis do fim do pré-operatório (4.5.8.1.5);
- 1ª pós em até 10 dias úteis (4.5.9.1);
- 2ª pós em até 30 dias (4.5.9.2);
- autorização válida por 90 dias;
- sem limite de idade (R03 desligada).

O IMR (cl. 7.1.3) tem as faixas da Ginecologia; o IMR 3 conta as consultas pós.

## Decisões do Pedro (14/12/2026)

1. **Devolvidos à regulação** (cobram só a consulta, R$ 100): entram no pacote com cobrança parcial.
2. **Chave SISREG não fechada** (cl. 7.2.1.7): glosa total do valor cobrado (`fechamento_chave` com
   `efeito: glosa_total`). Na Ginecologia continua fora.
3. **Turbinectomia de um lado só, ou AP de exame único**: sem glosa, só a observação (`uma_prova_para_todas`).
4. **Gabarito**: valem as regras do sistema. A 2ª pós cobrada e não apresentada do nº 17 é glosada (R$ 100); as
   auditoras não glosaram. É a única diferença.
5. **Boletim anestésico** ausente ou irregular (sem data, data divergente, sem carimbo ou assinatura): glosa total
   (R24, cl. 7.4.1.3.3). O boletim que só descreve outra anestesia (raquianestesia) não foi glosado pelas auditoras:
   a auditora o marca presente e escreve a observação.
6. **R12 desligada**: a 2ª pós antes do AP é aceita. Os prazos das pós ficam só como alerta.
7. **Prazo da cirurgia** (R15): conta da data mais tardia do pré-operatório (consulta pré, pré-anestésica e laudo da
   OCI). Só alerta.
8. **IMR próprio** (`imr_pacientes`):
   - glosa total não tira o paciente: o texto é "pacientes listados na prestação de contas";
   - só os operados entram: 39 − 17 = 22;
   - a complicação do não operado conta no numerador do IMR 4. O nº 15 teve intubação falha e a cirurgia suspensa:
     3/22.

   Os outros contratos seguem a regra de 08/12.
9. **Pontos para esclarecimento**: campo livre por competência, guardado na tabela `meta` (sem migração), com o botão
   "Copiar da competência anterior". Só o Otorrino tem.

## O que mudou no código

- **Parâmetros** (`parametros/contratos/057933-2026/`): é o primeiro contrato com estas chaves:
  - `extras_por_sigtap`, `aceita_sigtap_de_item` e `uma_prova_para_todas` (`pacotes.yaml`);
  - `so_com_cirurgia` (`documentos.yaml`);
  - `prazos.cirurgia_inicio_documentos`, `imr_pacientes` e `relatorio.pontos_esclarecimento` (`contrato.yaml`).
- **Importador** (`nucleo/importar.py`):
  - a célula "0404010520 + 0404010415 + 0209040041 + 0902010018" é dividida e cada código é formatado;
  - os extras saem da configuração, com o valor do contrato e nunca o "R$" da OBSERVAÇÃO, que também cita os
    R$ 7.364,88 do pacote;
  - o extra vem do código da célula ou de uma palavra ("+ OCI"). A palavra só vale se o valor comporta o extra, e, na
    linha da cirurgia, ainda o pacote inteiro;
  - linha só com a consulta: consultas = (valor − extras) ÷ 100;
  - sobra sem item: vira o extra "exame", que a R18 glosa até a justificativa (R$ 240 = consulta + OCI + R$ 10);
  - documentos `so_com_cirurgia` do não operado entram como "não se aplica";
  - **vale para todos**: com três datas ou mais na consulta pós, valem a 1ª e a última, e a prévia avisa as datas do
    meio.
- **Cálculo** (`calculo.py`, `cobranca.py`): `uma_prova_para_todas`. Com o documento presente, as unidades cobradas
  ficam comprovadas; com ele irregular, todas ficam irregulares.
- **Regras** (`regras.py`):
  - R21, R23 e R24 pulam o documento `so_com_cirurgia` do não operado;
  - R15 usa a conclusão do pré-operatório;
  - **vale para todos**: a R13 não avalia a consulta pós marcada ausente. A data da planilha não foi comprovada: no
    nº 6, ela era da 2ª pós.
- **IMR** (`servico._imr`, `imr.calcular`): conforme `imr_pacientes`. A memória diz "(N pacientes não operados fora
  da conta)".
- **Relatório** (`relatorio.py`, `relatorio_base.html`):
  - APAC do item 4 também com a OCI cobrada como extra;
  - bloco `pontos_esclarecimento`: uma linha do auditor é um parágrafo, e a linha que começa com "5.1." etc. sai em
    negrito;
  - **vale para todos**: o documento comum a dois itens (descrição cirúrgica) sai uma vez nas linhas "não cobrada".
- **Telas**:
  - `paginas/fechamento.py`: o campo dos pontos e o botão de copiar;
  - `paginas/paciente.py`: "Não se aplica: paciente não operado" e a quantidade de unidades por linha de item.

## Gabarito de Outubro/26

Fica fora do repositório, em `fiscalizacao-dados\gabarito\hueb-otorrino\outubro-2026\`:
- `entrada_10-2026.xlsx`: o PDF do hospital transcrito no formato HUEB, conferido linha a linha (39 pacientes,
  R$ 167.438,36). Nas linhas 31 a 39 o layout do PDF embaralha as colunas; valeu a ordem do texto, conferida com a
  análise;
- `analise_auditores_057933.xlsx`: a análise das auditoras;
- `conferencia_auditoras_10-2026.json`: as marcações de cada paciente, geradas por `gerar_conferencia.py` a partir das
  anotações delas.

O teste é `testes/test_gabarito_otorrino_hueb.py`, com a variável `FISCALIZACAO_GABARITO_OTORRINO_HUEB`.

| | Sistema | Auditoras |
|---|---|---|
| Cobrado | R$ 167.438,36 | R$ 167.438,36 |
| Glosa | **R$ 47.547,14** | R$ 47.447,14 (nº 17: + R$ 100) |
| Aprovado | R$ 119.891,22 | R$ 119.991,22 |
| IMR 1 | 385/22 = 17,50 dias | memória 368/22 = 16,72 (a planilha delas soma 385) |
| IMR 3 | 32/44 = 72,73% → 2% | igual |
| IMR 4 | 3/22 = 13,64% → 5% | igual |
| Desconto (7%) | R$ 8.392,39 | R$ 8.399,39 |
| A pagar | **R$ 111.498,83** | R$ 111.591,83 |

As diferenças que ficam no RA, por seguir o padrão do sistema:
- o item 4 tem o bloco da AIH (14/12);
- blocos sem paciente não saem;
- o item 5 usa "Paciente nº N: iniciais".

Os tópicos 5.1 a 5.5 do RA delas saem quando a auditora os escreve no campo dos pontos.

Na conferência do sistema, o auditor precisa:
- preencher a chave SISREG dos devolvidos, que a planilha não traz (correção pelo prontuário). Sem ela, a R01 glosa o
  total;
- marcar TCLE e APAC dos não operados como "não se aplica".
