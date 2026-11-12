# Sistema de Apoio à Fiscalização — Contrato 055041/2025 (HUEB) · v1

Ferramenta local para analisar a prestação de contas mensal do contrato SES/DF × Hospital HUEB.
O sistema calcula e aponta; o auditor confere os documentos e decide.

## Como rodar

```bash
pip install -r requirements.txt
streamlit run app.py          # abre em http://localhost:8501 (só neste computador)
python -m pytest testes -q    # testes do núcleo (o de gabarito precisa de FISCALIZACAO_GABARITO)
```

O sistema exige login (veja **Login** abaixo). Para desenvolver neste computador sem configurar o Google:

```powershell
$env:FISCALIZACAO_SEM_LOGIN = "1"; streamlit run app.py    # entra como "Desenvolvimento local" (admin)
```

Esse modo mostra a faixa "Modo local, sem login". Ele **só liga pela variável de ambiente** e só com o
servidor preso a este computador (`server.address = "127.0.0.1"` em `.streamlit/config.toml`). O `secrets.toml`
não liga mais esse modo, e abrir o endereço para a rede o desliga sozinho. Sem as chaves e sem essa
variável, o sistema não abre: mostra "Login não configurado".

Para testar sem dados reais: na tela **1. Competências**, clique em **Usar planilha de exemplo**
(83 pacientes fictícios, gerados por `scripts/gerar_exemplo.py`, com os mesmos totais da entrada 08/2026).

## Login

Entrada com conta Google (`st.login`). Só entra quem estiver cadastrado na tela **Usuários**, ativo, com e-mail
confirmado pelo Google. A lista é conferida a cada clique: desativar alguém corta o acesso na hora.

| Papel | Pode |
| --- | --- |
| Auditor | Importar, conferir, decidir, fechar e reabrir competências |
| Administrador | Tudo do auditor, mais **excluir competência**, **gerenciar usuários** e ver o registro de acessos e ações |

- Quem fez o quê fica gravado: autor de cada decisão, de cada fechamento/reabertura e da importação, além de um
  registro de entradas, acessos negados e ações (tela Usuários). Dados anteriores ao login ficam sem autor.
- Os e-mails em `[acesso] admins` do `secrets.toml` são sempre administradores: não mudam pela tela e voltam a ser
  admin ativo a cada entrada. O sistema também não deixa ficar sem nenhum admin ativo.

### Configurar o Google (uma vez)

1. Em [console.cloud.google.com](https://console.cloud.google.com), crie um projeto (ex.: "Fiscalizacao").
2. **APIs e serviços › Tela de consentimento OAuth** (ou "Google Auth Platform"): tipo **Externo**; preencha nome do
   app e e-mail de suporte. Escopos: só os básicos (openid, e-mail, perfil), que não exigem verificação do Google.
   Deixe o app em **Teste** e cadastre em **Usuários de teste** os e-mails da equipe (segunda barreira, até 100).
3. **Credenciais › Criar credenciais › ID do cliente OAuth › Aplicativo da Web**. Em **URIs de redirecionamento
   autorizados**, adicione `http://127.0.0.1:8501/oauth2callback` e, quando houver servidor,
   `https://SEU-ENDERECO/oauth2callback`.
4. Copie `.streamlit/secrets.example.toml` para `.streamlit/secrets.toml` e preencha `client_id`, `client_secret`,
   um `cookie_secret` aleatório (`python -c "import secrets; print(secrets.token_hex(32))"`) e o seu e-mail em
   `admins`. O `secrets.toml` está no `.gitignore`: **nunca** o envie para o git.
5. `streamlit run app.py`, clique em **Entrar com Google** e cadastre os demais na tela **Usuários**.

## Fluxo (seção 2 do planejamento)

| Passo | Tela | O que acontece |
| --- | --- | --- |
| 1 | Competências | Importa o Excel, mostra prévia editável com erros, confere o total e grava |
| 2 | Conferência | Lista de pacientes e página de cada um: checklist (recebido/irregular e data), datas e conferência com o prontuário, itens cobrados, extras e observação. "Salvar" mantém em conferência; "Concluir conferência" marca conferido |
| 3–4 | Validação | Roda as regras, lista apontamentos; o auditor glosa ou aceita (justificativa obrigatória quando contraria o proposto); ação em lote |
| 5 | Fechamento | IMR com memória de cálculo, totais, conferência cruzada saída 1 × GACAC, exportação; fechar trava a competência (reabrir pede justificativa) e faz backup do banco |

## Estrutura

```
app.py, ui_comum.py      interface (Streamlit) e portão de login
paginas/                 as 4 telas + Usuários (só admin)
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
  acesso.py              login: usuários autorizados, papéis, registro de ações
  saida_analise.py       saída 1 (8.2)
  saida_gacac.py         saída 2 (8.3)
testes/                  pytest
dados/                   o .db fica aqui (fora do Git); FISCALIZACAO_DB aponta outro banco
scripts/auditoria_c3.py  consulta só leitura de glosas em dobro antigas (R08 + R07/R09)
scripts/auditoria_r12_r14.py  consulta só leitura de glosas R12/R14 sobre consulta não cobrada (competências fechadas)
scripts/retrato_competencia.py  retrato de uma competência para o gabarito (grava fora do repositório)
docs/                    inventários para o sistema novo (arredondamentos, SQL das telas)
```

## Decisões de implementação que vale revisar

- **R00 (nova):** paciente não conferido vira *bloqueio*. Sem isso, um paciente sem checklist geraria glosa de tudo.
- **Sobrestado** saiu do sistema (dúvida 23, decisão do Pedro em 11/11/2026): a decisão é só glosar ou aceitar.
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
23. ~~Sobrestado na saída 1~~ **Resolvida (11/11/2026):** o sobrestado saiu do sistema.
26. ~~Consulta fora de prazo e não cobrada~~ **Resolvida (11/11/2026):** a R12/R14 só gera observação, sem glosa.
24. **Valor da AIH:** vem da planilha, é digitado ou a coluna R sai do modelo?

25. **Valor total da cl. 5.1.** Σ qtd anual × valor por paciente dá **R$ 4.557.697,45**. O planejamento cita
    **R$ 5.013.467,20**, que é exatamente 10% a mais. Pode ser acréscimo do Termo Aditivo, reserva ou erro de
    transcrição — conferir no contrato. O teste `test_total_anual_dos_pacotes` documenta isso.

## O que ainda falta (fases do plano)

- **Gabarito Julho/26** (plano geral, etapa 2.2): a competência 07/2026, auditada pelo Pedro dentro do
  sistema, é o gabarito (Agosto/26 não está auditado). O retrato fica fora do repositório e do OneDrive, porque
  tem dados de saúde:

  ```powershell
  python scripts/retrato_competencia.py <banco.db> 07/2026 <pasta fora do OneDrive>
  $env:FISCALIZACAO_GABARITO = "<pasta>"; python -m pytest testes/test_gabarito.py
  python testes/test_gabarito.py <pasta>     # lista as diferenças de forma legível
  ```

  O teste revalida uma cópia do banco do retrato com as regras atuais e compara centavo a centavo.
- **Fase 6:** uso em paralelo com a planilha manual.
- Itens da v2 (seção 11): leitura do PDF, preço automático dos extras, multiusuário.

## LGPD

Dados de saúde são sensíveis (art. 11). O banco fica em `dados/`, fora do Git. Não use dados reais
antes de confirmar a autorização, e mantenha o disco criptografado.

## Sistema web (etapa 3, em construção na branch `sistema-web`)

FastAPI + PostgreSQL (API em `app/`, migrações em `migrations/`) e front React + TypeScript (`web/`).
O Streamlit continua sendo o sistema em uso até a etapa 3.6.

```powershell
pip install -r requirements-web.txt
cd web; npm install; npm run build; cd ..            # front pronto em web/dist (a API entrega)
$env:FISCALIZACAO_SEM_LOGIN = "1"                    # modo local, só em 127.0.0.1
alembic upgrade head                                 # cria/atualiza as tabelas
uvicorn app.main:criar --factory --port 8000         # abre em http://127.0.0.1:8000
```

- **Banco:** sem `FISCALIZACAO_PG_URL`, usa um PostgreSQL embutido (pacote `pgserver`) em
  `C:\Users\<você>\fiscalizacao-dados\pg-dev`, fora do OneDrive. Em servidor, sempre `FISCALIZACAO_PG_URL`.
- **Login:** `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `FISCALIZACAO_SESSAO` (segredo do cookie) e
  `FISCALIZACAO_ADMINS` (e-mails separados por vírgula). Sem o modo local, a API não sobe sem `FISCALIZACAO_SESSAO`.
- **Trazer os dados do sistema atual:** `python scripts/importar_sqlite.py <banco.db> <seu e-mail>` simula e mostra o
  relatório; com `--gravar`, grava. Os totais de cada competência são conferidos antes e depois.
- **Desenvolver o front:** `cd web; npm run dev` (Vite em http://127.0.0.1:5173, encaminhando `/api` para a porta 8000).
- **Testes:** `python -m pytest testes_web` (sobe um PostgreSQL temporário) e `cd web; npx vitest run`.
