# Sistema de Apoio à Fiscalização — contratos de cirurgias eletivas SES/DF · v1

Ferramenta local para analisar a prestação de contas mensal dos contratos de cirurgias eletivas da SES/DF (os
contratos ficam em `parametros/contratos/`). O sistema calcula e aponta; o auditor confere os documentos e decide.

## Como rodar

**Nesta fase, o sistema roda sem login, na máquina de cada um** (decisão de 26/11/2026). O login com Google está
pronto e desligado; ele é ligado na publicação (veja **Publicação: ligar o login**).

- **Abrir:** duplo clique em **`Iniciar sistema.cmd`**. Ele liga o modo sem login só naquela janela, prende o sistema
  a este computador (`127.0.0.1`) e recusa abrir sem a pasta de dados (`FISCALIZACAO_DADOS`).
- **Testes** (comando oficial, ver "Testes"): `powershell -ExecutionPolicy Bypass -File scripts\testar.ps1`

### Auditor: instalar e atualizar

O auditor usa o sistema no computador dele, com dados reais. Ele recebe só **versões liberadas** (tags `vAAAA.MM.DD`):
- instalação, uma vez: duplo clique em **`Instalar sistema.cmd`** (detalhes em **[INSTALAR.md](INSTALAR.md)**);
- atualização: duplo clique em **`Atualizar sistema.cmd`**. O atalho confere que o sistema está fechado, faz backup de
  todos os bancos, mostra o que mudou (`NOVIDADES.md`) e troca a versão. Para voltar:
  `scripts\atualizar.ps1 -Voltar`;
- com `FISCALIZACAO_USUARIO` (o nome dele), as decisões e conferências ficam com ele como autor
  (`nome.sobrenome@modo.local`), e não "Admin (modo local)".

### Pedro: liberar uma versão para o auditor

```powershell
powershell -ExecutionPolicy Bypass -File scripts\liberar_versao.ps1
```

O script:
- recusa se houver algo sem commit ou se o `testar.ps1` falhar;
- pede o texto das novidades, em linguagem de auditor;
- grava no `NOVIDADES.md`;
- cria a tag do dia;
- envia branch e tag ao GitHub.

## Onde ficam os dados (revisão v3, 1.1)

Cada contrato tem o seu banco; usuários, login e o registro de todas as ações ficam num banco à parte:

```
C:\Users\osrod\fiscalizacao-dados\dados\    <- FISCALIZACAO_DADOS (dados reais)
  acesso.db                                 usuários, login e registro (o detalhe começa com o contrato)
  contratos\054990-2025\fiscalizacao.db     Lago Sul Cabeça e Pescoço (+ backups\)
  contratos\055041-2025\fiscalizacao.db     HUEB Urologia      (+ backups\ na mesma pasta)
  contratos\055047-2025\fiscalizacao.db     HUEB Vascular      (+ backups\)
  contratos\055050-2025\fiscalizacao.db     Lago Sul Vascular  (+ backups\)
  contratos\055052-2025\fiscalizacao.db     HC Ceilândia       (+ backups\)
  contratos\055147-2025\fiscalizacao.db     HC Ceilândia Cirurgia Geral (+ backups\)
  contratos\055148-2025\fiscalizacao.db     HUEB Cirurgia Geral (+ backups\)
  contratos\055157-2025\fiscalizacao.db     São Mateus Cirurgia Geral (+ backups\)
  contratos\055176-2025\fiscalizacao.db     São Mateus Vascular (+ backups\)
  contratos\055363-2025\fiscalizacao.db     São Mateus Cabeça e Pescoço (+ backups\)
  contratos\055569-2026\fiscalizacao.db     Lago Sul Cirurgia Geral (+ backups\)
  contratos\057933-2026\fiscalizacao.db     HUEB Otorrino      (+ backups\)
  contratos\058167-2026\fiscalizacao.db     HUEB Ginecologia   (+ backups\)
C:\Users\osrod\fiscalizacao-dados\dev\      cópia para DESENVOLVIMENTO, na mesma organização
```

- **A organização nova é a única suportada (revisão v4, 0.3).** `FISCALIZACAO_DADOS` aponta a pasta raiz.
  Se só a antiga `FISCALIZACAO_DB` estiver definida e a organização nova existir ao lado (`dados\contratos\` ou
  `acesso.db`), o sistema **para** com a mensagem "a organização nova já existe; defina FISCALIZACAO_DADOS", em vez
  de abrir os bancos velhos. A `FISCALIZACAO_DB` pode ser apagada (`reg delete HKCU\Environment /v FISCALIZACAO_DB`)
  e os arquivos antigos guardados em `backups\organizacao_antiga_2026-11-24\` (autorizado pelo Pedro em 24/11).
- **Cópias antigas de usuários e registro (0.4):** os bancos de contrato que vieram da organização antiga ainda têm
  as tabelas `usuario` e `registro` (o sistema usa só o `acesso.db`). `python scripts/limpar_copias_acesso.py`
  confere que tudo está no `acesso.db` (sem `--gravar` só simula); com `--gravar`, com o sistema fechado, faz backup
  e esvazia as cópias.
- Cada banco grava de qual contrato é (`meta.contrato_id`); abrir o banco de um contrato como se fosse de outro
  para com erro (1.2).
- **Passar da organização antiga para a nova:** feche o sistema e rode
  `python scripts/organizar_bancos.py C:\Users\osrod\fiscalizacao-dados\fiscalizacao.db C:\Users\osrod\fiscalizacao-dados`
  (sem `--gravar` só simula; com `--gravar` copia, confere tabela a tabela e cria o `acesso.db`). Nada é apagado:
  o script lista o que pode ser apagado depois do aceite. Em seguida `setx FISCALIZACAO_DADOS "C:\Users\osrod\fiscalizacao-dados"`.
- **Desenvolvimento nunca usa os dados reais (0.1):** no terminal de desenvolvimento,
  `$env:FISCALIZACAO_DADOS = "C:\Users\osrod\fiscalizacao-dados\dev"` (cópia feita com
  `organizar_bancos.py ... dev --gravar --copia-dev`). O topo de toda tela mostra **BANCO REAL** (vermelho),
  **CÓPIA DE DESENVOLVIMENTO (dados reais)** (verde; a cópia tem nomes, chaves e AIH de verdade) ou
  **BANCO DE TESTE**. O caminho da pasta só aparece para o administrador.
- **Uso do dia a dia** roda de uma versão fixa, aprovada pelo Pedro: `C:\Users\osrod\sistema-glosa-uso`
  (`git worktree`). Atualizar só quando uma versão for aprovada:
  `git -C C:\Users\osrod\sistema-glosa-uso checkout --detach <commit aprovado>`. O código em edição (esta pasta)
  recarrega sozinho a cada mudança; por isso não deve rodar com os dados reais.

## Testes

`scripts\testar.ps1` é o comando oficial: roda os testes do Streamlit e do web **com os onze gabaritos** e falha
se faltar algum (sem eles a suíte ficaria verde sem conferir os meses auditados à mão):

- `FISCALIZACAO_GABARITO` = `...\fiscalizacao-dados\gabarito\julho-2026\v2_gabarito` (HUEB, Julho/26);
- `FISCALIZACAO_GABARITO_VASCULAR` = a planilha de análise do vascular (Setembro/26);
- `FISCALIZACAO_GABARITO_VASCULAR_HUEB` = `...\fiscalizacao-dados\gabarito\hueb-vascular\junho-2026` (HUEB Vascular,
  Junho/26: entrada real + análise dos auditores);
- `FISCALIZACAO_GABARITO_VASCULAR_LAGOSUL` = `...\fiscalizacao-dados\gabarito\lago-sul-vascular\agosto-2026` (Lago Sul
  Vascular, Agosto/26: entrada real + análise dos auditores);
- `FISCALIZACAO_GABARITO_CABECA_PESCOCO_LAGOSUL` = `...\fiscalizacao-dados\gabarito\lago-sul-cabeca-pescoco\agosto-2026`
  (Lago Sul - Cabeça e Pescoço, Agosto/26: entrada real + análise dos auditores);
- `FISCALIZACAO_GABARITO_CABECA_PESCOCO_SAOMATEUS` = `...\fiscalizacao-dados\gabarito\sao-mateus-cabeca-pescoco\agosto-2026`
  (São Mateus - Cabeça e Pescoço, Agosto/26: entrada real + análise dos auditores);
- `FISCALIZACAO_GABARITO_CIRURGIA_GERAL_SAOMATEUS` = `...\fiscalizacao-dados\gabarito\sao-mateus-cirurgia-geral`
  (São Mateus - Cirurgia Geral: `julho-2026\` análise dos auditores, de onde a entrada é montada; `agosto-2026\`
  entrada real, só leitura). As colecistectomias de Julho/26 também rodam com os parâmetros do Lago Sul - Cirurgia
  Geral e têm de dar a mesma glosa;
- `FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL` = `...\fiscalizacao-dados\gabarito\lago-sul-cirurgia-geral`
  (Lago Sul - Cirurgia Geral: `agosto-2026\` entrada real transcrita do PDF do hospital, só leitura);
- `FISCALIZACAO_GABARITO_CIRURGIA_GERAL_HC` = `...\fiscalizacao-dados\gabarito\hc-cirurgia-geral` (HC Ceilândia -
  Cirurgia Geral, Julho/26: `julho-2026\` entrada real transcrita do PDF + análise dos auditores);
- `FISCALIZACAO_GABARITO_VASCULAR_SAOMATEUS` = `...\fiscalizacao-dados\gabarito\sao-mateus-vascular` (São Mateus -
  Vascular: `analise_auditores_055176.xlsx`, de onde as entradas de Julho/26 e Agosto/26 são montadas;
  `setembro-2026\` entrada real, só leitura);
- `FISCALIZACAO_GABARITO_OTORRINO_HUEB` = `...\fiscalizacao-dados\gabarito\hueb-otorrino` (HUEB - Otorrino,
  Outubro/26: `outubro-2026\` entrada transcrita do PDF, análise das auditoras e `conferencia_auditoras_10-2026.json`,
  as marcações de cada paciente tiradas das anotações delas, gerado por `gerar_conferencia.py` na mesma pasta).

Os testes nunca tocam o banco real: o `conftest.py` aponta os bancos para uma pasta temporária ao carregar
(antes até das fixtures de módulo).

Sem o atalho, o modo sem login liga assim (máquina de desenvolvimento):

```powershell
$env:FISCALIZACAO_SEM_LOGIN = "1"; streamlit run app.py --server.address 127.0.0.1   # "Admin (modo local)", com "Ver como"
```

Esse modo mostra a faixa "Modo local, sem login", com o nome de quem usa e a versão. Ele **só liga pela variável de ambiente** e só com o
servidor preso a este computador (`--server.address 127.0.0.1`, que o atalho já passa, ou o `config.toml` global do
Streamlit). O `secrets.toml` não liga esse modo, e abrir o endereço para a rede o desliga sozinho. Sem as chaves e sem essa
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

### Publicação: ligar o login

Nesta fase o login fica **desligado** (cada um roda na própria máquina pelo `Iniciar sistema.cmd`). O código do
login **não foi removido**: Google no Streamlit (`st.login`), OIDC no sistema web, usuários, papéis e registro.
Na publicação, ele é ligado sem reescrever nada. Roteiro:

1. **Onde roda:** servidor da SES ou nuvem, sempre com **HTTPS**. Banco e backups em disco local criptografado,
   fora de pasta sincronizada (OneDrive, Drive, Dropbox).
2. **Google Cloud:**
   - publicar o app OAuth (ou tipo **Interno**, se a SES usar Google Workspace);
   - cadastrar a URI de retorno do endereço definitivo (`https://<endereço>/oauth2callback`);
   - gerar um **`client_secret` novo**, que fica **só no servidor** (nunca no git nem no OneDrive).
3. **Segredos no servidor:**
   - `cookie_secret` e `FISCALIZACAO_SESSAO` novos (32+ caracteres);
   - `[acesso] admins` com o e-mail do administrador.
4. **Sem modo local:** `FISCALIZACAO_SEM_LOGIN` não existe no servidor, e o `Iniciar sistema.cmd` não é usado lá.
   Mesmo com a variável, o modo sem login não liga fora de `127.0.0.1`.
5. **Usuários:** o admin entra com o Google e cadastra os auditores na tela **Usuários** (papéis admin e auditor).
   O que cada auditor já fez na máquina dele fica com o autor `nome.sobrenome@modo.local`.
6. **Dados das máquinas locais:** levar ao servidor com os scripts existentes (`organizar_bancos.py` e, no sistema
   web, `importar_sqlite.py --contrato ...`), sempre com backup e conferência de totais.
7. **Antes de abrir para a equipe:** aplicar os itens de segurança da revisão v6 (Fase 0):
   - erros sem detalhes na tela;
   - limite de upload;
   - planilha exportada sem fórmula;
   - trava do modo sem login do web pelo endereço real.

## Fluxo (seção 2 do planejamento)

| Passo | Tela | O que acontece |
| --- | --- | --- |
| 0 | Contratos | Escolhe o contrato (HUEB, HC Ceilândia...). As demais telas só aparecem com um contrato escolhido |
| 1 | Competências | Importa o Excel, mostra prévia editável com erros, confere o total e grava |
| 2 | Conferência | Lista de pacientes e página de cada um: checklist (recebido/irregular e data), datas e conferência com o prontuário, itens cobrados, extras e observação. "Salvar" mantém em conferência; "Concluir conferência" marca conferido |
| 3–4 | Validação | Roda as regras, lista apontamentos; o auditor glosa ou aceita (justificativa obrigatória quando contraria o proposto); ação em lote |
| 5 | Fechamento | IMR com memória de cálculo, totais, conferência cruzada saída 1 × GACAC, exportação; fechar trava a competência (reabrir pede justificativa) e faz backup do banco |
| — | Recurso de glosa | Só em competência fechada. Importa a planilha de recurso do hospital (formato São Mateus com "Valor do recurso" ou Lago Sul com a lista de glosados; "Glosa aceita" = não recorre), o auditor marca os documentos que chegaram, as mesmas regras rodam de novo na memória (a conta regular não muda), IMR refeito para a competência inteira e valor ressarcido de IMR quando o % cai. Saídas: planilha do recurso e relatório do SEI (modelo SEI 221673229). Competência com recurso não reabre |

## Estrutura

```
app.py, ui_comum.py      interface (Streamlit) e portão de login
paginas/                 Contratos + as 4 telas + Usuários (só admin)
parametros/contratos/<nº>/*.yaml  um contrato por pasta: pacotes, preços com vigência, documentos, frases, prazos,
                         regras desligadas/textos próprios, IMR  ← mudar preço = editar YAML; contrato novo = pasta nova
                         (055041-2025 = HUEB, 055052-2025 = HC Ceilândia vascular; ver docs/plano_contrato_vascular.md)
parametros/relatorio_base.html  texto-base do relatório analítico (o mesmo para todos os contratos)
parametros/relatorio_recurso_base.html  texto do relatório do recurso de glosa (o resto vem do regular)
nucleo/                  regras de negócio, sem Streamlit (dá para trocar a interface depois)
  parametros.py          leitura dos YAML
  banco.py               SQLite (tabelas da seção 6) e migrações de esquema (PRAGMA user_version; 11 = recurso)
  importar.py            planilha de entrada (8.1)
  calculo.py             cálculo base (4.1) e consolidação das decisões
  regras.py              R00–R28 (na tela aparecem pelo nome); cada contrato liga/desliga pelo contrato.yaml
  observacao.py          rascunho da coluna OBSERVAÇÕES (4.4)
  imr.py                 IMR (5)
  servico.py             orquestra banco + regras + decisões
  acesso.py              login: usuários autorizados, papéis, registro de ações
  saida_analise.py       saída 1 (8.2)
  saida_gacac.py         saída 2 (8.3)
  recurso.py             recurso de glosa: planilha do hospital, análise pelos documentos, IMR e ressarcimento
  saida_recurso.py       planilha do recurso de glosa
testes/                  pytest
dados/                   sem variável de dados, a organização nova fica aqui (fora do Git); ver "Onde ficam os dados"
scripts/organizar_bancos.py  organização antiga -> nova (simula sem --gravar; nunca apaga)
scripts/testar.ps1       comando oficial de testes (exige os dois gabaritos)
scripts/montar_entrada_vascular.py  refaz a planilha de entrada de um mês a partir da análise dos auditores (gabarito)
scripts/exportar_contrato_pg.py  cópia de segurança de UM contrato do PostgreSQL (JSON)
scripts/limpar_copias_acesso.py  esvazia usuario/registro antigos nos bancos de contrato (simula sem --gravar; backup)
scripts/auditoria_c3.py  consulta só leitura de glosas em dobro antigas (R08 + R07/R09); --contrato <id>
scripts/auditoria_r12_r14.py  consulta só leitura de glosas R12/R14 sobre consulta não cobrada; --contrato <id>
scripts/retrato_competencia.py  retrato de uma competência para o gabarito (grava fora do repositório)
docs/                    inventários para o sistema novo (arredondamentos, SQL das telas)
```

## Decisões de implementação que vale revisar

- **R00 (nova):** paciente não conferido vira *bloqueio*. Sem isso, um paciente sem checklist geraria glosa de tudo.
- **Sobrestado** saiu do sistema (dúvida 23, decisão do Pedro em 11/11/2026): a decisão é só glosar ou aceitar.
  Continua fora também na Ginecologia (Pedro, 24/11/2026): o comprovante de fechamento da chave no SISREG ausente
  (cl. 4.5.30, "sob pena de sobrestamento") é só observação.
- **Extras** entram no "VALOR EMPRESA" (coluna S) e aparecem como linhas extras no bloco da GACAC.
- **R05 × R06 × R11:** um item faltante gera só um apontamento — R06 se o documento estava irregular, R11 para o duplo J, R05 nos demais.
- **R15:** como a entrada não tem data dos exames, o prazo consulta → cirurgia usa 30 dias (15 + 15). O prazo de
  15 dias até a 1ª consulta conta da **autorização do SISREG** (cliente, 13/11/2026: é a data do encaminhamento).
  O campo "data do encaminhamento" saiu da tela; a data digitada antes continua no banco, mas é **ignorada**.
- **R14 (Pedro, 24/11/2026; revisão v4, 1.3):** a consulta pré é comparada com a **data da cirurgia** da descrição
  cirúrgica; sem ela, com a admissão; nunca com a autorização do SISREG. Cobrada → glosa; não cobrada → observação.
  Comparação em 24/11, sobre cópias dos bancos: nenhum paciente mudou (Julho/26 v2, Agosto/26, vascular).
- **Feriados (revisão v4, 1.2):** `parametros/feriados.yaml` entra na assinatura dos parâmetros; incluir um feriado
  avulso revalida os prazos em dias úteis das competências abertas.
- **Decisões do Pedro de 13/11/2026 (revisão v3):** Julho/26 fica aberta de propósito (para ver o que muda a cada
  versão das regras; comparar sempre com o retrato do gabarito, nunca com o banco vivo); os alertas R15 novos de
  Julho/26 foram aprovados (gabarito v2); todo auditor vê todos os contratos (Streamlit e web); o vascular não tem
  lacre de OPME nem e-mail do CRDF no checklist; a duplicidade (R04) só procura dentro do mesmo contrato;
  Streamlit com um banco por contrato, web com um PostgreSQL só e o contrato em cada competência.
- **R22 e a descrição cirúrgica (Pedro, 16/11/2026):** a data da descrição NÃO entra nas datas impossíveis (R22
  como era antes da revisão v3). A R27 não glosa quando a descrição está no futuro, antes da admissão ou depois da alta.
- **Admissão vazia (cliente, 16/11/2026):** vale a data da autorização do SISREG nas datas impossíveis e nos prazos.
- **Contrato 058167/2026 — HUEB - Ginecologia (Pedro, 24/11/2026; `docs/plano_contrato_ginecologia.md`):** 4 pacotes
  de histerectomia com os mesmos itens (OCI, 4 consultas, USG transvaginal, AP). Cirurgia até 15 **dias úteis** após
  o laudo do risco (R15); 1ª pós até 15 dias úteis e 2ª pós até 40 dias (R13, alertas); dias úteis descontam os
  feriados de `parametros/feriados.yaml`. IMR 3 = consultas pós realizadas ÷ previstas (consulta não realizada com
  justificativa comprovada, marcada "não se aplica" na conferência, sai da conta). R12 glosa como no HUEB. Checklist do
  HUEB sem OPME, com o comprovante de fechamento da chave (observação; o sobrestado foi cancelado).
- **Contrato 055047/2025 — HUEB - Vascular (Pedro, 24/11/2026; `docs/plano_contrato_vascular_hueb.md`):** mesmo
  Edital 04/2025 e mesmo texto do HC Ceilândia (055052/2025): parâmetros copiados, só mudam cabeçalho, 1.162
  pacientes/ano, R$ 4.400.599,74 e preços desde 19/08/2025. IMR 3 abaixo de 85% → 2% e unilateral como no HC
  Ceilândia. Gabarito Junho/26 (entrada real): 27 pacientes, R$ 88.626,35, glosa zero, IMR 3 79,89% → 2%.
- **Contrato 055050/2025 — Lago Sul - Vascular (Pedro, 25/11/2026; `docs/plano_contrato_vascular_lagosul.md`):**
  mesmo Edital 04/2025; parâmetros do HC Ceilândia com 600 pacientes/ano, R$ 2.272.254,60 e preços desde 18/08/2025.
  O importador passou a aceitar o formato do Lago Sul (contrato com hífen, competência em linha própria, coluna
  "Chave", datas "Pré-/Pós- Cirurgica"). Gabarito Agosto/26 (entrada real, 48 pacientes): 46 batem com a planilha;
  2 têm a planilha contraditória (OBSERVAÇÃO × coluna de glosa) e seguem a OBSERVAÇÃO (Pedro: erro de preenchimento
  da tabela do auditor). Texto sem números no lugar de uma data ("Sem consulta pos") só avisa e grava a data vazia.
- **Contrato 055176/2025 — São Mateus - Vascular (Pedro, 07/12/2026; `docs/plano_contrato_vascular_saomateus.md`):**
  mesmo Edital 04/2025; parâmetros do Lago Sul com 500 pacientes/ano, R$ 1.893.545,50 e preços desde 25/08/2025
  (1º Termo Aditivo: prorrogação, preço igual). O importador passou a aceitar o SIGTAP só com o hífen
  ("040602056-6"). Gabarito com as entradas montadas da análise: Julho/26 (41 pacientes, glosa R$ 22.881,64) e
  Agosto/26 (16 pacientes, glosa R$ 462,44) batem centavo a centavo; a entrada real de Setembro/26 (14 pacientes)
  importa sem erro, só com o aviso "NÃO COMPARECEU".
- **Contrato 054990/2025 — Lago Sul - Cabeça e Pescoço (Pedro, 25/11/2026; `docs/plano_contrato_cabeca_pescoco_lagosul.md`):**
  primeiro contrato de cabeça e pescoço (Edital 06/2025): tireoidectomia total, R$ 7.370,00 (OCI, 4 consultas, cirurgia
  e anatomopatológico, com a última consulta pós depois do AP — R12), 150/ano, R$ 1.105.500,00. APAC ausente só
  observação; consultas cobradas sem dizer quais ("+3 Consultas") valem na ordem do checklist até o auditor corrigir na
  tela; sem compensação entre itens; sem limite de idade (R03 desligada, e a regra deixou de exigir `idade_minima`).
  O importador lê o valor numa 2ª aba (mesma linha) e os itens cobrados no PROCEDIMENTO (`itens_no_procedimento`, só
  neste pacote). Gabarito Agosto/26 (entrada real, 2 pacientes): glosa R$ 180,00 (planilha: "glosa técnica" R$ 80 e
  "descontado" R$ 40 — diferenças pelas decisões, explicadas no teste); IMR 3 78,57% → 2%.
- **Contrato 055363/2025 — São Mateus - Cabeça e Pescoço (Pedro, 26/11/2026; `docs/plano_contrato_cabeca_pescoco_saomateus.md`):**
  mesmo Edital 06/2025 do Lago Sul, com 2 pacotes: tireoidectomia total R$ 7.370,78 (245/ano) e parcial R$ 5.322,47
  (110/ano); anatomopatológico R$ 40,78; total da cl. 5.1 R$ 2.449.859,97 (contingência de 10% só do parcial, como no
  contrato). TSH e T4 livre (cl. 4.7.1.5, R$ 20,56) cobrados junto com o pacote viram **exame extra** na importação
  (`excedente_como_extra`): com laudo paga, sem laudo a R18 glosa. O importador passou a aceitar títulos em outra aba,
  competência no meio do texto, SIGTAP só com números, "VALOR TOTAL" ao lado de "VALOR SIGTAP" e duas datas na
  consulta pós ("24/08;14/09/2026": a 1ª vale, a 2ª é avisada). Gabarito Agosto/26 (entrada real, 6 pacientes): todos
  iguais à planilha — glosa R$ 12.854,93, aprovado R$ 29.424,24, IMR 5%.
- **R29 — consulta pré antes da autorização do SISREG (Pedro, 26/11/2026):** só alerta, em todos os contratos; o
  auditor decide glosar o total (Ap. I 5, paciente atendido antes da regulação). `VERSAO_REGRAS` = 10. No gabarito
  Julho/26 do HUEB apareceu em 1 paciente (nº 30), aceito sem mudar valor (`testes/test_gabarito.py`,
  `ALERTAS_NOVOS_ACEITOS`).
- **R23 — AIH sem glosa total (Pedro, 04/12/2026; entendimento institucional, Documento SEI nº 206112288):** o
  Espelho da AIH continua obrigatório no checklist, mas ausente ou irregular não glosa mais o paciente (efeito
  `observacao` no `documentos.yaml` dos 10 contratos). Vai para a observação ("- Espelho da AIH: não recebido.") e
  para o item 4 do relatório analítico (bloco "Ausência ou inconsistência da AIH", com o motivo do auditor).
  `VERSAO_REGRAS` = 12. Nenhum gabarito mudou: em nenhum mês auditado a AIH era o único motivo de glosa total.
  **Revisto em 14/12/2026 (Pedro):** só a AIH **irregular** (inconsistente) fica sem glosa (observação com o motivo e
  item 4). A AIH **ausente** (não apresentada) volta a dar glosa total: efeito `glosa_total` no `documentos.yaml` dos
  12 contratos, R23 de novo em `REGRAS_GLOSA_TOTAL`, frase `aih_ausente` na observação e paciente fora do IMR.
  `VERSAO_REGRAS` = 14. **Item 4 (texto aprovado pelo cliente, 14/12/2026):** o bloco "Ausência ou inconsistência da
  AIH" lista as duas (`relatorio.bloco_aih`); o parágrafo da ausente (glosa total, com a cláusula da R23 do
  `contrato.yaml`) e os da inconsistente (sem repercussão, SEI 206112288) só entram quando há paciente daquele tipo, e
  a linha da repercussão financeira sai em uma de três versões (blocos `ent_aih_*` do `relatorio_base.html`). Na
  Ginecologia a cláusula da R23 passou a "cl. 11.2.3".
- **Descrição cirúrgica irregular (Pedro, 11/12/2026):** glosa só o item da cirurgia (R06). A data dela não vale como
  data da cirurgia (`calculo.DATA_SO_SE_REGULAR`), então a R27 não glosa o total e os prazos contam da admissão:
  o paciente pode ter sido impedido de operar por segurança, e as consultas feitas são pagas. Descrição não recebida
  continua glosando só a cirurgia (R05). `VERSAO_REGRAS` = 13.
- **Item 4 — Descumprimento dos prazos assistenciais (Pedro, 08/12/2026; modelo do SEI 221940969):** bloco
  `ent_prazos` do relatório analítico, depois do da AIH. Lista os pacientes com consulta pós fora do prazo (R13; 1ª e
  2ª pós nos contratos com dois prazos) e com a 1ª consulta fora do prazo da autorização do SISREG (R15 `enc`), só os
  alertas que o auditor não glosou (o mesmo critério da observação). Cirurgia e exames fora do prazo ficam só no
  item 5. O trecho citado ("O contrato estabelece (grifo nosso)") vem do contrato da competência: `citacao_prazo` em
  cada `prazo_consulta_pos` (`pacotes.yaml`) e `citacao_encaminhamento` em `prazos` (`contrato.yaml`), com o grifo
  entre `**`; textos tirados dos PDFs dos 11 contratos. Sem regra nova: `VERSAO_REGRAS` não muda.
- **Item 4 — Ausência de comunicação de intercorrência grave à fiscalização (Pedro, 08/12/2026):** bloco
  `ent_intercorrencia`, depois do dos prazos. O auditor marca, na tela do paciente, "Intercorrência grave não
  comunicada à fiscalização" e é obrigado a escrever o que houve; o texto fica no JSON de correções
  (`intercorrencia_nao_comunicada`, sem mudar o banco) e vira linha da observação ("Intercorrência grave não
  comunicada à fiscalização: …"). As cláusulas citadas vêm de `citacao_intercorrencia` no `contrato.yaml`: mesmo
  texto em todos, número de cada contrato (11.1.25/11.1.19 e 11.2.20/11.2.21/11.3.22/11.2.26); a Ginecologia não
  tem a cláusula das 24 horas e sai no singular. Sem regra nova, sem glosa e sem efeito no IMR.
- **R30 — extra acima do previsto no contrato (Pedro, 26/11/2026; revisão v6, N.1):** extras separados da sobra do
  pacote têm teto (`excedente_como_extra`, `valor_unitario` e `max_qtd`): telas das hérnias do São Mateus Cirurgia
  Geral (R$ 125,00; até 1 ou 2) e TSH/T4 do São Mateus Cabeça e Pescoço (1 × R$ 20,56, cl. 4.7.1.5). Telas além do
  máximo, valor que não fecha em telas e TSH/T4 acima de R$ 20,56 são glosados **mesmo com o lacre ou o laudo**; sem o
  comprovante, a R18 glosa só a parte aceita (sem contar duas vezes). Na importação, o que passa do teto fica no valor
  do pacote e a R08 glosa. `VERSAO_REGRAS` = 11. Gabarito Julho/26 da Cirurgia Geral: 2 hérnias unilaterais com o
  SIGTAP da umbilical na análise (O.V.D.S., R.E.A.D.S.) corrigidas na montagem da entrada (Pedro confirmou: é a
  unilateral); com o SIGTAP errado numa planilha real, a R08 glosa R$ 1.300,00 de cada e a prévia avisa.
- **Contrato 055157/2025 — São Mateus - Cirurgia Geral (Pedro, 26/11/2026; `docs/plano_contrato_cirurgia_geral_saomateus.md`):**
  primeiro de cirurgia geral (Edital 08/2025): colecistectomia R$ 7.923,90 (4 consultas; pós até 10 dias e pós do
  histopatológico até 30 dias, R13 só alerta; R12), hernioplastias umbilical R$ 4.330, inguinal bilateral R$ 6.975 e
  inguinal/crural unilateral R$ 5.630; total da cl. 5.1 R$ 8.218.155,00. A **tela (OPME)** das hérnias, paga pela
  SIGTAP fora do pacote, vem somada no valor e o importador a separa como extra "OPME (tela)" (`excedente_como_extra`
  com `sem_texto`, `valor_unitario` R$ 125 e `max_qtd`); o lacre é o comprovante (sem lacre, R18: "cobrado sem o
  lacre", `regras.extras_sem_comprovante`). Bilateral feita de um lado só paga a unilateral (R26, glosa R$ 1.345).
  Duas datas sem ano na consulta pós ("17/08;24/08") usam o ano da competência. Gabarito Julho/26 (entrada montada
  da análise, 126 pacientes): todos iguais à planilha — glosa R$ 52.989,50, aprovado R$ 796.739,70, IMR 1%; 5 SIGTAP
  digitados errado na análise e 1 data de alta corrigidos e documentados no teste.
- **Contrato 055569/2026 — Lago Sul - Cirurgia Geral (Pedro, 27/11/2026; `docs/plano_contrato_cirurgia_geral_lagosul.md`):**
  mesmo Edital 08/2025 e mesmo texto do São Mateus - Cirurgia Geral, só com a colecistectomia (R$ 7.923,90, 184/ano;
  total da cl. 5.1 R$ 1.603.797,36; preços desde 04/03/2026). Cláusulas gerais renumeradas (4.3.6.x, 4.3.12.3,
  4.3.13.1); sem tela (OPME). Planilha do Daher: itens cobrados no PROCEDIMENTO, como no Lago Sul - Cabeça e Pescoço
  ("3 Consultas / OCI / Exame Anatomo Patologico" = R$ 7.823,90). O cabeçalho de Agosto/26 cita "055569/2025" (erro de
  ano do hospital): `contrato.numeros_aceitos_na_planilha` lista números aceitos com aviso na importação; qualquer
  outro número continua bloqueando. Sem análise própria ainda: as 78 colecistectomias do gabarito Julho/26 do São
  Mateus rodam com os parâmetros do Daher e dão a mesma glosa, paciente a paciente (R$ 49.969,50).
- **Contrato 055147/2025 — HC Ceilândia - Cirurgia Geral (Pedro, 27/11/2026; `docs/plano_contrato_cirurgia_geral_hc.md`):**
  mesmo Edital 08/2025, texto, pacotes, preços e cláusulas do São Mateus - Cirurgia Geral, com outras quantidades
  (184/60/37/26; total da cl. 5.1 R$ 2.334.477,86; preços desde 21/08/2025). O HC cobra a **tela numa linha própria**,
  abaixo do pacote, com o SIGTAP dela (nome, chave e datas mesclados ou repetidos): o importador junta toda linha com
  SIGTAP do grupo 07 (OPME) ao paciente de cima e a sobra vira o extra "OPME (tela)", como no São Mateus. A tela
  pequena (07.02.05.057-1, R$ 102) não está na lista do contrato (`excedente_como_extra.sigtaps`): é aceita (teto
  R$ 125) e a prévia avisa. Gabarito Julho/26 (entrada real transcrita do PDF, 20 pacientes): todos iguais à análise —
  glosa R$ 5.132,48, aprovado R$ 141.773,92, IMR 2% (R$ 2.835,48).
- **Contrato 055148/2025 — HUEB - Cirurgia Geral (Pedro, 11/12/2026; `docs/plano_contrato_cirurgia_geral_hueb.md`):**
  mesmo Edital 08/2025, texto, pacotes, preços e cláusulas do HC e do São Mateus - Cirurgia Geral; só mudam a
  quantidade anual da colecistectomia (183) e o total da cl. 5.1 (R$ 2.325.761,57). A planilha de Novembro/26 trouxe
  quatro situações novas, que valem para todos os contratos:
  - **Telas contadas pelo valor:** a sobra das hérnias vira tantas telas quantas o valor pede, até o máximo do contrato
    (R$ 204 na bilateral = 2 telas de R$ 102, pagas; R$ 304 = 2 telas, R$ 250 pagos e R$ 54 para a R08).
  - **Dois SIGTAP na mesma célula** ("04.07.04.009-9 / 04.07.04.003-0"): o 1º é o pacote; o outro vai para o
    PROCEDIMENTO com a marca "+ SIGTAP" e vira extra "Complicação/intercorrência" com o valor citado na OBSERVAÇÃO
    ("R$ 437,83"). Sem esse valor, a prévia barra.
  - **Cobrança parcial:** valor abaixo do pacote que a OBSERVAÇÃO explica centavo a centavo ("pré consulta e risco
    cirurgico" = R$ 230) entra só com os itens cobrados, com alerta; sem a explicação, o erro de 10% continua.
  - **Paciente não operado** (cirurgia não cobrada): no IMR 3 e na saída 1 conta só entre os itens cobrados; no IMR 1
    fica fora (sem data da cirurgia).
- **Contrato 057933/2026 — HUEB - Otorrino (Pedro, 14/12/2026; `docs/plano_contrato_otorrino_hueb.md`):** Edital
  03/2026, um pacote (septoplastia, R$ 7.364,88: consulta ×4, septoplastia, turbinectomia ×2, anatomopatológico ×2).
  Opções novas do YAML, só deste contrato:
  - `pacotes.yaml`: `extras_por_sigtap` (videoendoscopia nasal R$ 45,50 e OCI R$ 130,00 pela tabela SIGTAP, pelo
    código da célula ou pela palavra, com o valor do contrato e nunca o "R$" da OBSERVAÇÃO; a sobra que nenhum item
    explica vira o extra "exame"), `aceita_sigtap_de_item` (linha só com a consulta = paciente devolvido à regulação,
    cobrança parcial) e `uma_prova_para_todas` (a descrição cirúrgica comprova as 2 turbinectomias; o AP, os 2
    exames: unilateral ou exame único não glosa);
  - `documentos.yaml`: `so_com_cirurgia` (AIH, boletim anestésico, resumo de alta e óbito entram como "não se aplica"
    no paciente não operado); chave não fechada e boletim ausente/irregular dão glosa total (R24);
  - `contrato.yaml`: `prazos.cirurgia_inicio_documentos` (R15 conta do fim do pré-operatório: consulta pré,
    pré-anestésica e laudo da OCI), `imr_pacientes` (cl. 7.1.3: glosa total não tira o paciente do IMR, só os
    operados entram e a complicação do não operado conta no IMR 4) e `relatorio.pontos_esclarecimento` (campo livre
    no início do item 5, guardado na tabela `meta`, com o botão "Copiar da competência anterior").
  Mudanças que valem para todos: célula SIGTAP com "+" sem pontos é dividida; mais de duas datas na consulta pós usam
  a 1ª e a última (a prévia avisa); a R13 não avalia consulta pós marcada ausente; documento comum a dois itens sai uma
  vez nas linhas "não cobrada"; APAC do item 4 também com a OCI cobrada como extra. R12 desligada. Gabarito
  Outubro/26 (39 pacientes): glosa R$ 47.547,14 (a das auditoras + R$ 100 da 2ª pós do nº 17, decisão do Pedro),
  IMR 7% (R$ 8.392,39), a pagar R$ 111.498,83.
- **Cláusulas:** cada contrato informa as suas (`contrato.yaml`, `regras.clausulas`); sem cláusula, "padrão SES/DF".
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

20. ~~"Não se aplica" em documento de item~~ **Resolvida (26/11/2026):** fica como está (só óbito e consultas pós
    da Ginecologia, com justificativa obrigatória).
21. ~~IMR 1~~ **Resolvida (26/11/2026):** data da cirurgia = descrição cirúrgica → admissão; sem as duas, o paciente
    fica fora da média; negativos contam 0. A coluna I da saída 1 faz a mesma conta e a média do rodapé é a do IMR 1.
    **IMR sem os pacientes de glosa total (Pedro, 08/12/2026):** paciente com glosa total **decidida** sai dos 4
    indicadores (`servico.calcular_imr`); a memória de cálculo diz quantos saíram. Substitui a decisão de 13/11/2026
    (todos entravam). A saída 1 não muda: as linhas e o rodapé continuam com todos os pacientes; só o IMR, o desconto
    e a aba "Memória IMR" seguem a regra nova. Gabaritos que mudam de desconto: SM Vascular Julho/26 1% → 5% (tempo
    médio 30,19 dias) e Lago Sul CG 2% → 1% (itens 80,04%).
22. ~~Datas~~ **Resolvida (26/11/2026):** R02, R03 (idade), R13, R14, R15 e IMR 1 usam a mesma data da cirurgia
    (`regras.data_da_cirurgia`). Nos prazos, sem descrição nem admissão, conta da autorização do SISREG (16/11) e o
    texto diz isso; quando o auditor lança a admissão ou a data da descrição, o paciente entra no IMR 1 e o prazo
    conta da cirurgia. Gabarito HUEB Julho/26: 2 alertas R15 mudam e o IMR 1 vai de 20,29 para 19,20 dias, **sem
    mudar valor** — aprovado pelo Pedro em 26/11 (`testes/test_gabarito.py`, `DIFERENCAS_APROVADAS`).
23. ~~Sobrestado na saída 1~~ **Resolvida (11/11/2026):** o sobrestado saiu do sistema.
26. ~~Consulta fora de prazo e não cobrada~~ **Resolvida (11/11/2026):** a R12/R14 só gera observação, sem glosa.
24. ~~Valor da AIH~~ **Resolvida (26/11/2026):** a coluna "VALOR AIH" saiu da saída 1.

25. **Valor total da cl. 5.1.** Σ qtd anual × valor por paciente dá **R$ 4.557.697,45**. O planejamento cita
    **R$ 5.013.467,20**, que é exatamente 10% a mais. Pode ser acréscimo do Termo Aditivo, reserva ou erro de
    transcrição — conferir no contrato. O teste `test_total_anual_dos_pacotes` documenta isso.

## O que ainda falta (fases do plano)

- **Gabarito Julho/26** (plano geral, etapa 2.2): a competência 07/2026, auditada pelo Pedro dentro do
  sistema, é o gabarito (Agosto/26 não está auditado). O retrato fica fora do repositório e do OneDrive, porque
  tem dados de saúde:

  ```powershell
  python scripts/retrato_competencia.py <banco.db> 07/2026 <pasta fora do OneDrive> [--revalidar]
  $env:FISCALIZACAO_GABARITO = "<pasta>"; python -m pytest testes/test_gabarito.py
  python testes/test_gabarito.py <pasta>     # lista as diferenças de forma legível
  ```

  O teste revalida uma cópia do banco do retrato com as regras atuais e compara centavo a centavo.
  Versões: `v1_gabarito` (11/11/2026) e **`v2_gabarito` (16/11/2026, a que vale)**, gerada com `--revalidar` a
  partir de uma cópia do banco real: muda as observações, traz os 12 alertas R15 aprovados e os 7 bloqueios de
  data da descrição cirúrgica (ver revisão v3). O v1 continua guardado.
- **Fase 6:** uso em paralelo com a planilha manual.
- Itens da v2 (seção 11): leitura do PDF, preço automático dos extras, multiusuário.

## LGPD

Dados de saúde são sensíveis (art. 11). Os bancos ficam fora do Git e do OneDrive (`fiscalizacao-dados`). Não use dados reais
antes de confirmar a autorização, e mantenha o disco criptografado (**BitLocker** ligado em toda máquina com dados reais,
inclusive a do auditor: os backups são cópias completas).

- **Retenção dos backups (revisão v6, 3.2):** em cada `backups\`, as cópias de fechamento (`_fechada`) e de antes de
  excluir (`_antes_de_excluir`) ficam sempre; as demais (antes de atualizar, antes de limpar) ficam só as **30 mais
  novas** de cada banco (`banco.podar_backups`, a cada backup novo).
- **Dependências com versão fixa (3.1):** `requirements.txt` (uso), `requirements-dev.txt` (+ pytest),
  `requirements-web.txt` (web) e `requirements-web-dev.txt` (+ pytest e pgserver). Para subir uma versão, mude o
  arquivo, rode `scripts	estar.ps1` com os gabaritos e só então libere.

## Sistema web (etapa 3, em construção na branch `sistema-web`)

FastAPI + PostgreSQL (API em `app/`, migrações em `migrations/`) e front React + TypeScript (`web/`).
O Streamlit continua sendo o sistema em uso até a etapa 3.6.

```powershell
pip install -r requirements-web.txt                  # testes: requirements-web-dev.txt (pytest, pgserver)
cd web; npm install; npm run build; cd ..            # front pronto em web/dist (a API entrega)
$env:FISCALIZACAO_SEM_LOGIN = "1"                    # modo local, só em 127.0.0.1
alembic upgrade head                                 # cria/atualiza as tabelas
uvicorn app.main:criar --factory --port 8000         # abre em http://127.0.0.1:8000
```

- **Banco:** sem `FISCALIZACAO_PG_URL`, usa um PostgreSQL embutido (pacote `pgserver`) em
  `C:\Users\<você>\fiscalizacao-dados\pg-dev`, fora do OneDrive. Em servidor, sempre `FISCALIZACAO_PG_URL`.
- **Login:** `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `FISCALIZACAO_SESSAO` (segredo do cookie) e
  `FISCALIZACAO_ADMINS` (e-mails separados por vírgula). Sem o modo local, a API não sobe sem `FISCALIZACAO_SESSAO`
  nem com ele curto (menos de 32 caracteres; revisão v4, 0.1).
- **Trocar o segredo da sessão** (se ele aparecer em algum lugar; revisão v4, 0.1):
  `python -c "import secrets; print(secrets.token_hex(32))"`, depois `setx FISCALIZACAO_SESSAO <novo>` e abrir um
  terminal novo. As sessões abertas caem; é só entrar de novo. Nunca imprima o valor em listagem de variáveis.
- **Trazer os dados do sistema atual:** `python scripts/importar_sqlite.py <banco.db> <seu e-mail>` simula e mostra o
  relatório; com `--gravar`, grava. Os totais de cada competência são conferidos antes e depois.
- **Desenvolver o front:** `cd web; npm run dev` (Vite em http://127.0.0.1:5173, encaminhando `/api` para a porta 8000).
- **Testes:** `py -3.12 -m pytest testes_web` (sobe um PostgreSQL temporário; já está no `scripts\testar.ps1`) e
  `cd web; npx vitest run`. Os testes criam o app sem o front (`criar(..., com_front=False)`), então a pasta
  `web/dist` não atrapalha mais.
- **Vários contratos (revisão v3, fase 3):** migração 0002 (tipos de item extra por contrato, com gatilho; lado
  operado em coluna própria; pasta dos parâmetros no contrato). O cálculo (espelho do núcleo) serve qualquer
  contrato de `parametros/contratos/`. Todo usuário ativo vê todos os contratos ativos (a tabela
  `usuario_contrato` fica sem uso). A lista de competências usa a mesma conta do Fechamento.
- **Importar do Streamlit:** `python scripts/importar_sqlite.py <banco do contrato> <e-mail> --contrato <id>
  --acesso <acesso.db> [--gravar]`. Recusa banco de outro contrato (ou sem `meta.contrato_id`: rode antes o
  `organizar_bancos.py`) e competência já importada (salvo `--permitir-repetida`).
