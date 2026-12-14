# Novidades do sistema

Versões liberadas para uso, da mais nova para a mais antiga.

## v2026.12.14.3 (14/12/2026)

- Novo contrato: HUEB Otorrinolaringologia (057933/2026), com a septoplastia. A videoendoscopia nasal e a OCI de risco entram como extras e precisam do laudo. O paciente devolvido à regulação, que cobra só a consulta, entra como cobrança parcial. Chave SISREG não fechada e boletim anestésico ausente ou irregular dão glosa total. O IMR segue a cláusula 7.1.3 do contrato: contam só os pacientes operados. No relatório do Otorrino há um campo novo, Pontos para esclarecimento, no início do item 5, com o botão Copiar da competência anterior. Para todos os contratos: a consulta pós com três datas na planilha passou a ser aceita (vale a primeira e a última, e a prévia avisa), e a consulta pós marcada como ausente não aparece mais como fora do prazo.

## v2026.12.14.2 (14/12/2026)

- Relatório analítico: o item 4 volta a ter o bloco 'Ausência ou inconsistência da AIH' com as duas listas. AIH ausente aparece com glosa total do valor cobrado
- AIH inconsistente aparece sem repercussão financeira (SEI 206112288). A linha de repercussão financeira se ajusta conforme o caso. Nenhum valor de glosa muda.

## v2026.12.14 (14/12/2026)

- Espelho da AIH: se não for apresentado (ausente), volta a dar glosa total do paciente. Se for apresentado com inconsistência (irregular), continua sem glosa, só na observação e no item 4 do relatório, agora com o título 'Inconsistência da AIH'. Ao atualizar, confira a decisão pendente da AIH nos pacientes com AIH ausente e revise a observação se já tiver editado.

## v2026.12.11.3 (11/12/2026)

- Novo contrato 055148/2025 (HUEB - Cirurgia Geral). Telas das hérnias contadas pelo valor (2 telas de R$ 102 na bilateral são pagas)
- dois SIGTAP na mesma célula viram pacote + extra de complicação
- paciente não operado (só consulta pré e risco) entra só com os itens cobrados e não derruba o IMR 3

## v2026.12.11.2 (11/12/2026)

- Descrição cirúrgica irregular agora glosa só a cirurgia, sem glosa total do paciente (as consultas feitas são pagas e os prazos contam da admissão)

## v2026.12.11 (11/12/2026)

- Recurso de glosa: nova etapa 5 (Recurso), aberta pela aba do topo ou pelo botão Recurso no cartão da competência, só com a competência fechada
- Importa a planilha de recurso do hospital (formato com Valor do recurso ou lista dos glosados com Glosa aceita) e acha cada paciente pela chave, AIH ou iniciais
- Análise de cada paciente pelos documentos do recurso, com Salvar, Concluir e próximo e a barra no pé da tela mostrando o paciente aberto
- O sistema recalcula a glosa mantida e o IMR da competência inteira, com valor ressarcido de IMR quando o percentual cai
- Saídas do recurso: planilha e relatório para o SEI
- Competência com recurso não pode mais ser reaberta
- O fechamento passa a guardar o percentual do IMR e o aprovado

## v2026.12.08.4 (08/12/2026)

- Lista de novidades: corrigida a repetição da versão anterior.

## v2026.12.08.3 (08/12/2026)

- Relatório analítico: novo tópico no item 4, Ausência de comunicação de intercorrência grave à fiscalização, marcado na tela do paciente.

## v2026.12.08.2 (08/12/2026)

- IMR: pacientes com glosa total não entram mais no cálculo dos indicadores.

## v2026.12.08 (08/12/2026)

- Relatório analítico: novo tópico no item 4, Descumprimento dos prazos assistenciais, com o trecho do contrato de cada especialidade.

## v2026.12.07 (07/12/2026)

- "Novo contrato: São Mateus - Vascular (055176/2025). Planilha com SIGTAP só com hífen (040602056-6) passa a ser aceita."

## v2026.12.04.2 (04/12/2026)

- AIH ausente ou irregular não gera mais glosa total (SEI 206112288): continua obrigatória, fica na observação e no item 4 do relatório.

## v2026.12.04 (04/12/2026)

- A observação passa a listar também os itens do pacote que não foram cobrados (ex.: "- Pré-anestésica: não cobrada.")

## v2026.12.02.2 (02/12/2026)

- O sistema agora tem nome e logo: AuditCare, com cores para o modo claro e o modo escuro. Regras, cálculos e dados não mudaram

## v2026.12.02 (02/12/2026)

- Instalador novo: um duplo clique em 'Instalar sistema.cmd' instala tudo num computador novo
- O sistema não pede mais e-mail na janela preta na primeira abertura

## v2026.11.27 (27/11/2026)

- Novo contrato: Lago Sul - Cirurgia Geral (055569/2026, colecistectomia).
- Novo contrato: HC Ceilândia - Cirurgia Geral (055147/2025, colecistectomia e hérnias).
- Planilha do Lago Sul que cita o contrato como 055569/2025 é aceita, com aviso.
- Tela cobrada em linha própria (HC) é somada ao paciente e separada como OPME; tela fora da lista do contrato aparece como aviso.

## v2026.11.26.2 (26/11/2026)

O mesmo sistema da v2026.11.26, com o texto das novidades completo (o da v2026.11.26 saiu cortado).

- Sistema sem login nesta fase: abra pelo atalho "Iniciar sistema.cmd" e atualize pelo "Atualizar sistema.cmd".
- Nova opção "Glosar o total" nos alertas (consulta pré antes da autorização, boletim anestésico ilegível).
- Nova regra R30: tela (OPME) e TSH/T4 acima do previsto no contrato são glosados, mesmo com lacre ou laudo.
- Prazos, idade e IMR 1 contam da data da descrição cirúrgica (sem ela, da admissão). Se a planilha vier sem a
  admissão, lance a data na conferência para o paciente entrar no IMR 1.
- Data da descrição cirúrgica incoerente com a admissão ou a alta agora gera alerta.
- "Não compareceu" à consulta pós exige justificativa.
- A 2ª data da consulta pós da planilha já vem preenchida no checklist (confirme no prontuário).
- Salvar as decisões do paciente grava tudo ou nada, e só o que mudou.
- A coluna "VALOR AIH" saiu da planilha de análise.

## v2026.11.26 (26/11/2026)

- Sistema sem login nesta fase (texto cortado; ver a v2026.11.26.2).
