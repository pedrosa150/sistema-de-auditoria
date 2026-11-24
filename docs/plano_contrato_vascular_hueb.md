# Contrato 055047/2025 — HUEB - Vascular (Hospital HUEB Ltda, Cirurgia Vascular)

Data: 24/11/2026. Situação: **implementado** (parâmetros, testes e gabarito de junho/2026).

## 1. O contrato em resumo

| Campo | Valor | Cláusula |
|---|---|---|
| Número | 055047/2025-SES/DF | cabeçalho |
| Contratada | Hospital HUEB Ltda, CNPJ 31.612.634/0001-29 (a mesma da Urologia e da Ginecologia) | 1.1 |
| Processo SEI | 00060-00346017/2025-53 | cabeçalho |
| Edital | Credenciamento nº 04/2025 (**o mesmo do HC Ceilândia, 055052/2025**) | 2.1 |
| Assinatura | 14/08/2025 (contratada) e 19/08/2025 (SES); 12 meses, prorrogável até 120 | 8.1 |
| Pacote | Tratamento cirúrgico de varizes bilateral, R$ 3.442,81 por paciente | 4.3.4.1 e 5.1 |
| Quantidade anual | 1.162 → R$ 4.000.545,22 + 10% de contingência R$ 400.054,52 = **R$ 4.400.599,74** | 5.1 |

O pacote é idêntico ao do HC Ceilândia:
- 1 OCI de risco: R$ 130,00;
- 3 consultas a R$ 100,00;
- varizes bilateral: R$ 2.781,59;
- 2 Doppler a R$ 115,61.

## 2. O que é igual ao HC Ceilândia (055052/2025)

O texto do contrato é o mesmo, com a mesma numeração. Por isso os parâmetros são uma cópia dos do HC Ceilândia,
com as decisões do cliente de 13/11/2026 (`docs/plano_contrato_vascular.md`). Valem:

- **Prazos:** autorização válida por 90 dias (4.3.3.2 d); 1ª consulta, Doppler e cirurgia em 15 dias cada (4.3.3.3);
  consulta pós em até 30 dias (4.3.3.3 f e 4.3.4.1.8), só alerta.
- **Unilateral (4.3.4.1.3):** procedimento 04.06.02.057-4 pelo SIGTAP (R$ 692,19), pacote unilateral de R$ 1.353,41 e
  glosa de R$ 2.089,40. Glosa total só sem nenhuma perna comprovada (R26/R28).
- **CEAP:** fora da análise.
- **Checklist:** sem lacre de OPME e sem e-mail do CRDF. Documento com foto ausente gera glosa total. APAC ausente é
  só observação.
- **IMR:**
  - IMR 2 em percentual;
  - IMR 3 com 7 itens por paciente: **abaixo de 85% → 2%**, de 85% a 99% → 1%. O contrato deixa um vão entre 79% e
    85%; Pedro decidiu em 24/11/2026 seguir o HC Ceilândia;
  - IMR 4 = pacientes com complicação;
  - todos os pacientes entram no IMR.
- **R27** (cirurgia fora da competência): vale para todos os contratos.

## 3. O que é próprio deste contrato

Só o cabeçalho e os números:
- nome "**HUEB - Vascular**" (Pedro, 24/11/2026) e prefixo dos arquivos `HUEB-Vascular`;
- 1.162 pacientes por ano e valor total de R$ 4.400.599,74;
- preços a partir de 19/08/2025.

Nenhuma regra nova e nenhuma mudança de código nas regras. O banco é próprio:
`dados\contratos\055047-2025\fiscalizacao.db`, criado na primeira abertura. A duplicidade (R04) só olha o
próprio contrato.

## 4. Gabarito — Junho/2026

As planilhas ficam fora do repositório e do OneDrive, em `C:\Users\osrod\fiscalizacao-dados\gabarito\hueb-vascular\junho-2026\`:
- `entrada_06-2026.xlsx`: a planilha real do hospital;
- `analise_auditores_055047.xlsx`: a análise dos auditores, aba Junho2026.

Variável: `FISCALIZACAO_GABARITO_VASCULAR_HUEB`. Teste: `testes/test_gabarito_vascular_hueb.py`.

| Junho/2026 | Planilha | Sistema |
|---|---|---|
| Pacientes | 27 | 27 |
| Cobrado | R$ 88.626,35 | R$ 88.626,35 |
| Glosado | R$ 0,00 | R$ 0,00 (paciente a paciente) |
| Aprovado | R$ 88.626,35 | R$ 88.626,35 |
| Itens executados (IMR 3) | 151 / 189 | 151 / 189 = 79,89% → **2%** |

Observações:
- A entrada mandada como "julho" é de **junho**: o cabeçalho diz 06/2026 e todas as admissões são de junho. A
  análise de julho existe (33 pacientes, R$ 10.335,99 de glosa), mas sem a entrada; entra quando ela aparecer.
- **Cobranças parciais:** o hospital cobra só o que fez. Exemplo: R$ 3.211,59 = pacote sem os 2 Doppler. A coluna
  OBSERVAÇÃO diz o que foi cobrado.
- **Paciente 27:** cobrou R$ 3.212,81, que inclui os Doppler, mas a OBSERVAÇÃO não cita os Doppler. O sistema lê a
  OBSERVAÇÃO (R$ 2.981,59) e mostraria R$ 231,22 de "valor acima do contrato" até o auditor marcar os Doppler como
  cobrados na tela de itens. No gabarito, os itens cobrados de cada paciente são o pacote menos os "ITENS NÃO
  ENTREGUES" da análise. Os auditores anotaram "porém, não a cobrou" em todos esses itens, e a conta fecha com o
  valor cobrado de todos os 27 pacientes.
