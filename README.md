# Sistema de Apoio à Fiscalização — Contrato 055041/2025 (HUEB) · v1

Ferramenta local para analisar a prestação de contas mensal do contrato SES/DF × Hospital HUEB.
O sistema calcula e aponta; o auditor confere os documentos e decide.

## Como rodar

```bash
pip install -r requirements.txt
streamlit run app.py          # abre em http://localhost:8501 (só neste computador)
python -m pytest testes -q    # 110 testes
```

Para testar sem dados reais: na tela **1. Competências**, clique em **Usar planilha de exemplo**
(83 pacientes fictícios, gerados por `scripts/gerar_exemplo.py`, com os mesmos totais da entrada 08/2026).

## Fluxo (seção 2 do planejamento)

| Passo | Tela | O que acontece |
| --- | --- | --- |
| 1 | Competências | Importa o Excel, mostra prévia editável com erros, confere o total e grava |
| 2 | Conferência | Lista de pacientes e página de cada um: checklist (recebido/irregular e data), datas e conferência com o prontuário, itens cobrados, extras e observação. "Salvar" mantém em conferência; "Concluir conferência" marca conferido |
| 3–4 | Validação | Roda as regras, lista apontamentos; o auditor glosa/aceita/sobrestá (justificativa obrigatória quando contraria o proposto); ação em lote |
| 5 | Fechamento | IMR com memória de cálculo, totais, conferência cruzada saída 1 × GACAC, exportação; fechar trava a competência (reabrir pede justificativa) e faz backup do banco |

## Estrutura

```
app.py, ui_comum.py      interface (Streamlit)
paginas/                 as 4 telas
parametros/*.yaml        pacotes, preços com vigência, documentos, frases, IMR  ← mudar preço = editar YAML
nucleo/                  regras de negócio, sem Streamlit (dá para trocar a interface depois)
  parametros.py          leitura dos YAML
  banco.py               SQLite (tabelas da seção 6) e migrações de esquema (PRAGMA user_version)
  importar.py            planilha de entrada (8.1)
  calculo.py             cálculo base (4.1) e consolidação das decisões
  regras.py              R00–R24 (na tela aparecem pelo nome)
  observacao.py          rascunho da coluna OBSERVAÇÕES (4.4)
  imr.py                 IMR (5)
  servico.py             orquestra banco + regras + decisões
  saida_analise.py       saída 1 (8.2)
  saida_gacac.py         saída 2 (8.3)
testes/                  pytest
dados/                   o .db fica aqui (fora do Git); FISCALIZACAO_DB aponta outro banco
scripts/auditoria_c3.py  consulta só leitura de glosas em dobro antigas (R08 + R07/R09)
```

## Decisões de implementação que vale revisar

- **R00 (nova):** paciente não conferido vira *bloqueio*. Sem isso, um paciente sem checklist geraria glosa de tudo.
- **Sobrestado** sai do aprovado (coluna V = cobrado − glosa − sobrestado). O plano dizia V = S − U.
- **Extras** entram no "VALOR EMPRESA" (coluna S) e aparecem como linhas extras no bloco da GACAC.
- **R05 × R06 × R11:** um item faltante gera só um apontamento — R06 se o documento estava irregular, R11 para o duplo J, R05 nos demais.
- **R15:** como a entrada não tem data dos exames, o prazo consulta → cirurgia usa 30 dias (15 + 15).
- **Status do paciente:** "Salvar" grava *em conferência* (bloqueia o fechamento); "Concluir conferência" grava *conferido*; "com pendência" é marcado à mão (cl. 7.3.7).
- **Excesso de cobrança (plano C3):** quando o excesso tem item identificado, a glosa cita o item (quantidade acima da
  prevista ou OCI na vasectomia). "Valor acima do contrato" (R08) fica só com a sobra que nenhum item explica.
- **Decisão desatualizada (C1):** se o apontamento muda de valor ou quantidade depois da decisão, ela volta a ser pendente.
- **GACAC (A1):** montada a partir das mesmas decisões da saída 1; o que não tem item vai para "Glosas sem item específico".
- **Documento sem marcação** num paciente já conferido (ex.: documento novo no YAML) gera bloqueio "reconferir", não glosa.
- **Datas:** a data do documento no checklist prevalece sobre a da planilha; se divergem, entra a observação de divergência.
- **Valor da decisão:** no máximo o valor em risco (nos alertas, o total cobrado); glosa total fica travada no total.
- **Competência fechada** não aceita alteração nenhuma; reabrir registra a justificativa.
- **Tabelas espelho** (`pacote`, `item_pacote`, `documento_tipo`): continuam, porque `verificacao_documento` depende de
  `documento_tipo` por chave estrangeira. Removê-las exige recriar essa tabela; decidir junto com a ideia de guardar o
  preço aplicado em cada competência.

## Dúvidas abertas novas

Pendências de negócio do plano de correção (não implementadas até haver resposta):

20. **"Não se aplica" em documento de item:** tira o item do previsto ou não pode ser usado? Hoje conta como ausente
    (glosa o item e reduz o IMR 3); a tela só oferece essa opção para a declaração de óbito.
21. **IMR 1:** a média conta todos os pacientes ou só os que têm as duas datas? Dias negativos contam como zero?
    Hoje o IMR 1 divide pelos que têm data e zera negativos; a coluna I da saída 1 divide por todos e mantém negativos.
22. **Datas:** a data da descrição cirúrgica deve substituir a de admissão nos prazos?
23. **Sobrestado na saída 1:** coluna nova ou linha no rodapé? Hoje S − U ≠ V quando há sobrestado.
24. **Valor da AIH:** vem da planilha, é digitado ou a coluna R sai do modelo?

25. **Valor total da cl. 5.1.** Σ qtd anual × valor por paciente dá **R$ 4.557.697,45**. O planejamento cita
    **R$ 5.013.467,20**, que é exatamente 10% a mais. Pode ser acréscimo do Termo Aditivo, reserva ou erro de
    transcrição — conferir no contrato. O teste `test_total_anual_dos_pacotes` documenta isso.

## O que ainda falta (fases do plano)

- **Fase 5 (gabarito Agosto/26):** precisa das planilhas reais (Agosto/26 – Humberto e GACAC) para criar
  `testes/test_gabarito.py` e o script que relança os 112 pacientes.
- **Fase 6:** uso em paralelo com a planilha manual.
- Itens da v2 (seção 11): sobrestados entre competências, leitura do PDF, preço automático dos extras, multiusuário.

## LGPD

Dados de saúde são sensíveis (art. 11). O banco fica em `dados/`, fora do Git. Não use dados reais
antes de confirmar a autorização, e mantenha o disco criptografado.
