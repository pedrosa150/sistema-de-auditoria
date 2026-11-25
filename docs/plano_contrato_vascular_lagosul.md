# Contrato 055050/2025 — Lago Sul - Vascular (Hospital Lago Sul S/A, Daher; Cirurgia Vascular)

Data: 25/11/2026. Situação: **implementado** (parâmetros, importador, testes e gabarito de agosto/2026).

## 1. O contrato em resumo

| Campo | Valor | Cláusula |
|---|---|---|
| Número | 055050/2025-SES/DF | cabeçalho |
| Contratada | Hospital Lago Sul S/A, CNPJ 00.382.069/0001-27 | 1.1 |
| Processo SEI | 00060-00353852/2025-40 | cabeçalho |
| Edital | Credenciamento nº 04/2025 (o mesmo do HC Ceilândia e do HUEB Vascular) | 2.1 |
| Assinatura | 15/08/2025 (SES) e 18/08/2025 (contratada); preços desde 18/08/2025 (última assinatura) | 8.1 |
| Pacote | Tratamento cirúrgico de varizes bilateral, R$ 3.442,81 por paciente | 4.3.4.1 e 5.1 |
| Quantidade anual | 600 → R$ 2.065.686,00 + 10% de contingência R$ 206.568,60 = **R$ 2.272.254,60** | 5.1 |

## 2. Regras

O texto é o mesmo do HC Ceilândia (055052/2025), com a mesma numeração. Os parâmetros foram copiados de lá, com as
decisões do cliente de 13/11/2026, e o Pedro confirmou em 25/11/2026 que valem também aqui:
- IMR 3 abaixo de 85% → 2%;
- unilateral: pacote de R$ 1.353,41 e glosa de R$ 2.089,40;
- CEAP fora da análise;
- sem lacre de OPME e sem e-mail do CRDF;
- prazos só como alerta.

Nome na tela e nos arquivos: "**Lago Sul - Vascular**", prefixo `LagoSul-Vascular`. Nenhuma regra nova.

## 3. Importador

A planilha do Lago Sul é escrita de outro jeito. Ajustes genéricos em `nucleo/importar.py`, que valem para qualquer
contrato e não mudam o HUEB nem o HC Ceilândia:

- contrato com hífen ("CONTRATO: Nº 055050-2025") e competência numa linha própria ("08/2026");
- coluna da chave chamada só "Chave";
- datas "Data Consulta Pré- Cirurgica" / "Pós- Cirurgica" (hífen seguido de espaço);
- sem coluna OBSERVAÇÃO: o hospital cobra o pacote cheio, então todos os itens contam como cobrados (já era assim).

Na prévia da importação, o sistema acusa o que o hospital escreveu errado, e o auditor corrige:
- **chave e AIH repetidas** em duas linhas → alerta de duplicidade (R04);
- "**Sem consulta pos**" (texto sem nenhum número) no lugar de uma data → **alerta** na prévia, sem travar, e a data é
  gravada vazia (Pedro, 25/11/2026). Texto com números que não forma data ("31/02/2026") continua erro, porque pode
  ser uma data de verdade digitada errado;
- **datas da planilha diferentes do prontuário** → o auditor informa a data do prontuário no checklist e fica só a
  observação de divergência (R17). Duas consultas pré vêm com data depois da cirurgia na planilha.

## 4. Gabarito — Agosto/2026

As planilhas ficam fora do repositório e do OneDrive, em
`C:\Users\osrod\fiscalizacao-dados\gabarito\lago-sul-vascular\agosto-2026\`:
- `entrada_08-2026.xlsx`: a planilha real do hospital;
- `analise_auditores_055050.xlsx`: a análise dos auditores, aba "Regular agosto2026".

Variável: `FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL`. Teste: `testes/test_gabarito_vascular_lagosul.py`.

**Como os pacientes são casados.** As duas planilhas estão em ordens diferentes, então o casamento é pela chave SISREG.
As linhas 28 e 29 da entrada têm a mesma chave e a mesma AIH; a que não é dona da chave (pelo nome) recebe a correção
do auditor.

**Como o checklist é montado.** Sai das OBSERVAÇÕES dos auditores, com as datas do prontuário. Quando a data da análise
está vazia ou é absurda (2060), vale a da entrada.

| Agosto/2026 | Planilha | Sistema |
|---|---|---|
| Pacientes | 48 | 48 |
| Cobrado | R$ 165.254,88 | R$ 165.254,88 |
| Glosado | R$ 5.418,06 | R$ 5.286,84 |
| Aprovado | R$ 159.836,82 | R$ 159.968,04 |

46 pacientes batem centavo a centavo. Os outros **2 têm a planilha contraditória**: a OBSERVAÇÃO diz uma coisa e a
coluna VALOR DE GLOSA outra. O sistema segue a OBSERVAÇÃO.
- **nº 43:** "não foi encaminhado ... Doppler ..., nem a consulta pós-operatória ... Glosa total: R$ 331,22", mas a
  coluna diz R$ 231,22.
- **nº 44:** "encaminhou ... pós-cirúrgica e o comprovante ... Doppler" (tudo recebido), mas a coluna diz R$ 231,22.

**Decisão do Pedro (25/11/2026):** é erro de preenchimento da tabela do auditor; vale a OBSERVAÇÃO, como o sistema faz.

A contagem de itens da análise também tem erros:
- 3 pacientes sem contagem;
- nº 42 com 2 itens não realizados, quando faltaram 3;
- nº 45 com 7 de 7, mas com glosa do Doppler.

Por isso o IMR 3 é conferido pela conta feita a partir das OBSERVAÇÕES, que fica abaixo de 85%, com desconto de 2%. A
aba "IMR" da planilha segue um modelo antigo (infecção, complicação, insatisfação) e não serve de comparação.
