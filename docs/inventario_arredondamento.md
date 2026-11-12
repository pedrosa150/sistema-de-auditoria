# Inventário de arredondamentos (plano geral, item 1.6)

Levantado em 11/11/2026 sobre a branch `correcoes-plano`. Nenhum arredondamento foi mudado: a regra é não
introduzir arredondamento novo nem trocar o modo de arredondar. Este documento serve de especificação para o
sistema novo, em que dinheiro passa a ser `Decimal`/`NUMERIC`.

Classificação:

- **Desnecessário**: soma, subtração ou multiplicação por quantidade inteira de valores que já estão em
  centavos. O resultado é exato; o `round` só esconde erro binário do `float`. Sai quando o dinheiro virar `Decimal`.
- **Inevitável**: a conta gera fração de centavo (ou de ponto percentual). Precisa de confirmação do Pedro
  (pendência 0.9): em que ponto e de que modo o valor é arredondado.
- **Entrada**: arredonda um valor que vem de fora (planilha). Pode cortar dado em silêncio.

## Decisões do Pedro (11/11/2026)

- **I1 e I2 (desconto e a pagar):** empate arredonda **para cima**, na tela e na planilha. Implementado em
  `nucleo/imr.py` com `Decimal` e `ROUND_HALF_UP`; a saída 1 já usava o `ROUND` do Excel, que faz o mesmo.
- **I3 a I6 (comparação do IMR com a meta):** mantido como está, com o percentual em 2 casas antes de comparar
  ("nesse caso você fez certo"). Se a intenção for comparar com o valor exato, é uma linha por indicador.

## Inevitáveis: confirmar com o Pedro (pendência 0.9)

| # | Onde | Conta | Hoje | Referência |
|---|---|---|---|---|
| I1 | `nucleo/imr.py` `ResultadoIMR.desconto` | aprovado × percentual de desconto | `round(…, 2)`: meio-par do Python (*banker's rounding*) sobre `float` | Planilha HUEB jul/26: `=ROUND(V × pct; 2)` (o Excel arredonda o 5 para cima). A saída 1 grava a mesma fórmula do Excel |
| I2 | `nucleo/imr.py` `ResultadoIMR.a_pagar` | round(aprovado, 2) − desconto | `round(round(aprovado, 2) − desconto, 2)` | Aba jul/26: `ROUND(W48,2) − ROUND(W50,2)` |
| I3 | `nucleo/imr.py` IMR 1 | média de dias = Σ dias ÷ pacientes | `round(…, 2)` **antes** de comparar com a meta de 30 dias | Ver também dúvida 21 (divisor e dias negativos) |
| I4 | `nucleo/imr.py` IMR 2 | reclamações ÷ cirurgias × 100 | `round(…, 2)` **antes** de comparar com a meta de 3% | — |
| I5 | `nucleo/imr.py` IMR 3 | itens executados ÷ previstos × 100 | `round(…, 2)` **antes** de comparar com 100% e com a faixa de 79% | — |
| I6 | `nucleo/imr.py` IMR 4 | pacientes com complicação ÷ pacientes × 100 | `round(…, 2)` **antes** de comparar com a meta de 10% | — |

**Ponto de atenção em I3 a I6:** arredondar antes de comparar pode mudar a conformidade em casos de borda.
Exemplo do IMR 2: 7 reclamações em 233 cirurgias = 3,0043%. Arredondado, vira 3,00% e passa como conforme
(meta ≤ 3%); sem arredondar, é não conforme e gera desconto de 3%. Pergunta ao Pedro: a comparação com a meta usa o
valor exato ou o valor com 2 casas?

**Ponto de atenção em I1:** o `round` do Python trabalha sobre o valor binário do `float` e, nos empates, arredonda
para o par; o `ROUND` do Excel arredonda o "5" para cima. Hoje a tela usa o Python e a saída 1 grava a fórmula do
Excel, então quando o terceiro dígito é 5 a tela e a planilha podem diferir em 1 centavo. Pergunta ao Pedro: qual modo vale (o da planilha do HUEB, presumivelmente)?

## Entrada: pode cortar dado

| # | Onde | Conta | Risco |
|---|---|---|---|
| E1 | `nucleo/importar.py` `para_valor` (linhas 69 e 73) | valor da planilha do hospital | Valor com mais de 2 casas é arredondado em silêncio. No sistema novo, listar para conferência (plano 3.3) |

## Desnecessários (somem com `Decimal`)

| Onde | Conta |
|---|---|
| `nucleo/calculo.py` `Caso.valor_extras`, `Caso.total_cobrado` | soma de valores em centavos |
| `nucleo/calculo.py` `ItemCalc.valor_aprovado` | quantidade inteira × preço |
| `nucleo/calculo.py` `calculo_base` (aprovado, glosa) | soma e subtração |
| `nucleo/calculo.py` `Resultado.aprovado`, `consolidar` (glosa, sobrestado, valores por item) | soma e subtração |
| `nucleo/cobranca.py` linha 97 | quantidade inteira × preço |
| `nucleo/importar.py` linhas 243, 328, 371 | soma; quantidade × preço |
| `nucleo/imr.py` `ResultadoIMR.percentual` | soma de percentuais de 0,01 a 0,05 (exata em decimal) |
| `nucleo/observacao.py` linha 113 | soma |
| `nucleo/parametros.py` `Pacote.valor_contratual` | quantidade × preço, somados |
| `nucleo/regras.py` R05, R06, R07, R09, `conta_do_cobrado` | quantidade × preço; somas |
| `nucleo/relatorio.py` linha 131 (por extenso) e 354 | conversão de valor já em centavos; cópia |
| `nucleo/saida_gacac.py` linhas 50, 65, 92, 96, 105, 120, 125, 129–131, 137 | somas e quantidade × preço |
| `nucleo/servico.py` linhas 212, 345, 457, 488–496, 503 | somas e quantidade × preço |

## Tolerância de 0,005 nas comparações

Aparece em `importar.py` (240, 244, 308, 329), `regras.py` (`conta_do_cobrado`, R08), `saida_gacac.py` (54–55)
e `servico.py` (274, 371). É sinal de `float` e some no sistema novo; o gabarito de Julho compara com tolerância zero.
