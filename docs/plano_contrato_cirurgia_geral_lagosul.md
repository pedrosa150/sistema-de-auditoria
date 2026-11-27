# Plano: Contrato 055569/2026 (Lago Sul/Daher, Cirurgia Geral, só colecistectomia)

Status: **implementado em 27/11/2026** (branch `contrato-cirurgia-geral-lagosul`).

## Resultado da implementação

- **Testes:** 495 do Streamlit com os 8 gabaritos e 50 do web, todos verdes. Os 7 gabaritos antigos não mudaram.
- **Equivalência com o São Mateus** (`testes/test_gabarito_cirurgia_geral_lagosul.py`): as 78 colecistectomias de
  Julho/26 do São Mateus, importadas num banco do 055569-2026 com os parâmetros do Daher, batem centavo a centavo com
  a planilha dos auditores.
  - Cobrado R$ 618.064,20; glosa R$ 49.969,50; aprovado R$ 568.094,70.
  - Há 5 glosas totais e 73 parciais ou zeradas; nenhum bloqueio nem pendência.
- **Entrada de Agosto/26** (transcrita do PDF, conferida com a imagem da página): 25 pacientes, total R$ 195.597,50,
  sem erro na prévia.
  - Todos lidos como 3 consultas + OCI + AP + cirurgia = R$ 7.823,90.
  - Avisos: nº 16 com a chave e a AIH do nº 15 (R04); **pré depois da admissão nos nº 2, 8, 11, 17, 22 e 23**
    (R14 glosa a consulta se o auditor confirmar a data); "valor diferente do pacote" em todos (a 4ª consulta não é
    cobrada, como no Lago Sul - Cabeça e Pescoço).
  - O cabeçalho cita "055569/2025": a tela avisa e libera a importação.
- **Código:** `Parametros.situacao_contrato_planilha` (nucleo/parametros.py) e o aviso em paginas/competencias.py.
  `VERSAO_REGRAS` não mudou. O teste do São Mateus ganhou `processar(...)` e o número do contrato em
  `montar_entrada(...)`, para ser reaproveitado.
- **Atenção na transcrição:** o PDF tem as datas de consulta deslocadas uma linha quando extraído "com layout"; a
  ordem correta é a do conteúdo da página (`pdftotext -raw`), conferida linha a linha com a imagem.

## Contexto

É o 9º contrato e o 3º do Lago Sul/Daher. Vem do **mesmo Edital de Credenciamento nº 08/2025** do São Mateus Cirurgia
Geral (055157/2025, já no sistema), com o mesmo texto. A diferença é que tem **um único pacote**, a colecistectomia
videolaparoscópica. Por isso os parâmetros saem do 055157-2025, só com o pacote 1. Não há regra nova.

**Comparação contrato a contrato** (PDF SEI 195069641 × 055157/2025):

| | Daher 055569/2026 | São Mateus 055157/2025 |
|---|---|---|
| Pacotes | só colecistectomia, 184 por ano | colecistectomia (500) + 3 hérnias |
| Pacote da colecistectomia | OCI 130 + 4 consultas × 100 + AP 40,78 + cirurgia 7.353,12 = **R$ 7.923,90** | igual |
| Consultas pós (cl. 4.3.5.1.4) | 1ª até 10 dias; 2ª, após o histopatológico, até 30 dias | igual |
| Total da cl. 5.1 | R$ 1.457.997,60 + 10% = **R$ 1.603.797,36** | R$ 8.218.155,00 |
| Assinatura | 23/02/2026 (contratada) e **04/03/2026** (SES) | 25/08/2025 |
| IMR, Ap. I, documentos de 7.4.1.1 e 7.6 | iguais | — |
| Numeração das cláusulas gerais | 4.3.6.x, perfil em 4.3.12.3, critério em 4.3.13.1 | 4.3.9.x, 4.3.15.3, 4.3.16.1 |
| Tela (OPME) | não há (o pacote não tem hérnia) | hérnias |

Como no São Mateus, a cl. 5.1 traz a linha dos lotes rotulada "Valor estimado para pagamento de OPME's", o que é erro
de redação.

**Entrada de Agosto/26** (`cirurgia geral DAHE agosto.pdf`, só em PDF): 25 pacientes, todos a R$ 7.823,90, total
R$ 195.597,50.
- O layout é o mesmo das planilhas do Daher Cabeça e Pescoço: cabeçalho em linhas, coluna "Chave", PROCEDIMENTO e
  VALOR DO PROCEDIMENTO.
- PROCEDIMENTO: "COLECISTECTOMIA COM VIDEO / 3 Consultas / OCI / Exame Anatomo Patologico".
  - 3 × 100 + 130 + 40,78 + 7.353,12 = 7.823,90; a 4ª consulta não é cobrada, como no Daher Cabeça e Pescoço.
- O cabeçalho diz **"Nº 055569/2025"**, um erro de ano do hospital.

## Decisões do Pedro (27/11/2026)

1. **Número do contrato na planilha:** "055569/2025" é aceito, com aviso. Qualquer outro número continua bloqueado.
2. **Entrada em PDF:** eu monto o Excel a partir do PDF, conferido linha a linha, e guardo fora do repositório. Ele serve
   para o teste de leitura e para o Pedro importar.
3. **Conferência sem análise do Daher:** rodar as 78 colecistectomias do gabarito do São Mateus (Julho/26) com os
   parâmetros do Daher. A glosa tem de ser idêntica. O gabarito próprio entra quando o Daher for auditado.
4. **Nome:** "Lago Sul - Cirurgia Geral", prefixo `LagoSul-CirurgiaGeral`.

**Herdadas** (Daher Cabeça e Pescoço e São Mateus Cirurgia Geral, já na `main`):
- Itens lidos do PROCEDIMENTO (`itens_no_procedimento`).
- "3 Consultas" sem dizer quais valem na ordem do checklist (pré, pré-anestésica, pós 1); o auditor corrige na tela.
- Item a item, sem compensação; APAC ausente só gera observação.
- R13 com dois prazos, só alerta; consulta → cirurgia 30 dias, só alerta; pediátricos fora (R03, 18 anos).
- Boletim ilegível: alerta, com "glosar o total" (revisão v6); R29 e R30 valem para todos.

## 1. Parâmetros — `parametros/contratos/055569-2026/` (pasta nova)

Partir dos 4 YAML de `parametros/contratos/055157-2025/` (versão atual da `main`, com a revisão v6).

- **`contrato.yaml`:**
  - número "055569/2026", hospital "HOSPITAL LAGO SUL S/A", `hospital_curto` "Lago Sul - Cirurgia Geral", prefixo
    `LagoSul-CirurgiaGeral`;
  - `linha_edital` "Edital de Credenciamento nº 08/2025 - Contrato Nº 055569/2026";
  - `valor_total_cl_5_1: 1603797.36`;
  - **novo:** `numeros_aceitos_na_planilha: ["055569/2025"]`, com o comentário "erro de ano no cabeçalho do hospital,
    Agosto/26";
  - prazos e IMR iguais;
  - tipos de extra `exame`, `complicacao` e `uti` (sem `opme`); sem `extras_sem_comprovante` de tela;
  - desligadas: R09, R11, R16, R19, e também **R26/R28** (sem pacote bilateral);
  - **cláusulas renumeradas** pelo PDF do Daher:

    | Regra | Cláusula |
    |---|---|
    | R01, R29 | 4.3.3.1; 4.3.13.1; 7.4.1.1 II; Ap. I 5 |
    | R03 | 4.3.12.3 |
    | R07 | 4.3.5.1; Ap. I 4 |
    | R10 | 4.3.6.5 II; 4.3.6.7 |
    | R18 | 4.3.5.1.5; 4.3.6.8; 4.3.6.9 |
    | R20 | 4.3.6.6 |
    | demais | mesmas do São Mateus (4.3.3.x, 7.4.1.1, Ap. I) |

- **`pacotes.yaml`:** só o pacote 1, igual ao do São Mateus, com estas diferenças:
  - `qtd_anual: 184`;
  - preços desde **2026-03-04**;
  - `itens_no_procedimento: true`;
  - `palavras_itens` com "colecistectomia" para a cirurgia e "anatomo"/"histopatol" para o AP;
  - R12 e R13 iguais.
- **`documentos.yaml` / `frases.yaml`:** os do São Mateus, só com o pacote 1. Sem o lacre da tela e sem a frase da
  unilateral; cláusulas gerais renumeradas.

## 2. Código (pequeno, sem migração e sem mudar regra)

- **`nucleo/parametros.py`:** função `situacao_contrato_planilha(numero) -> "igual" | "aceito" | "outro"`, lendo
  `numeros_aceitos_na_planilha` do `contrato.yaml`.
- **`paginas/competencias.py`:** troca a comparação direta (linha 116) por essa função.
  - `"aceito"` mostra o aviso "A planilha cita o contrato 055569/2025; o contrato é 055569/2026 (erro conhecido do
    hospital)" e libera a importação;
  - `"outro"` continua bloqueando;
  - os outros contratos não mudam, porque não têm a lista.
- **`VERSAO_REGRAS`** não muda.
- **Leitura da planilha:** nada novo. O layout é o do Daher Cabeça e Pescoço, e o leitor de "3 Consultas" / OCI / AP
  pelo PROCEDIMENTO já existe. O teste confirma.

## 3. Entrada de Agosto/26 em Excel

- Transcrever as 25 linhas do PDF para
  `C:\Users\osrod\fiscalizacao-dados\gabarito\lago-sul-cirurgia-geral\agosto-2026\entrada_08-2026.xlsx`.
  - Formato do Daher: "HOSPITAL DAHER LAGO SUL" / "CONTRATO: Nº 055569/2025 – COLECISTECTOMIA" / "08/2026" e a linha de
    títulos com os mesmos nomes de coluna; total R$ 195.597,50.
- Conferir por script contra o texto do PDF: 25 nomes, chaves, AIH, 4 datas por paciente e valores.
- Pontos do hospital que o sistema vai sinalizar (não corrigir na transcrição):
  - nº 15 e 16 com a **mesma chave (76832) e a mesma AIH** (R04);
  - **consulta pré depois da admissão** em vários pacientes (pelo menos nº 2, 8, 11, 17, 22 e 23; a lista exata sai da
    conferência do Excel com o PDF). Parece que o hospital pôs a 1ª pós na coluna da pré. Gera alerta na prévia e R14
    quando o auditor confirmar a data;
  - AIH do nº 1 com dígito e hífen (532650023755-3), as demais sem.

## 4. Testes

- **`testes/test_cirurgia_geral_lagosul.py`:**
  - **Cadastro:** pacote R$ 7.923,90, 184 por ano, total da cl. 5.1 R$ 1.603.797,36, preços desde 04/03/2026, banco
    próprio, nome e prefixo.
  - **Igualdade com o São Mateus:** pacote 1, prazos, IMR, R12/R13 e documentos do pacote 1 iguais; diferem só o
    cabeçalho, a quantidade anual, a data dos preços e a numeração das cláusulas.
  - **Número da planilha:** 055569/2026 dá "igual", 055569/2025 dá "aceito" e 055157/2025 dá "outro"; nos outros
    contratos nada muda.
  - **Leitura da entrada real de Agosto** (pulada sem a variável): 25 pacientes, sem erro, total R$ 195.597,50.
    - Itens: 3 consultas + OCI + AP + cirurgia = R$ 7.823,90.
    - Avisos: chave e AIH repetidas, pré depois da cirurgia e número do contrato aceito.
  - **Casos de cálculo:** "3 Consultas" na ordem do checklist; OCI ausente R$ 130; pós 1 ausente R$ 100; R13 só
    alerta; pediátrico glosa total.
- **Equivalência com o São Mateus** (`testes/test_gabarito_cirurgia_geral_lagosul.py`):
  - reaproveita `ler_analise`, `montar_entrada` e `conferencia` de `testes/test_gabarito_cirurgia_geral_saomateus.py`,
    restritas às 78 colecistectomias de Julho/26, com o cabeçalho trocado para o Daher;
  - importa num banco do 055569-2026 e confere que **cada paciente tem a mesma glosa e o mesmo aprovado da planilha do
    São Mateus**;
  - usa a variável do gabarito do São Mateus Cirurgia Geral, que já existe, mais
    `FISCALIZACAO_GABARITO_CIRURGIA_GERAL_LAGOSUL` para a entrada de agosto.
- **Ajustes:**
  - `conftest.py` e `testar.ps1`: nova variável;
  - `test_revisao_v3.py`: parametrize de cláusulas, com "Ap. I" permitido;
  - listas de bancos próprios e de `itens_no_procedimento` (o 055569 passa a ser o 2º com a opção ligada);
  - `testes_web/test_modelo.py`: cadastro com 1 pacote.
- **Regressão:** os 7 gabaritos antigos sem mudança.

## 5. Documentação

- `docs/plano_contrato_cirurgia_geral_lagosul.md`: este plano e o resultado.
- README:
  - diagrama dos bancos;
  - variável;
  - parágrafo do contrato;
  - `numeros_aceitos_na_planilha`.

## Verificação

1. `scripts\testar.ps1` com todos os gabaritos e `py -3.12 -m pytest testes_web`, tudo verde.
2. As 78 colecistectomias do São Mateus dão o mesmo resultado com os parâmetros do Daher.
3. O Excel de agosto, transcrito do PDF, importa sem erro na prévia. O aviso do número do contrato aparece e a
   importação fica liberada.
4. Branch `contrato-cirurgia-geral-lagosul` num worktree fora do OneDrive. Commit, merge e versão de uso só com o ok do
   Pedro.
   - Depois do merge, a versão chega ao auditor quando o Pedro rodar `scripts\liberar_versao.ps1` (tag da revisão v6).
