# Consultas SQL escritas fora do serviço (plano geral, item 1.13)

Levantado em 11/11/2026. As telas do Streamlit serão reescritas, então o SQL **não** foi retirado delas.
Esta lista é a especificação do que cada consulta responde, para virar função de serviço/API no sistema novo.

| Onde | O que responde | Consulta (resumo) | No sistema novo |
|---|---|---|---|
| `paginas/competencias.py` (linha 34) | Quantos pacientes de cada competência já foram conferidos (barra de progresso do card) | `COUNT(*)` de `atendimento` com `status IN ('conferido','com_pendencia')` por competência, uma consulta por card | Uma consulta só para a lista inteira (`GROUP BY competencia_id`), dentro do serviço de competências |
| `paginas/conferencia.py` (linha 29) | Quantos apontamentos sem decisão vigente cada paciente tem (marcador da lista de pacientes) | `apontamento` ⟕ `decisao` (mesma chave, `orfa = 0`, `desatualizada = 0`), sem bloqueios, onde não há decisão; `GROUP BY atendimento_id` | Mesmo critério de `servico.decisao_vigente`; deve ser uma única função usada também pela Validação e pelo Fechamento |
| `paginas/validacao.py` (linha 43, "todos") | Todos os apontamentos da competência, com nome, ordem, pacote e correções do paciente | `apontamento` ⨝ `atendimento` filtrado pela competência, ordenado por ordem e regra | Endpoint de apontamentos da competência (paginado e filtrável por regra, pacote e situação) |
| `paginas/validacao.py` (linha 46, "decs") | Todas as decisões da competência, indexadas por (paciente, chave do apontamento) | `decisao` ⨝ `atendimento` filtrado pela competência | Vem junto com os apontamentos (decisão vigente + histórico) |
| `ui_comum.py` (linha 649) | Lista de competências para o seletor do menu lateral | `competencia` ordenada por ano, mês, id decrescentes | Endpoint de competências do contrato, filtrado pelos contratos do usuário |
| `nucleo/relatorio.py` (linha 322) | Pacientes da competência que têm apontamento R02 (chave vencida), para o texto do relatório analítico | `apontamento` ⨝ `atendimento` com `regra = 'R02'` | Serviço de apontamentos por regra; o relatório não acessa o banco direto |

Observação: a Validação carrega todos os apontamentos e decisões da competência e filtra em Python; com várias
competências e contratos isso precisa ser paginado no banco (plano 3.5).
