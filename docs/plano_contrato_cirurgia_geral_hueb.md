# Plano: Contrato 055148/2025 (HUEB, Cirurgia Geral)

Status: **implementado em 11/12/2026** (branch `contrato-cirurgia-geral-hueb`).

## Contexto

É o 12º contrato e o 4º do Hospital HUEB (os outros: Urologia 055041/2025, Vascular 055047/2025 e Ginecologia
058167/2026). Vem do **mesmo Edital 08/2025** do São Mateus (055157/2025) e do HC Ceilândia (055147/2025) - Cirurgia
Geral, com o **mesmo texto e a mesma numeração de cláusulas** (4.3.3.x, 4.3.5 a 4.3.9, 4.3.15.3, 4.3.16.1, 7.1.3,
7.4.1.1, 11.1.25, 11.2.20, Apêndices I e II). Tem também os **mesmos 4 pacotes e preços**. Os parâmetros saem do
055147-2025. Não há regra nova de contrato.

**Comparação** (PDF SEI 179285347 × 055147/2025):

| | HUEB 055148/2025 | HC 055147/2025 |
|---|---|---|
| Colecistectomia R$ 7.923,90 | **183**/ano | 184 |
| Umbilical R$ 4.330,00 | 60 | 60 |
| Inguinal bilateral R$ 6.975,00 | 37 | 37 |
| Inguinal/crural unilateral R$ 5.630,00 | 26 | 26 |
| Total da cl. 5.1 | R$ 2.114.328,70 + 10% = **R$ 2.325.761,57** | R$ 2.334.477,86 |
| Assinatura da SES | 21/08/2025 | 21/08/2025 |
| Cláusulas, IMR, Ap. I e II, 7.4.1.1 e 7.6 d | iguais | — |

Como nos outros, a linha dos lotes da cl. 5.1 está rotulada "Valor estimado para pagamento de OPME's".

### Entrada de Novembro/26

- 33 pacientes, total R$ 223.670,93. Cabeçalho "PLANILHA DE FATURAMENTO / HOSPITAL HUEB LTDA / 055148/2025 -
  11/2026"; o importador já lê esse formato. A cópia fica em
  `C:\Users\osrod\fiscalizacao-dados\gabarito\hueb-cirurgia-geral\novembro-2026\entrada_11-2026.xlsx`, fora do
  OneDrive e do repo.
- A tela vem **somada ao pacote, na mesma linha**, e a OBSERVAÇÃO diz o que foi cobrado ("Foi cobrado pré consulta,
  pós consulta, pré anestésica, risco cirurgico, procedimento cirúrgico e tela").
- Não há análise dos auditores deste mês: sem gabarito. A saída segue o padrão dos outros contratos.

## Situações novas e decisões do Pedro (11/12/2026)

1. **Telas contadas pelo valor** (vale para todos os contratos): bilateral de R$ 7.179 = 6.975 + R$ 204 (2 telas de
   R$ 102). Antes, a importação contava 1 tela de até R$ 125 e deixava R$ 79 para a R08. Agora a sobra vira
   `ceil(sobra ÷ R$ 125)` telas, até o máximo do contrato: R$ 204 → 2 telas pagas; R$ 304 → 2 telas, R$ 250 pagos e
   R$ 54 para a R08.
2. **Dois SIGTAP na mesma célula:** nº 16, "04.07.04.009-9 / 04.07.04.003-0", R$ 7.616,83 = 6.975 + 204 (telas) +
   R$ 437,83 de drenagem de hematoma pela tabela SIGTAP (cl. 4.3.9.9). O 1º é o pacote; o 2º vai para o PROCEDIMENTO
   com a marca "+ SIGTAP" e vira extra "Complicação/intercorrência" com o valor citado na OBSERVAÇÃO. O auditor
   confere a justificativa (R18). Sem um "R$" na OBSERVAÇÃO para cada SIGTAP, a prévia barra.
3. **Paciente não operado:** nº 7 e nº 29, R$ 230 = consulta pré (R$ 100) + risco (R$ 130), sem admissão, alta nem
   AIH. Antes a importação barrava ("menor que 10% do pacote"). Agora, quando a OBSERVAÇÃO explica o valor centavo a
   centavo, a linha entra só com os itens cobrados e um alerta. Sem a explicação, o erro de 10% continua.
4. **IMR desses pacientes:** no IMR 3, previstos = itens cobrados e executados = os desses itens com o documento da
   unidade cobrada recebido (2 de 2 com tudo certo). No IMR 1 ficam fora (sem data da cirurgia). Só muda quem não
   teve a cirurgia cobrada; operado com item não cobrado segue o pacote inteiro.

## Mudanças

- `parametros/contratos/055148-2025/`: os 4 YAML do 055147-2025 com número, hospital, nome "HUEB - Cirurgia Geral",
  prefixo `HUEB-CirurgiaGeral`, linha do edital, total da cl. 5.1, 183 colecistectomias e cabeçalhos.
- `nucleo/importar.py`: "pré/pós consulta" na OBSERVAÇÃO; dois SIGTAP na célula (`extras_sigtap`); cobrança
  parcial (`cobranca_parcial`); mensagens da prévia.
- `nucleo/cobranca.py`: "pré/pós consulta" na escolha dos documentos cobrados.
- `nucleo/calculo.py`: `separar_excedente` conta as telas pelo valor; `sem_cirurgia_cobrada`, `itens_previstos` e
  `itens_realizados` para o paciente não operado.
- `nucleo/imr.py` e `nucleo/servico.py`: IMR 3 e saída 1 usam `itens_previstos`.

## Verificação

- `testes/test_cirurgia_geral_hueb.py` (dados fictícios): cadastro, igualdade com o HC, as 4 situações na prévia e na
  gravação, glosa com tudo comprovado (só os R$ 54) e IMR do não operado.
- `test_cirurgia_geral_saomateus`: R$ 200 na bilateral passa a ser 2 telas, sem glosa; mensagem de sobra acima do
  contrato.
- A entrada real de Novembro/26 importa sem erro: soma R$ 223.670,93 igual ao total; com tudo comprovado, a única
  glosa é R$ 54 (nº 33).
- `scripts\testar.ps1` com todos os gabaritos e os testes web.
